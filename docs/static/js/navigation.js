/* EVENTFLOW Sticky Navigation, Dropdowns, Mobile Drawer & Dashboard Section Router */
(function () {
  const EF = (window.EventFlow = window.EventFlow || {});

  EF.switchDashboardSection = function (sectionId, pushHash = true) {
    const sections = document.querySelectorAll(".dash-section");
    if (!sections.length) return;

    sections.forEach((sec) => {
      sec.classList.toggle("is-active", sec.id === `section-${sectionId}`);
    });
    document.querySelectorAll("[data-dash-target]").forEach((btn) => {
      btn.classList.toggle("is-active", btn.getAttribute("data-dash-target") === sectionId);
    });

    const sidebar = document.getElementById("dash-sidebar");
    if (sidebar) sidebar.classList.remove("is-mobile-open");

    if (pushHash && sectionId) {
      history.replaceState(null, "", `#${sectionId}`);
    }
    document.dispatchEvent(new CustomEvent("eventflow:section_changed", { detail: { section: sectionId } }));
  };

  document.addEventListener("DOMContentLoaded", () => {
    const navbar = document.getElementById("ef-navbar");
    if (navbar) {
      const onScroll = () => navbar.classList.toggle("is-scrolled", window.scrollY > 12);
      window.addEventListener("scroll", onScroll, { passive: true });
      onScroll();
    }

    // Dropdown toggles
    document.addEventListener("click", (e) => {
      const toggle = e.target.closest("[data-dropdown-toggle]");
      if (toggle) {
        e.stopPropagation();
        const dropdown = toggle.closest(".dropdown");
        const isOpen = dropdown.classList.contains("is-open");
        document.querySelectorAll(".dropdown.is-open").forEach((d) => d.classList.remove("is-open"));
        if (!isOpen) dropdown.classList.add("is-open");
        return;
      }
      if (!e.target.closest(".dropdown-menu")) {
        document.querySelectorAll(".dropdown.is-open").forEach((d) => d.classList.remove("is-open"));
      }
    });

    // Mobile nav drawer
    const mobileBtn = document.getElementById("ef-mobile-menu-btn");
    const mobileDrawer = document.getElementById("ef-mobile-drawer");
    if (mobileBtn && mobileDrawer) {
      mobileBtn.addEventListener("click", () => {
        const open = mobileDrawer.classList.toggle("is-open");
        mobileBtn.setAttribute("aria-expanded", open ? "true" : "false");
      });
    }

    // Dashboard sidebar toggle on tablet/mobile
    const sideToggle = document.getElementById("dash-sidebar-toggle");
    const sidebar = document.getElementById("dash-sidebar");
    if (sideToggle && sidebar) {
      sideToggle.addEventListener("click", () => sidebar.classList.toggle("is-mobile-open"));
    }

    // Dashboard section navigation
    document.addEventListener("click", (e) => {
      const navTrigger = e.target.closest("[data-dash-target]");
      if (navTrigger) {
        const target = navTrigger.getAttribute("data-dash-target");
        EF.switchDashboardSection(target);
      }
    });

    // Restore section from URL hash
    if (window.location.hash) {
      const initial = window.location.hash.slice(1);
      if (document.getElementById(`section-${initial}`)) {
        EF.switchDashboardSection(initial, false);
      }
    }
  });
})();
