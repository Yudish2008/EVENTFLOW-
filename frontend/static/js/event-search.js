/* EVENTFLOW Event Discovery, Debounced Search, Filters & Quick-View Modal */
(function () {
  const EF = (window.EventFlow = window.EventFlow || {});

  let cachedEvents = {};

  function openQuickView(slug) {
    const ev = cachedEvents[slug];
    if (!ev) {
      window.location.href = `/events/${slug}/`;
      return;
    }
    const modalBody = document.getElementById("quick-view-body");
    const modalTitle = document.getElementById("quick-view-title");
    const modalLink = document.getElementById("quick-view-link");
    if (!modalBody) return;

    modalTitle.textContent = ev.title;
    modalLink.href = ev.url;
    modalLink.textContent = ev.user_registration ? "View Pass & Details" : "Open Event & Register";
    modalBody.innerHTML = `
      <div style="display:flex;flex-wrap:wrap;gap:8px;margin-bottom:14px;">
        <span class="badge badge-accent">${EF.escapeHtml(ev.category?.name || "")}</span>
        <span class="badge ${ev.is_full ? "badge-warning" : "badge-success"}">${ev.is_full ? "Waitlist Open" : `${ev.available_seats} seats available`}</span>
        <span class="badge badge-neutral">${ev.is_free ? "Free" : `$${Number(ev.price).toFixed(2)}`}</span>
      </div>
      <p style="color:var(--text-secondary);margin-bottom:16px;">${EF.escapeHtml(ev.summary || "Join this curated event on EventFlow.")}</p>
      <div style="display:grid;gap:8px;font-size:13px;padding:14px;border-radius:12px;background:var(--bg-subtle);margin-bottom:16px;">
        <div><strong>When:</strong> ${EF.formatDateTime(ev.start_datetime)} – ${EF.formatDateTime(ev.end_datetime)}</div>
        <div><strong>Location:</strong> ${EF.escapeHtml(ev.location_label)}</div>
        <div><strong>Organizer:</strong> ${EF.escapeHtml(ev.organizer?.name || "")} ${ev.organizer?.organization ? `(${EF.escapeHtml(ev.organizer.organization)})` : ""}</div>
        <div><strong>Capacity:</strong> ${ev.confirmed_count} / ${ev.capacity} registered</div>
      </div>
      <div style="display:flex;justify-content:space-between;align-items:center;">
        <button type="button" class="btn btn-secondary btn-sm" data-share-url="${window.location.origin}${EF.escapeHtml(ev.url)}">Share Event Link</button>
        <span class="text-muted">Live sync enabled</span>
      </div>
    `;
    EF.openModal("quick-view-modal");
  }

  document.addEventListener("click", (e) => {
    const qvBtn = e.target.closest("[data-quick-view]");
    if (qvBtn) {
      e.preventDefault();
      const slug = qvBtn.getAttribute("data-quick-view");
      if (!cachedEvents[slug]) {
        EF.apiFetch(`/api/events/?q=${encodeURIComponent(slug)}&page_size=20`)
          .then((res) => {
            (res.events || []).forEach((item) => { cachedEvents[item.slug] = item; });
            openQuickView(slug);
          })
          .catch(() => (window.location.href = `/events/${slug}/`));
      } else {
        openQuickView(slug);
      }
      return;
    }

    const shareBtn = e.target.closest("[data-share-url]");
    if (shareBtn) {
      const url = shareBtn.getAttribute("data-share-url");
      if (navigator.clipboard) {
        navigator.clipboard.writeText(url).then(() => {
          EF.showToast("Link Copied", "Event URL copied to clipboard.", "success", 2400);
        });
      }
    }
  });

  EF.initDiscoveryPage = function () {
    const grid = document.getElementById("discovery-events-grid");
    if (!grid) return;

    const searchInput = document.getElementById("discovery-search");
    const suggestionsBox = document.getElementById("search-suggestions");
    const categorySel = document.getElementById("filter-category");
    const modeSel = document.getElementById("filter-mode");
    const priceSel = document.getElementById("filter-price");
    const locationInput = document.getElementById("filter-location");
    const dateFromInput = document.getElementById("filter-date-from");
    const statusSel = document.getElementById("filter-status");
    const availChk = document.getElementById("filter-available");
    const sortSel = document.getElementById("filter-sort");
    const clearBtn = document.getElementById("filter-clear-btn");
    const filterCountBadge = document.getElementById("active-filter-count");
    const resultsSummary = document.getElementById("discovery-results-summary");
    const paginationEl = document.getElementById("discovery-pagination");

    let page = 1;
    let debounceTimer = null;

    function renderSkeletons() {
      grid.innerHTML = Array.from({ length: 6 })
        .map(
          () => `
          <div class="card" style="padding:0;overflow:hidden;">
            <div class="skeleton" style="height:158px;border-radius:0;"></div>
            <div style="padding:20px;">
              <div class="skeleton" style="height:20px;width:82%;margin-bottom:12px;"></div>
              <div class="skeleton" style="height:14px;width:60%;margin-bottom:8px;"></div>
              <div class="skeleton" style="height:14px;width:70%;margin-bottom:18px;"></div>
              <div class="skeleton" style="height:32px;width:100%;"></div>
            </div>
          </div>`
        )
        .join("");
    }

    function updateFilterCount() {
      let count = 0;
      if (searchInput.value.trim()) count++;
      if (categorySel.value && categorySel.value !== "all") count++;
      if (modeSel.value) count++;
      if (priceSel.value) count++;
      if (locationInput.value.trim()) count++;
      if (dateFromInput.value) count++;
      if (statusSel.value && statusSel.value !== "all") count++;
      if (availChk.checked) count++;
      filterCountBadge.textContent = count ? `${count} active` : "0 active";
    }

    async function fetchEvents() {
      updateFilterCount();
      renderSkeletons();

      const params = new URLSearchParams({
        q: searchInput.value.trim(),
        category: categorySel.value,
        mode: modeSel.value,
        price_type: priceSel.value,
        location: locationInput.value.trim(),
        date_from: dateFromInput.value,
        status: statusSel.value,
        available_only: availChk.checked ? "1" : "0",
        sort: sortSel.value,
        page: String(page),
        page_size: "9",
      });

      try {
        const res = await EF.apiFetch(`/api/events/?${params.toString()}`);
        const events = res.events || [];
        events.forEach((ev) => { cachedEvents[ev.slug] = ev; });

        if (!events.length) {
          grid.innerHTML = `
            <div class="state-panel" style="grid-column:1 / -1;">
              <div class="state-panel-icon">
                <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="11" cy="11" r="8"/><line x1="21" y1="21" x2="16.65" y2="16.65"/></svg>
              </div>
              <h3>No matching events found</h3>
              <p style="max-width:420px;margin:0 auto 16px;">Try adjusting your search keywords, date range, or category filters.</p>
              <button type="button" class="btn btn-primary btn-sm" id="empty-reset-btn">Reset All Filters</button>
            </div>`;
          const resetBtn = document.getElementById("empty-reset-btn");
          if (resetBtn) resetBtn.onclick = resetFilters;
          resultsSummary.textContent = "0 events found";
          paginationEl.innerHTML = "";
          return;
        }

        grid.innerHTML = events.map(EF.renderEventCard).join("");
        const p = res.pagination;
        resultsSummary.textContent = `Showing ${events.length} of ${p.total} events`;
        paginationEl.innerHTML = `
          <button type="button" class="btn btn-secondary btn-sm" id="pg-prev" ${!p.has_previous ? "disabled" : ""}>Previous</button>
          <span class="badge badge-neutral">Page ${p.page} of ${p.num_pages}</span>
          <button type="button" class="btn btn-secondary btn-sm" id="pg-next" ${!p.has_next ? "disabled" : ""}>Next</button>
        `;
        document.getElementById("pg-prev").onclick = () => { if (p.has_previous) { page--; fetchEvents(); } };
        document.getElementById("pg-next").onclick = () => { if (p.has_next) { page++; fetchEvents(); } };
      } catch (err) {
        grid.innerHTML = `
          <div class="state-panel" style="grid-column:1 / -1;">
            <h3>Unable to load events</h3>
            <p>${EF.escapeHtml(err.message)}</p>
            <button type="button" class="btn btn-primary btn-sm" id="retry-events-btn">Retry</button>
          </div>`;
        document.getElementById("retry-events-btn").onclick = fetchEvents;
      }
    }

    function resetFilters() {
      searchInput.value = "";
      categorySel.value = "all";
      modeSel.value = "";
      priceSel.value = "";
      locationInput.value = "";
      dateFromInput.value = "";
      statusSel.value = "all";
      availChk.checked = false;
      sortSel.value = "soonest";
      page = 1;
      fetchEvents();
    }

    searchInput.addEventListener("input", () => {
      clearTimeout(debounceTimer);
      const q = searchInput.value.trim();
      debounceTimer = setTimeout(async () => {
        page = 1;
        fetchEvents();
        if (q.length >= 2 && suggestionsBox) {
          try {
            const sres = await EF.apiFetch(`/api/events/?suggest=1&q=${encodeURIComponent(q)}`);
            if (sres.suggestions && sres.suggestions.length) {
              suggestionsBox.innerHTML = sres.suggestions
                .map(
                  (s) => `
                  <a href="/events/${EF.escapeHtml(s.slug)}/" class="search-suggestion-item">
                    <span>${EF.escapeHtml(s.title)}</span>
                    <span class="badge badge-neutral">${EF.escapeHtml(s.category)}</span>
                  </a>`
                )
                .join("");
              suggestionsBox.classList.add("is-open");
            } else {
              suggestionsBox.classList.remove("is-open");
            }
          } catch (_) {}
        } else if (suggestionsBox) {
          suggestionsBox.classList.remove("is-open");
        }
      }, 260);
    });

    document.addEventListener("click", (e) => {
      if (suggestionsBox && !e.target.closest(".search-box")) {
        suggestionsBox.classList.remove("is-open");
      }
    });

    [categorySel, modeSel, priceSel, locationInput, dateFromInput, statusSel, availChk, sortSel].forEach((el) => {
      el.addEventListener("change", () => {
        page = 1;
        fetchEvents();
      });
    });

    clearBtn.addEventListener("click", resetFilters);

    // Grid / List Toggle
    document.querySelectorAll("[data-view-mode]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const mode = btn.getAttribute("data-view-mode");
        document.querySelectorAll("[data-view-mode]").forEach((b) => b.classList.remove("btn-primary"));
        btn.classList.add("btn-primary");
        grid.classList.toggle("is-list-view", mode === "list");
      });
    });

    // Live updates from WebSocket
    document.addEventListener("eventflow:event_update", (e) => {
      const updated = e.detail?.event;
      if (updated && cachedEvents[updated.slug]) {
        Object.assign(cachedEvents[updated.slug], updated);
      }
    });

    fetchEvents();
  };

  document.addEventListener("DOMContentLoaded", EF.initDiscoveryPage);
})();
