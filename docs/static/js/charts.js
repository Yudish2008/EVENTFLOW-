/* EVENTFLOW Chart.js Visualization & Sparkline Engine */
(function () {
  const EF = (window.EventFlow = window.EventFlow || {});
  const chartRegistry = {};

  function getThemeColors() {
    const cs = getComputedStyle(document.documentElement);
    return {
      text: cs.getPropertyValue("--text-secondary").trim() || "#94A3B8",
      grid: cs.getPropertyValue("--chart-grid").trim() || "rgba(148,163,184,0.12)",
      primary: cs.getPropertyValue("--accent-primary").trim() || "#7C5CFC",
      secondary: cs.getPropertyValue("--accent-secondary").trim() || "#3997FF",
      success: cs.getPropertyValue("--status-success").trim() || "#22C55E",
      warning: cs.getPropertyValue("--status-warning").trim() || "#F59E0B",
      error: cs.getPropertyValue("--status-error").trim() || "#EF4444",
    };
  }

  EF.renderChart = function (canvasId, configBuilder) {
    const canvas = document.getElementById(canvasId);
    if (!canvas || !window.Chart) return null;
    if (chartRegistry[canvasId]) {
      chartRegistry[canvasId].destroy();
    }
    const palette = getThemeColors();
    const cfg = configBuilder(palette, canvas.getContext("2d"));
    cfg.options = cfg.options || {};
    cfg.options.responsive = true;
    cfg.options.maintainAspectRatio = false;
    cfg.options.animation = EF.prefersReducedMotion && EF.prefersReducedMotion() ? false : { duration: 680 };

    const instance = new window.Chart(canvas, cfg);
    chartRegistry[canvasId] = instance;
    canvas._efBuilder = configBuilder;
    return instance;
  };

  EF.renderSparkline = function (svgEl, values, color = "#7C5CFC") {
    if (!svgEl || !values || !values.length) return;
    const w = 120;
    const h = 28;
    const min = Math.min(...values);
    const max = Math.max(...values);
    const span = max - min || 1;
    const pts = values
      .map((v, idx) => {
        const x = (idx / Math.max(1, values.length - 1)) * w;
        const y = h - 4 - ((v - min) / span) * (h - 8);
        return `${x.toFixed(1)},${y.toFixed(1)}`;
      })
      .join(" ");
    svgEl.setAttribute("viewBox", `0 0 ${w} ${h}`);
    svgEl.innerHTML = `<polyline fill="none" stroke="${color}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" points="${pts}" />`;
  };

  // Re-theme active charts cleanly when user toggles dark/light mode
  document.addEventListener("eventflow:theme_changed", () => {
    Object.keys(chartRegistry).forEach((id) => {
      const canvas = document.getElementById(id);
      if (canvas && canvas._efBuilder) {
        EF.renderChart(id, canvas._efBuilder);
      }
    });
  });
})();
