/* Factory Flow Lab — Deterministic SimPy Event Replay & Live Demonstrator */

const GUIDED_STEPS = [
  {
    replay: "baseline",
    label: "Step 1 — Observe the factory",
    question: "How does a transformer tank move through the line?",
    caption: "Jobs enter from raw material input and flow through Fin Folding, Rib Welding, Assembly, the 3-server Welding Pool, Shot Blasting, Testing, and Painting to Finished Storage.",
    selectStation: "fin_folding",
    view: "flow"
  },
  {
    replay: "baseline",
    label: "Step 2 — Identify the constraint",
    question: "Which resource limits the baseline factory?",
    caption: "Fin Folding runs at 52.2 min/tank (100% utilization), capping the entire line at ~419 tanks/364 h. Downstream stations cannot exceed the bottleneck's release rate.",
    selectStation: "fin_folding",
    view: "flow"
  },
  {
    replay: "handling_fast_40",
    label: "Step 3 — Improve material handling",
    question: "Does faster material handling increase monthly output?",
    caption: "Moving from 10 to 40 m/min on the optimized S1 layout cuts average cycle time from 534.3 to 492.3 min (-7.9%), yet throughput remains fixed at 418 tanks/364 h.",
    selectStation: "fin_folding",
    view: "layout"
  },
  {
    replay: "demand_stress_530",
    label: "Step 4 — Increase demand",
    question: "What happens if we release 530 tanks/month into the baseline line?",
    caption: "Output stays capped at 419 tanks/364 h. Excess releases accumulate as unbounded WIP (avg 107.5 tanks) and drive cycle time from 502.5 to 4,430.3 min.",
    selectStation: "fin_folding",
    view: "flow"
  },
  {
    replay: "laser_paper_39_03",
    label: "Step 5 — Apply the proposed laser upgrade",
    question: "Does the 39.03 min laser cutting upgrade reach the 534-tank target?",
    caption: "No! Fin Folding speeds up, but the constraint immediately shifts to Rib Welding (50.1 min, 100% util). Output rises only from 419 to 436 tanks/364 h, with WIP piling up before Rib Welding.",
    selectStation: "rib_welding",
    view: "flow"
  },
  {
    replay: "seq_step_1",
    label: "Step 6 — Follow the bottleneck",
    question: "What happens after we expand Rib Welding capacity (1 → 2 servers)?",
    caption: "Output jumps to 472 tanks/364 h and the bottleneck migrates again to Shot Blasting (46.2 min, 100% util). Improve the system constraint, reassess the entire line, and repeat.",
    selectStation: "shot_blasting",
    view: "flow"
  }
];

const STATION_LABELS = {
  fin_folding: "Fin Folding",
  rib_welding: "Rib Welding",
  assembly: "Assembly",
  tank_welding_pool: "Welding Pool",
  welding_1: "Welding 1",
  welding_2: "Welding 2",
  welding_3: "Welding 3",
  shot_blasting: "Shot Blasting",
  testing: "Testing",
  painting_group: "Painting Line (D9)",
  washing_mc: "Washing",
  furnace: "Furnace",
  first_powder_coating: "Powder 1",
  chemical_treatment_1: "Chem. 1",
  second_powder_coating: "Powder 2",
  chemical_treatment_2: "Chem. 2",
  painted_tanks_storage: "Finished (D10)"
};

const PAINT_STATIONS = [
  "washing_mc", "furnace", "first_powder_coating",
  "chemical_treatment_1", "second_powder_coating", "chemical_treatment_2"
];

let meta = { departments: [], aisles: null, results: [] };
let replayData = null;
let eventIdx = 0;
let playing = false;
let simTime = 0;
let rafId = null;
let lastFrameTs = null;
let selectedStation = "fin_folding";
let expandPainting = false;
let currentView = "flow";
let currentStep = 0;

// Reconstructed state at current eventIdx
let simState = null;

