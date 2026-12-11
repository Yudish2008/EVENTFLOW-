/* EVENTFLOW Interactive Notification Center (Part 10) */
(function () {
  const EF = (window.EventFlow = window.EventFlow || {});
  const shownNotificationIds = new Set();
  let currentCategory = "all";

  function updateBadge(count) {
    document.querySelectorAll("[data-notif-badge]").forEach((badge) => {
      badge.textContent = count > 99 ? "99+" : String(count);
      badge.style.display = count > 0 ? "grid" : "none";
    });
  }

  function renderNotificationItem(n) {
    return `
      <div class="notif-item ${n.is_read ? "" : "is-unread"}" data-notif-id="${n.id}" data-notif-link="${EF.escapeHtml(n.link || "")}">
        <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;">
          <span class="badge badge-accent" style="font-size:10px;text-transform:capitalize;">${EF.escapeHtml(n.category)}</span>
          <div style="display:flex;gap:4px;align-items:center;">
            <span class="text-muted" style="font-size:11px;">${EF.formatDateTime(n.created_at)}</span>
            <button type="button" class="btn-icon" style="width:22px;height:22px;border:none;" data-notif-archive="${n.id}" title="Archive" aria-label="Archive notification">&times;</button>
          </div>
        </div>
        <div style="font-weight:600;font-size:13px;color:var(--text-primary);">${EF.escapeHtml(n.title)}</div>
        <div style="font-size:12px;color:var(--text-secondary);">${EF.escapeHtml(n.message)}</div>
      </div>
    `;
  }

  EF.loadNotifications = async function (category = currentCategory) {
    currentCategory = category;
    const listContainers = document.querySelectorAll("[data-notif-list]");
    if (!listContainers.length) return;

    try {
      const res = await EF.apiFetch(`/api/notifications/?category=${encodeURIComponent(category)}`);
      updateBadge(res.unread_count || 0);
      res.notifications.forEach((n) => shownNotificationIds.add(n.id));

      const html = res.notifications.length
        ? res.notifications.map(renderNotificationItem).join("")
        : `<div style="padding:24px;text-align:center;color:var(--text-muted);font-size:13px;">No notifications in this category.</div>`;
      listContainers.forEach((el) => {
        el.innerHTML = html;
      });
    } catch (_) {
      // Unauthenticated or transient error
    }
  };

  document.addEventListener("click", async (e) => {
    const toggleBtn = e.target.closest("[data-notif-toggle]");
    if (toggleBtn) {
      EF.loadNotifications();
      return;
    }

    const markAllBtn = e.target.closest("[data-notif-mark-all]");
    if (markAllBtn) {
      e.preventDefault();
      try {
        const res = await EF.apiFetch("/api/notifications/action/", {
          method: "POST",
          body: { action: "mark_all_read" },
        });
        updateBadge(res.unread_count || 0);
        EF.loadNotifications();
        EF.showToast("Notifications cleared", "All notifications marked as read.", "success", 2400);
      } catch (_) {}
      return;
    }

    const archiveBtn = e.target.closest("[data-notif-archive]");
    if (archiveBtn) {
      e.stopPropagation();
      const id = Number(archiveBtn.getAttribute("data-notif-archive"));
      try {
        const res = await EF.apiFetch("/api/notifications/action/", {
          method: "POST",
          body: { action: "archive", id },
        });
        updateBadge(res.unread_count || 0);
        EF.loadNotifications();
      } catch (_) {}
      return;
    }

    const catBtn = e.target.closest("[data-notif-cat]");
    if (catBtn) {
      e.stopPropagation();
      const cat = catBtn.getAttribute("data-notif-cat");
      document.querySelectorAll("[data-notif-cat]").forEach((b) => b.classList.remove("is-active"));
      catBtn.classList.add("is-active");
      EF.loadNotifications(cat);
      return;
    }

    const item = e.target.closest("[data-notif-id]");
    if (item) {
      const id = Number(item.getAttribute("data-notif-id"));
      const link = item.getAttribute("data-notif-link");
      try {
        const res = await EF.apiFetch("/api/notifications/action/", {
          method: "POST",
          body: { action: "mark_read", id },
        });
        updateBadge(res.unread_count || 0);
        item.classList.remove("is-unread");
      } catch (_) {}
      if (link) window.location.href = link;
    }
  });

  document.addEventListener("eventflow:notification", (e) => {
    const { notification, unread_count } = e.detail || {};
    if (!notification || shownNotificationIds.has(notification.id)) return;
    shownNotificationIds.add(notification.id);
    updateBadge(unread_count || 1);

    const bell = document.querySelector("[data-notif-toggle]");
    if (bell) {
      bell.classList.remove("animate-bell");
      void bell.offsetWidth;
      bell.classList.add("animate-bell");
    }

    EF.showToast(notification.title, notification.message, "info", 5000);
    EF.loadNotifications();
  });

  document.addEventListener("DOMContentLoaded", () => {
    if (document.querySelector("[data-notif-list]")) {
      EF.loadNotifications();
    }
  });
})();
