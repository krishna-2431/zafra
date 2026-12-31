(function () {
  const { api, escapeHtml, toast, hasGsap } = window.Zafra;

  function els() {
    return {
      modal: document.getElementById("location-modal"),
      backdrop: document.getElementById("location-modal-backdrop"),
      closeBtn: document.getElementById("location-modal-close"),
      input: document.getElementById("loc-search-input"),
      list: document.getElementById("loc-suggestions"),
      gpsBtn: document.getElementById("loc-use-gps-btn"),
      status: document.getElementById("loc-status-msg"),
      savedWrap: document.getElementById("loc-saved-section"),
      savedList: document.getElementById("loc-saved-list"),
    };
  }

  function updateLabels(label) {
    document.querySelectorAll("[data-current-location-label]").forEach((el) => {
      el.textContent = label;
    });
  }

  function openModal() {
    const e = els();
    if (!e.modal || !e.backdrop) return;
    e.modal.hidden = false;
    e.backdrop.hidden = false;
    document.body.classList.add("modal-open");
    if (hasGsap()) {
      window.gsap.killTweensOf([e.modal, e.backdrop]);
      window.gsap.fromTo(e.backdrop, { opacity: 0 }, { opacity: 1, duration: 0.18, ease: "power2.out" });
      window.gsap.fromTo(
        e.modal,
        { opacity: 0, scale: 0.94, xPercent: -50, yPercent: -50, y: 12 },
        { opacity: 1, scale: 1, xPercent: -50, yPercent: -50, y: 0, duration: 0.24, ease: "power3.out" }
      );
    }
    loadSavedAddresses();
    window.setTimeout(() => { if (e.input) e.input.focus(); }, 60);
  }

  function closeModal() {
    const e = els();
    if (!e.modal || e.modal.hidden) return;
    if (hasGsap()) {
      window.gsap.killTweensOf([e.modal, e.backdrop]);
      window.gsap.to(e.backdrop, { opacity: 0, duration: 0.15, ease: "power2.in" });
      window.gsap.to(e.modal, {
        opacity: 0,
        scale: 0.96,
        xPercent: -50,
        yPercent: -50,
        y: 8,
        duration: 0.15,
        ease: "power2.in",
        onComplete: () => {
          e.modal.hidden = true;
          e.backdrop.hidden = true;
          e.modal.style.transform = "";
          e.modal.style.opacity = "";
          e.backdrop.style.opacity = "";
          document.body.classList.remove("modal-open");
        },
      });
    } else {
      e.modal.hidden = true;
      e.backdrop.hidden = true;
      document.body.classList.remove("modal-open");
    }
  }

  async function saveLocation(payload) {
    try {
      const res = await api("/api/location/select", { method: "POST", body: payload });
      const loc = res.data.location;
      updateLabels(loc.label);
      toast("Delivering to " + loc.label);
      closeModal();
      const path = window.location.pathname;
      if (path === "/home" || path === "/restaurants" || path === "/search" || path === "/addresses") {
        // Clear any explicit ?city= query param on /restaurants so the newly selected city takes effect.
        if (path === "/restaurants" && window.location.search.includes("city=")) {
          const url = new URL(window.location.href);
          url.searchParams.delete("city");
          url.searchParams.delete("page");
          window.location.href = url.toString();
        } else {
          window.location.reload();
        }
      }
    } catch (err) {
      toast(err.message, true);
    }
  }

  async function loadSavedAddresses() {
    const e = els();
    if (!e.savedWrap || !e.savedList) return;
    if (document.body.getAttribute("data-authenticated") !== "true") {
      e.savedWrap.hidden = true;
      return;
    }
    try {
      const res = await api("/api/addresses");
      const rows = (res.data && res.data.addresses) || [];
      if (!rows.length) {
        e.savedWrap.hidden = true;
        return;
      }
      e.savedList.innerHTML = rows
        .map(
          (a) =>
            '<button type="button" class="loc-sug-item" data-saved-addr=\'' +
            escapeHtml(
              JSON.stringify({
                label: a.label + " · " + (a.city || ""),
                area: a.line2 || a.line1,
                city: a.city || "Bengaluru",
                formatted_address: a.formatted,
                lat: a.latitude,
                lng: a.longitude,
              })
            ) +
            "'><strong>" +
            escapeHtml(a.label) +
            "</strong><span>" +
            escapeHtml(a.formatted) +
            "</span></button>"
        )
        .join("");
      e.savedWrap.hidden = false;
    } catch (_err) {
      e.savedWrap.hidden = true;
    }
  }

  document.addEventListener("DOMContentLoaded", () => {
    const e = els();
    if (!e.modal) return;

    document.addEventListener("click", (ev) => {
      if (ev.target.closest("[data-open-location-modal]")) {
        openModal();
        return;
      }
      const quickBtn = ev.target.closest("[data-quick-loc]");
      if (quickBtn) {
        try { saveLocation(JSON.parse(quickBtn.getAttribute("data-quick-loc"))); } catch (_e) {}
        return;
      }
      const savedBtn = ev.target.closest("[data-saved-addr]");
      if (savedBtn) {
        try { saveLocation(JSON.parse(savedBtn.getAttribute("data-saved-addr"))); } catch (_e) {}
      }
    });

    if (e.closeBtn) e.closeBtn.addEventListener("click", closeModal);
    if (e.backdrop) e.backdrop.addEventListener("click", closeModal);
    document.addEventListener("keydown", (ev) => {
      if (ev.key === "Escape" && !e.modal.hidden) closeModal();
    });

    let timer = null;
    if (e.input && e.list) {
      e.input.addEventListener("input", () => {
        const q = e.input.value.trim();
        window.clearTimeout(timer);
        if (q.length < 2) {
          e.list.hidden = true;
          e.list.innerHTML = "";
          return;
        }
        timer = window.setTimeout(async () => {
          try {
            const res = await api("/api/location/autocomplete?q=" + encodeURIComponent(q));
            const items = (res.data && res.data.predictions) || [];
            if (!items.length) {
              e.list.innerHTML = '<div class="loc-sug-empty">No matching locations found.</div>';
              e.list.hidden = false;
              return;
            }
            e.list.innerHTML = "";
            items.forEach((p) => {
              const btn = document.createElement("button");
              btn.type = "button";
              btn.className = "loc-sug-item";
              const strong = document.createElement("strong");
              strong.textContent = p.main_text || p.description;
              const span = document.createElement("span");
              span.textContent = p.secondary_text || p.description;
              btn.appendChild(strong);
              btn.appendChild(span);
              btn.addEventListener("click", async () => {
                if (p.place_id) {
                  try {
                    const det = await api("/api/location/details?place_id=" + encodeURIComponent(p.place_id));
                    const pl = det.data.place;
                    saveLocation({
                      label: (pl.area || pl.city || p.main_text).slice(0, 28),
                      area: pl.area,
                      city: pl.city,
                      formatted_address: pl.formatted_address,
                      lat: pl.lat != null ? pl.lat : p.lat,
                      lng: pl.lng != null ? pl.lng : p.lng,
                    });
                    return;
                  } catch (_e) {}
                }
                if (p.lat != null && p.lng != null) {
                  const descLower = (p.description || "").toLowerCase();
                  let guessedCity = "";
                  if (descLower.includes("vijayawada")) guessedCity = "Vijayawada";
                  else if (descLower.includes("bengaluru") || descLower.includes("bangalore")) guessedCity = "Bengaluru";
                  saveLocation({
                    label: (p.main_text || guessedCity || q).slice(0, 28),
                    area: p.main_text || "",
                    city: guessedCity,
                    formatted_address: p.description || p.main_text,
                    lat: p.lat,
                    lng: p.lng,
                  });
                }
              });
              e.list.appendChild(btn);
            });
            e.list.hidden = false;
          } catch (_err) {
            e.list.hidden = true;
          }
        }, 260);
      });
    }

    if (e.gpsBtn) {
      e.gpsBtn.addEventListener("click", () => {
        if (!navigator.geolocation) {
          toast("Geolocation is not supported in this browser.", true);
          return;
        }
        e.gpsBtn.disabled = true;
        if (e.status) { e.status.textContent = "Detecting your GPS location..."; e.status.hidden = false; }
        navigator.geolocation.getCurrentPosition(
          async (pos) => {
            try {
              const lat = pos.coords.latitude;
              const lng = pos.coords.longitude;
              const res = await api("/api/location/reverse?lat=" + lat + "&lng=" + lng);
              const pl = res.data.place;
              await saveLocation({
                label: (pl.area || pl.city || "Current GPS").slice(0, 28),
                area: pl.area,
                city: pl.city || "Bengaluru",
                formatted_address: pl.formatted_address,
                lat,
                lng,
              });
            } catch (err) {
              toast(err.message, true);
            } finally {
              e.gpsBtn.disabled = false;
              if (e.status) e.status.hidden = true;
            }
          },
          () => {
            if (e.status) {
              e.status.textContent = "Location permission denied. Search your area above instead.";
              e.status.hidden = false;
            }
            e.gpsBtn.disabled = false;
          },
          { enableHighAccuracy: true, timeout: 9000 }
        );
      });
    }
  });
})();