function emptyState() {
  return {
    t: 0,
    completed: 0,
    created: 0,
    inSystem: new Set(),
    queues: {},     // station_id -> [entity_id]
    busy: {},       // station_id -> { id, start, dur }
    craneBusy: null,
    craneQueue: [],
    transports: {}  // entity_id -> { from, to, start, dur, link }
  };
}

function applyEvent(state, ev) {
  state.t = ev.t;
  const st = ev.station;
  const id = ev.id;
  switch (ev.type) {
    case "entity_created":
      state.created += 1;
      state.inSystem.add(id);
      break;
    case "queue_enter":
      if (!state.queues[st]) state.queues[st] = [];
      state.queues[st].push(id);
      break;
    case "processing_start": {
      const qKey = ev.extra && ev.extra.pool ? ev.extra.pool : st;
      if (state.queues[qKey]) {
        const i = state.queues[qKey].indexOf(id);
        if (i >= 0) state.queues[qKey].splice(i, 1);
      }
      state.busy[st] = { id, start: ev.t, dur: ev.dur || 1 };
      break;
    }
    case "processing_end":
      delete state.busy[st];
      break;
    case "crane_wait_start":
      state.craneQueue.push(id);
      break;
    case "crane_move_start": {
      const ci = state.craneQueue.indexOf(id);
      if (ci >= 0) state.craneQueue.splice(ci, 1);
      state.craneBusy = { id, start: ev.t, dur: ev.dur || 1 };
      break;
    }
    case "crane_move_end":
      state.craneBusy = null;
      break;
    case "transport_start":
      state.transports[id] = { from: ev.from, to: ev.to, start: ev.t, dur: ev.dur || 1, link: ev.extra && ev.extra.link };
      break;
    case "transport_end":
      delete state.transports[id];
      break;
    case "entity_completed":
      state.completed += 1;
      state.inSystem.delete(id);
      delete state.transports[id];
      break;
  }
}

function rebuildStateToIndex(idx) {
  const s = emptyState();
  const events = replayData ? replayData.events : [];
  const clamped = Math.max(0, Math.min(idx, events.length));
  for (let i = 0; i < clamped; i++) applyEvent(s, events[i]);
  simState = s;
  eventIdx = clamped;
  simTime = s.t;
}

function getFlowNodes() {
  if (!expandPainting) {
    return [
      { id: "fin_folding", x: 55, y: 165, w: 120, h: 78, dept: "D2" },
      { id: "rib_welding", x: 215, y: 165, w: 120, h: 78, dept: "D2" },
      { id: "assembly", x: 375, y: 165, w: 120, h: 78, dept: "D4" },
      { id: "tank_welding_pool", x: 535, y: 80, w: 165, h: 248, dept: "D5", isPool: true },
      { id: "shot_blasting", x: 745, y: 165, w: 120, h: 78, dept: "D6" },
      { id: "testing", x: 905, y: 165, w: 105, h: 78, dept: "D8" },
      { id: "painting_group", x: 1045, y: 165, w: 115, h: 78, dept: "D9", isPaintGroup: true },
      { id: "painted_tanks_storage", x: 1190, y: 175, w: 72, h: 58, dept: "D10", isSink: true }
    ];
  }
  return [
    { id: "fin_folding", x: 22, y: 165, w: 96, h: 72, dept: "D2" },
    { id: "rib_welding", x: 136, y: 165, w: 96, h: 72, dept: "D2" },
    { id: "assembly", x: 250, y: 165, w: 92, h: 72, dept: "D4" },
    { id: "tank_welding_pool", x: 360, y: 80, w: 130, h: 240, dept: "D5", isPool: true },
    { id: "shot_blasting", x: 508, y: 165, w: 92, h: 72, dept: "D6" },
    { id: "testing", x: 618, y: 165, w: 80, h: 72, dept: "D8" },
    { id: "washing_mc", x: 716, y: 165, w: 68, h: 72, dept: "D9" },
    { id: "furnace", x: 794, y: 165, w: 68, h: 72, dept: "D9" },
    { id: "first_powder_coating", x: 872, y: 165, w: 68, h: 72, dept: "D9" },
    { id: "chemical_treatment_1", x: 950, y: 165, w: 68, h: 72, dept: "D9" },
    { id: "second_powder_coating", x: 1028, y: 165, w: 68, h: 72, dept: "D9" },
    { id: "chemical_treatment_2", x: 1106, y: 165, w: 68, h: 72, dept: "D9" },
    { id: "painted_tanks_storage", x: 1192, y: 175, w: 68, h: 52, dept: "D10", isSink: true }
  ];
}

