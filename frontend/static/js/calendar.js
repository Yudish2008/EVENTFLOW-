/* EVENTFLOW Interactive Scheduling Calendar with FullCalendar.js & Backend Conflict Resolution (Part 7) */
(function () {
  const EF = (window.EventFlow = window.EventFlow || {});

  EF.initCalendar = function (containerId = "ef-fullcalendar", options = {}) {
    const el = document.getElementById(containerId);
    if (!el || !window.FullCalendar) return null;

    let scope = options.defaultScope || "all";
    let category = "all";
    let venue = "";
    let query = "";

    const calendar = new window.FullCalendar.Calendar(el, {
      initialView: window.innerWidth < 768 ? "listWeek" : options.initialView || "dayGridMonth",
      headerToolbar: {
        left: "prev,next today",
        center: "title",
        right: "dayGridMonth,timeGridWeek,timeGridDay,listWeek",
      },
      height: "auto",
      navLinks: true,
      editable: Boolean(options.canEdit),
      selectable: Boolean(options.canEdit),
      eventTimeFormat: { hour: "numeric", minute: "2-digit", meridiem: "short" },

      events: async (info, successCb, failureCb) => {
        try {
          const params = new URLSearchParams({ scope, category, venue, q: query });
          const res = await EF.apiFetch(`/api/calendar/events/?${params.toString()}`);
          successCb(res.events || []);
        } catch (err) {
          failureCb(err);
        }
      },

      eventClick: (info) => {
        const props = info.event.extendedProps || {};
        const modal = document.getElementById("calendar-event-modal");
        if (!modal) {
          if (props.url) window.location.href = props.url;
          return;
        }
        document.getElementById("cal-modal-title").textContent = info.event.title;
        document.getElementById("cal-modal-body").innerHTML = `
          <div style="display:flex;gap:8px;flex-wrap:wrap;margin-bottom:14px;">
            <span class="badge badge-accent">${EF.escapeHtml(props.category || "")}</span>
            <span class="badge badge-neutral">${EF.escapeHtml(props.status || "")}</span>
            <span class="badge badge-info">${props.confirmed || 0} / ${props.capacity || 0} seats</span>
          </div>
          <div style="display:grid;gap:8px;font-size:13px;background:var(--bg-subtle);padding:14px;border-radius:12px;">
            <div><strong>Starts:</strong> ${EF.formatDateTime(info.event.start?.toISOString())}</div>
            <div><strong>Ends:</strong> ${EF.formatDateTime(info.event.end?.toISOString())}</div>
            <div><strong>Location:</strong> ${EF.escapeHtml(props.location || "")}</div>
            <div><strong>Organizer:</strong> ${EF.escapeHtml(props.organizer || "")}</div>
          </div>
        `;
        document.getElementById("cal-modal-open-link").href = props.url || "#";
        const reschedBtn = document.getElementById("cal-modal-reschedule-btn");
        if (reschedBtn) {
          reschedBtn.style.display = props.can_edit ? "inline-flex" : "none";
          reschedBtn.onclick = () => {
            EF.closeModal("calendar-event-modal");
            openRescheduleModal(info.event);
          };
        }
        EF.openModal("calendar-event-modal");
      },

      select: (selectionInfo) => {
        if (!options.canEdit) return;
        const startInput = document.getElementById("quick-ev-start");
        const endInput = document.getElementById("quick-ev-end");
        if (startInput && endInput) {
          startInput.value = toLocalInputString(selectionInfo.start);
          endInput.value = toLocalInputString(selectionInfo.end);
          EF.openModal("quick-schedule-modal");
        }
      },

      eventDrop: async (dropInfo) => {
        await handleBackendReschedule(dropInfo.event, dropInfo.revert);
      },

      eventResize: async (resizeInfo) => {
        await handleBackendReschedule(resizeInfo.event, resizeInfo.revert);
      },
    });

    function toLocalInputString(date) {
      const pad = (n) => String(n).padStart(2, "0");
      return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}T${pad(date.getHours())}:${pad(date.getMinutes())}`;
    }

    async function handleBackendReschedule(fcEvent, revertFn, customVenueId = null) {
      try {
        await EF.apiFetch("/api/calendar/reschedule/", {
          method: "POST",
          body: {
            event_id: Number(fcEvent.id),
            start_datetime: fcEvent.start.toISOString(),
            end_datetime: (fcEvent.end || new Date(fcEvent.start.getTime() + 3600000)).toISOString(),
            venue_id: customVenueId || fcEvent.extendedProps?.venue_id || null,
          },
        });
        EF.showToast("Schedule Updated", `"${fcEvent.title}" rescheduled and participants notified.`, "success");
        calendar.refetchEvents();
      } catch (err) {
        if (revertFn) revertFn();
        if (err.data && err.data.conflict) {
          showConflictModal(fcEvent, err.data.conflicts || [], err.data.alternatives || []);
        } else {
          EF.showToast("Reschedule Blocked", err.message, "error");
        }
      }
    }

    function openRescheduleModal(fcEvent) {
      const idEl = document.getElementById("resched-event-id");
      const startEl = document.getElementById("resched-start");
      const endEl = document.getElementById("resched-end");
      const venueEl = document.getElementById("resched-venue");
      if (!idEl) return;

      idEl.value = fcEvent.id;
      startEl.value = toLocalInputString(fcEvent.start);
      endEl.value = toLocalInputString(fcEvent.end || new Date(fcEvent.start.getTime() + 7200000));
      if (venueEl && fcEvent.extendedProps?.venue_id) {
        venueEl.value = String(fcEvent.extendedProps.venue_id);
      }
      EF.openModal("reschedule-modal");

      const saveBtn = document.getElementById("resched-save-btn");
      saveBtn.onclick = async () => {
        saveBtn.disabled = true;
        try {
          await EF.apiFetch("/api/calendar/reschedule/", {
            method: "POST",
            body: {
              event_id: Number(idEl.value),
              start_datetime: new Date(startEl.value).toISOString(),
              end_datetime: new Date(endEl.value).toISOString(),
              venue_id: venueEl ? venueEl.value || null : null,
            },
          });
          EF.closeModal("reschedule-modal");
          EF.showToast("Event Rescheduled", "All schedule checks passed.", "success");
          calendar.refetchEvents();
        } catch (err) {
          if (err.data && err.data.conflict) {
            EF.closeModal("reschedule-modal");
            showConflictModal(fcEvent, err.data.conflicts || [], err.data.alternatives || []);
          } else {
            EF.showToast("Error", err.message, "error");
          }
        } finally {
          saveBtn.disabled = false;
        }
      };
    }

    function showConflictModal(fcEvent, conflicts, alternatives) {
      const box = document.getElementById("conflict-details-body");
      if (!box) {
        EF.showToast("Scheduling Conflict", conflicts[0]?.message || "Resource unavailable", "error");
        return;
      }
      box.innerHTML = `
        <div class="badge badge-error" style="margin-bottom:12px;">Conflict Detected</div>
        <div style="display:grid;gap:8px;margin-bottom:16px;">
          ${conflicts
            .map(
              (c) => `
              <div style="padding:12px;border-radius:10px;background:var(--status-error-soft);border:1px solid rgba(239,68,68,0.3);font-size:13px;">
                <strong style="text-transform:capitalize;">${EF.escapeHtml(c.type)} Conflict (${EF.escapeHtml(c.resource_name)}):</strong>
                <div>${EF.escapeHtml(c.message)}</div>
              </div>`
            )
            .join("")}
        </div>
        ${
          alternatives.length
            ? `<h4 style="font-size:14px;margin-bottom:8px;">Suggested Available Alternatives</h4>
               <div style="display:grid;gap:8px;">
                 ${alternatives
                   .map(
                     (alt) => `
                     <button type="button" class="btn btn-secondary btn-sm" style="justify-content:space-between;" data-alt-start="${EF.escapeHtml(alt.start)}" data-alt-end="${EF.escapeHtml(alt.end)}">
                       <span>${EF.escapeHtml(alt.label)}</span>
                       <span class="badge badge-success">Available</span>
                     </button>`
                   )
                   .join("")}
               </div>`
            : `<p class="text-muted">No immediate slots found in the next 48 hours. Please pick another date or venue.</p>`
        }
      `;
      box.querySelectorAll("[data-alt-start]").forEach((btn) => {
        btn.onclick = async () => {
          EF.closeModal("conflict-warning-modal");
          try {
            await EF.apiFetch("/api/calendar/reschedule/", {
              method: "POST",
              body: {
                event_id: Number(fcEvent.id),
                start_datetime: btn.getAttribute("data-alt-start"),
                end_datetime: btn.getAttribute("data-alt-end"),
              },
            });
            EF.showToast("Rescheduled to Alternative Slot", "Conflict resolved cleanly.", "success");
            calendar.refetchEvents();
          } catch (err) {
            EF.showToast("Could not apply slot", err.message, "error");
          }
        };
      });
      EF.openModal("conflict-warning-modal");
    }

    calendar.render();

    // Filter bindings
    const scopeSel = document.getElementById("cal-filter-scope");
    const catSel = document.getElementById("cal-filter-category");
    const venueSel = document.getElementById("cal-filter-venue");
    const searchInp = document.getElementById("cal-filter-search");
    if (scopeSel) scopeSel.onchange = () => { scope = scopeSel.value; calendar.refetchEvents(); };
    if (catSel) catSel.onchange = () => { category = catSel.value; calendar.refetchEvents(); };
    if (venueSel) venueSel.onchange = () => { venue = venueSel.value; calendar.refetchEvents(); };
    if (searchInp) {
      let t = null;
      searchInp.oninput = () => {
        clearTimeout(t);
        t = setTimeout(() => { query = searchInp.value.trim(); calendar.refetchEvents(); }, 250);
      };
    }

    // Re-sync on section change or WebSocket update
    document.addEventListener("eventflow:section_changed", () => setTimeout(() => calendar.updateSize(), 60));
    document.addEventListener("eventflow:event_update", () => calendar.refetchEvents());

    return calendar;
  };

  document.addEventListener("DOMContentLoaded", () => {
    const mainCal = document.getElementById("ef-fullcalendar");
    if (mainCal) {
      EF.initCalendar("ef-fullcalendar", {
        canEdit: mainCal.getAttribute("data-can-edit") === "1",
        defaultScope: mainCal.getAttribute("data-default-scope") || "all",
      });
    }
  });
})();
