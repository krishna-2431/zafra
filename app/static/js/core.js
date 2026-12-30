window.Zafra = (function () {
  function reducedMotion() {
    return Boolean(window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches);
  }

  function hasGsap() {
    return !reducedMotion() && typeof window.gsap !== "undefined";
  }

  function csrfToken() {
    const meta = document.querySelector('meta[name="csrf-token"]');
    return meta ? meta.getAttribute("content") || "" : "";
  }

  function escapeHtml(val) {
    return String(val == null ? "" : val)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function formatInr(paise) {
    const amt = Math.round(Number(paise || 0));
    const rupees = Math.floor(Math.abs(amt) / 100);
    const rem = Math.abs(amt) % 100;
    const formatted = rupees.toLocaleString("en-IN");
    const sign = amt < 0 ? "-" : "";
    return rem ? sign + "₹" + formatted + "." + String(rem).padStart(2, "0") : sign + "₹" + formatted;
  }

  function toast(message, isError = false) {
    const region = document.getElementById("toast-region");
    if (!region || !message) return;
    const el = document.createElement("div");
    el.className = isError ? "toast is-error" : "toast";
    el.setAttribute("role", isError ? "alert" : "status");
    el.textContent = message;
    region.appendChild(el);

    if (hasGsap()) {
      window.gsap.fromTo(
        el,
        { y: 16, opacity: 0, scale: 0.96 },
        { y: 0, opacity: 1, scale: 1, duration: 0.24, ease: "power3.out" }
      );
      window.setTimeout(() => {
        window.gsap.to(el, {
          y: 10,
          opacity: 0,
          scale: 0.96,
          duration: 0.2,
          ease: "power2.in",
          onComplete: () => el.remove(),
        });
      }, 3100);
    } else {
      window.setTimeout(() => el.remove(), 3400);
    }
  }

  async function api(url, options = {}) {
    const method = (options.method || "GET").toUpperCase();
    const headers = Object.assign({ Accept: "application/json" }, options.headers || {});
    if (method !== "GET" && method !== "HEAD") {
      headers["X-CSRFToken"] = csrfToken();
    }
    const fetchOpts = { method, headers, credentials: "same-origin" };
    if (options.body !== undefined) {
      headers["Content-Type"] = "application/json";
      fetchOpts.body = JSON.stringify(options.body);
    }
    const resp = await fetch(url, fetchOpts);
    let json = {};
    try { json = await resp.json(); } catch (_e) { json = {}; }
    if (!resp.ok || json.success === false) {
      const err = new Error(json.message || "Something went wrong.");
      err.status = resp.status;
      err.code = json.code || "";
      err.errors = json.errors || {};
      err.data = json.data || {};
      throw err;
    }
    return json;
  }

  function pulseCartBadge() {
    if (!hasGsap()) return;
    const cnt = document.getElementById("nav-cart-count");
    const bar = document.getElementById("floating-cart-bar");
    if (cnt) {
      window.gsap.fromTo(
        cnt,
        { scale: 1 },
        { scale: 1.38, duration: 0.16, yoyo: true, repeat: 1, ease: "power2.out", clearProps: "transform" }
      );
    }
    if (bar && !bar.hidden) {
      window.gsap.fromTo(
        bar,
        { y: 12 },
        { y: 0, duration: 0.28, ease: "back.out(1.7)", clearProps: "transform" }
      );
    }
  }

  function flyToCart(imgEl) {
    if (!hasGsap() || !imgEl) return;
    const bar = document.getElementById("floating-cart-bar");
    const desktopCart = document.getElementById("nav-cart-count");
    const target =
      bar && !bar.hidden && bar.offsetParent !== null
        ? bar
        : desktopCart && desktopCart.offsetParent !== null
          ? desktopCart
          : null;
    if (!target) return;

    const srcRect = imgEl.getBoundingClientRect();
    const dstRect = target.getBoundingClientRect();
    if (!srcRect.width || !dstRect.width) return;

    const ghost = document.createElement("img");
    ghost.src = imgEl.currentSrc || imgEl.src;
    ghost.alt = "";
    ghost.className = "fly-cart-ghost";
    ghost.style.left = srcRect.left + srcRect.width / 2 - 28 + "px";
    ghost.style.top = srcRect.top + srcRect.height / 2 - 28 + "px";
    document.body.appendChild(ghost);

    const dx = dstRect.left + dstRect.width / 2 - (srcRect.left + srcRect.width / 2);
    const dy = dstRect.top + dstRect.height / 2 - (srcRect.top + srcRect.height / 2);

    window.gsap.to(ghost, {
      x: dx,
      y: dy,
      scale: 0.28,
      opacity: 0.35,
      duration: 0.56,
      ease: "power3.inOut",
      onComplete: () => {
        ghost.remove();
        pulseCartBadge();
      },
    });
  }

  function updateNavCart(cart) {
    if (!cart) return;
    const cnt = document.getElementById("nav-cart-count");
    const tot = document.getElementById("nav-cart-total");
    const bar = document.getElementById("floating-cart-bar");
    const sum = document.getElementById("floating-cart-summary");
    const prevCount = cnt ? Number(cnt.textContent || 0) : 0;
    const nextCount = Number(cart.item_count || 0);
    if (cnt) cnt.textContent = String(nextCount);
    if (tot) tot.textContent = nextCount > 0 ? cart.total_display : "Cart";
    if (bar && sum) {
      if (nextCount > 0) {
        const wasHidden = bar.hidden;
        bar.hidden = false;
        sum.textContent = nextCount + (nextCount === 1 ? " item · " : " items · ") + cart.total_display;
        if (wasHidden && hasGsap()) {
          window.gsap.fromTo(
            bar,
            { y: 28, opacity: 0 },
            { y: 0, opacity: 1, duration: 0.3, ease: "back.out(1.6)", clearProps: "transform,opacity" }
          );
        }
      } else {
        bar.hidden = true;
      }
    }
    if (nextCount !== prevCount && nextCount > 0) {
      pulseCartBadge();
    }
  }

  function showConfirm(message, onConfirm) {
    const modal = document.getElementById("confirm-modal");
    const backdrop = document.getElementById("confirm-modal-backdrop");
    const msgEl = document.getElementById("confirm-modal-message");
    const okBtn = document.getElementById("confirm-modal-ok");
    const cancelBtn = document.getElementById("confirm-modal-cancel");
    const closeBtn = document.getElementById("confirm-modal-close");
    if (!modal || !backdrop) {
      if (window.confirm(message)) onConfirm();
      return;
    }
    msgEl.textContent = message;
    modal.hidden = false;
    backdrop.hidden = false;
    document.body.classList.add("modal-open");

    if (hasGsap()) {
      window.gsap.killTweensOf([modal, backdrop]);
      window.gsap.fromTo(backdrop, { opacity: 0 }, { opacity: 1, duration: 0.18, ease: "power2.out" });
      window.gsap.fromTo(
        modal,
        { opacity: 0, scale: 0.94, xPercent: -50, yPercent: -50, y: 10 },
        { opacity: 1, scale: 1, xPercent: -50, yPercent: -50, y: 0, duration: 0.24, ease: "power3.out" }
      );
    }

    function cleanup() {
      okBtn.onclick = null;
      cancelBtn.onclick = null;
      closeBtn.onclick = null;
      backdrop.onclick = null;
      if (hasGsap()) {
        window.gsap.killTweensOf([modal, backdrop]);
        window.gsap.to(backdrop, { opacity: 0, duration: 0.15, ease: "power2.in" });
        window.gsap.to(modal, {
          opacity: 0,
          scale: 0.96,
          xPercent: -50,
          yPercent: -50,
          y: 8,
          duration: 0.15,
          ease: "power2.in",
          onComplete: () => {
            modal.hidden = true;
            backdrop.hidden = true;
            modal.style.transform = "";
            modal.style.opacity = "";
            backdrop.style.opacity = "";
            document.body.classList.remove("modal-open");
          },
        });
      } else {
        modal.hidden = true;
        backdrop.hidden = true;
        document.body.classList.remove("modal-open");
      }
    }
    cancelBtn.onclick = cleanup;
    closeBtn.onclick = cleanup;
    backdrop.onclick = cleanup;
    okBtn.onclick = () => {
      cleanup();
      onConfirm();
    };
  }

  function initScrollFX() {
    const header = document.getElementById("site-header");
    const progress = document.getElementById("scroll-progress");
    if (!header && !progress) return;

    let ticking = false;
    function update() {
      ticking = false;
      const y = window.scrollY || document.documentElement.scrollTop || 0;
      if (header) header.classList.toggle("is-scrolled", y > 10);
      if (progress) {
        const docH = document.documentElement.scrollHeight - window.innerHeight;
        const ratio = docH > 0 ? Math.min(1, Math.max(0, y / docH)) : 0;
        progress.style.transform = "scaleX(" + ratio.toFixed(4) + ")";
      }
    }

    window.addEventListener(
      "scroll",
      () => {
        if (!ticking) {
          ticking = true;
          window.requestAnimationFrame(update);
        }
      },
      { passive: true }
    );
    update();
  }

  function initMotionChoreography() {
    if (!hasGsap()) return;

    const mainEl = document.querySelector("main");
    if (mainEl) {
      window.gsap.fromTo(
        mainEl,
        { y: 10 },
        { y: 0, duration: 0.34, ease: "power3.out", clearProps: "transform" }
      );
    }

    const heroItems = document.querySelectorAll(".home-hero-bar .eyebrow, .home-hero-bar .page-title, .home-hero-bar .muted, .home-hero-bar .btn");
    if (heroItems.length) {
      window.gsap.fromTo(
        heroItems,
        { y: 14 },
        { y: 0, duration: 0.42, stagger: 0.045, ease: "power3.out", clearProps: "transform" }
      );
    }

    const chips = document.querySelectorAll(".cuisine-chip");
    if (chips.length) {
      window.gsap.fromTo(
        chips,
        { y: 12, scale: 0.94 },
        { y: 0, scale: 1, duration: 0.38, stagger: 0.035, ease: "back.out(1.4)", clearProps: "transform" }
      );
    }

    const revealEls = Array.from(document.querySelectorAll(".gs-reveal, .coupon-card, .pick-card, .rest-card, .kpi-card"));
    const aboveFold = [];
    const belowFold = [];
    const vh = window.innerHeight || 900;

    revealEls.forEach((el) => {
      const rect = el.getBoundingClientRect();
      if (rect.top < vh * 0.95) aboveFold.push(el);
      else belowFold.push(el);
    });

    if (aboveFold.length) {
      window.gsap.fromTo(
        aboveFold,
        { y: 16, scale: 0.985 },
        { y: 0, scale: 1, duration: 0.38, stagger: 0.03, ease: "power2.out", clearProps: "transform" }
      );
    }

    if (belowFold.length && "IntersectionObserver" in window) {
      const io = new IntersectionObserver(
        (entries) => {
          const visible = entries.filter((e) => e.isIntersecting).map((e) => e.target);
          if (!visible.length) return;
          visible.forEach((el) => io.unobserve(el));
          window.gsap.fromTo(
            visible,
            { y: 20, scale: 0.98 },
            { y: 0, scale: 1, duration: 0.4, stagger: 0.04, ease: "power3.out", clearProps: "transform" }
          );
        },
        { rootMargin: "0px 0px -30px 0px", threshold: 0.06 }
      );
      belowFold.forEach((el) => io.observe(el));
      window.addEventListener("beforeunload", () => io.disconnect(), { once: true });
    }
  }

  function initGlobalActions() {
    const menuToggle = document.getElementById("mobile-menu-toggle");
    const menuDrawer = document.getElementById("mobile-nav-drawer");
    if (menuToggle && menuDrawer) {
      menuToggle.addEventListener("click", () => {
        const isOpen = !menuDrawer.hidden;
        if (isOpen) {
          if (hasGsap()) {
            window.gsap.to(menuDrawer, {
              y: -8,
              opacity: 0,
              duration: 0.16,
              ease: "power2.in",
              onComplete: () => {
                menuDrawer.hidden = true;
                menuDrawer.style.transform = "";
                menuDrawer.style.opacity = "";
              },
            });
          } else {
            menuDrawer.hidden = true;
          }
          menuToggle.setAttribute("aria-expanded", "false");
        } else {
          menuDrawer.hidden = false;
          menuToggle.setAttribute("aria-expanded", "true");
          if (hasGsap()) {
            window.gsap.fromTo(
              menuDrawer,
              { y: -10, opacity: 0 },
              { y: 0, opacity: 1, duration: 0.24, ease: "power3.out", clearProps: "transform,opacity" }
            );
          }
        }
      });
    }

    document.addEventListener("click", async (event) => {
      const favBtn = event.target.closest("[data-fav-toggle]");
      if (favBtn) {
        const restId = favBtn.getAttribute("data-fav-toggle");
        const active = favBtn.classList.contains("is-active") || (favBtn.textContent || "").includes("Saved");
        if (hasGsap()) {
          window.gsap.fromTo(
            favBtn,
            { scale: 1 },
            { scale: 1.32, duration: 0.14, yoyo: true, repeat: 1, ease: "power2.out", clearProps: "transform" }
          );
        }
        try {
          await api("/api/favourites/" + restId, { method: active ? "DELETE" : "POST" });
          favBtn.classList.toggle("is-active", !active);
          const span = favBtn.querySelector("span");
          if (span) span.textContent = !active ? "Saved" : "Save";
          toast(!active ? "Saved to favourites" : "Removed from favourites");
        } catch (err) {
          toast(err.message, true);
        }
        return;
      }

      const copyBtn = event.target.closest("[data-copy-code]");
      if (copyBtn) {
        const code = copyBtn.getAttribute("data-copy-code");
        if (navigator.clipboard) {
          navigator.clipboard.writeText(code).catch(() => {});
        }
        copyBtn.textContent = "Copied";
        if (hasGsap()) {
          window.gsap.fromTo(
            copyBtn,
            { scale: 1 },
            { scale: 1.1, duration: 0.12, yoyo: true, repeat: 1, ease: "power2.out", clearProps: "transform" }
          );
        }
        toast("Copied coupon " + code);
        window.setTimeout(() => (copyBtn.textContent = "Copy"), 1500);
      }
    });

    initScrollFX();
    initMotionChoreography();
  }

  document.addEventListener("DOMContentLoaded", initGlobalActions);

  return { api, escapeHtml, formatInr, toast, updateNavCart, showConfirm, flyToCart, pulseCartBadge, hasGsap };
})();