function el(tag, attrs = {}, text = null) {
  const node = document.createElementNS("http://www.w3.org/2000/svg", tag);
  for (const [k, v] of Object.entries(attrs)) node.setAttribute(k, v);
  if (text !== null) node.textContent = text;
  return node;
}

function renderFlowView() {
  const svg = document.getElementById("flowSvg");
  svg.innerHTML = "";
  if (!replayData || !simState) return;

  const summary = replayData.summary;
  const bn = summary.bottleneck_station;
  const nodes = getFlowNodes();

  // Connecting arrows
  for (let i = 0; i < nodes.length - 1; i++) {
    const a = nodes[i], b = nodes[i + 1];
    svg.appendChild(el("line", {
      x1: a.x + a.w, y1: a.y + a.h / 2,
      x2: b.x - 4, y2: b.y + b.h / 2,
      stroke: "#94a3b8", "stroke-width": 2.5
    }));
  }

  // Crane status banner
  const craneBusy = !!simState.craneBusy;
  const craneActive = summary.crane_enabled;
  svg.appendChild(el("rect", {
    x: 420, y: 18, width: 440, height: 32, rx: 16,
    fill: craneBusy ? "#fef3c7" : "#f1f5f9",
    stroke: craneBusy ? "#d97706" : "#cbd5e1", "stroke-width": 1.5
  }));
  const craneTxt = craneActive
    ? (craneBusy ? `Overhead Crane BUSY (Tank #${simState.craneBusy.id}) · Wait Q: ${simState.craneQueue.length}` : `Overhead Crane IDLE · Enabled on D4→D5, D5→D6`)
    : "Overhead Crane: Unassigned in Baseline (What-If Toggle Available)";
  svg.appendChild(el("text", {
    x: 640, y: 39, "text-anchor": "middle", "font-size": 12, "font-weight": 700,
    fill: craneBusy ? "#92400e" : "#475569"
  }, craneTxt));

  for (const n of nodes) {
    const isBN = (n.id === bn) || (n.isPaintGroup && PAINT_STATIONS.includes(bn));
    const isSelected = (n.id === selectedStation);
    const sm = summary.station_metrics[n.id] || {};
    const util = sm.utilization_pct ?? 0;

    let isBusy = !!simState.busy[n.id];
    let qList = simState.queues[n.id] || [];
    if (n.isPaintGroup) {
      isBusy = PAINT_STATIONS.some(ps => !!simState.busy[ps]);
      qList = PAINT_STATIONS.flatMap(ps => simState.queues[ps] || []);
    }

    const stroke = isBN ? "#dc2626" : (isSelected ? "#1b2a4a" : (isBusy ? "#0d9488" : "#cbd5e1"));
    const fill = n.isSink ? "#e2e8f0" : (isBN ? "#fff5f5" : (isBusy ? "#f0fdfa" : "#ffffff"));

    const g = el("g", { style: "cursor:pointer" });
    g.addEventListener("click", () => {
      selectedStation = n.isPaintGroup ? "chemical_treatment_1" : n.id;
      updateKPIs();
      renderFlowView();
    });

    g.appendChild(el("rect", {
      x: n.x, y: n.y, width: n.w, height: n.h, rx: 10,
      fill, stroke, "stroke-width": isBN ? 3.5 : (isSelected ? 2.5 : 1.8)
    }));

    // Department tag
    g.appendChild(el("text", {
      x: n.x + n.w / 2, y: n.y + 18, "text-anchor": "middle",
      "font-size": 10, "font-weight": 700, fill: "#64748b"
    }, n.dept));

    // Station label
    g.appendChild(el("text", {
      x: n.x + n.w / 2, y: n.y + (n.isPool ? 34 : 36), "text-anchor": "middle",
      "font-size": n.w < 80 ? 10 : 12.5, "font-weight": 700, fill: "#1b2a4a"
    }, STATION_LABELS[n.id] || n.id));

    if (n.isPool) {
      const members = ["welding_1", "welding_2", "welding_3"];
      members.forEach((wid, idx) => {
        const my = n.y + 52 + idx * 60;
        const wb = simState.busy[wid];
        const wFill = wb ? "#ccfbf1" : "#f8fafc";
        g.appendChild(el("rect", {
          x: n.x + 12, y: my, width: n.w - 24, height: 48, rx: 7,
          fill: wFill, stroke: wb ? "#0d9488" : "#cbd5e1", "stroke-width": 1.5
        }));
        g.appendChild(el("text", {
          x: n.x + n.w / 2, y: my + 20, "text-anchor": "middle",
          "font-size": 11, "font-weight": 700, fill: "#1b2a4a"
        }, STATION_LABELS[wid]));
        const wu = (summary.station_metrics[wid] || {}).utilization_pct ?? 0;
        g.appendChild(el("text", {
          x: n.x + n.w / 2, y: my + 36, "text-anchor": "middle",
          "font-size": 10, fill: wb ? "#0f766e" : "#64748b"
        }, wb ? `Tank #${wb.id} · ${wu}%` : `Idle · ${wu}%`));
      });
    } else if (n.isSink) {
      g.appendChild(el("text", {
        x: n.x + n.w / 2, y: n.y + 42, "text-anchor": "middle",
        "font-size": 13, "font-weight": 800, fill: "#1b2a4a"
      }, `${simState.completed}`));
    } else {
      g.appendChild(el("text", {
        x: n.x + n.w / 2, y: n.y + 53, "text-anchor": "middle",
        "font-size": 10.5, "font-weight": 600, fill: isBN ? "#dc2626" : "#475569"
      }, n.isPaintGroup ? "6 subprocesses" : `${util}% util`));

      // Processing progress bar
      if (isBusy && !n.isPaintGroup) {
        const b = simState.busy[n.id];
        const frac = Math.max(0.05, Math.min(1, (simTime - b.start) / (b.dur || 1)));
        g.appendChild(el("rect", { x: n.x + 12, y: n.y + n.h - 14, width: n.w - 24, height: 6, rx: 3, fill: "#e2e8f0" }));
        g.appendChild(el("rect", { x: n.x + 12, y: n.y + n.h - 14, width: (n.w - 24) * frac, height: 6, rx: 3, fill: isBN ? "#dc2626" : "#0d9488" }));
      }
    }

    // Queue tokens drawn above station
    const qLen = qList.length;
    if (qLen > 0) {
      const show = Math.min(qLen, 6);
      for (let qi = 0; qi < show; qi++) {
        g.appendChild(el("circle", {
          cx: n.x + 14 + qi * 16, cy: n.y - 14, r: 6.5,
          fill: "#d97706", stroke: "#fff", "stroke-width": 1.2
        }));
      }
      if (qLen > 6) {
        g.appendChild(el("text", {
          x: n.x + 14 + 6 * 16, y: n.y - 10, "font-size": 10.5, "font-weight": 700, fill: "#92400e"
        }, `+${qLen - 6}`));
      }
      g.appendChild(el("text", {
        x: n.x + n.w / 2, y: n.y - 26, "text-anchor": "middle",
        "font-size": 10, "font-weight": 700, fill: "#b45309"
      }, `Q: ${qLen}`));
    }

    if (isBN) {
      g.appendChild(el("rect", {
        x: n.x + n.w / 2 - 42, y: n.y + n.h + 8, width: 84, height: 20, rx: 10, fill: "#dc2626"
      }));
      g.appendChild(el("text", {
        x: n.x + n.w / 2, y: n.y + n.h + 22, "text-anchor": "middle",
        "font-size": 10, "font-weight": 800, fill: "#fff"
      }, "BOTTLENECK"));
    }

    svg.appendChild(g);
  }
}

