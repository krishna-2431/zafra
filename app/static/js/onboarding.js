(function () {
  document.addEventListener("DOMContentLoaded", () => {
    const reduced = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    const useGsap = !reduced && typeof window.gsap !== "undefined";

    if (useGsap) {
      const introCopy = document.querySelectorAll("#intro-copy .eyebrow, #intro-copy .intro-title, #intro-copy .intro-lead, #intro-copy .intro-cta-row, #intro-copy .intro-auth-inline, #intro-copy .intro-feat-item");
      if (introCopy.length) {
        window.gsap.fromTo(
          introCopy,
          { y: 18 },
          { y: 0, duration: 0.48, stagger: 0.055, ease: "power3.out", clearProps: "transform" }
        );
      }
      const mosaicPhotos = document.querySelectorAll("#intro-mosaic .intro-photo");
      if (mosaicPhotos.length) {
        window.gsap.fromTo(
          mosaicPhotos,
          { y: 22, scale: 0.96 },
          { y: 0, scale: 1, duration: 0.54, stagger: 0.08, delay: 0.08, ease: "power3.out", clearProps: "transform" }
        );
      }
      const authCard = document.getElementById("auth-card");
      if (authCard) {
        window.gsap.fromTo(
          authCard,
          { y: 18, scale: 0.98 },
          { y: 0, scale: 1, duration: 0.4, ease: "power3.out", clearProps: "transform" }
        );
      }
      const authScrim = document.querySelectorAll(".auth-scrim > *");
      if (authScrim.length) {
        window.gsap.fromTo(
          authScrim,
          { y: 14 },
          { y: 0, duration: 0.46, stagger: 0.06, delay: 0.06, ease: "power3.out", clearProps: "transform" }
        );
      }
    }

    const card = document.getElementById("onboarding-card");
    if (card) {
      if (useGsap) {
        window.gsap.fromTo(card, { y: 16, scale: 0.98 }, { y: 0, scale: 1, duration: 0.4, ease: "power3.out", clearProps: "transform" });
      }
      let startX = null;
      card.addEventListener("touchstart", (e) => { startX = e.touches[0].clientX; }, { passive: true });
      card.addEventListener("touchend", (e) => {
        if (startX === null) return;
        const dx = e.changedTouches[0].clientX - startX;
        const nextUrl = card.getAttribute("data-next-url");
        const prevUrl = card.getAttribute("data-prev-url");
        if (dx < -60 && nextUrl) window.location.href = nextUrl;
        else if (dx > 60 && prevUrl) window.location.href = prevUrl;
        startX = null;
      }, { passive: true });
    }

    document.addEventListener("click", (ev) => {
      const btn = ev.target.closest("[data-toggle-password]");
      if (!btn) return;
      const inputId = btn.getAttribute("data-toggle-password");
      const input = document.getElementById(inputId);
      if (!input) return;
      const showing = input.type === "text";
      input.type = showing ? "password" : "text";
      btn.setAttribute("aria-label", showing ? "Show password" : "Hide password");
      const eye = btn.querySelector(".pw-eye");
      const eyeOff = btn.querySelector(".pw-eye-off");
      if (eye) eye.hidden = !showing;
      if (eyeOff) eyeOff.hidden = showing;
    });

    const pwInput = document.getElementById("password");
    const confirmInput = document.getElementById("confirm_password");
    const fill = document.getElementById("pw-strength-fill");
    const label = document.getElementById("pw-strength-label");
    const matchHint = document.getElementById("pw-match-hint");

    function updateStrength() {
      if (!pwInput || !fill || !label) return;
      const v = pwInput.value || "";
      let score = 0;
      if (v.length >= 8) score += 1;
      if (v.length >= 12) score += 1;
      if (/[A-Z]/.test(v) && /[a-z]/.test(v)) score += 1;
      if (/\d/.test(v) && /[^A-Za-z0-9]/.test(v)) score += 1;
      const pct = v.length === 0 ? 0 : Math.min(1, Math.max(0.22, score / 4));
      fill.style.transform = "scaleX(" + pct.toFixed(2) + ")";
      fill.classList.toggle("is-fair", score === 2 || score === 3);
      fill.classList.toggle("is-strong", score >= 4);
      if (!v.length) label.textContent = "Min 8 characters";
      else if (score <= 1) label.textContent = "Weak";
      else if (score <= 3) label.textContent = "Good";
      else label.textContent = "Strong";
    }

    function updateMatch() {
      if (!pwInput || !confirmInput || !matchHint) return;
      if (!confirmInput.value) {
        matchHint.hidden = true;
        return;
      }
      matchHint.hidden = false;
      if (pwInput.value === confirmInput.value) {
        matchHint.textContent = "Passwords match";
        matchHint.style.color = "var(--veg)";
      } else {
        matchHint.textContent = "Passwords do not match";
        matchHint.style.color = "var(--accent)";
      }
    }

    if (pwInput) {
      pwInput.addEventListener("input", () => {
        updateStrength();
        updateMatch();
      });
    }
    if (confirmInput) {
      confirmInput.addEventListener("input", updateMatch);
    }
  });
})();
