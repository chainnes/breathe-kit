(function () {
  const state = {
    api: false,
    theme: localStorage.getItem("breathe-theme") || "light",
    indoor: null,
    outdoor: null,
    trend: [],
    alerts: [],
    evaluation: null,
    advisor: null,
  };

  const els = {
    badge: document.getElementById("data-badge"),
    themeToggle: document.getElementById("theme-toggle"),
    heroTitle: document.getElementById("hero-title"),
    heroCopy: document.getElementById("hero-copy"),
    aqiOrb: document.getElementById("aqi-orb"),
    aqiValue: document.getElementById("aqi-value"),
    aqiCategory: document.getElementById("aqi-category"),
    indoorMetrics: document.getElementById("indoor-metrics"),
    outdoorMetrics: document.getElementById("outdoor-metrics"),
    indoorStatus: document.getElementById("indoor-status"),
    outdoorStatus: document.getElementById("outdoor-status"),
    chart: document.getElementById("trend-chart"),
    advice: document.getElementById("advice-stack"),
    alerts: document.getElementById("alert-list"),
    advisorSource: document.getElementById("advisor-source"),
    advisorHeadline: document.getElementById("advisor-headline"),
    advisorBody: document.getElementById("advisor-body"),
    advisorNext: document.getElementById("advisor-next"),
    refreshBtn: document.getElementById("refresh-btn"),
    simulateBtn: document.getElementById("simulate-btn"),
  };

  function applyTheme(theme) {
    state.theme = theme;
    document.documentElement.setAttribute("data-theme", theme);
    localStorage.setItem("breathe-theme", theme);
    const dark = theme === "dark";
    els.themeToggle.setAttribute("aria-pressed", String(dark));
    els.themeToggle.textContent = dark ? "Light mode" : "Dark mode";
  }

  function metricBlock(reading) {
    if (!reading) {
      return "<div><dt>Status</dt><dd>No data</dd></div>";
    }
    const rows = [
      ["PM2.5", `${Number(reading.pm25).toFixed(1)} µg/m³`],
      ["PM10", `${Number(reading.pm10).toFixed(1)} µg/m³`],
      ["CO2", `${Math.round(reading.co2)} ppm`],
      ["Temperature", `${Number(reading.temperature).toFixed(1)} °C`],
      ["Humidity", `${Number(reading.humidity).toFixed(0)} %`],
      ["AQI", `${reading.aqi} · ${reading.aqi_label}`],
    ];
    return rows
      .map(([label, value]) => `<div><dt>${label}</dt><dd>${value}</dd></div>`)
      .join("");
  }

  function drawChart(points) {
    const canvas = els.chart;
    const ctx = canvas.getContext("2d");
    const width = canvas.width;
    const height = canvas.height;
    ctx.clearRect(0, 0, width, height);
    const styles = getComputedStyle(document.documentElement);
    const ink = styles.getPropertyValue("--muted").trim();
    const accent = styles.getPropertyValue("--accent").trim();
    const line = styles.getPropertyValue("--line").trim();
    ctx.strokeStyle = line;
    ctx.lineWidth = 1;
    for (let i = 0; i <= 4; i += 1) {
      const y = 16 + ((height - 36) * i) / 4;
      ctx.beginPath();
      ctx.moveTo(36, y);
      ctx.lineTo(width - 12, y);
      ctx.stroke();
    }
    if (!points.length) return;
    const maxAqi = Math.max(50, ...points.map((p) => p.aqi));
    ctx.strokeStyle = accent;
    ctx.lineWidth = 2.5;
    ctx.beginPath();
    points.forEach((point, index) => {
      const x = 36 + ((width - 52) * index) / Math.max(points.length - 1, 1);
      const y = height - 20 - ((height - 40) * point.aqi) / maxAqi;
      if (index === 0) ctx.moveTo(x, y);
      else ctx.lineTo(x, y);
    });
    ctx.stroke();
    ctx.fillStyle = ink;
    ctx.font = "12px sans-serif";
    ctx.fillText("0", 8, height - 16);
    ctx.fillText(String(Math.round(maxAqi)), 8, 20);
  }

  function render() {
    const indoor = state.indoor;
    const evaluation = state.evaluation;
    if (indoor && evaluation) {
      els.aqiValue.textContent = String(evaluation.aqi.aqi);
      els.aqiCategory.textContent = evaluation.aqi.label;
      els.aqiOrb.setAttribute("data-slug", evaluation.aqi.slug);
      els.heroTitle.textContent = `Indoor air is ${evaluation.aqi.label.toLowerCase()}`;
      els.heroCopy.textContent = evaluation.ventilation.detail;
      els.indoorStatus.textContent = indoor.room;
    }
    if (state.outdoor) {
      els.outdoorStatus.textContent = state.outdoor.room;
    }
    els.indoorMetrics.innerHTML = metricBlock(indoor);
    els.outdoorMetrics.innerHTML = metricBlock(state.outdoor);

    if (evaluation) {
      els.advice.innerHTML = `
        <div class="advice">
          <h3>${evaluation.ventilation.title}</h3>
          <p>${evaluation.ventilation.detail}</p>
        </div>
        <div class="advice">
          <h3>${evaluation.filtration.title}</h3>
          <p>${evaluation.filtration.detail}</p>
        </div>
      `;
    }

    if (!state.alerts.length) {
      els.alerts.innerHTML = "<li>No active threshold alerts.</li>";
    } else {
      els.alerts.innerHTML = state.alerts
        .slice(0, 8)
        .map(
          (alert) =>
            `<li data-severity="${alert.severity}"><strong>${alert.severity}</strong> · ${alert.message}</li>`
        )
        .join("");
    }

    if (state.advisor) {
      els.advisorSource.textContent =
        state.advisor.source === "llm" ? "LLM advisor" : "Deterministic offline fallback";
      els.advisorHeadline.textContent = state.advisor.headline;
      els.advisorBody.textContent = state.advisor.advice || state.advisor.summary;
      els.advisorNext.textContent = state.advisor.next_step;
    }

    drawChart(state.trend);
  }

  async function detectApi() {
    try {
      const response = await fetch("/api/health", { cache: "no-store" });
      return response.ok;
    } catch (_err) {
      return false;
    }
  }

  async function loadFromApi() {
    const [summaryRes, advisorRes] = await Promise.all([
      fetch("/api/summary"),
      fetch("/api/advisor?force_offline=true"),
    ]);
    if (!summaryRes.ok) throw new Error("summary failed");
    const summary = await summaryRes.json();
    const advisor = advisorRes.ok ? await advisorRes.json() : null;
    state.indoor = summary.latest.indoor;
    state.outdoor = summary.latest.outdoor;
    state.evaluation = summary.latest.evaluation;
    state.trend = (summary.trend || []).filter((row) => row.location === "indoor");
    state.alerts = (summary.latest.evaluation && summary.latest.evaluation.alerts) || summary.alerts || [];
    state.advisor = advisor;
    els.badge.textContent = "Live API · synthetic demo data";
  }

  function loadFromSynthetic() {
    const now = new Date();
    const indoor = window.BreatheSynthetic.reading("indoor", now, 0.3);
    const outdoor = window.BreatheSynthetic.reading("outdoor", now, -0.2);
    const evaluation = window.BreatheSynthetic.evaluate(indoor, outdoor);
    indoor.aqi = evaluation.aqi.aqi;
    indoor.aqi_label = evaluation.aqi.label;
    indoor.aqi_slug = evaluation.aqi.slug;
    const hist = window.BreatheSynthetic.history(12).filter((row) => row.location === "indoor");
    state.indoor = indoor;
    state.outdoor = outdoor;
    state.evaluation = evaluation;
    state.trend = hist;
    state.alerts = evaluation.alerts;
    state.advisor = window.BreatheSynthetic.advisor(indoor, evaluation);
    els.badge.textContent = "Standalone demo · synthetic telemetry";
  }

  async function refresh() {
    state.api = await detectApi();
    if (state.api) {
      try {
        await loadFromApi();
      } catch (_err) {
        loadFromSynthetic();
      }
    } else {
      loadFromSynthetic();
    }
    render();
  }

  async function pushSynthetic() {
    const sample = window.BreatheSynthetic.reading("indoor", new Date(), 1.1);
    if (state.api) {
      await fetch("/api/telemetry", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(sample),
      });
    }
    await refresh();
  }

  els.themeToggle.addEventListener("click", () => {
    applyTheme(state.theme === "dark" ? "light" : "dark");
    render();
  });
  els.refreshBtn.addEventListener("click", refresh);
  els.simulateBtn.addEventListener("click", pushSynthetic);

  applyTheme(state.theme);
  refresh();
  setInterval(refresh, 15000);
})();