function renderLayoutView() {
  const svg = document.getElementById("layoutSvg");
  svg.innerHTML = "";
  if (!meta.departments.length) return;

  // Map factory (x in [0,140], y in [0,570]) horizontally into SVG (900 x 440)
  const padX = 35, padY = 40;
  const scale = Math.min((900 - 2 * padX) / 570, (440 - 2 * padY) / 140);
  const sx = y => padX + y * scale;       // factory Y -> horizontal
  const sy = x => padY + (140 - x) * scale; // factory X -> vertical

  // Floor outline
  svg.appendChild(el("rect", {
    x: padX, y: padY, width: 570 * scale, height: 140 * scale,
    fill: "#ffffff", stroke: "#1b2a4a", "stroke-width": 2
  }));

  // Restricted T-shaped aisle
  if (meta.aisles) {
    const va = meta.aisles.vertical_aisle;
    const ha = meta.aisles.horizontal_aisle;
    svg.appendChild(el("rect", {
      x: sx(va.y), y: sy(va.x + va.width), width: va.height * scale, height: va.width * scale,
      fill: "#e2e8f0", opacity: 0.9
    }));
    svg.appendChild(el("rect", {
      x: sx(ha.y), y: sy(ha.x + ha.width), width: ha.height * scale, height: ha.width * scale,
      fill: "#e2e8f0", opacity: 0.9
    }));
  }

  // Centroid flow polyline D1 -> D10
  const byId = Object.fromEntries(meta.departments.map(d => [d.id, d]));
  const seq = ["D1","D2","D3","D4","D5","D6","D7","D8","D9","D10"];
  for (let i = 0; i < seq.length - 1; i++) {
    const a = byId[seq[i]], b = byId[seq[i + 1]];
    if (!a || !b) continue;
    svg.appendChild(el("line", {
      x1: sx(a.y), y1: sy(a.x), x2: sx(b.y), y2: sy(b.x),
      stroke: "#0d9488", "stroke-width": 2, "stroke-dasharray": "6,4", opacity: 0.75
    }));
  }

  const bn = replayData ? replayData.summary.bottleneck_station : "";
  const bnDept = { fin_folding: "D2", rib_welding: "D2", assembly: "D4", tank_welding_pool: "D5", shot_blasting: "D6", testing: "D8" }[bn];

  for (const d of meta.departments) {
    const x = sx(d.y - d.h / 2);
    const y = sy(d.x + d.w / 2);
    const w = d.h * scale;
    const h = d.w * scale;
    const isBN = d.id === bnDept;
    svg.appendChild(el("rect", {
      x, y, width: w, height: h, rx: 4,
      fill: isBN ? "#fee2e2" : "#f0fdfa",
      stroke: isBN ? "#dc2626" : "#0d9488",
      "stroke-width": isBN ? 3 : 1.5
    }));
    svg.appendChild(el("text", {
      x: x + w / 2, y: y + h / 2 - 4, "text-anchor": "middle",
      "font-size": 12, "font-weight": 800, fill: "#1b2a4a"
    }, d.id));
    svg.appendChild(el("text", {
      x: x + w / 2, y: y + h / 2 + 10, "text-anchor": "middle",
      "font-size": 9, fill: "#475569"
    }, d.name.slice(0, 14)));
  }

  svg.appendChild(el("text", {
    x: 450, y: 24, "text-anchor": "middle", "font-size": 13, "font-weight": 700, fill: "#1b2a4a"
  }, "Optimized MILP Layout (S1_Fixed_0m) — 140m × 570m Factory · Centroid Flow Lines"));
}

