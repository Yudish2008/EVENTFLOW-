/* EVENTFLOW Core App Utilities, Branded Loader, API Client, Modals & Toasts */
(function () {
  const EF = (window.EventFlow = window.EventFlow || {});

  EF.getCookie = function (name) {
    const match = document.cookie.match(new RegExp("(^| )" + name + "=([^;]+)"));
    return match ? decodeURIComponent(match[2]) : "";
  };

  EF.getCsrfToken = function () {
    const meta = document.querySelector('meta[name="csrf-token"]');
    return EF.getCookie("csrftoken") || (meta ? meta.getAttribute("content") : "");
  };

  EF.escapeHtml = function (str) {
    if (str === null || str === undefined) return "";
    return String(str)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  };

  EF.apiFetch = async function (url, options = {}) {
    const opts = { ...options };
    opts.headers = {
      Accept: "application/json",
      ...(options.headers || {}),
    };
    const method = (opts.method || "GET").toUpperCase();
    if (method !== "GET" && method !== "HEAD") {
      opts.headers["X-CSRFToken"] = EF.getCsrfToken();
      if (opts.body && typeof opts.body === "object" && !(opts.body instanceof FormData)) {
        opts.headers["Content-Type"] = "application/json";
        opts.body = JSON.stringify(opts.body);
      }
    }
    const resp = await fetch(url, opts);
    let data = {};
    const ct = resp.headers.get("content-type") || "";
    if (ct.includes("application/json")) {
      data = await resp.json();
    }
    if (!resp.ok) {
      const err = new Error(data.error || `Request failed (${resp.status})`);
      err.status = resp.status;
      err.data = data;
      throw err;
    }
    return data;
  };

  /* Toast Notification Stack */
  EF.showToast = function (title, message = "", type = "info", duration = 4200) {
    let stack = document.getElementById("ef-toast-stack");
    if (!stack) {
      stack = document.createElement("div");
      stack.id = "ef-toast-stack";
      stack.className = "ef-toast-stack";
      stack.setAttribute("aria-live", "polite");
      document.body.appendChild(stack);
    }
    const toast = document.createElement("div");
    toast.className = `ef-toast is-${type}`;
    toast.innerHTML = `
      <div style="flex:1;min-width:0;">
        <div style="font-weight:700;font-size:13px;color:var(--text-primary);">${EF.escapeHtml(title)}</div>
        ${message ? `<div style="font-size:12px;color:var(--text-secondary);margin-top:2px;">${EF.escapeHtml(message)}</div>` : ""}
      </div>
      <button type="button" class="btn-icon" style="width:26px;height:26px;border:none;" aria-label="Dismiss notification">&times;</button>
    `;
    const closeBtn = toast.querySelector("button");
    const remove = () => {
      toast.style.opacity = "0";
      toast.style.transform = "translateY(6px)";
      setTimeout(() => toast.remove(), 180);
    };
    closeBtn.addEventListener("click", remove);
    stack.appendChild(toast);
    if (duration > 0) setTimeout(remove, duration);
  };

  /* Accessible Modal Manager */
  let lastFocusedEl = null;

  EF.openModal = function (modalId) {
    const backdrop = document.getElementById(modalId);
    if (!backdrop) return;
    lastFocusedEl = document.activeElement;
    backdrop.classList.add("is-open");
    backdrop.setAttribute("aria-hidden", "false");
    const focusTarget = backdrop.querySelector("input, select, textarea, button:not([data-modal-close])");
    if (focusTarget) setTimeout(() => focusTarget.focus(), 40);
  };

  EF.closeModal = function (modalId) {
    const backdrop = typeof modalId === "string" ? document.getElementById(modalId) : modalId;
    if (!backdrop) return;
    backdrop.classList.remove("is-open");
    backdrop.setAttribute("aria-hidden", "true");
    if (lastFocusedEl && typeof lastFocusedEl.focus === "function") {
      lastFocusedEl.focus();
    }
  };

  document.addEventListener("click", (e) => {
    const closeTrigger = e.target.closest("[data-modal-close]");
    if (closeTrigger) {
      const backdrop = closeTrigger.closest(".ef-modal-backdrop");
      if (backdrop) EF.closeModal(backdrop);
      return;
    }
    if (e.target.classList.contains("ef-modal-backdrop")) {
      EF.closeModal(e.target);
    }
  });

  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") {
      document.querySelectorAll(".ef-modal-backdrop.is-open").forEach((m) => EF.closeModal(m));
    }
  });

  /* Formatters */
  EF.formatDateTime = function (isoStr) {
    if (!isoStr) return "";
    const d = new Date(isoStr);
    return d.toLocaleString(undefined, {
      month: "short",
      day: "numeric",
      year: "numeric",
      hour: "numeric",
      minute: "2-digit",
    });
  };

  /* Reusable Event Card HTML Builder (Part 9) */
  EF.renderEventCard = function (ev) {
    const pct = ev.fill_percentage || 0;
    const isFull = ev.is_full;
    const priceLabel = ev.is_free ? "Free" : `$${Number(ev.price).toFixed(0)}`;
    const seatText = isFull ? `Full (${ev.confirmed_count} / ${ev.capacity})` : `${ev.confirmed_count} / ${ev.capacity} Registered`;
    const favClass = ev.is_favorited ? "is-favorited" : "";
    const statusBadge =
      ev.status === "cancelled"
        ? `<span class="badge badge-error">Cancelled</span>`
        : ev.status === "completed"
        ? `<span class="badge badge-neutral">Completed</span>`
        : isFull
        ? `<span class="badge badge-warning">Waitlist Open</span>`
        : `<span class="badge badge-success">${ev.available_seats} seats left</span>`;

    return `
      <article class="event-card" data-event-id="${ev.id}" data-event-slug="${EF.escapeHtml(ev.slug)}">
        <div class="event-card-banner">
          <div class="event-card-banner-bg banner-${EF.escapeHtml(ev.banner_theme || "aurora")}"></div>
          <div class="event-card-banner-top">
            <span class="badge" style="background:rgba(11,16,32,0.68);color:#fff;backdrop-filter:blur(8px);">
              ${EF.escapeHtml(ev.category?.name || "Event")}
            </span>
            <button type="button" class="fav-btn ${favClass}" data-fav-event="${ev.id}" aria-label="Toggle favorite for ${EF.escapeHtml(ev.title)}" title="Save event">
              <svg width="16" height="16" viewBox="0 0 24 24" fill="${ev.is_favorited ? "currentColor" : "none"}" stroke="currentColor" stroke-width="2">
                <path d="M20.84 4.61a5.5 5.5 0 0 0-7.78 0L12 5.67l-1.06-1.06a5.5 5.5 0 0 0-7.78 7.78l1.06 1.06L12 21.23l7.78-7.78 1.06-1.06a5.5 5.5 0 0 0 0-7.78z"></path>
              </svg>
            </button>
          </div>
          <div style="position:relative;z-index:2;display:flex;justify-content:space-between;align-items:center;">
            ${statusBadge}
            <span class="badge" style="background:rgba(11,16,32,0.68);color:#fff;">${priceLabel}</span>
          </div>
        </div>
        <div class="event-card-body">
          <a href="${EF.escapeHtml(ev.url)}" class="event-card-title">${EF.escapeHtml(ev.title)}</a>
          <div class="event-card-meta">
            <div class="event-card-meta-row">
              <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="3" y="4" width="18" height="18" rx="2"/><line x1="16" y1="2" x2="16" y2="6"/><line x1="8" y1="2" x2="8" y2="6"/><line x1="3" y1="10" x2="21" y2="10"/></svg>
              <span>${EF.formatDateTime(ev.start_datetime)}</span>
            </div>
            <div class="event-card-meta-row">
              <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M21 10c0 7-9 13-9 13s-9-6-9-13a9 9 0 0 1 18 0z"/><circle cx="12" cy="10" r="3"/></svg>
              <span>${EF.escapeHtml(ev.location_label)}</span>
            </div>
            <div class="event-card-meta-row">
              <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2"/><circle cx="12" cy="7" r="4"/></svg>
              <span>By ${EF.escapeHtml(ev.organizer?.name || "Organizer")}</span>
            </div>
          </div>
          <div style="margin-bottom:var(--space-3);">
            <div style="display:flex;justify-content:space-between;font-size:12px;margin-bottom:5px;">
              <span class="text-secondary" data-seat-label="${ev.id}">${seatText}</span>
              <span style="font-weight:600;">${pct}%</span>
            </div>
            <div class="progress-track">
              <div class="progress-fill ${isFull ? "is-full" : ""}" data-seat-bar="${ev.id}" style="width:${pct}%"></div>
            </div>
          </div>
          <div class="event-card-footer">
            <button type="button" class="btn btn-ghost btn-sm" data-quick-view="${EF.escapeHtml(ev.slug)}">Quick View</button>
            <div style="display:flex;gap:0.4rem;">
              <a href="${EF.escapeHtml(ev.url)}" class="btn btn-primary btn-sm">
                ${ev.user_registration ? "View Pass" : isFull ? "Join Waitlist" : "Register"}
              </a>
            </div>
          </div>
        </div>
      </article>
    `;
  };

  /* Branded Initial Application Loader (Part 2.1) */
  EF.initAppLoader = async function () {
    const loader = document.getElementById("ef-app-loader");
    if (!loader) return;

    // Only display full-screen branded loader once per session to avoid slowing navigation
    if (sessionStorage.getItem("ef_bootstrapped") === "1") {
      loader.classList.add("is-hidden");
      return;
    }

    const bar = loader.querySelector(".ef-loader-bar");
    const status = loader.querySelector(".ef-loader-status");
    const retryBtn = loader.querySelector("[data-loader-retry]");

    async function runBootstrap() {
      if (retryBtn) retryBtn.style.display = "none";
      if (status) status.textContent = "Connecting to EventFlow platform...";
      if (bar) bar.style.width = "35%";

      try {
        const data = await EF.apiFetch("/api/bootstrap/");
        if (bar) bar.style.width = "85%";
        if (status) status.textContent = "Preparing your experience...";
        EF.bootstrapData = data;
        if (bar) bar.style.width = "100%";
        sessionStorage.setItem("ef_bootstrapped", "1");
        setTimeout(() => {
          loader.classList.add("is-hidden");
          document.dispatchEvent(new CustomEvent("eventflow:ready", { detail: data }));
        }, 220);
      } catch (err) {
        if (status) status.textContent = "Could not load initial application data.";
        if (bar) bar.style.width = "20%";
        if (retryBtn) {
          retryBtn.style.display = "inline-flex";
          retryBtn.onclick = runBootstrap;
        }
      }
    }

    runBootstrap();
  };

  /* Global Favorite Toggle Handler */
  document.addEventListener("click", async (e) => {
    const favBtn = e.target.closest("[data-fav-event]");
    if (!favBtn) return;
    e.preventDefault();
    e.stopPropagation();
    const eventId = favBtn.getAttribute("data-fav-event");
    try {
      const res = await EF.apiFetch(`/api/events/${eventId}/favorite/`, { method: "POST" });
      favBtn.classList.toggle("is-favorited", res.favorited);
      const svg = favBtn.querySelector("svg");
      if (svg) svg.setAttribute("fill", res.favorited ? "currentColor" : "none");
      EF.showToast(res.favorited ? "Saved to Favorites" : "Removed from Favorites", "", "success", 2400);
    } catch (err) {
      if (err.status === 401 || err.status === 403 || String(err.message).includes("Unexpected")) {
        window.location.href = `/login/?next=${encodeURIComponent(window.location.pathname)}`;
      } else {
        EF.showToast("Sign in required", "Please sign in to save events.", "warning");
      }
    }
  });

  document.addEventListener("DOMContentLoaded", () => {
    EF.initAppLoader();
  });
})();
