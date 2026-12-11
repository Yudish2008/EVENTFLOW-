/* EVENTFLOW Theme & Reduced Motion Persistence */
(function () {
  const EF = (window.EventFlow = window.EventFlow || {});

  function applyTheme(theme) {
    const resolved = theme === "light" ? "light" : "dark";
    document.documentElement.setAttribute("data-theme", resolved);
    localStorage.setItem("ef_theme", resolved);

    document.querySelectorAll("[data-theme-toggle]").forEach((btn) => {
      btn.setAttribute("aria-pressed", resolved === "light" ? "true" : "false");
      const iconMoon = btn.querySelector("[data-icon-moon]");
      const iconSun = btn.querySelector("[data-icon-sun]");
      if (iconMoon && iconSun) {
        iconMoon.style.display = resolved === "dark" ? "none" : "block";
        iconSun.style.display = resolved === "dark" ? "block" : "none";
      }
    });
    document.dispatchEvent(new CustomEvent("eventflow:theme_changed", { detail: { theme: resolved } }));
  }

  EF.toggleTheme = async function () {
    const current = document.documentElement.getAttribute("data-theme") || "dark";
    const next = current === "dark" ? "light" : "dark";
    applyTheme(next);
    try {
      await EF.apiFetch("/api/preferences/theme/", { method: "POST", body: { theme: next } });
    } catch (_) {
      // Local preference already saved
    }
  };

  EF.setReducedMotion = function (enabled) {
    document.documentElement.setAttribute("data-reduced-motion", enabled ? "true" : "false");
    localStorage.setItem("ef_reduced_motion", enabled ? "1" : "0");
  };

  document.addEventListener("DOMContentLoaded", () => {
    const savedTheme = localStorage.getItem("ef_theme") || document.documentElement.getAttribute("data-theme") || "dark";
    applyTheme(savedTheme);

    if (localStorage.getItem("ef_reduced_motion") === "1") {
      EF.setReducedMotion(true);
    }

    document.querySelectorAll("[data-theme-toggle]").forEach((btn) => {
      btn.addEventListener("click", EF.toggleTheme);
    });
  });
})();