function updateKPIs() {
  if (!replayData || !simState) return;
  const s = replayData.summary;
  document.getElementById("kpiReplayDone").textContent = simState.completed;
  document.getElementById("kpiSimTime").textContent = `t = ${simTime.toFixed(1)} min`;
  document.getElementById("kpiMonthlyOut").textContent = s.throughput_364h;
  document.getElementById("kpiWip").textContent = `${simState.inSystem.size} / ${s.avg_wip.toFixed(1)}`;
  document.getElementById("kpiCT").textContent = `${s.avg_prod_ct_min.toFixed(1)} min`;
  document.getElementById("kpiBN").textContent = STATION_LABELS[s.bottleneck_station] || s.bottleneck_station;
  document.getElementById("kpiBNUtil").textContent = `${s.bottleneck_utilization_pct.toFixed(1)}% util`;

  const sel = s.station_metrics[selectedStation] || {};
  document.getElementById("kpiSelUtil").textContent = `${(sel.utilization_pct ?? 0).toFixed(1)}%`;
  document.getElementById("kpiSelName").textContent = selectedStation;

  const badge = document.getElementById("sourceBadge");
  badge.textContent = replayData.meta.source === "LIVE_SIMPY_RUN" ? "LIVE SIMPY RUN" : "PRECOMPUTED SIMPY RUN";
  badge.className = replayData.meta.source === "LIVE_SIMPY_RUN" ? "badge live" : "badge";

  document.getElementById("scrubber").max = replayData.events.length;
  document.getElementById("scrubber").value = eventIdx;
  document.getElementById("eventCounter").textContent = `${eventIdx} / ${replayData.events.length} events`;

  // Populate technical inspector table
  const tbody = document.querySelector("#stationTable tbody");
  tbody.innerHTML = "";
  const caps = replayData.capacities || {};
  const order = ["fin_folding","rib_welding","assembly","tank_welding_pool","welding_1","welding_2","welding_3","shot_blasting","testing","washing_mc","furnace","first_powder_coating","chemical_treatment_1","second_powder_coating","chemical_treatment_2"];
  for (const sid of order) {
    const c = caps[sid];
    const m = s.station_metrics[sid];
    if (!c || !m) continue;
    const tr = document.createElement("tr");
    if (sid === s.bottleneck_station) tr.style.background = "#fff5f5";
    tr.innerHTML = `<td><strong>${sid}</strong></td><td>${c.capacity_servers}</td><td>${c.service_time_min}</td><td>${c.nominal_capacity_per_month}</td><td>${m.utilization_pct}%</td><td>${m.avg_wait_time_min}</td>`;
    tbody.appendChild(tr);
  }
}

