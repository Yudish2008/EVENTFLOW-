/* Static GitHub Pages Interactive Preview Controller */
(function () {
  const DEMO_EVENTS = [
    {
      id: 1,
      title: "Global AI Systems & Real-Time Architecture Summit 2026",
      category: "Conferences",
      theme: "aurora",
      date: "Dec 14, 2026 · 10:00 AM",
      startISO: "2026-12-14T10:00:00",
      endISO: "2026-12-14T17:00:00",
      location: "Apex Innovation Auditorium, San Francisco",
      organizer: "Elena Vance",
      capacity: 100,
      confirmed: 94,
      price: "$149",
      mode: "offline",
      summary: "Flagship keynote and engineering summit exploring autonomous workflows and low-latency streaming.",
      color: "#7C5CFC",
    },
    {
      id: 2,
      title: "GSAP Motion Craft & SaaS Design Systems Workshop",
      category: "Workshops",
      theme: "cyber",
      date: "Dec 16, 2026 · 1:00 PM",
      startISO: "2026-12-16T13:00:00",
      endISO: "2026-12-16T17:00:00",
      location: "Skybridge Tech Hub, New York",
      organizer: "Elena Vance",
      capacity: 45,
      confirmed: 38,
      price: "Free",
      mode: "offline",
      summary: "Hands-on intensive building tactile micro-interactions, accessible themes, and high-FPS UI transitions.",
      color: "#3997FF",
    },
    {
      id: 3,
      title: "Cloud-Native Postgres & Redis Performance Lab",
      category: "Technical",
      theme: "emerald",
      date: "Dec 13, 2026 · 3:00 PM",
      startISO: "2026-12-13T15:00:00",
      endISO: "2026-12-13T18:00:00",
      location: "Online Live Stream",
      organizer: "Marcus Reid",
      capacity: 200,
      confirmed: 142,
      price: "Free",
      mode: "online",
      summary: "Deep-dive virtual lab on transaction locking, atomic seat reservations, and high-concurrency caching.",
      color: "#22C55E",
    },
    {
      id: 4,
      title: "Product Leaders Roundtable: Future of Digital Gatherings",
      category: "Seminars",
      theme: "sunset",
      date: "Dec 18, 2026 · 11:00 AM",
      startISO: "2026-12-18T11:00:00",
      endISO: "2026-12-18T14:00:00",
      location: "Horizon Design Loft, Austin",
      organizer: "Marcus Reid",
      capacity: 30,
      confirmed: 30,
      price: "$75",
      mode: "offline",
      summary: "Executive seminar on hybrid event engagement, community analytics, and automated scheduling.",
      color: "#F59E0B",
    },
    {
      id: 5,
      title: "Interactive Typography & Digital Culture Showcase",
      category: "Cultural",
      theme: "indigo",
      date: "Dec 20, 2026 · 6:00 PM",
      startISO: "2026-12-20T18:00:00",
      endISO: "2026-12-20T21:00:00",
      location: "Meridian Amphitheater, Toronto",
      organizer: "Marcus Reid",
      capacity: 150,
      confirmed: 88,
      price: "Free",
      mode: "offline",
      summary: "Evening exhibition celebrating generative visual art, kinetic typography, and creative coding.",
      color: "#EC4899",
    },
    {
      id: 6,
      title: "Tech Builders 5K Sunrise Run & Wellness Meetup",
      category: "Sports",
      theme: "emerald",
      date: "Dec 23, 2026 · 8:00 AM",
      startISO: "2026-12-23T08:00:00",
      endISO: "2026-12-23T11:00:00",
      location: "Meridian Amphitheater, Toronto",
      organizer: "Elena Vance",
      capacity: 120,
      confirmed: 64,
      price: "Free",
      mode: "offline",
      summary: "Community morning run followed by recovery smoothies and outdoor founder networking.",
      color: "#06B6D4",
    },
  ];

  const favorites = new Set(JSON.parse(localStorage.getItem("ef_demo_favs") || "[]"));
  let selectedEvent = null;
  let currentStep = 1;

  function renderCards() {
    const grid = document.getElementById("demo-events-grid");
    if (!grid) return;
    const q = (document.getElementById("demo-search")?.value || "").trim().toLowerCase();
    const cat = document.getElementById("demo-cat")?.value || "all";
    const mode = document.getElementById("demo-mode")?.value || "all";

    const filtered = DEMO_EVENTS.filter((ev) => {
      if (q && !(`${ev.title} ${ev.location} ${ev.organizer} ${ev.category}`.toLowerCase().includes(q))) return false;
      if (cat !== "all" && ev.category !== cat) return false;
      if (mode !== "all" && ev.mode !== mode) return false;
      return true;
    });

    if (!filtered.length) {
      grid.innerHTML = `<div class="state-panel" style="grid-column:1/-1;"><h3>No matching events</h3><p>Try clearing your search or category filter.</p></div>`;
      return;
    }

    grid.innerHTML = filtered
      .map((ev) => {
        const pct = Math.min(100, Math.round((ev.confirmed / ev.capacity) * 100));
        const avail = Math.max(0, ev.capacity - ev.confirmed);
        const isFav = favorites.has(ev.id);
        return `
          <article class="event-card">
            <div class="event-card-banner">
              <div class="event-card-banner-bg banner-${ev.theme}"></div>
              <div class="event-card-banner-top">
                <span class="badge" style="background:rgba(11,16,32,0.7);color:#fff;">${ev.category}</span>
                <button type="button" class="fav-btn ${isFav ? "is-favorited" : ""}" data-demo-fav="${ev.id}" aria-label="Favorite">
                  <svg width="16" height="16" viewBox="0 0 24 24" fill="${isFav ? "currentColor" : "none"}" stroke="currentColor" stroke-width="2"><path d="M20.84 4.61a5.5 5.5 0 0 0-7.78 0L12 5.67l-1.06-1.06a5.5 5.5 0 0 0-7.78 7.78l1.06 1.06L12 21.23l7.78-7.78 1.06-1.06a5.5 5.5 0 0 0 0-7.78z"/></svg>
                </button>
              </div>
              <div style="position:relative;z-index:2;display:flex;justify-content:space-between;">
                <span class="badge ${avail === 0 ? "badge-warning" : "badge-success"}">${avail === 0 ? "Waitlist Open" : `${avail} seats left`}</span>
                <span class="badge" style="background:rgba(11,16,32,0.7);color:#fff;">${ev.price}</span>
              </div>
            </div>
            <div class="event-card-body">
              <div class="event-card-title">${ev.title}</div>
              <div class="event-card-meta">
                <div class="event-card-meta-row"><span>${ev.date}</span></div>
                <div class="event-card-meta-row"><span>${ev.location}</span></div>
                <div class="event-card-meta-row"><span>By ${ev.organizer}</span></div>
              </div>
              <div style="margin-bottom:12px;">
                <div style="display:flex;justify-content:space-between;font-size:12px;margin-bottom:5px;">
                  <span class="text-secondary">${ev.confirmed} / ${ev.capacity} Registered</span>
                  <strong>${pct}%</strong>
                </div>
                <div class="progress-track"><div class="progress-fill ${avail === 0 ? "is-full" : ""}" style="width:${pct}%;"></div></div>
              </div>
              <div class="event-card-footer">
                <button type="button" class="btn btn-ghost btn-sm" data-demo-view="${ev.id}">Details</button>
                <button type="button" class="btn btn-primary btn-sm" data-demo-reg="${ev.id}">${avail === 0 ? "Join Waitlist" : "Register"}</button>
              </div>
            </div>
          </article>`;
      })
      .join("");
  }

  function openDemoReg(ev) {
    selectedEvent = ev;
    currentStep = 1;
    document.getElementById("demo-reg-event-name").textContent = ev.title;
    updateStepUI();
    document.getElementById("demo-reg-modal").classList.add("is-open");
  }

  function updateStepUI() {
    document.querySelectorAll("[data-dstep]").forEach((el) => {
      el.style.display = Number(el.getAttribute("data-dstep")) === currentStep ? "block" : "none";
    });
    document.querySelectorAll("[data-dpill]").forEach((pill) => {
      const n = Number(pill.getAttribute("data-dpill"));
      pill.classList.toggle("is-active", n === currentStep);
      pill.classList.toggle("is-done", n < currentStep);
    });
    document.getElementById("dreg-prev").style.display = currentStep > 1 && currentStep < 4 ? "inline-flex" : "none";
    document.getElementById("dreg-next").style.display = currentStep < 3 ? "inline-flex" : "none";
    document.getElementById("dreg-submit").style.display = currentStep === 3 ? "inline-flex" : "none";
  }

  document.addEventListener("click", (e) => {
    const fav = e.target.closest("[data-demo-fav]");
    if (fav) {
      const id = Number(fav.getAttribute("data-demo-fav"));
      if (favorites.has(id)) favorites.delete(id);
      else favorites.add(id);
      localStorage.setItem("ef_demo_favs", JSON.stringify([...favorites]));
      renderCards();
    }

    const regBtn = e.target.closest("[data-demo-reg]");
    if (regBtn) {
      const ev = DEMO_EVENTS.find((x) => x.id === Number(regBtn.getAttribute("data-demo-reg")));
      if (ev) openDemoReg(ev);
    }

    const viewBtn = e.target.closest("[data-demo-view]");
    if (viewBtn) {
      const ev = DEMO_EVENTS.find((x) => x.id === Number(viewBtn.getAttribute("data-demo-view")));
      if (ev) {
        document.getElementById("demo-qv-title").textContent = ev.title;
        document.getElementById("demo-qv-body").innerHTML = `
          <p>${ev.summary}</p>
          <div style="display:grid;gap:8px;padding:12px;border-radius:10px;background:var(--bg-subtle);font-size:13px;">
            <div><strong>Date:</strong> ${ev.date}</div>
            <div><strong>Location:</strong> ${ev.location}</div>
            <div><strong>Organizer:</strong> ${ev.organizer}</div>
            <div><strong>Seats:</strong> ${ev.confirmed} / ${ev.capacity} registered</div>
          </div>`;
        document.getElementById("demo-qv-modal").classList.add("is-open");
      }
    }

    if (e.target.closest("[data-demo-close]") || e.target.classList.contains("ef-modal-backdrop")) {
      document.querySelectorAll(".ef-modal-backdrop").forEach((m) => m.classList.remove("is-open"));
    }
  });

  document.addEventListener("DOMContentLoaded", () => {
    const loader = document.getElementById("ef-app-loader");
    if (loader) {
      setTimeout(() => loader.classList.add("is-hidden"), 320);
    }

    renderCards();
    ["demo-search", "demo-cat", "demo-mode"].forEach((id) => {
      const el = document.getElementById(id);
      if (el) el.addEventListener("input", renderCards);
      if (el) el.addEventListener("change", renderCards);
    });

    const prev = document.getElementById("dreg-prev");
    const next = document.getElementById("dreg-next");
    const submit = document.getElementById("dreg-submit");
    if (prev) prev.onclick = () => { currentStep = Math.max(1, currentStep - 1); updateStepUI(); };
    if (next) next.onclick = () => { currentStep = Math.min(3, currentStep + 1); updateStepUI(); };
    if (submit) {
      submit.onclick = () => {
        if (selectedEvent && selectedEvent.confirmed < selectedEvent.capacity) {
          selectedEvent.confirmed++;
        }
        currentStep = 4;
        updateStepUI();
        document.getElementById("dreg-code").textContent = "EF-2026-" + Math.random().toString(16).slice(2, 8).toUpperCase();
        renderCards();
      };
    }

    // Charts Preview
    if (window.EventFlow?.renderChart) {
      window.EventFlow.renderChart("demo-chart-growth", (pal) => ({
        type: "line",
        data: {
          labels: ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"],
          datasets: [{ label: "Registrations", data: [24, 39, 52, 68, 81, 95, 118], borderColor: pal.primary, backgroundColor: "rgba(124,92,252,0.18)", fill: true, tension: 0.35 }],
        },
        options: { scales: { x: { ticks: { color: pal.text }, grid: { color: pal.grid } }, y: { ticks: { color: pal.text }, grid: { color: pal.grid } } }, plugins: { legend: { labels: { color: pal.text } } } },
      }));

      window.EventFlow.renderChart("demo-chart-cats", (pal) => ({
        type: "doughnut",
        data: {
          labels: DEMO_EVENTS.map((e) => e.category),
          datasets: [{ data: DEMO_EVENTS.map((e) => e.confirmed), backgroundColor: DEMO_EVENTS.map((e) => e.color), borderWidth: 0 }],
        },
        options: { plugins: { legend: { position: "bottom", labels: { color: pal.text } } } },
      }));
    }

    // FullCalendar Preview
    const calEl = document.getElementById("demo-calendar");
    if (calEl && window.FullCalendar) {
      const cal = new window.FullCalendar.Calendar(calEl, {
        initialView: window.innerWidth < 768 ? "listWeek" : "dayGridMonth",
        initialDate: "2026-12-14",
        headerToolbar: { left: "prev,next today", center: "title", right: "dayGridMonth,timeGridWeek,listWeek" },
        height: "auto",
        events: DEMO_EVENTS.map((e) => ({
          id: String(e.id),
          title: e.title,
          start: e.startISO,
          end: e.endISO,
          backgroundColor: e.color,
          borderColor: e.color,
        })),
      });
      cal.render();
    }
  });
})();
