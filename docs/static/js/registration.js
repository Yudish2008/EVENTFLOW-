/* EVENTFLOW Multi-Step Registration Wizard & Live Capacity Handler (Part 6 & Part 8) */
(function () {
  const EF = (window.EventFlow = window.EventFlow || {});

  EF.initRegistrationWizard = function () {
    const wizard = document.getElementById("reg-wizard");
    if (!wizard) return;

    const eventId = wizard.getAttribute("data-event-id");
    const isFullInitial = wizard.getAttribute("data-is-full") === "1";
    let currentStep = 1;
    let isWaitlistMode = isFullInitial;

    const stepPanels = wizard.querySelectorAll("[data-step-panel]");
    const stepPills = wizard.querySelectorAll("[data-step-pill]");
    const prevBtn = document.getElementById("reg-prev-btn");
    const nextBtn = document.getElementById("reg-next-btn");
    const submitBtn = document.getElementById("reg-submit-btn");
    const errorBox = document.getElementById("reg-error-box");

    const nameInput = document.getElementById("reg-full-name");
    const emailInput = document.getElementById("reg-email");
    const phoneInput = document.getElementById("reg-phone");
    const orgInput = document.getElementById("reg-organization");
    const notesInput = document.getElementById("reg-notes");
    const eligChk = document.getElementById("reg-eligibility");
    const reviewBox = document.getElementById("reg-review-summary");
    const confirmBox = document.getElementById("reg-confirmation-view");
    const footerNav = document.getElementById("reg-wizard-footer");

    function showError(msg) {
      errorBox.textContent = msg;
      errorBox.style.display = msg ? "block" : "none";
    }

    function renderStep() {
      showError("");
      stepPanels.forEach((p) => {
        p.style.display = Number(p.getAttribute("data-step-panel")) === currentStep ? "block" : "none";
      });
      stepPills.forEach((pill) => {
        const s = Number(pill.getAttribute("data-step-pill"));
        pill.classList.toggle("is-active", s === currentStep);
        pill.classList.toggle("is-done", s < currentStep);
      });
      if (footerNav) footerNav.style.display = currentStep === 6 ? "none" : "flex";
      if (prevBtn) prevBtn.style.display = currentStep > 1 && currentStep < 6 ? "inline-flex" : "none";
      if (nextBtn) nextBtn.style.display = currentStep < 5 ? "inline-flex" : "none";
      if (submitBtn) {
        submitBtn.style.display = currentStep === 5 ? "inline-flex" : "none";
        submitBtn.textContent = isWaitlistMode ? "Confirm Waitlist Entry" : "Complete Registration";
      }

      if (currentStep === 4 && reviewBox) {
        reviewBox.innerHTML = `
          <div style="display:grid;gap:8px;font-size:13px;">
            <div><strong>Participant:</strong> ${EF.escapeHtml(nameInput.value)}</div>
            <div><strong>Email:</strong> ${EF.escapeHtml(emailInput.value)}</div>
            <div><strong>Phone:</strong> ${EF.escapeHtml(phoneInput.value || "Not provided")}</div>
            <div><strong>Organization:</strong> ${EF.escapeHtml(orgInput.value || "Independent")}</div>
            <div><strong>Mode:</strong> ${isWaitlistMode ? "Waiting List Entry" : "Confirmed Seat Reservation"}</div>
          </div>
        `;
      }
    }

    function validateStep(step) {
      if (step === 2) {
        if (!nameInput.value.trim() || nameInput.value.trim().length < 2) {
          showError("Please enter your full name.");
          nameInput.focus();
          return false;
        }
        if (!emailInput.value.includes("@")) {
          showError("Please enter a valid email address.");
          emailInput.focus();
          return false;
        }
      }
      if (step === 3 && !eligChk.checked) {
        showError("Please confirm the event eligibility and code of conduct before continuing.");
        return false;
      }
      return true;
    }

    if (nextBtn) {
      nextBtn.addEventListener("click", () => {
        if (!validateStep(currentStep)) return;
        currentStep = Math.min(5, currentStep + 1);
        renderStep();
      });
    }

    if (prevBtn) {
      prevBtn.addEventListener("click", () => {
        currentStep = Math.max(1, currentStep - 1);
        renderStep();
      });
    }

    if (submitBtn) {
      submitBtn.addEventListener("click", async () => {
        showError("");
        submitBtn.disabled = true;
        const origText = submitBtn.textContent;
        submitBtn.innerHTML = `<span class="spinner"></span> Submitting...`;

        try {
          const res = await EF.apiFetch(`/api/events/${eventId}/register/`, {
            method: "POST",
            body: {
              full_name: nameInput.value.trim(),
              email: emailInput.value.trim(),
              phone: phoneInput.value.trim(),
              organization: orgInput.value.trim(),
              notes: notesInput ? notesInput.value.trim() : "",
              eligibility_confirmed: eligChk.checked,
              allow_waitlist: true,
            },
          });

          const reg = res.registration;
          currentStep = 6;
          renderStep();
          confirmBox.innerHTML = `
            <div class="success-pop" style="text-align:center;padding:12px 0;">
              <div style="width:56px;height:56px;margin:0 auto 12px;border-radius:50%;background:var(--status-success-soft);color:var(--status-success);display:grid;place-items:center;">
                <svg width="28" height="28" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5"><polyline points="20 6 9 17 4 12"/></svg>
              </div>
              <h3 style="margin-bottom:6px;">${reg.status === "waitlisted" ? `Added to Waitlist (#${reg.waitlist_position})` : "Registration Confirmed!"}</h3>
              <p class="text-secondary" style="margin-bottom:14px;">Registration ID: <strong class="font-mono" style="color:var(--text-primary);">${EF.escapeHtml(reg.code)}</strong></p>
              <div style="display:flex;justify-content:center;gap:10px;flex-wrap:wrap;">
                <a href="${EF.escapeHtml(reg.ticket_url)}" class="btn btn-primary btn-sm">Open QR Ticket</a>
                <a href="${EF.escapeHtml(reg.ics_url)}" class="btn btn-secondary btn-sm">Add to Calendar (.ics)</a>
              </div>
            </div>
          `;
          EF.showToast("Registration Complete", `Pass ${reg.code} issued.`, "success");

          // Update right-rail CTA cleanly
          const railActionArea = document.getElementById("event-rail-cta-area");
          if (railActionArea) {
            railActionArea.innerHTML = `
              <a href="${EF.escapeHtml(reg.ticket_url)}" class="btn btn-primary" style="width:100%;">View Your QR Pass (${EF.escapeHtml(reg.code)})</a>
            `;
          }
        } catch (err) {
          showError(err.message || "Could not complete registration.");
        } finally {
          submitBtn.disabled = false;
          submitBtn.textContent = origText;
        }
      });
    }

    // Real-time capacity update while user is viewing event details
    document.addEventListener("eventflow:event_update", (e) => {
      const ev = e.detail?.event;
      if (!ev || String(ev.id) !== String(eventId)) return;
      isWaitlistMode = Boolean(ev.is_full);

      const openRegBtn = document.getElementById("open-reg-wizard-btn");
      if (openRegBtn) {
        if (ev.status === "cancelled") {
          openRegBtn.disabled = true;
          openRegBtn.textContent = "Event Cancelled";
        } else if (ev.is_full) {
          openRegBtn.textContent = "Event Full · Join Waitlist";
        } else {
          openRegBtn.textContent = "Register Now";
        }
      }
    });

    renderStep();
  };

  document.addEventListener("DOMContentLoaded", EF.initRegistrationWizard);
})();