function render() {
  if (currentView === "flow") renderFlowView();
  else renderLayoutView();
  updateKPIs();
}

function tick(ts) {
  if (!playing || !replayData) return;
  if (lastFrameTs === null) lastFrameTs = ts;
  const dtSec = Math.min(0.1, (ts - lastFrameTs) / 1000);
  lastFrameTs = ts;
  const speed = parseFloat(document.getElementById("selSpeed").value || "1");
  simTime += dtSec * 40 * speed; // 40 simulated minutes per real second at 1x

  const events = replayData.events;
  while (eventIdx < events.length && events[eventIdx].t <= simTime) {
    applyEvent(simState, events[eventIdx]);
    eventIdx += 1;
  }
  render();
  if (eventIdx >= events.length) {
    playing = false;
    return;
  }
  rafId = requestAnimationFrame(tick);
}

async function loadReplay(name) {
  playing = false;
  if (rafId) cancelAnimationFrame(rafId);
  const res = await fetch(`/api/replay/${name}`);
  replayData = await res.json();
  rebuildStateToIndex(0);
  // Jump slightly forward so the audience immediately sees active jobs
  rebuildStateToIndex(Math.min(45, replayData.events.length));
  render();
}

async function runLive(opts) {
  playing = false;
  if (rafId) cancelAnimationFrame(rafId);
  const q = new URLSearchParams(opts).toString();
  const res = await fetch(`/api/run?${q}`);
  replayData = await res.json();
  rebuildStateToIndex(Math.min(45, replayData.events.length));
  render();
}

