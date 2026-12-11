/* EVENTFLOW Real-Time WebSocket Client (Django Channels + Redis) */
(function () {
  const EF = (window.EventFlow = window.EventFlow || {});

  let socket = null;
  let reconnectTimer = null;
  let retryDelay = 1200;
  const processedEvents = new Set();

  function updateStatusIndicator(connected) {
    document.querySelectorAll("[data-ws-status]").forEach((el) => {
      const dot = el.querySelector(".live-dot");
      const label = el.querySelector("[data-ws-label]");
      if (dot) dot.classList.toggle("is-offline", !connected);
      if (label) label.textContent = connected ? "Live Sync" : "Reconnecting...";
    });
  }

  function applyLiveSeatUpdate(ev) {
    if (!ev || !ev.id) return;
    document.querySelectorAll(`[data-seat-label="${ev.id}"]`).forEach((el) => {
      el.textContent = ev.is_full
        ? `Full (${ev.confirmed_count} / ${ev.capacity})`
        : `${ev.confirmed_count} / ${ev.capacity} Registered`;
    });
    document.querySelectorAll(`[data-seat-avail="${ev.id}"]`).forEach((el) => {
      el.textContent = ev.available_seats;
    });
    document.querySelectorAll(`[data-seat-confirmed="${ev.id}"]`).forEach((el) => {
      el.textContent = ev.confirmed_count;
    });
    document.querySelectorAll(`[data-seat-waitlist="${ev.id}"]`).forEach((el) => {
      el.textContent = ev.waitlisted_count;
    });
    document.querySelectorAll(`[data-seat-bar="${ev.id}"]`).forEach((el) => {
      el.style.width = `${ev.fill_percentage}%`;
      el.classList.toggle("is-full", Boolean(ev.is_full));
    });
  }

  EF.connectWebSocket = function () {
    if (!("WebSocket" in window)) return;
    const proto = window.location.protocol === "https:" ? "wss:" : "ws:";
    const eventContainer = document.querySelector("[data-live-event-id]");
    const eventId = eventContainer ? eventContainer.getAttribute("data-live-event-id") : null;
    const path = eventId ? `/ws/events/${eventId}/` : "/ws/live/";
    const wsUrl = `${proto}//${window.location.host}${path}`;

    try {
      socket = new WebSocket(wsUrl);
    } catch (_) {
      updateStatusIndicator(false);
      return;
    }

    socket.onopen = () => {
      retryDelay = 1200;
      updateStatusIndicator(true);
    };

    socket.onmessage = (msg) => {
      let data = null;
      try {
        data = JSON.parse(msg.data);
      } catch (_) {
        return;
      }

      if (data.type === "event_update" && data.event) {
        const dedupKey = `${data.event.id}:${data.event.confirmed_count}:${data.event.waitlisted_count}:${data.event.status}:${data.reason}`;
        if (processedEvents.has(dedupKey)) return;
        processedEvents.add(dedupKey);
        if (processedEvents.size > 150) processedEvents.clear();

        applyLiveSeatUpdate(data.event);
        document.dispatchEvent(new CustomEvent("eventflow:event_update", { detail: data }));
      } else if (data.type === "notification" && data.notification) {
        document.dispatchEvent(new CustomEvent("eventflow:notification", { detail: data }));
      }
    };

    socket.onclose = () => {
      updateStatusIndicator(false);
      clearTimeout(reconnectTimer);
      reconnectTimer = setTimeout(() => {
        retryDelay = Math.min(12000, retryDelay * 1.5);
        EF.connectWebSocket();
      }, retryDelay);
    };

    socket.onerror = () => {
      updateStatusIndicator(false);
    };
  };

  document.addEventListener("DOMContentLoaded", () => {
    EF.connectWebSocket();
  });
})();
