(function () {
  const { api, toast } = window.Zafra;

  document.addEventListener("DOMContentLoaded", () => {
    document.addEventListener("click", async (ev) => {
      const availBtn = ev.target.closest("[data-toggle-avail]");
      if (availBtn) {
        const id = availBtn.getAttribute("data-toggle-avail");
        const nextAvail = availBtn.getAttribute("data-next-avail") === "true";
        try {
          await api("/api/owner/dishes/" + id, { method: "PATCH", body: { is_available: nextAvail } });
          availBtn.setAttribute("data-next-avail", String(!nextAvail));
          availBtn.textContent = nextAvail ? "Available" : "Unavailable";
          availBtn.className = "status-pill " + (nextAvail ? "status-delivered" : "status-cancelled");
          toast("Availability updated");
        } catch (err) {
          toast(err.message, true);
        }
        return;
      }

      const delBtn = ev.target.closest("[data-delete-dish]");
      if (delBtn) {
        if (!window.confirm("Delete this dish permanently from your menu?")) return;
        const id = delBtn.getAttribute("data-delete-dish");
        try {
          await api("/api/owner/dishes/" + id, { method: "DELETE" });
          const row = document.querySelector('[data-owner-dish-row="' + id + '"]');
          if (row) row.remove();
          toast("Dish deleted");
        } catch (err) {
          toast(err.message, true);
        }
        return;
      }

      const stBtn = ev.target.closest("[data-owner-status-order]");
      if (stBtn) {
        const oid = stBtn.getAttribute("data-owner-status-order");
        const nxt = stBtn.getAttribute("data-owner-next-status");
        const noteEl = document.getElementById("status-note");
        try {
          await api("/api/owner/orders/" + oid + "/status", {
            method: "PATCH",
            body: { status: nxt, note: noteEl ? noteEl.value.trim() : "" },
          });
          window.location.reload();
        } catch (err) {
          toast(err.message, true);
        }
      }
    });

    const mapEl = document.getElementById("owner-order-map");
    const geoEl = document.getElementById("owner-geo-data");
    if (mapEl && geoEl && window.ZafraMap) {
      const geo = JSON.parse(geoEl.textContent);
      const mapHandle = window.ZafraMap.create(mapEl, geo);
      const gpsBtn = document.getElementById("share-gps-btn");
      const orderIdAttr = gpsBtn ? gpsBtn.getAttribute("data-order-id") : null;
      if (orderIdAttr && mapHandle) window.ZafraMap.loadRoute(Number(orderIdAttr), mapHandle);
      const statusMsg = document.getElementById("gps-status-msg");
      let watchId = null;
      if (gpsBtn) {
        gpsBtn.addEventListener("click", () => {
          const orderId = gpsBtn.getAttribute("data-order-id");
          if (watchId !== null) {
            navigator.geolocation.clearWatch(watchId);
            watchId = null;
            gpsBtn.textContent = "Share Live GPS";
            if (statusMsg) statusMsg.textContent = "Stopped sharing live GPS.";
            return;
          }
          if (!navigator.geolocation) {
            toast("Browser geolocation is not available.", true);
            return;
          }
          gpsBtn.textContent = "Stop Live GPS";
          watchId = navigator.geolocation.watchPosition(
            async (pos) => {
              const lat = pos.coords.latitude;
              const lng = pos.coords.longitude;
              try {
                const res = await api("/api/orders/" + orderId + "/rider/location", {
                  method: "POST",
                  body: { lat, lng },
                });
                const g = res.data.geo;
                if (mapHandle && g.rider) mapHandle.moveRider(g.rider.lat, g.rider.lng, g.rider.heading);
                if (statusMsg) statusMsg.textContent = "Live GPS broadcast: " + lat.toFixed(5) + ", " + lng.toFixed(5);
              } catch (err) {
                toast(err.message, true);
              }
            },
            () => {
              toast("Location permission denied.", true);
              gpsBtn.textContent = "Share Live GPS";
              watchId = null;
            },
            { enableHighAccuracy: true, maximumAge: 3000 }
          );
        });
      }

      const simBtn = document.getElementById("owner-sim-btn");
      if (simBtn) {
        simBtn.addEventListener("click", async () => {
          const orderId = simBtn.getAttribute("data-order-id");
          simBtn.disabled = true;
          try {
            const res = await api("/api/orders/" + orderId + "/rider/simulate", { method: "POST" });
            toast(res.message);
            if (statusMsg) statusMsg.textContent = "Simulating route live via WebSocket...";
          } catch (err) {
            toast(err.message, true);
            simBtn.disabled = false;
          }
        });
      }
    }
  });
})();