function setView(v) {
  currentView = v;
  document.getElementById("flowView").classList.toggle("active", v === "flow");
  document.getElementById("layoutView").classList.toggle("active", v === "layout");
  document.getElementById("btnViewFlow").classList.toggle("active", v === "flow");
  document.getElementById("btnViewLayout").classList.toggle("active", v === "layout");
  render();
}

async function selectGuidedStep(idx) {
  currentStep = idx;
  const st = GUIDED_STEPS[idx];
  document.querySelectorAll(".step-pill").forEach((b, i) => b.classList.toggle("active", i === idx));
  document.getElementById("narrativeLabel").textContent = st.label;
  document.getElementById("narrativeQuestion").textContent = st.question;
  document.getElementById("narrativeCaption").textContent = st.caption;
  selectedStation = st.selectStation;
  setView(st.view);
  await loadReplay(st.replay);
}

async function init() {
  // Always wire UI controls FIRST so buttons are clickable even if fetch fails
  document.getElementById("btnViewFlow").onclick = () => setView("flow");
  document.getElementById("btnViewLayout").onclick = () => setView("layout");
  document.getElementById("btnFullscreen").onclick = () => {
    if (!document.fullscreenElement) document.documentElement.requestFullscreen();
    else document.exitFullscreen();
  };
  document.querySelectorAll(".step-pill").forEach(btn => {
    btn.onclick = () => selectGuidedStep(parseInt(btn.dataset.step, 10));
  });

  document.getElementById("btnPlay").onclick = () => {
    if (!replayData) return;
    if (eventIdx >= replayData.events.length) rebuildStateToIndex(0);
    playing = true; lastFrameTs = null; rafId = requestAnimationFrame(tick);
  };
  document.getElementById("btnPause").onclick = () => { playing = false; };
  document.getElementById("btnReset").onclick = () => { playing = false; rebuildStateToIndex(0); render(); };
  document.getElementById("btnStep").onclick = () => {
    playing = false;
    if (replayData && eventIdx < replayData.events.length) {
      applyEvent(simState, replayData.events[eventIdx]);
      eventIdx += 1;
      simTime = simState.t;
      render();
    }
  };
  document.getElementById("scrubber").oninput = e => {
    playing = false;
    rebuildStateToIndex(parseInt(e.target.value, 10));
    render();
  };

  document.getElementById("btnLaser").onclick = () => selectGuidedStep(4);
  document.getElementById("btnImproveBN").onclick = () => selectGuidedStep(5);
  document.getElementById("btnRestore").onclick = () => selectGuidedStep(0);
  document.getElementById("btnTogglePaint").onclick = e => {
    expandPainting = !expandPainting;
    e.target.textContent = expandPainting ? "Collapse Painting (D9)" : "Expand Painting (D9)";
    render();
  };
  document.getElementById("btnRunLive").onclick = () => {
    runLive({
      transport: "MANHATTAN_PARAMETERIZED",
      speed: document.getElementById("selHandling").value,
      demand: document.getElementById("selDemand").value,
      crane: document.getElementById("chkCrane").checked ? "1" : "0",
      laser: currentStep >= 4 ? "1" : "0",
      improve_bn: currentStep >= 5 ? "1" : "0"
    });
  };

  try {
    const mres = await fetch("/api/meta");
    if (!mres.ok) throw new Error(`/api/meta failed: ${mres.status}`);
    meta = await mres.json();
    await selectGuidedStep(0);
  } catch (err) {
    console.error("Factory Flow Lab init error:", err);
    document.getElementById("narrativeCaption").textContent = "Error loading simulation data: " + err.message;
  }
}

init();
