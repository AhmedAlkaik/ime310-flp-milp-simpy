"""Lightweight local HTTP server for Factory Flow Lab (zero external dependencies).

Serves static assets from `final_defense/web/`, precomputed replays from
`final_defense/outputs/replays/`, and provides `/api/run` for live SimPy reruns.
"""

from __future__ import annotations

import http.server
import json
import mimetypes
import socketserver
import sys
import urllib.parse
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
REPO_ROOT = BASE_DIR.parent
WEB_DIR = BASE_DIR / "web"
OUTPUT_DIR = BASE_DIR / "outputs"
REPLAY_DIR = OUTPUT_DIR / "replays"
MILP_COORDS = REPO_ROOT / "flp-milp-benchmark" / "outputs" / "coordinates" / "S1_Fixed_0m.csv"
AISLES_JSON = REPO_ROOT / "flp-milp-benchmark" / "data" / "aisles.json"

for p in (str(REPO_ROOT), str(REPO_ROOT / "flp-simpy-baseline")):
    if p not in sys.path:
        sys.path.insert(0, p)

from final_defense.bottleneck_analysis import run_single_experiment

PORT = 8765


class FactoryFlowHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, format: str, *args: object) -> None:
        return  # Keep terminal output quiet during presentations

    def _send_json(self, data: object, status: int = 200) -> None:
        raw = json.dumps(data, separators=(",", ":"))
        raw = raw.replace(":NaN", ":null").replace(",NaN", ",null").replace("[NaN", "[null")
        body = raw.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path

        if path == "/api/meta":
            import csv

            depts = []
            with open(MILP_COORDS, newline="", encoding="utf-8") as f:
                for row in csv.DictReader(f):
                    depts.append(
                        {
                            "id": row["id"],
                            "name": row["name"],
                            "x": float(row["x"]),
                            "y": float(row["y"]),
                            "w": float(row["w_eff"]),
                            "h": float(row["h_eff"]),
                        }
                    )
            aisles = json.loads(AISLES_JSON.read_text(encoding="utf-8"))
            results_path = OUTPUT_DIR / "bottleneck_migration_results.json"
            results = json.loads(results_path.read_text(encoding="utf-8")) if results_path.exists() else []
            self._send_json({"departments": depts, "aisles": aisles, "results": results})
            return

        if path.startswith("/api/replay/"):
            name = path.removeprefix("/api/replay/").strip()
            rfile = REPLAY_DIR / f"{name}.json"
            if not rfile.exists():
                self._send_json({"error": f"Replay '{name}' not found."}, status=404)
                return
            raw = rfile.read_text(encoding="utf-8")
            raw = raw.replace(":NaN", ":null").replace(",NaN", ",null").replace("[NaN", "[null")
            body = raw.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return

        if path == "/api/run":
            qs = urllib.parse.parse_qs(parsed.query)
            laser = qs.get("laser", ["0"])[0] == "1"
            improve_bn = qs.get("improve_bn", ["0"])[0] == "1"
            demand = qs.get("demand", ["unlimited_supply"])[0]
            speed = float(qs.get("speed", ["40"])[0])
            transport_mode = qs.get("transport", ["TABLE_A4"])[0]
            crane = qs.get("crane", ["0"])[0] == "1"

            overrides: dict[str, dict[str, object]] = {}
            if laser:
                overrides["fin_folding"] = {"service_time_min": 39.03}
            if improve_bn:
                target = "rib_welding" if laser else "fin_folding"
                overrides[target] = {**overrides.get(target, {}), "capacity": 2}

            summary, replay = run_single_experiment(
                name="live_custom",
                label="Live SimPy Run",
                description=f"Live run (transport={transport_mode}, speed={speed} m/min, crane={crane}, laser={laser}).",
                evidence_status="LIVE_SIMULATION_RUN",
                arrival_scenario=demand,
                transport_mode=transport_mode,
                handling_speed_m_per_min=speed,
                crane_enabled=crane,
                station_overrides=overrides or None,
                capture_replay=True,
                replay_max_time=2400.0,
            )
            if replay is not None:
                replay["meta"]["source"] = "LIVE_SIMPY_RUN"
            self._send_json(replay or summary)
            return

        # Serve static files from WEB_DIR
        rel = "index.html" if path in ("/", "") else path.lstrip("/")
        fpath = (WEB_DIR / rel).resolve()
        if not str(fpath).startswith(str(WEB_DIR.resolve())) or not fpath.exists() or not fpath.is_file():
            self.send_error(404, "Not found")
            return
        mime, _ = mimetypes.guess_type(str(fpath))
        body = fpath.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", mime or "application/octet-stream")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)


def main() -> None:
    port = int(sys.argv[1]) if len(sys.argv) > 1 else PORT
    socketserver.ThreadingTCPServer.allow_reuse_address = True
    with socketserver.ThreadingTCPServer(("127.0.0.1", port), FactoryFlowHandler) as httpd:
        print(f"Factory Flow Lab running at http://127.0.0.1:{port}")
        print("Press Ctrl+C to stop.")
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
