(function () {
  const { api, toast } = window.Zafra;

  const STAGE_KEYS = [
    "placed",
    "confirmed",
    "preparing",
    "ready_for_pickup",
    "out_for_delivery",
    "delivered",
  ];

  const STATUS_LABELS = {
    placed: "Placed",
    confirmed: "Confirmed",
    preparing: "Preparing",
    ready_for_pickup: "Ready for Pickup",
    out_for_delivery: "Out for Delivery",
    delivered: "Delivered",
    cancelled: "Cancelled",
  };

  function initMapTracking(root) {
    const mapEl = document.getElementById("tracking-map");
    const geoEl = document.getElementById("tracking-geo-data");
    if (!mapEl || !geoEl || !window.ZafraMap) return;

    let geo;
    try { geo = JSON.parse(geoEl.textContent); } catch (_e) { return; }

    const orderId = Number(root.getAttribute("data-order-id"));
    const mapHandle = window.ZafraMap.create(mapEl, geo);
    if (!mapHandle) return;

    const engineEl = document.getElementById("map-engine-label");
    if (engineEl) {
      engineEl.textContent =
        mapHandle.renderer === "ola"
          ? "Ola Maps (vector roads)"
          : "Leaflet fallback — add OLA_MAPS_API_KEY in .env for Ola Maps";
    }
    window.ZafraMap.loadRoute(orderId, mapHandle);

    const wsPill = document.getElementById("ws-status-pill");
    const wsText = document.getElementById("ws-status-text");
    const statusPill = document.getElementById("track-status-pill");
    const distEl = document.getElementById("track-distance");
    const etaEl = document.getElementById("track-eta");
    const pingEl = document.getElementById("track-ping");
    const fillEl = document.getElementById("tracking-progress-fill");
    const reduced = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;

    function updateProgress(status) {
      const idx = STAGE_KEYS.indexOf(status);
      const pct = idx >= 0 ? Math.min(100, Math.round(((idx + 1) / STAGE_KEYS.length) * 100)) : 0;
      if (fillEl) {
        if (!reduced && window.gsap) window.gsap.to(fillEl, { width: pct + "%", duration: 0.5, ease: "power2.out" });
        else fillEl.style.width = pct + "%";
      }
      if (statusPill) {
        statusPill.textContent = STATUS_LABELS[status] || status;
        statusPill.className = "status-pill status-" + status;
      }
      document.querySelectorAll("[data-stage-key]").forEach((stepEl, i) => {
        stepEl.classList.toggle("is-done", idx >= 0 && i < idx);
        stepEl.classList.toggle("is-current", idx >= 0 && i === idx);
      });
    }

    function applyRiderLocation(rider, distanceKm, etaMins) {
      if (!rider) return;
      mapHandle.moveRider(rider.lat, rider.lng, rider.heading);
      if (distEl && distanceKm != null) distEl.textContent = Number(distanceKm).toFixed(2) + " km";
      if (etaEl && etaMins != null) etaEl.textContent = "~" + etaMins + " min";
      if (pingEl) pingEl.textContent = new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" });
    }

    function renderHistory(list) {
      const ul = document.getElementById("status-history-list");
      if (!ul || !Array.isArray(list)) return;
      ul.innerHTML = "";
      list.forEach((h) => {
        const li = document.createElement("li");
        li.style.cssText = "font-size:0.82rem;display:flex;justify-content:space-between;gap:0.75rem;";
        const span = document.createElement("span");
        const strong = document.createElement("strong");
        strong.textContent = STATUS_LABELS[h.to_status] || h.to_status;
        span.appendChild(strong);
        span.appendChild(document.createTextNode(" — " + (h.note || "")));
        li.appendChild(span);
        ul.appendChild(li);
      });
    }

    let pollTimer = null;
    function startFallbackPolling() {
      if (pollTimer) return;
      pollTimer = window.setInterval(async () => {
        try {
          const res = await api("/api/orders/" + orderId);
          updateProgress(res.data.order.status);
          if (res.data.order.geo && res.data.order.geo.rider) {
            applyRiderLocation(
              res.data.order.geo.rider,
              res.data.order.geo.distance_km,
              Math.max(1, Math.round((res.data.order.geo.distance_km || 0) * 4.2))
            );
          }
        } catch (_e) {}
      }, 6000);
    }

    if (typeof window.io !== "undefined") {
      const socket = window.io();
      socket.on("connect", () => {
        if (wsPill) wsPill.classList.add("is-live");
        if (wsText) wsText.textContent = "Live WebSocket";
        if (pollTimer) { window.clearInterval(pollTimer); pollTimer = null; }
        socket.emit("join_order", { order_id: orderId });
      });
      socket.on("disconnect", () => {
        if (wsPill) wsPill.classList.remove("is-live");
        if (wsText) wsText.textContent = "Polling fallback";
        startFallbackPolling();
      });
      socket.on("connect_error", () => {
        if (wsPill) wsPill.classList.remove("is-live");
        if (wsText) wsText.textContent = "Polling fallback";
        startFallbackPolling();
      });
      socket.on("order_update", (data) => {
        if (data.order_id !== orderId) return;
        updateProgress(data.status);
        if (data.status_history) renderHistory(data.status_history);
        if (data.geo && data.geo.rider) {
          applyRiderLocation(
            data.geo.rider,
            data.geo.distance_km,
            Math.max(1, Math.round((data.geo.distance_km || 0) * 4.2))
          );
        }
      });
      socket.on("rider_location_update", (data) => {
        if (data.order_id !== orderId) return;
        applyRiderLocation(data.rider, data.distance_km, data.eta_mins);
      });
      window.addEventListener("beforeunload", () => {
        socket.emit("leave_order", { order_id: orderId });
        socket.disconnect();
      });
    } else {
      if (wsText) wsText.textContent = "Polling mode";
      startFallbackPolling();
    }

    const simBtn = document.getElementById("simulate-rider-btn");
    if (simBtn) {
      simBtn.addEventListener("click", async () => {
        simBtn.disabled = true;
        simBtn.textContent = "Dispatching...";
        try {
          const res = await api("/api/orders/" + orderId + "/rider/simulate", { method: "POST" });
          toast(res.message);
          simBtn.textContent = "Simulation running";
        } catch (err) {
          toast(err.message, true);
          simBtn.disabled = false;
          simBtn.textContent = "Simulate Rider Dispatch";
        }
      });
    }
  }

  document.addEventListener("DOMContentLoaded", () => {
    const reduced = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    const seal = document.getElementById("success-seal");
    if (seal && !reduced && window.gsap) {
      window.gsap.fromTo(seal, { scale: 0.4, opacity: 0 }, { scale: 1, opacity: 1, duration: 0.45, ease: "back.out(1.7)" });
    }

    const root = document.getElementById("tracking-root");
    if (root) {
      const idx = Number(root.getAttribute("data-stage-index"));
      const total = Number(root.getAttribute("data-total-stages")) || 6;
      const fill = document.getElementById("tracking-progress-fill");
      const pct = idx >= 0 ? Math.min(100, Math.round(((idx + 1) / total) * 100)) : 0;
      if (fill) {
        if (!reduced && window.gsap) window.gsap.to(fill, { width: pct + "%", duration: 0.6, ease: "power2.out" });
        else fill.style.width = pct + "%";
      }
      initMapTracking(root);
    }

    const cancelBtn = document.getElementById("cancel-order-btn");
    if (cancelBtn) {
      cancelBtn.addEventListener("click", async () => {
        if (!window.confirm("Cancel this order?")) return;
        const oid = cancelBtn.getAttribute("data-order-id");
        try {
          await api("/api/orders/" + oid + "/cancel", { method: "POST", body: { reason: "Cancelled by customer" } });
          window.location.reload();
        } catch (err) {
          toast(err.message, true);
        }
      });
    }

    const ratingForm = document.getElementById("rating-form");
    if (ratingForm) {
      ratingForm.addEventListener("submit", async (ev) => {
        ev.preventDefault();
        const oid = ratingForm.getAttribute("data-order-id");
        const score = Number(document.getElementById("score").value);
        const comment = document.getElementById("comment").value.trim();
        try {
          await api("/api/orders/" + oid + "/rating", { method: "POST", body: { score, comment } });
          window.location.reload();
        } catch (err) {
          toast(err.message, true);
        }
      });
    }
  });
})();
