/* EVENTFLOW Dashboards (Admin, Organizer, Participant), Event Form, Check-In & Analytics */
(function () {
  const EF = (window.EventFlow = window.EventFlow || {});

  function statusBadge(status) {
    const map = {
      published: "badge-success",
      confirmed: "badge-success",
      attended: "badge-info",
      waitlisted: "badge-warning",
      pending: "badge-warning",
      draft: "badge-neutral",
      cancelled: "badge-error",
      completed: "badge-neutral",
    };
    return `<span class="badge ${map[status] || "badge-neutral"}" style="text-transform:capitalize;">${EF.escapeHtml(status)}</span>`;
  }

  /* ==================== ADMIN DASHBOARD ==================== */
  EF.initAdminDashboard = function () {
    const root = document.getElementById("admin-dashboard-root");
    if (!root) return;

    let currentRange = "30d";

    const usersTbl = EF.createTableController({
      tableId: "admin-users-table",
      searchInputId: "admin-users-search",
      paginationId: "admin-users-pagination",
      columns: [
        { key: "display_name", label: "Name", render: (r) => `<strong>${EF.escapeHtml(r.display_name)}</strong><div class="text-muted">${EF.escapeHtml(r.username)}</div>` },
        { key: "email", label: "Email" },
        { key: "role", label: "Role", render: (r) => `<span class="badge badge-accent" style="text-transform:capitalize;">${EF.escapeHtml(r.role)}</span>` },
        { key: "organization", label: "Organization" },
        { key: "is_active", label: "Status", render: (r) => r.is_active ? `<span class="badge badge-success">Active</span>` : `<span class="badge badge-error">Suspended</span>` },
        { key: "joined", label: "Joined" },
      ],
      rowActions: (r) => `
        <button type="button" class="btn btn-secondary btn-sm" data-admin-toggle-user="${r.id}">
          ${r.is_active ? "Suspend" : "Activate"}
        </button>`,
    });

    const organizersTbl = EF.createTableController({
      tableId: "admin-organizers-table",
      searchInputId: "admin-organizers-search",
      paginationId: "admin-organizers-pagination",
      columns: [
        { key: "display_name", label: "Organizer" },
        { key: "organization", label: "Organization" },
        { key: "email", label: "Email" },
        { key: "is_verified_organizer", label: "Verification", render: (r) => r.is_verified_organizer ? `<span class="badge badge-success">Verified</span>` : `<span class="badge badge-warning">Pending</span>` },
      ],
      rowActions: (r) => `
        <button type="button" class="btn btn-primary btn-sm" data-admin-verify-org="${r.id}">
          ${r.is_verified_organizer ? "Revoke" : "Verify"}
        </button>`,
    });

    const eventsTbl = EF.createTableController({
      tableId: "admin-events-table",
      searchInputId: "admin-events-search",
      paginationId: "admin-events-pagination",
      columns: [
        { key: "title", label: "Event", render: (r) => `<a href="${EF.escapeHtml(r.url)}" style="font-weight:600;">${EF.escapeHtml(r.title)}</a>` },
        { key: "location_label", label: "Location" },
        { key: "confirmed_count", label: "Seats", render: (r) => `${r.confirmed_count} / ${r.capacity}` },
        { key: "status", label: "Status", render: (r) => statusBadge(r.status) },
      ],
      rowActions: (r) => `
        <div style="display:flex;gap:6px;">
          <button type="button" class="btn btn-secondary btn-sm" data-admin-ev-status="${r.id}" data-next-status="published">Publish</button>
          <button type="button" class="btn btn-danger btn-sm" data-admin-ev-status="${r.id}" data-next-status="cancelled">Cancel</button>
        </div>`,
    });

    const regsTbl = EF.createTableController({
      tableId: "admin-regs-table",
      searchInputId: "admin-regs-search",
      paginationId: "admin-regs-pagination",
      columns: [
        { key: "code", label: "Code", render: (r) => `<span class="font-mono">${EF.escapeHtml(r.code)}</span>` },
        { key: "participant", label: "Participant" },
        { key: "event_title", label: "Event" },
        { key: "status", label: "Status", render: (r) => statusBadge(r.status) },
        { key: "created_at", label: "Registered" },
      ],
    });

    const logsTbl = EF.createTableController({
      tableId: "admin-logs-table",
      searchInputId: "admin-logs-search",
      paginationId: "admin-logs-pagination",
      columns: [
        { key: "actor", label: "Actor" },
        { key: "action", label: "Action", render: (r) => `<span class="font-mono">${EF.escapeHtml(r.action)}</span>` },
        { key: "target", label: "Target" },
        { key: "severity", label: "Severity", render: (r) => statusBadge(r.severity === "warning" ? "waitlisted" : r.severity === "critical" ? "cancelled" : "published") },
        { key: "ip_address", label: "IP" },
        { key: "created_at", label: "Timestamp" },
      ],
    });

    async function loadAdminData() {
      try {
        const data = await EF.apiFetch(`/api/dashboard/admin/data/?range=${currentRange}`);
        const k = data.kpis;
        const map = {
          "kpi-users": k.total_users,
          "kpi-organizers": k.total_organizers,
          "kpi-events": k.total_events,
          "kpi-active-events": k.active_events,
          "kpi-registrations": k.total_registrations,
          "kpi-attendance": k.total_attendance,
          "kpi-pending": k.pending_approvals,
          "kpi-cancelled": k.cancelled_events,
        };
        Object.entries(map).forEach(([id, val]) => {
          const el = document.getElementById(id);
          if (el) EF.animateCounter(el, val, 750);
        });

        document.querySelectorAll("[data-sparkline]").forEach((svg, idx) => {
          const base = data.charts.user_growth.values.length ? data.charts.user_growth.values : [2, 4, 3, 6, 8, 7, 10];
          const series = base.map((v, i) => v + ((idx + i) % 4));
          EF.renderSparkline(svg, series, idx % 2 === 0 ? "#7C5CFC" : "#3997FF");
        });

        // Charts
        EF.renderChart("admin-chart-growth", (pal) => ({
          type: "line",
          data: {
            labels: data.charts.user_growth.labels,
            datasets: [{
              label: "New Users",
              data: data.charts.user_growth.values,
              borderColor: pal.primary,
              backgroundColor: "rgba(124,92,252,0.16)",
              fill: true,
              tension: 0.35,
            }],
          },
          options: { scales: { x: { ticks: { color: pal.text }, grid: { color: pal.grid } }, y: { ticks: { color: pal.text }, grid: { color: pal.grid } } }, plugins: { legend: { labels: { color: pal.text } } } },
        }));

        EF.renderChart("admin-chart-categories", (pal) => ({
          type: "doughnut",
          data: {
            labels: data.charts.event_distribution.map((c) => c.name),
            datasets: [{
              data: data.charts.event_distribution.map((c) => c.c),
              backgroundColor: data.charts.event_distribution.map((c) => c.color || pal.primary),
              borderWidth: 0,
            }],
          },
          options: { plugins: { legend: { position: "bottom", labels: { color: pal.text } } } },
        }));

        const rs = data.charts.registration_analytics;
        EF.renderChart("admin-chart-registrations", (pal) => ({
          type: "bar",
          data: {
            labels: ["Confirmed", "Attended", "Waitlisted", "Cancelled"],
            datasets: [{
              label: "Registrations",
              data: [rs.confirmed, rs.attended, rs.waitlisted, rs.cancelled],
              backgroundColor: [pal.primary, pal.success, pal.warning, pal.error],
              borderRadius: 8,
            }],
          },
          options: { scales: { x: { ticks: { color: pal.text }, grid: { display: false } }, y: { ticks: { color: pal.text }, grid: { color: pal.grid } } }, plugins: { legend: { display: false } } },
        }));

        const att = data.charts.attendance_analytics;
        EF.renderChart("admin-chart-attendance", (pal) => ({
          type: "bar",
          data: {
            labels: att.labels,
            datasets: [
              { label: "Registered", data: att.registered, backgroundColor: pal.secondary, borderRadius: 6 },
              { label: "Attended", data: att.attended, backgroundColor: pal.success, borderRadius: 6 },
              { label: "Absent", data: att.absent, backgroundColor: pal.warning, borderRadius: 6 },
            ],
          },
          options: { scales: { x: { ticks: { color: pal.text }, grid: { display: false } }, y: { ticks: { color: pal.text }, grid: { color: pal.grid } } }, plugins: { legend: { labels: { color: pal.text } } } },
        }));

        // Activity Feed
        const feedEl = document.getElementById("admin-activity-feed");
        if (feedEl) {
          feedEl.innerHTML = data.security_logs.slice(0, 8).map((l) => `
            <div style="display:flex;justify-content:space-between;align-items:center;padding:10px 0;border-bottom:1px solid var(--border-subtle);">
              <div>
                <div style="font-weight:600;font-size:13px;">${EF.escapeHtml(l.action)} · <span class="text-secondary">${EF.escapeHtml(l.target || "System")}</span></div>
                <div class="text-muted">${EF.escapeHtml(l.actor)} · ${EF.escapeHtml(l.details)}</div>
              </div>
              <span class="text-muted">${EF.escapeHtml(l.created_at)}</span>
            </div>`).join("");
        }

        // Categories & Venues lists
        const catGrid = document.getElementById("admin-categories-list");
        if (catGrid) {
          catGrid.innerHTML = data.categories.map((c) => `
            <div class="card" style="padding:16px;">
              <div style="display:flex;justify-content:space-between;align-items:center;">
                <span class="badge" style="background:${EF.escapeHtml(c.color)}22;color:${EF.escapeHtml(c.color)};">${EF.escapeHtml(c.name)}</span>
                <span class="text-muted">${c.event_count} events</span>
              </div>
              <p class="text-muted" style="margin:8px 0 0;">${EF.escapeHtml(c.description || "Curated event category.")}</p>
            </div>`).join("");
        }

        const venueGrid = document.getElementById("admin-venues-list");
        if (venueGrid) {
          venueGrid.innerHTML = data.venues.map((v) => `
            <div class="card" style="padding:16px;">
              <div style="display:flex;justify-content:space-between;align-items:center;">
                <strong>${EF.escapeHtml(v.name)}</strong>
                <span class="badge ${v.is_virtual ? "badge-info" : "badge-accent"}">${v.is_virtual ? "Virtual" : `${v.capacity} cap`}</span>
              </div>
              <div class="text-muted" style="margin-top:6px;">${EF.escapeHtml(v.address)} ${EF.escapeHtml(v.city)} · ${v.event_count} events</div>
            </div>`).join("");
        }

        usersTbl.setData(data.users);
        organizersTbl.setData(data.organizers);
        eventsTbl.setData(data.events);
        regsTbl.setData(data.registrations);
        logsTbl.setData(data.security_logs);
      } catch (err) {
        EF.showToast("Dashboard Load Error", err.message, "error");
      }
    }

    document.addEventListener("click", async (e) => {
      const toggleUser = e.target.closest("[data-admin-toggle-user]");
      if (toggleUser) {
        try {
          await EF.apiFetch("/api/admin/actions/", { method: "POST", body: { action: "toggle_user_active", user_id: Number(toggleUser.getAttribute("data-admin-toggle-user")) } });
          EF.showToast("User Updated", "Account status updated.", "success");
          loadAdminData();
        } catch (err) { EF.showToast("Error", err.message, "error"); }
      }

      const verifyOrg = e.target.closest("[data-admin-verify-org]");
      if (verifyOrg) {
        try {
          await EF.apiFetch("/api/admin/actions/", { method: "POST", body: { action: "verify_organizer", user_id: Number(verifyOrg.getAttribute("data-admin-verify-org")) } });
          EF.showToast("Organizer Updated", "Verification status changed.", "success");
          loadAdminData();
        } catch (err) { EF.showToast("Error", err.message, "error"); }
      }

      const evBtn = e.target.closest("[data-admin-ev-status]");
      if (evBtn) {
        const nextStatus = evBtn.getAttribute("data-next-status");
        if (nextStatus === "cancelled" && !confirm("Cancel this event and notify all registered participants?")) return;
        try {
          await EF.apiFetch("/api/admin/actions/", { method: "POST", body: { action: "change_event_status", event_id: Number(evBtn.getAttribute("data-admin-ev-status")), status: nextStatus } });
          EF.showToast("Event Status Updated", `Event marked as ${nextStatus}.`, "success");
          loadAdminData();
        } catch (err) { EF.showToast("Error", err.message, "error"); }
      }
    });

    const catForm = document.getElementById("admin-create-category-form");
    if (catForm) {
      catForm.addEventListener("submit", async (e) => {
        e.preventDefault();
        try {
          await EF.apiFetch("/api/admin/actions/", {
            method: "POST",
            body: {
              action: "create_category",
              name: document.getElementById("new-cat-name").value,
              color: document.getElementById("new-cat-color").value,
              description: document.getElementById("new-cat-desc").value,
            },
          });
          catForm.reset();
          EF.showToast("Category Created", "New category added.", "success");
          loadAdminData();
        } catch (err) { EF.showToast("Error", err.message, "error"); }
      });
    }

    const venueForm = document.getElementById("admin-create-venue-form");
    if (venueForm) {
      venueForm.addEventListener("submit", async (e) => {
        e.preventDefault();
        try {
          await EF.apiFetch("/api/admin/actions/", {
            method: "POST",
            body: {
              action: "create_venue",
              name: document.getElementById("new-venue-name").value,
              city: document.getElementById("new-venue-city").value,
              address: document.getElementById("new-venue-address").value,
              capacity: Number(document.getElementById("new-venue-cap").value || 100),
            },
          });
          venueForm.reset();
          EF.showToast("Venue Created", "New venue added.", "success");
          loadAdminData();
        } catch (err) { EF.showToast("Error", err.message, "error"); }
      });
    }

    const rangeSel = document.getElementById("admin-range-filter");
    if (rangeSel) rangeSel.onchange = () => { currentRange = rangeSel.value; loadAdminData(); };

    document.addEventListener("eventflow:event_update", loadAdminData);
    loadAdminData();
  };

  /* ==================== ORGANIZER DASHBOARD ==================== */
  EF.initOrganizerDashboard = function () {
    const root = document.getElementById("organizer-dashboard-root");
    if (!root) return;

    const myEventsTbl = EF.createTableController({
      tableId: "org-events-table",
      searchInputId: "org-events-search",
      paginationId: "org-events-pagination",
      columns: [
        { key: "title", label: "Event", render: (r) => `<a href="${EF.escapeHtml(r.url)}" style="font-weight:600;">${EF.escapeHtml(r.title)}</a>` },
        { key: "location_label", label: "Venue" },
        { key: "confirmed_count", label: "Registered", render: (r) => `${r.confirmed_count} / ${r.capacity}` },
        { key: "status", label: "Status", render: (r) => statusBadge(r.status) },
      ],
      rowActions: (r) => `
        <div style="display:flex;gap:6px;">
          <a href="/events/create/?edit=${r.id}" class="btn btn-secondary btn-sm">Edit</a>
          <button type="button" class="btn btn-danger btn-sm" data-org-cancel-event="${r.id}">Cancel</button>
        </div>`,
    });

    const regsTbl = EF.createTableController({
      tableId: "org-regs-table",
      searchInputId: "org-regs-search",
      paginationId: "org-regs-pagination",
      columns: [
        { key: "code", label: "Ticket Code", render: (r) => `<span class="font-mono">${EF.escapeHtml(r.code)}</span>` },
        { key: "full_name", label: "Participant" },
        { key: "email", label: "Email" },
        { key: "event_title", label: "Event" },
        { key: "status", label: "Status", render: (r) => statusBadge(r.status) },
      ],
      rowActions: (r) => r.status === "confirmed" ? `<button type="button" class="btn btn-primary btn-sm" data-quick-checkin="${EF.escapeHtml(r.code)}">Check In</button>` : `<span class="text-muted">—</span>`,
    });

    const waitlistTbl = EF.createTableController({
      tableId: "org-waitlist-table",
      paginationId: "org-waitlist-pagination",
      columns: [
        { key: "waitlist_position", label: "Pos", render: (r) => `#${r.waitlist_position || "-"}` },
        { key: "full_name", label: "Participant" },
        { key: "email", label: "Email" },
        { key: "event_title", label: "Event" },
        { key: "created_at", label: "Joined Waitlist" },
      ],
    });

    async function loadOrganizerData() {
      try {
        const data = await EF.apiFetch("/api/dashboard/organizer/data/");
        const k = data.kpis;
        const map = {
          "org-kpi-created": k.total_created,
          "org-kpi-published": k.published_events,
          "org-kpi-regs": k.total_registrations,
          "org-kpi-seats": k.available_seats,
          "org-kpi-attended": k.total_attendance,
          "org-kpi-pending": k.pending_approvals,
          "org-kpi-waitlist": k.waitlisted_participants,
        };
        Object.entries(map).forEach(([id, val]) => {
          const el = document.getElementById(id);
          if (el) EF.animateCounter(el, val, 750);
        });

        EF.renderChart("org-chart-growth", (pal) => ({
          type: "line",
          data: {
            labels: data.charts.registration_growth.labels,
            datasets: [{
              label: "Daily Registrations",
              data: data.charts.registration_growth.values,
              borderColor: pal.secondary,
              backgroundColor: "rgba(57,151,255,0.16)",
              fill: true,
              tension: 0.35,
            }],
          },
          options: { scales: { x: { ticks: { color: pal.text }, grid: { color: pal.grid } }, y: { ticks: { color: pal.text }, grid: { color: pal.grid } } }, plugins: { legend: { labels: { color: pal.text } } } },
        }));

        EF.renderChart("org-chart-eventwise", (pal) => ({
          type: "bar",
          data: {
            labels: data.charts.event_wise.map((e) => e.title),
            datasets: [
              { label: "Confirmed", data: data.charts.event_wise.map((e) => e.confirmed), backgroundColor: pal.primary, borderRadius: 6 },
              { label: "Attended", data: data.charts.event_wise.map((e) => e.attended), backgroundColor: pal.success, borderRadius: 6 },
              { label: "Cancelled", data: data.charts.event_wise.map((e) => e.cancelled), backgroundColor: pal.error, borderRadius: 6 },
            ],
          },
          options: { scales: { x: { ticks: { color: pal.text }, grid: { display: false } }, y: { ticks: { color: pal.text }, grid: { color: pal.grid } } }, plugins: { legend: { labels: { color: pal.text } } } },
        }));

        myEventsTbl.setData(data.events);
        regsTbl.setData(data.registrations);
        waitlistTbl.setData(data.registrations.filter((r) => r.status === "waitlisted"));

        const annList = document.getElementById("org-announcements-list");
        if (annList) {
          annList.innerHTML = data.announcements.length
            ? data.announcements.map((a) => `
                <div class="card" style="padding:14px;margin-bottom:10px;">
                  <div style="display:flex;justify-content:space-between;"><strong>${EF.escapeHtml(a.title)}</strong><span class="text-muted">${EF.escapeHtml(a.created_at)}</span></div>
                  <div class="badge badge-accent" style="margin:6px 0;">${EF.escapeHtml(a.event_title)}</div>
                  <p style="margin:4px 0 0;font-size:13px;">${EF.escapeHtml(a.message)}</p>
                </div>`).join("")
            : `<div class="state-panel"><p>No announcements sent yet.</p></div>`;
        }
      } catch (err) {
        EF.showToast("Organizer Load Error", err.message, "error");
      }
    }

    // QR Check-In Form
    const checkinForm = document.getElementById("qr-checkin-form");
    if (checkinForm) {
      checkinForm.addEventListener("submit", async (e) => {
        e.preventDefault();
        const codeInput = document.getElementById("qr-checkin-input");
        const resultBox = document.getElementById("qr-checkin-result");
        try {
          const res = await EF.apiFetch("/api/registrations/checkin/", {
            method: "POST",
            body: { code: codeInput.value.trim() },
          });
          resultBox.innerHTML = `<div class="badge badge-success" style="padding:10px 14px;">${EF.escapeHtml(res.message)}</div>`;
          codeInput.value = "";
          loadOrganizerData();
        } catch (err) {
          resultBox.innerHTML = `<div class="badge badge-error" style="padding:10px 14px;">${EF.escapeHtml(err.message)}</div>`;
        }
      });
    }

    document.addEventListener("click", async (e) => {
      const quickBtn = e.target.closest("[data-quick-checkin]");
      if (quickBtn) {
        try {
          const res = await EF.apiFetch("/api/registrations/checkin/", { method: "POST", body: { code: quickBtn.getAttribute("data-quick-checkin") } });
          EF.showToast("Checked In", res.message, "success");
          loadOrganizerData();
        } catch (err) { EF.showToast("Check-In Error", err.message, "error"); }
      }

      const cancelEv = e.target.closest("[data-org-cancel-event]");
      if (cancelEv) {
        if (!confirm("Cancel this event and notify all registered participants?")) return;
        try {
          await EF.apiFetch(`/api/events/${cancelEv.getAttribute("data-org-cancel-event")}/delete/`, { method: "POST", body: { mode: "cancel" } });
          EF.showToast("Event Cancelled", "Participants notified.", "warning");
          loadOrganizerData();
        } catch (err) { EF.showToast("Error", err.message, "error"); }
      }
    });

    const annForm = document.getElementById("org-announcement-form");
    if (annForm) {
      annForm.addEventListener("submit", async (e) => {
        e.preventDefault();
        try {
          await EF.apiFetch("/api/organizer/announcements/", {
            method: "POST",
            body: {
              event_id: Number(document.getElementById("ann-event-id").value),
              title: document.getElementById("ann-title").value,
              message: document.getElementById("ann-message").value,
            },
          });
          annForm.reset();
          EF.showToast("Announcement Sent", "All confirmed participants notified in real time.", "success");
          loadOrganizerData();
        } catch (err) { EF.showToast("Error", err.message, "error"); }
      });
    }

    const calEl = document.getElementById("org-embedded-calendar");
    if (calEl) {
      EF.initCalendar("org-embedded-calendar", { canEdit: true, defaultScope: "mine" });
    }

    document.addEventListener("eventflow:event_update", loadOrganizerData);
    loadOrganizerData();
  };

  /* ==================== PARTICIPANT DASHBOARD ==================== */
  EF.initParticipantDashboard = function () {
    const root = document.getElementById("participant-dashboard-root");
    if (!root) return;

    async function loadParticipantData() {
      try {
        const data = await EF.apiFetch("/api/dashboard/participant/data/");
        const k = data.kpis;
        EF.animateCounter(document.getElementById("part-kpi-total"), k.total_registrations, 700);
        EF.animateCounter(document.getElementById("part-kpi-upcoming"), k.upcoming_events, 700);
        EF.animateCounter(document.getElementById("part-kpi-attended"), k.attended_events, 700);
        EF.animateCounter(document.getElementById("part-kpi-waitlist"), k.waitlist_positions, 700);

        const upcomingGrid = document.getElementById("part-upcoming-grid");
        if (upcomingGrid) {
          upcomingGrid.innerHTML = data.upcoming.length
            ? data.upcoming.map((r) => {
                const daysLeft = Math.max(0, Math.ceil((new Date(r.event.start_datetime) - new Date()) / 86400000));
                return `
                  <div class="card" style="display:flex;flex-direction:column;gap:12px;">
                    <div style="display:flex;justify-content:space-between;align-items:center;">
                      <span class="badge badge-accent">${EF.escapeHtml(r.event.category?.name || "")}</span>
                      ${statusBadge(r.status)}
                    </div>
                    <a href="${EF.escapeHtml(r.event.url)}" style="font-size:17px;font-weight:700;color:var(--text-primary);">${EF.escapeHtml(r.event.title)}</a>
                    <div class="text-muted">${EF.formatDateTime(r.event.start_datetime)} · ${EF.escapeHtml(r.event.location_label)}</div>
                    <div class="badge badge-info" style="width:fit-content;">Starts in ${daysLeft} day${daysLeft === 1 ? "" : "s"}</div>
                    <div style="display:flex;gap:8px;margin-top:auto;padding-top:10px;border-top:1px solid var(--border-subtle);">
                      <a href="${EF.escapeHtml(r.ticket_url)}" class="btn btn-primary btn-sm">QR Ticket</a>
                      <a href="${EF.escapeHtml(r.ics_url)}" class="btn btn-secondary btn-sm">.ics</a>
                      <button type="button" class="btn btn-danger btn-sm" data-cancel-reg="${r.id}">Cancel</button>
                    </div>
                  </div>`;
              }).join("")
            : `<div class="state-panel" style="grid-column:1 / -1;"><h3>No upcoming registrations</h3><p>Explore live events and reserve your seat.</p><a href="/events/" class="btn btn-primary btn-sm">Discover Events</a></div>`;
        }

        const regsBody = document.getElementById("part-regs-tbody");
        if (regsBody) {
          regsBody.innerHTML = data.registrations.length
            ? data.registrations.map((r) => `
                <tr>
                  <td class="font-mono">${EF.escapeHtml(r.code)}</td>
                  <td><a href="${EF.escapeHtml(r.event.url)}" style="font-weight:600;">${EF.escapeHtml(r.event.title)}</a></td>
                  <td>${EF.formatDateTime(r.event.start_datetime)}</td>
                  <td>${statusBadge(r.status)}${r.waitlist_position ? ` #${r.waitlist_position}` : ""}</td>
                  <td>
                    <div style="display:flex;gap:6px;">
                      <a href="${EF.escapeHtml(r.ticket_url)}" class="btn btn-secondary btn-sm">Ticket</a>
                      ${r.status === "confirmed" || r.status === "waitlisted" ? `<button type="button" class="btn btn-danger btn-sm" data-cancel-reg="${r.id}">Cancel</button>` : ""}
                    </div>
                  </td>
                </tr>`).join("")
            : `<tr><td colspan="5" style="text-align:center;padding:24px;color:var(--text-muted);">No registrations yet.</td></tr>`;
        }

        const favGrid = document.getElementById("part-favorites-grid");
        if (favGrid) {
          favGrid.innerHTML = data.favorites.length
            ? data.favorites.map(EF.renderEventCard).join("")
            : `<div class="state-panel" style="grid-column:1 / -1;"><p>No saved favorite events yet.</p></div>`;
        }
      } catch (err) {
        EF.showToast("Could not load dashboard", err.message, "error");
      }
    }

    document.addEventListener("click", async (e) => {
      const cancelBtn = e.target.closest("[data-cancel-reg]");
      if (!cancelBtn) return;
      if (!confirm("Cancel this registration? If waitlisted participants are waiting, your seat will be released to them.")) return;
      try {
        const res = await EF.apiFetch(`/api/registrations/${cancelBtn.getAttribute("data-cancel-reg")}/cancel/`, { method: "POST" });
        EF.showToast("Cancelled", res.message, "success");
        loadParticipantData();
      } catch (err) {
        EF.showToast("Error", err.message, "error");
      }
    });

    const pCal = document.getElementById("part-embedded-calendar");
    if (pCal) {
      EF.initCalendar("part-embedded-calendar", { canEdit: false, defaultScope: "mine" });
    }

    document.addEventListener("eventflow:event_update", loadParticipantData);
    loadParticipantData();
  };

  /* ==================== EVENT CREATE / EDIT FORM ==================== */
  EF.initEventForm = function () {
    const form = document.getElementById("event-create-form");
    if (!form) return;

    const editId = form.getAttribute("data-edit-id");
    const conflictBanner = document.getElementById("event-conflict-banner");
    const submitBtn = document.getElementById("event-form-submit");

    function collectPayload() {
      const speakerSelect = document.getElementById("ev-speakers");
      const speakerIds = speakerSelect ? Array.from(speakerSelect.selectedOptions).map((o) => Number(o.value)) : [];
      return {
        title: document.getElementById("ev-title").value.trim(),
        summary: document.getElementById("ev-summary").value.trim(),
        description: document.getElementById("ev-description").value.trim(),
        category_id: Number(document.getElementById("ev-category").value),
        venue_id: document.getElementById("ev-venue").value ? Number(document.getElementById("ev-venue").value) : null,
        is_online: document.getElementById("ev-online").checked,
        online_url: document.getElementById("ev-online-url").value.trim(),
        start_datetime: new Date(document.getElementById("ev-start").value).toISOString(),
        end_datetime: new Date(document.getElementById("ev-end").value).toISOString(),
        capacity: Number(document.getElementById("ev-capacity").value),
        is_free: document.getElementById("ev-free").checked,
        price: Number(document.getElementById("ev-price").value || 0),
        banner_theme: document.getElementById("ev-theme").value,
        eligibility_requirements: document.getElementById("ev-eligibility").value.trim(),
        rules: document.getElementById("ev-rules").value.trim(),
        status: document.getElementById("ev-status").value,
        speaker_ids: speakerIds,
      };
    }

    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      if (conflictBanner) conflictBanner.style.display = "none";
      submitBtn.disabled = true;
      try {
        const payload = collectPayload();
        const url = editId ? `/api/events/${editId}/update/` : "/api/events/create/";
        const res = await EF.apiFetch(url, { method: "POST", body: payload });
        EF.showToast(editId ? "Event Updated" : "Event Created", res.event.title, "success");
        setTimeout(() => { window.location.href = res.event.url; }, 500);
      } catch (err) {
        if (err.data && err.data.conflict && conflictBanner) {
          conflictBanner.style.display = "block";
          conflictBanner.innerHTML = `
            <strong style="color:var(--status-error);">Scheduling Conflict Detected</strong>
            <ul style="margin:8px 0 8px 18px;font-size:13px;">
              ${(err.data.conflicts || []).map((c) => `<li>${EF.escapeHtml(c.message)}</li>`).join("")}
            </ul>
            ${
              err.data.alternatives?.length
                ? `<div style="font-size:12px;margin-top:8px;"><strong>Available Slots:</strong> ${err.data.alternatives
                    .map((a) => `<button type="button" class="btn btn-secondary btn-sm" style="margin:4px;" data-pick-alt-start="${a.start}" data-pick-alt-end="${a.end}">${EF.escapeHtml(a.label)}</button>`)
                    .join("")}</div>`
                : ""
            }
          `;
          conflictBanner.querySelectorAll("[data-pick-alt-start]").forEach((b) => {
            b.onclick = () => {
              const s = new Date(b.getAttribute("data-pick-alt-start"));
              const en = new Date(b.getAttribute("data-pick-alt-end"));
              const pad = (n) => String(n).padStart(2, "0");
              const fmt = (d) => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`;
              document.getElementById("ev-start").value = fmt(s);
              document.getElementById("ev-end").value = fmt(en);
              conflictBanner.style.display = "none";
            };
          });
        } else {
          EF.showToast("Validation Error", err.message, "error");
        }
      } finally {
        submitBtn.disabled = false;
      }
    });
  };

  /* ==================== SHARED PROFILE FORM ==================== */
  EF.initProfileForm = function () {
    const pForm = document.getElementById("profile-settings-form");
    if (!pForm) return;
    pForm.addEventListener("submit", async (e) => {
      e.preventDefault();
      try {
        await EF.apiFetch("/api/profile/update/", {
          method: "POST",
          body: {
            first_name: document.getElementById("prof-first-name").value,
            last_name: document.getElementById("prof-last-name").value,
            phone: document.getElementById("prof-phone").value,
            organization: document.getElementById("prof-org").value,
            job_title: document.getElementById("prof-title").value,
            bio: document.getElementById("prof-bio").value,
          },
        });
        EF.showToast("Profile Saved", "Your profile changes have been persisted.", "success");
      } catch (err) {
        EF.showToast("Error", err.message, "error");
      }
    });
  };

  document.addEventListener("DOMContentLoaded", () => {
    EF.initAdminDashboard();
    EF.initOrganizerDashboard();
    EF.initParticipantDashboard();
    EF.initEventForm();
    EF.initProfileForm();
  });
})();
