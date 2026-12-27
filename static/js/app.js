/* CACHE LAB — Frontend Controller
 * Handles UI state, Flask API calls, cache visualization, step-by-step playback,
 * and Chart.js rendering. All cache math & CSV generation happen in Python.
 */

const state = {
  traceFilename: null,
  traceMeta: null,
  steps: [],
  currentStepIdx: -1,
  playTimer: null,
  charts: {},
  simConfig: null,
};

// DOM refs
const el = (id) => document.getElementById(id);

function setStatus(text, mode = "ready") {
  el("statusText").textContent = text;
  const dot = el("statusDot");
  dot.className = "status-dot";
  if (mode === "busy") dot.classList.add("busy");
  if (mode === "error") dot.classList.add("error");
}

function showError(msg) {
  const banner = el("alertBanner");
  banner.textContent = msg;
  banner.classList.remove("hidden");
  setStatus("Error", "error");
}

function clearError() {
  el("alertBanner").classList.add("hidden");
}

function updateOrgControls() {
  const org = el("orgSelect").value;
  const assocField = el("assocField");
  const policyField = el("policyField");

  if (org === "Direct Mapped") {
    assocField.classList.add("hidden");
    policyField.classList.add("hidden");
  } else if (org === "Fully Associative") {
    assocField.classList.add("hidden");
    policyField.classList.remove("hidden");
  } else {
    assocField.classList.remove("hidden");
    policyField.classList.remove("hidden");
  }
  updateAddressSplitPreview();
}

function updateAddressSplitPreview() {
  const cap = parseInt(el("capacitySelect").value, 10);
  const block = parseInt(el("blockSizeSelect").value, 10);
  const org = el("orgSelect").value;
  const assocSel = parseInt(el("assocSelect").value, 10);

  if (cap < block) {
    el("setsWaysPill").textContent = "Invalid: Capacity < Block Size";
    return;
  }

  const numBlocks = cap / block;
  let ways = 1;
  let numSets = numBlocks;
  if (org === "Fully Associative") {
    ways = numBlocks;
    numSets = 1;
  } else if (org === "Set Associative") {
    ways = assocSel;
    if (numBlocks < ways) {
      el("setsWaysPill").textContent = `Invalid: ${numBlocks} blocks < ${ways} ways`;
      return;
    }
    numSets = numBlocks / ways;
  }

  const offsetBits = Math.log2(block);
  const indexBits = numSets > 1 ? Math.log2(numSets) : 0;
  const tagBits = 32 - indexBits - offsetBits;

  el("tagBitsPill").textContent = `Tag: ${tagBits} bits`;
  el("indexBitsPill").textContent = `Index: ${indexBits} bits`;
  el("offsetBitsPill").textContent = `Offset: ${offsetBits} bits`;
  el("setsWaysPill").textContent = `${numSets} Sets × ${ways} Ways (${numBlocks} Blocks)`;
}

function populateWorkloadOptions() {
  const catalog = window.WORKLOAD_CATALOG || {};
  const wname = el("workloadSelect").value;
  const spec = catalog[wname];
  if (!spec) return;

  const algoSel = el("algoSelect");
  algoSel.innerHTML = spec.algorithms
    .map((a) => `<option value="${a}">${a}</option>`)
    .join("");

  const sizeSel = el("sizeSelect");
  sizeSel.innerHTML = spec.input_sizes
    .map((s) => `<option value="${s.value}">${s.label}</option>`)
    .join("");

  // Invalidate cached trace filename so the newly selected workload generates fresh trace
  state.traceFilename = null;
  el("traceActiveBadge").textContent = "Trace Outdated — Generate or Run";
}

function getConfigPayload() {
  return {
    organization: el("orgSelect").value,
    capacity: parseInt(el("capacitySelect").value, 10),
    block_size: parseInt(el("blockSizeSelect").value, 10),
    associativity: parseInt(el("assocSelect").value, 10),
    replacement_policy: el("policySelect").value,
    workload_name: el("workloadSelect").value,
    algorithm: el("algoSelect").value,
    input_size: el("sizeSelect").value,
    trace_filename: state.traceFilename || "",
  };
}

