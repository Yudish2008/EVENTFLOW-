/* EVENTFLOW GSAP & IntersectionObserver Animation Engine (Part 2 & Part 19) */
(function () {
  const EF = (window.EventFlow = window.EventFlow || {});

  EF.prefersReducedMotion = function () {
    return (
      window.matchMedia("(prefers-reduced-motion: reduce)").matches ||
      document.documentElement.getAttribute("data-reduced-motion") === "true"
    );
  };

  EF.animateCounter = function (el, targetVal, duration = 900) {
    if (!el) return;
    const target = Number(targetVal) || 0;
    if (EF.prefersReducedMotion()) {
      el.textContent = target.toLocaleString();
      return;
    }
    const startVal = Number(el.textContent.replace(/[^0-9.-]/g, "")) || 0;
    const obj = { val: startVal };
    if (window.gsap) {
      window.gsap.to(obj, {
        val: target,
        duration: duration / 1000,
        ease: "power2.out",
        onUpdate: () => {
          el.textContent = Math.round(obj.val).toLocaleString();
        },
      });
    } else {
      el.textContent = target.toLocaleString();
    }
  };

  EF.initLandingAnimations = function () {
    if (EF.prefersReducedMotion() || !window.gsap) return;
    if (window.ScrollTrigger) window.gsap.registerPlugin(window.ScrollTrigger);

    // Word-by-word hero title reveal
    const heroTitle = document.querySelector("[data-hero-title]");
    if (heroTitle && !heroTitle.dataset.animated) {
      heroTitle.dataset.animated = "1";
      const words = heroTitle.textContent.trim().split(/\s+/);
      heroTitle.innerHTML = words
        .map((w) => `<span style="display:inline-block;opacity:0;transform:translateY(14px);" class="hero-word">${EF.escapeHtml(w)}</span>`)
        .join(" ");

      const tl = window.gsap.timeline({ defaults: { ease: "power3.out" } });
      tl.to(".hero-word", { opacity: 1, y: 0, duration: 0.45, stagger: 0.045 })
        .from("[data-hero-subtitle]", { opacity: 0, y: 14, duration: 0.4 }, "-=0.2")
        .from("[data-hero-cta] > *", { opacity: 0, y: 12, duration: 0.35, stagger: 0.08 }, "-=0.22")
        .from("[data-hero-preview]", { opacity: 0, y: 20, scale: 0.98, duration: 0.55 }, "-=0.3");
    }

    // Once-only IntersectionObserver for scroll sections
    const revealEls = document.querySelectorAll("[data-reveal]");
    if (revealEls.length && "IntersectionObserver" in window) {
      revealEls.forEach((el) => {
        el.style.opacity = "0";
        el.style.transform = "translateY(16px)";
      });
      const obs = new IntersectionObserver(
        (entries) => {
          entries.forEach((entry) => {
            if (entry.isIntersecting) {
              window.gsap.to(entry.target, {
                opacity: 1,
                y: 0,
                duration: 0.42,
                ease: "power2.out",
                clearProps: "transform",
              });
              obs.unobserve(entry.target);
            }
          });
        },
        { threshold: 0.12 }
      );
      revealEls.forEach((el) => obs.observe(el));
    }
  };

  EF.initDashboardAnimations = function () {
    if (EF.prefersReducedMotion() || !window.gsap) return;
    const kpis = document.querySelectorAll(".kpi-card");
    if (kpis.length) {
      window.gsap.from(kpis, {
        opacity: 0,
        y: 14,
        duration: 0.34,
        stagger: 0.05,
        ease: "power2.out",
        clearProps: "transform",
      });
    }
  };

  document.addEventListener("DOMContentLoaded", () => {
    if (document.querySelector("[data-hero-title]")) {
      EF.initLandingAnimations();
    }
    if (document.querySelector(".dash-shell")) {
      EF.initDashboardAnimations();
    }
    document.querySelectorAll("[data-countup]").forEach((el) => {
      EF.animateCounter(el, el.getAttribute("data-countup"), 950);
    });
  });
})();
