(function () {
  const { api, toast } = window.Zafra;

  document.addEventListener("DOMContentLoaded", () => {
    const root = document.getElementById("rider-root");
    const mapEl = document.getElementById("rider-map");
    const geoEl = document.getElementById("rider-geo-data");
    if (!root || !mapEl || !geoEl || !window.ZafraMap) return;

    const orderId = Number(root.getAttribute("data-order-id"));
    let geo;
    try { geo = JSON.parse(geoEl.textContent); } catch (_e) { return; }

    const mapHandle = window.ZafraMap.create(mapEl, geo);
    const engineLabel = document.getElementById("map-engine-label");
    if (engineLabel && mapHandle) {
      engineLabel.textContent =
        mapHandle.renderer === "ola"
          ? "Ola Maps (vector roads)"
          : "Leaflet fallback — add OLA_MAPS_API_KEY in .env for Ola Maps";
    }
    window.ZafraMap.loadRoute(orderId, mapHandle);

    const distEl = document.getElementById("rider-distance");
    const etaEl = document.getElementById("rider-eta");
    const pingEl = document.getElementById("rider-ping");
    const wsPill = document.getElementById("ws-status-pill");
    const wsText = document.getElementById("ws-status-text");
    const statusMsg = document.getElementById("rider-gps-msg");

    function updateMetrics(rider, distanceKm, etaMins) {
      if (rider && mapHandle) mapHandle.moveRider(rider.lat, rider.lng, rider.heading);
      if (distEl && distanceKm != null) distEl.textContent = Number(distanceKm).toFixed(2) + " km";
      if (etaEl && etaMins != null) etaEl.textContent = "~" + etaMins + " min";
      if (pingEl) pingEl.textContent = new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" });
    }

    if (typeof window.io !== "undefined") {
      const socket = window.io();
      socket.on("connect", () => {
        if (wsPill) wsPill.classList.add("is-live");
        if (wsText) wsText.textContent = "Live WebSocket";
        socket.emit("join_order", { order_id: orderId });
      });
      socket.on("disconnect", () => {
        if (wsPill) wsPill.classList.remove("is-live");
        if (wsText) wsText.textContent = "Reconnecting...";
      });
      socket.on("rider_location_update", (data) => {
        if (data.order_id !== orderId) return;
        updateMetrics(data.rider, data.distance_km, data.eta_mins);
      });
      window.addEventListener("beforeunload", () => {
        socket.emit("leave_order", { order_id: orderId });
        socket.disconnect();
      });
    }

    let watchId = null;
    let wakeLock = null;
    let lastSentAt = 0;

    async function requestWakeLock() {
      if ("wakeLock" in navigator) {
        try { wakeLock = await navigator.wakeLock.request("screen"); } catch (_e) {}
      }
    }
    async function releaseWakeLock() {
      if (wakeLock) {
        try { await wakeLock.release(); } catch (_e) {}
        wakeLock = null;
      }
    }

    const gpsBtn = document.getElementById("rider-gps-btn");
    if (gpsBtn) {
      gpsBtn.addEventListener("click", async () => {
        if (watchId !== null) {
          navigator.geolocation.clearWatch(watchId);
          watchId = null;
          await releaseWakeLock();
          gpsBtn.textContent = "Start Live GPS Sharing";
          gpsBtn.className = "btn btn-primary btn-full";
          if (statusMsg) statusMsg.textContent = "Live GPS stopped.";
          return;
        }
        if (!navigator.geolocation) {
          toast("Geolocation is not supported in this browser.", true);
          return;
        }
        await requestWakeLock();
        gpsBtn.textContent = "Stop Live GPS Sharing";
        gpsBtn.className = "btn btn-dark btn-full";
        if (statusMsg) statusMsg.textContent = "Acquiring GPS lock — keep this page open while delivering...";

        watchId = navigator.geolocation.watchPosition(
          async (pos) => {
            const now = Date.now();
            if (now - lastSentAt < 2500) return;
            lastSentAt = now;
            const lat = pos.coords.latitude;
            const lng = pos.coords.longitude;
            try {
              const res = await api("/api/orders/" + orderId + "/rider/location", {
                method: "POST",
                body: { lat, lng },
              });
              const g = res.data.geo;
              updateMetrics(g.rider, g.distance_km, g.distance_km != null ? Math.max(1, Math.round(g.distance_km * 4.2)) : null);
              if (statusMsg) statusMsg.textContent = "Broadcasting live: " + lat.toFixed(5) + ", " + lng.toFixed(5);
            } catch (err) {
              toast(err.message, true);
            }
          },
          () => {
            toast("Location permission denied. Allow GPS in browser settings.", true);
            gpsBtn.textContent = "Start Live GPS Sharing";
            gpsBtn.className = "btn btn-primary btn-full";
            watchId = null;
            releaseWakeLock();
          },
          { enableHighAccuracy: true, maximumAge: 3000, timeout: 10000 }
        );
      });
    }

    const simBtn = document.getElementById("rider-sim-btn");
    if (simBtn) {
      simBtn.addEventListener("click", async () => {
        simBtn.disabled = true;
        simBtn.textContent = "Simulating ride...";
        try {
          const res = await api("/api/orders/" + orderId + "/rider/simulate", { method: "POST" });
          toast(res.message);
          if (statusMsg) statusMsg.textContent = "Streaming simulated scooter route to customer & admin...";
        } catch (err) {
          toast(err.message, true);
          simBtn.disabled = false;
          simBtn.textContent = "Simulate Ride";
        }
      });
    }
  });
})();