async function generateTrace() {
  clearError();
  setStatus("Generating trace...", "busy");
  try {
    const payload = getConfigPayload();
    const res = await fetch("/api/generate-trace", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const data = await res.json();
    if (!data.ok) {
      showError(data.error || "Failed to generate trace.");
      return;
    }

    state.traceFilename = data.trace_filename;
    state.traceMeta = data;
    el("traceActiveBadge").textContent = `${data.algorithm} (${data.input_size}) · ${data.trace_length} refs`;
    el("traceLenVal").textContent = data.trace_length.toLocaleString();
    el("traceElemVal").textContent = `${data.element_size} B`;
    el("statRW").textContent = `Reads: ${data.reads.toLocaleString()} · Writes: ${data.writes.toLocaleString()}`;

    const dlBtn = el("btnDownloadTrace");
    dlBtn.href = `/download/trace/${encodeURIComponent(data.trace_filename)}`;
    dlBtn.classList.remove("disabled");

    renderTraceSample(data.sample || []);
    setStatus("Trace ready", "ready");
  } catch (err) {
    showError("Network error while generating trace: " + err.message);
  }
}

function renderTraceSample(sample) {
  const body = el("traceTableBody");
  if (!sample.length) {
    body.innerHTML = `<tr><td colspan="3" class="empty-cell">No addresses recorded.</td></tr>`;
    return;
  }
  body.innerHTML = sample
    .map(
      (row) => `
      <tr>
        <td>${row.index}</td>
        <td><span class="op-badge ${row.op === "W" ? "op-w" : "op-r"}">${row.op}</span></td>
        <td>${row.address_hex}</td>
      </tr>`
    )
    .join("");
}

async function runSimulation() {
  clearError();
  stopAutoPlay();
  setStatus("Running simulation...", "busy");
  try {
    // Generate trace automatically if none matches current selection
    if (!state.traceFilename) {
      await generateTrace();
      if (!state.traceFilename) return;
    }

    const payload = { ...getConfigPayload(), record_steps: true, max_steps: 150 };
    const res = await fetch("/api/simulate", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const data = await res.json();
    if (!data.ok) {
      showError(data.error || "Simulation failed.");
      return;
    }

    state.simConfig = data.geometry;
    state.steps = data.steps || [];
    state.currentStepIdx = state.steps.length - 1;

    updateStats(data.stats);
    renderCacheGrid(data.cache_state);
    updateStepUI();
    el("stepInfoBar").textContent =
      `Completed ${data.stats.total_accesses.toLocaleString()} accesses · ` +
      `Policy: ${data.replacement_policy} · Final cache snapshot shown (use Prev/Next to step through first ${state.steps.length} accesses).`;

    setStatus("Simulation complete", "ready");
  } catch (err) {
    showError("Network error during simulation: " + err.message);
  }
}

function updateStats(stats) {
  el("statTotal").textContent = stats.total_accesses.toLocaleString();
  el("statHits").textContent = stats.hits.toLocaleString();
  el("statMisses").textContent = stats.misses.toLocaleString();
  el("statHitRate").textContent = `${stats.hit_rate.toFixed(2)}%`;
  el("statMissRate").textContent = `${stats.miss_rate.toFixed(2)}%`;
  el("statRW").textContent = `Reads: ${stats.reads.toLocaleString()} · Writes: ${stats.writes.toLocaleString()}`;
  el("statEvictions").textContent = `Evictions: ${stats.evictions.toLocaleString()}`;
}

function renderCacheGrid(cacheState) {
  const wrap = el("cacheGridWrap");
  if (!cacheState || !cacheState.length) {
    wrap.innerHTML = `<div class="empty-state">No cache sets to display.</div>`;
    return;
  }

  wrap.innerHTML = cacheState
    .map((setObj) => {
      const blocksHtml = setObj.lines
        .map((line) => {
          const classes = ["cache-block"];
          if (line.valid) classes.push("valid");
          if (line.is_last) {
            classes.push(line.last_result === "HIT" ? "last-hit" : "last-miss");
          }
          const validBadge = line.valid
            ? `<span class="valid-dot">V:1</span>`
            : `<span class="invalid-dot">V:0</span>`;
          const hitMiss = line.is_last ? ` · ${line.last_result}` : "";
          return `
            <div class="${classes.join(" ")}">
              <div class="block-top">
                <span>B${line.way}${hitMiss}</span>
                ${validBadge}
              </div>
              <div class="block-tag">Tag: ${line.tag_hex}</div>
            </div>`;
        })
        .join("");

      return `
        <div class="cache-set-row">
          <div class="set-label">Set ${setObj.set_index}</div>
          <div class="set-blocks">${blocksHtml}</div>
        </div>`;
    })
    .join("");
}

function replaySnapshotAtStep(stepIdx) {
  if (!state.simConfig || stepIdx < 0 || stepIdx >= state.steps.length) return;
  const { num_sets, ways } = state.simConfig;
  const displaySets = Math.min(num_sets, 64);

  const grid = Array.from({ length: displaySets }, (_, s) => ({
    set_index: s,
    lines: Array.from({ length: ways }, (_, w) => ({
      way: w,
      valid: false,
      tag_hex: "-",
      is_last: false,
      last_result: null,
    })),
  }));

  for (let i = 0; i <= stepIdx; i++) {
    const ev = state.steps[i];
    if (ev.set_index < displaySets && ev.way < ways) {
      const line = grid[ev.set_index].lines[ev.way];
      line.valid = true;
      line.tag_hex = ev.tag_hex;
    }
  }

  const last = state.steps[stepIdx];
  if (last.set_index < displaySets && last.way < ways) {
    grid[last.set_index].lines[last.way].is_last = true;
    grid[last.set_index].lines[last.way].last_result = last.result;
  }

  renderCacheGrid(grid);
  el("stepInfoBar").textContent =
    `Step #${last.step + 1} | ${last.op} ${last.address_hex} → ` +
    `Tag ${last.tag_hex}, Set ${last.set_index}, Off ${last.offset} → ` +
    `Way ${last.way} [${last.result}]` +
    (last.evicted ? ` (Evicted ${last.evicted_tag_hex})` : "");
}

function updateStepUI() {
  const total = state.steps.length;
  el("stepCounter").textContent = total ? `Step ${state.currentStepIdx + 1} / ${total}` : "Step 0 / 0";
  el("btnStepBack").disabled = total === 0 || state.currentStepIdx <= 0;
  el("btnStepNext").disabled = total === 0 || state.currentStepIdx >= total - 1;
  el("btnStepPlay").disabled = total === 0;
}

function stopAutoPlay() {
  if (state.playTimer) {
    clearInterval(state.playTimer);
    state.playTimer = null;
    el("btnStepPlay").textContent = "Auto Play";
  }
}

function toggleAutoPlay() {
  if (state.playTimer) {
    stopAutoPlay();
    return;
  }
  if (!state.steps.length) return;
  if (state.currentStepIdx >= state.steps.length - 1) {
    state.currentStepIdx = 0;
  }
  el("btnStepPlay").textContent = "Pause";
  state.playTimer = setInterval(() => {
    replaySnapshotAtStep(state.currentStepIdx);
    updateStepUI();
    if (state.currentStepIdx >= state.steps.length - 1) {
      stopAutoPlay();
    } else {
      state.currentStepIdx += 1;
    }
  }, 260);
}

async function compareConfigurations() {
  clearError();
  setStatus("Running experiment suite...", "busy");
  try {
    if (!state.traceFilename) {
      await generateTrace();
      if (!state.traceFilename) return;
    }

    const res = await fetch("/api/compare", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(getConfigPayload()),
    });
    const data = await res.json();
    if (!data.ok) {
      showError(data.error || "Comparison failed.");
      return;
    }

    // Surface non-monotonic insight
    const insightBox = el("insightBox");
    if (data.non_monotonic_insight && data.non_monotonic_insight.summary) {
      insightBox.innerHTML = `<strong>Key Observation (${data.non_monotonic_insight.dimension}):</strong> ${data.non_monotonic_insight.summary}`;
      insightBox.classList.remove("hidden");
    }

    renderCharts(data);
    renderComparisonTable([...data.all_rows, ...data.workload_comparison]);
    setStatus("Comparison complete (CSVs saved)", "ready");
  } catch (err) {
    showError("Network error during comparison: " + err.message);
  }
}

function destroyChart(key) {
  if (state.charts[key]) {
    state.charts[key].destroy();
    delete state.charts[key];
  }
}

function commonChartOptions(yMax = 100) {
  return {
    responsive: true,
    maintainAspectRatio: false,
    plugins: {
      legend: { labels: { color: "#cbd5e1", font: { size: 10 } } },
    },
    scales: {
      x: { ticks: { color: "#94a3b8", font: { size: 10 } }, grid: { color: "rgba(30,45,74,0.4)" } },
      y: {
        min: 0,
        max: yMax,
        ticks: { color: "#94a3b8", font: { size: 10 }, callback: (v) => v + "%" },
        grid: { color: "rgba(30,45,74,0.4)" },
      },
    },
  };
}

function renderCharts(data) {
  if (typeof Chart === "undefined") {
    showError("Chart.js CDN could not be loaded (check internet connection). Tables and CSV exports still work.");
    return;
  }

  // 1. Capacity sweep
  destroyChart("capacity");
  state.charts.capacity = new Chart(el("capacityChart"), {
    type: "bar",
    data: {
      labels: data.capacity_sweep.map((r) => `${r.cache_capacity} B`),
      datasets: [
        { label: "Hit Rate %", data: data.capacity_sweep.map((r) => r.hit_rate), backgroundColor: "#06b6d4" },
        { label: "Miss Rate %", data: data.capacity_sweep.map((r) => r.miss_rate), backgroundColor: "#f43f5e" },
      ],
    },
    options: commonChartOptions(100),
  });

  // 2. Block Size sweep
  destroyChart("blockSize");
  state.charts.blockSize = new Chart(el("blockSizeChart"), {
    type: "line",
    data: {
      labels: data.block_size_sweep.map((r) => `${r.block_size} B`),
      datasets: [
        {
          label: "Hit Rate %",
          data: data.block_size_sweep.map((r) => r.hit_rate),
          borderColor: "#3b82f6",
          backgroundColor: "rgba(59,130,246,0.2)",
          fill: true,
          tension: 0.25,
        },
        {
          label: "Miss Rate %",
          data: data.block_size_sweep.map((r) => r.miss_rate),
          borderColor: "#f43f5e",
          backgroundColor: "rgba(244,63,94,0.12)",
          fill: false,
          tension: 0.25,
        },
      ],
    },
    options: commonChartOptions(100),
  });

  // 3. Associativity & Replacement Policy combined
  destroyChart("assocPolicy");
  const assocLabels = data.associativity_sweep.map((r) =>
    r.cache_organization === "Set Associative" ? `${r.associativity}-Way` : r.cache_organization.replace(" Associative", "")
  );
  const policyLabels = data.policy_sweep.map((r) => `Pol: ${r.replacement_policy}`);
  state.charts.assocPolicy = new Chart(el("assocPolicyChart"), {
    type: "bar",
    data: {
      labels: [...assocLabels, ...policyLabels],
      datasets: [
        {
          label: "Hit Rate %",
          data: [...data.associativity_sweep.map((r) => r.hit_rate), ...data.policy_sweep.map((r) => r.hit_rate)],
          backgroundColor: [
            ...assocLabels.map(() => "#3b82f6"),
            ...policyLabels.map(() => "#10b981"),
          ],
        },
      ],
    },
    options: commonChartOptions(100),
  });

  // 4. Workload comparison
  destroyChart("workload");
  state.charts.workload = new Chart(el("workloadChart"), {
    type: "bar",
    data: {
      labels: data.workload_comparison.map((r) => `${r.algorithm} (${r.input_size})`),
      datasets: [
        {
          label: "Hit Rate %",
          data: data.workload_comparison.map((r) => r.hit_rate),
          backgroundColor: ["#f43f5e", "#06b6d4", "#8b5cf6", "#3b82f6", "#10b981", "#f59e0b"],
        },
      ],
    },
    options: commonChartOptions(100),
  });
}

function renderComparisonTable(rows) {
  const body = el("compTableBody");
  body.innerHTML = rows
    .map(
      (r) => `
      <tr>
        <td>${r.workload_name}</td>
        <td>${r.algorithm}</td>
        <td class="num">${r.input_size}</td>
        <td class="num">${r.cache_capacity} B</td>
        <td class="num">${r.block_size} B</td>
        <td>${r.cache_organization}</td>
        <td class="num">${r.associativity}-way</td>
        <td>${r.replacement_policy}</td>
        <td class="num">${r.total_memory_accesses.toLocaleString()}</td>
        <td class="num">${r.cache_hits.toLocaleString()}</td>
        <td class="num">${r.cache_misses.toLocaleString()}</td>
        <td class="num rate-good">${Number(r.hit_rate).toFixed(2)}%</td>
        <td class="num rate-bad">${Number(r.miss_rate).toFixed(2)}%</td>
      </tr>`
    )
    .join("");
}

function resetAll() {
  stopAutoPlay();
  clearError();
  state.traceFilename = null;
  state.traceMeta = null;
  state.steps = [];
  state.currentStepIdx = -1;

  ["statTotal", "statHits", "statMisses", "statHitRate", "statMissRate", "traceLenVal", "traceElemVal"].forEach((id) => {
    el(id).textContent = "—";
  });
  el("statRW").textContent = "Reads: — · Writes: —";
  el("statEvictions").textContent = "Evictions: —";
  el("traceActiveBadge").textContent = "No Trace Loaded";
  el("btnDownloadTrace").classList.add("disabled");
  el("cacheGridWrap").innerHTML = `<div class="empty-state">No simulation data yet. Click <strong>Run Simulation</strong> to populate cache sets.</div>`;
  el("traceTableBody").innerHTML = `<tr><td colspan="3" class="empty-cell">Click <strong>Generate Trace</strong> or <strong>Run Simulation</strong> to view hex addresses.</td></tr>`;
  el("stepInfoBar").textContent = "Run a simulation to inspect cache sets, block tags, valid bits, and step-by-step hit/miss events.";
  el("insightBox").classList.add("hidden");
  updateStepUI();
  setStatus("Ready", "ready");
}

// Wire up events
document.addEventListener("DOMContentLoaded", () => {
  populateWorkloadOptions();
  updateOrgControls();

  el("orgSelect").addEventListener("change", updateOrgControls);
  el("capacitySelect").addEventListener("change", updateAddressSplitPreview);
  el("blockSizeSelect").addEventListener("change", updateAddressSplitPreview);
  el("assocSelect").addEventListener("change", updateAddressSplitPreview);

  el("workloadSelect").addEventListener("change", populateWorkloadOptions);
  el("algoSelect").addEventListener("change", () => {
    state.traceFilename = null;
    el("traceActiveBadge").textContent = "Trace Outdated — Generate or Run";
  });
  el("sizeSelect").addEventListener("change", () => {
    state.traceFilename = null;
    el("traceActiveBadge").textContent = "Trace Outdated — Generate or Run";
  });

  el("btnGenerateTrace").addEventListener("click", generateTrace);
  el("btnRunSim").addEventListener("click", runSimulation);
  el("btnCompare").addEventListener("click", compareConfigurations);
  el("btnReset").addEventListener("click", resetAll);

  el("btnStepBack").addEventListener("click", () => {
    if (state.currentStepIdx > 0) {
      state.currentStepIdx -= 1;
      replaySnapshotAtStep(state.currentStepIdx);
      updateStepUI();
    }
  });
  el("btnStepNext").addEventListener("click", () => {
    if (state.currentStepIdx < state.steps.length - 1) {
      state.currentStepIdx += 1;
      replaySnapshotAtStep(state.currentStepIdx);
      updateStepUI();
    }
  });
  el("btnStepPlay").addEventListener("click", toggleAutoPlay);
});
