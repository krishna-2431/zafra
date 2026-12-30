(function () {
  document.addEventListener("DOMContentLoaded", () => {
    const mapEl = document.getElementById("address-picker-map");
    const latInput = document.getElementById("addr-lat");
    const lngInput = document.getElementById("addr-lng");
    const labelEl = document.getElementById("addr-pin-label");
    const gpsBtn = document.getElementById("use-gps-btn");
    if (!mapEl || !latInput || !lngInput || typeof window.L === "undefined") return;

    const startLat = 12.9716;
    const startLng = 77.5946;
    const map = L.map(mapEl).setView([startLat, startLng], 12);
    L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
      attribution: "&copy; OpenStreetMap contributors",
      maxZoom: 19,
    }).addTo(map);

    let marker = null;
    function setPin(lat, lng) {
      latInput.value = lat.toFixed(6);
      lngInput.value = lng.toFixed(6);
      if (!marker) marker = L.marker([lat, lng], { draggable: true }).addTo(map);
      else marker.setLatLng([lat, lng]);
      marker.off("dragend");
      marker.on("dragend", () => {
        const p = marker.getLatLng();
        setPin(p.lat, p.lng);
      });
      if (labelEl) labelEl.textContent = "Pinned: " + lat.toFixed(5) + ", " + lng.toFixed(5);
    }

    map.on("click", (ev) => setPin(ev.latlng.lat, ev.latlng.lng));

    if (gpsBtn) {
      gpsBtn.addEventListener("click", () => {
        if (!navigator.geolocation) {
          if (labelEl) labelEl.textContent = "GPS not supported in this browser.";
          return;
        }
        gpsBtn.disabled = true;
        navigator.geolocation.getCurrentPosition(
          (pos) => {
            setPin(pos.coords.latitude, pos.coords.longitude);
            map.setView([pos.coords.latitude, pos.coords.longitude], 15);
            gpsBtn.disabled = false;
          },
          () => {
            if (labelEl) labelEl.textContent = "Permission denied. Tap on the map instead.";
            gpsBtn.disabled = false;
          },
          { enableHighAccuracy: true, timeout: 8000 }
        );
      });
    }
  });
})();
