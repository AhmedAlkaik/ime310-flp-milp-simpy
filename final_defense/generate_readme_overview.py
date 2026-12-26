"""Render the repository overview as a self-contained SVG using committed data.

Run from the repository root: python final_defense/generate_readme_overview.py
Uses only the Python standard library. No simulation or optimization is rerun.
"""
from pathlib import Path
import csv
import json
from html import escape

ROOT = Path(__file__).resolve().parents[1]
MILP = ROOT / "flp-milp-benchmark"
SCENARIO = "S1_Fixed_0m_40m_per_min"


def rows(path):
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def main():
    data = rows(MILP / "outputs" / "coordinates" / f"{SCENARIO}.csv")
    summary = next(row for row in rows(MILP / "outputs" / "benchmark_summary.csv")
                   if row["scenario"] == SCENARIO)
    results = {r["intervention"]: r for r in rows(ROOT / "final_defense" / "outputs" / "bottleneck_migration_results.csv")}
    aisles = json.loads((MILP / "data" / "aisles.json").read_text())
    baseline = int(results["baseline"]["throughput_364h"])
    laser = int(results["laser_paper_39_03"]["throughput_364h"])
    rib = int(results["seq_step_1_rib_welding"]["throughput_364h"])
    blasting = int(results["seq_step_2_shot_blasting"]["throughput_364h"])
    labels = {
        "D1": ("Raw material", "area"),
        "D2": ("Fin folding &", "rib welding"),
        "D3": ("Welded", "ribs"),
        "D4": ("Tank", "assembly"),
        "D5": ("Welding", "area"),
        "D6": ("Shot", "blasting"),
        "D7": ("Testing", "waiting"),
        "D8": ("Testing", "area"),
        "D9": ("Painting", "area"),
        "D10": ("Painted tanks", "storage"),
    }
    colors = ["#bbd5ed", "#f7d292", "#d5d9e5", "#a9d7cd", "#c5b9e8",
              "#eeb9ab", "#cde0a6", "#afd2de", "#e2c4dc", "#c9d1d8"]
    svg = ['<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="590" viewBox="0 0 1200 590" role="img" aria-labelledby="title desc">',
           '<title id="title">IME 310 project outcomes</title>',
           '<desc id="desc">Landscape rendering of the 40 m/min MILP layout and SimPy bottleneck migration results from the committed CSV files.</desc>',
           '<rect width="1200" height="590" rx="20" fill="#f6f8fb"/>',
           '<rect x="0" y="0" width="1200" height="112" rx="20" fill="#102c46"/>',
           '<rect x="0" y="92" width="1200" height="20" fill="#102c46"/>']

    def text(x, y, value, size=18, color="#102c46", weight=400, anchor="start"):
        svg.append(f'<text x="{x:.2f}" y="{y:.2f}" fill="{color}" font-family="Arial, Helvetica, sans-serif" font-size="{size}" font-weight="{weight}" text-anchor="{anchor}">{escape(str(value))}</text>')

    def rect(x, y, w, h, fill, stroke="none", radius=0):
        svg.append(f'<rect x="{x:.2f}" y="{y:.2f}" width="{w:.2f}" height="{h:.2f}" rx="{radius}" fill="{fill}" stroke="{stroke}" stroke-width="1.2"/>')

    text(30, 33, "IME 310  /  E-JUST   |   FINAL DEFENSE", 13, "#a5d6d4", 700)
    text(30, 75, "Facility Layout & Material Flow Optimization", 31, "#ffffff", 700)
    text(1170, 76, "Transformer tank manufacturing", 15, "#d7e8f5", 400, "end")

    text(31, 143, "01  /  OPTIMIZED FACILITY LAYOUT", 15, "#287c75", 700)
    text(31, 172, f'{float(summary["optimal_tmhc_le"]):,.2f} EGP  ·  Model optimum at assumed 40 m/min', 22, "#102c46", 700)
    # Use original y as horizontal screen position and original x as downward screen
    # position: a clockwise rotation of the plan, not a change to the model.
    x0, y0, scale = 34, 190, 1.98
    w, h = float(aisles["factory"]["height_m"])*scale, float(aisles["factory"]["width_m"])*scale
    rect(x0,y0,w,h,"#ffffff","#8e9ca8")
    for key in ("vertical_aisle", "horizontal_aisle"):
        a=aisles[key]
        rect(x0+float(a["y"])*scale,y0+float(a["x"])*scale,
             float(a["height"])*scale,float(a["width"])*scale,"#e2e8ef","#abb7c3")
    for i,row in enumerate(data):
        x,y,ww,hh = [float(row[k]) for k in ("x","y","w_eff","h_eff")]
        cx,cy=x0+y*scale,y0+x*scale
        rect(cx-hh*scale/2,cy-ww*scale/2,hh*scale,ww*scale,colors[i%len(colors)],"#526778",2)
        text(cx, cy-11,row["id"],13,"#102c46",700,"middle")
        for j,line in enumerate(labels[row["id"]]):
            text(cx,cy+4+j*13,line,11,"#102c46",400,"middle")
    text(34, 484, "570 m × 140 m shown horizontally  |  Grey = restricted T-aisle  |  10 departments; D2 houses two distinct stations",12,"#4b6074")
    text(34, 514, "02  /  SIMPY BOTTLENECK MIGRATION  (TANKS PER 364 OPERATING HOURS)", 14, "#287c75",700)
    span = 274
    for i,(name,number) in enumerate([("Baseline",baseline),("Fin folding upgrade",laser),("+ Rib welding capacity",rib),("+ Shot blasting capacity",blasting)]):
        x=34+i*290
        rect(x,529,span,45,"#e5edf4","none",7)
        text(x+13,548,name,12,"#4b6074",600)
        text(x+span-13,562,number,27,"#102c46",700,"end")
    svg.append("</svg>")
    out = ROOT / "final_defense" / "outputs" / "figures" / "project-overview.svg"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(svg)+"\n", encoding="utf-8")
    print(out.relative_to(ROOT))


if __name__ == "__main__":
    main()
