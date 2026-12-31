(function () {
  const { api } = window.Zafra || {};

  document.addEventListener("DOMContentLoaded", () => {
    const mapEl = document.getElementById("address-picker-map");
    const latInput = document.getElementById("addr-lat");
    const lngInput = document.getElementById("addr-lng");
    const labelEl = document.getElementById("addr-pin-label");
    const gpsBtn = document.getElementById("use-gps-btn");
    const searchInput = document.getElementById("addr-map-search");
    const sugBox = document.getElementById("addr-map-suggestions");
    const line1El = document.getElementById("line1");
    const line2El = document.getElementById("line2");
    const cityEl = document.getElementById("city");
    const pinEl = document.getElementById("pincode");
    if (!mapEl || !latInput || !lngInput) return;

    const olaKey = mapEl.getAttribute("data-ola-key") || "";
    const startLat = Number(mapEl.getAttribute("data-start-lat")) || 12.9716;
    const startLng = Number(mapEl.getAttribute("data-start-lng")) || 77.5946;

    let movePinTo = null;

    function fillFields(place) {
      if (!place) return;
      if (line1El && place.line1 && !line1El.value.trim()) line1El.value = place.line1;
      if (line2El && place.area) line2El.value = place.area;
      if (cityEl && place.city) cityEl.value = place.city;
      if (pinEl && place.pincode) pinEl.value = place.pincode;
    }

    async function handlePinPlaced(lat, lng, skipReverse) {
      latInput.value = lat.toFixed(6);
      lngInput.value = lng.toFixed(6);
      if (labelEl) labelEl.textContent = "Pinned: " + lat.toFixed(5) + ", " + lng.toFixed(5);
      if (skipReverse || !api) return;
      try {
        const res = await api("/api/location/reverse?lat=" + lat + "&lng=" + lng);
        const pl = res.data && res.data.place;
        if (pl) {
          fillFields(pl);
          if (labelEl) labelEl.textContent = pl.formatted_address || ("Pinned: " + lat.toFixed(5) + ", " + lng.toFixed(5));
        }
      } catch (_e) {}
    }

    if (olaKey && typeof window.maplibregl !== "undefined") {
      const map = new window.maplibregl.Map({
        container: mapEl,
        style: "https://api.olamaps.io/tiles/vector/v1/styles/default-light-standard/style.json?api_key=" + encodeURIComponent(olaKey),
        center: [startLng, startLat],
        zoom: 13,
        transformRequest: (url) => {
          if (url.includes("api.olamaps.io") && !url.includes("api_key=")) {
            const sep = url.includes("?") ? "&" : "?";
            return { url: url + sep + "api_key=" + encodeURIComponent(olaKey) };
          }
          return { url };
        },
      });
      map.addControl(new window.maplibregl.NavigationControl(), "top-right");
      let marker = null;
      movePinTo = (lat, lng, zoom = 15, skipReverse = false) => {
        if (!marker) {
          marker = new window.maplibregl.Marker({ draggable: true, color: "#c23b22" })
            .setLngLat([lng, lat])
            .addTo(map);
          marker.on("dragend", () => {
            const p = marker.getLngLat();
            handlePinPlaced(p.lat, p.lng, false);
          });
        } else {
          marker.setLngLat([lng, lat]);
        }
        map.flyTo({ center: [lng, lat], zoom, speed: 1.4 });
        handlePinPlaced(lat, lng, skipReverse);
      };
      map.on("click", (ev) => movePinTo(ev.lngLat.lat, ev.lngLat.lng, Math.max(map.getZoom(), 15), false));
    } else if (typeof window.L !== "undefined") {
      const map = window.L.map(mapEl).setView([startLat, startLng], 12);
      window.L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
        attribution: "&copy; OpenStreetMap contributors",
        maxZoom: 19,
      }).addTo(map);
      let marker = null;
      movePinTo = (lat, lng, zoom = 15, skipReverse = false) => {
        if (!marker) {
          marker = window.L.marker([lat, lng], { draggable: true }).addTo(map);
          marker.on("dragend", () => {
            const p = marker.getLatLng();
            handlePinPlaced(p.lat, p.lng, false);
          });
        } else {
          marker.setLatLng([lat, lng]);
        }
        map.setView([lat, lng], zoom);
        handlePinPlaced(lat, lng, skipReverse);
      };
      map.on("click", (ev) => movePinTo(ev.latlng.lat, ev.latlng.lng, Math.max(map.getZoom(), 15), false));
    }

    if (gpsBtn && movePinTo) {
      gpsBtn.addEventListener("click", () => {
        if (!navigator.geolocation) {
          if (labelEl) labelEl.textContent = "GPS not supported in this browser.";
          return;
        }
        gpsBtn.disabled = true;
        navigator.geolocation.getCurrentPosition(
          (pos) => {
            movePinTo(pos.coords.latitude, pos.coords.longitude, 16, false);
            gpsBtn.disabled = false;
          },
          () => {
            if (labelEl) labelEl.textContent = "Permission denied. Search or tap the map instead.";
            gpsBtn.disabled = false;
          },
          { enableHighAccuracy: true, timeout: 9000 }
        );
      });
    }

    if (searchInput && sugBox && api && movePinTo) {
      let timer = null;
      searchInput.addEventListener("input", () => {
        const q = searchInput.value.trim();
        window.clearTimeout(timer);
        if (q.length < 2) {
          sugBox.hidden = true;
          sugBox.innerHTML = "";
          return;
        }
        timer = window.setTimeout(async () => {
          try {
            const res = await api("/api/location/autocomplete?q=" + encodeURIComponent(q));
            const items = (res.data && res.data.predictions) || [];
            sugBox.innerHTML = "";
            if (!items.length) {
              sugBox.innerHTML = '<div class="loc-sug-empty">No matching places.</div>';
              sugBox.hidden = false;
              return;
            }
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
                sugBox.hidden = true;
                searchInput.value = p.main_text || p.description;
                if (p.lat != null && p.lng != null) {
                  movePinTo(Number(p.lat), Number(p.lng), 16, false);
                } else if (p.place_id) {
                  const det = await api("/api/location/details?place_id=" + encodeURIComponent(p.place_id));
                  const pl = det.data && det.data.place;
                  if (pl && pl.lat != null && pl.lng != null) {
                    fillFields(pl);
                    movePinTo(Number(pl.lat), Number(pl.lng), 16, true);
                  }
                }
              });
              sugBox.appendChild(btn);
            });
            sugBox.hidden = false;
          } catch (_err) {
            sugBox.hidden = true;
          }
        }, 250);
      });
    }
  });
})();
