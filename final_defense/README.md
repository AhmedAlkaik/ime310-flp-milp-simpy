# Factory Flow Lab — IME310 Final Defense Module

Local, offline-ready interactive simulation demonstrator and bottleneck migration analysis built directly on the verified `flp-simpy-baseline` SimPy engine and `flp-milp-benchmark` MILP layout outputs.

## Quick Start

1. **Launch the Interactive Demonstrator:**
   ```bash
   python final_defense/serve.py
   ```
   Open **http://127.0.0.1:8765** in your browser. Press **Fullscreen** for a 16:9 projector.

2. **Re-run the Bottleneck Migration Analysis & Regenerate Replays:**
   ```bash
   python final_defense/bottleneck_analysis.py
   python final_defense/generate_evidence.py
   ```

3. **Run All Verification Tests:**
   ```bash
   pytest -q final_defense/tests flp-simpy-baseline/tests flp-milp-benchmark/tests
   ```

## Contents

- `AUDIT.md` — Repository, data, and evidence audit.
- `DEFENSE_SUMMARY.md` — One-page engineering summary & 3–4 minute presenter script.
- `bottleneck_analysis.py` — Controlled SimPy bottleneck migration experiments + replay generator.
- `event_logger.py` — Minimally invasive chronological event logger.
- `serve.py` — Local stdlib HTTP server with `/api/replay/*` and live `/api/run`.
- `web/` — Offline-capable HTML/CSS/JS + SVG interactive demonstrator.
- `generate_evidence.py` — Presentation figure generator (`outputs/figures/`).
- `outputs/` — Reproducible CSV/JSON results, precomputed replays, and PNG charts.
- `tests/test_final_defense.py` — Regression, capacity, event-log, and bottleneck tests.
