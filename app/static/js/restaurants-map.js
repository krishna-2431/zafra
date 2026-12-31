(function () {
  document.addEventListener("DOMContentLoaded", () => {
    const listBtn = document.getElementById("view-list-btn");
    const mapBtn = document.getElementById("view-map-btn");
    const listWrap = document.getElementById("restaurants-list-wrap");
    const mapWrap = document.getElementById("restaurants-map-wrap");
    const mapEl = document.getElementById("restaurants-map");
    const dataEl = document.getElementById("restaurants-map-data");
    if (!listBtn || !mapBtn || !listWrap || !mapWrap || !mapEl || !dataEl) return;

    const olaKey = mapEl.getAttribute("data-ola-key") || "";
    const centerLat = Number(mapEl.getAttribute("data-center-lat")) || 12.9716;
    const centerLng = Number(mapEl.getAttribute("data-center-lng")) || 77.5946;
    const centerLabel = mapEl.getAttribute("data-center-label") || "Your location";

    let mapInstance = null;
    let mapKind = null;

    function buildPopupHtml(r) {
      const rating = r.avg_rating != null ? " · ★ " + r.avg_rating : "";
      return (
        "<strong>" + r.name + "</strong><br>" +
        r.cuisine + " · " + r.area + ", " + (r.city || "") + rating + "<br>" +
        '<a href="/restaurants/' + r.id + '" style="color:#c23b22;font-weight:700;">Open Menu →</a>'
      );
    }

    function initMap() {
      if (mapInstance) return;
      const items = JSON.parse(dataEl.textContent) || [];

      if (olaKey && typeof window.maplibregl !== "undefined") {
        mapKind = "ola";
        mapInstance = new window.maplibregl.Map({
          container: mapEl,
          style: "https://api.olamaps.io/tiles/vector/v1/styles/default-light-standard/style.json?api_key=" + encodeURIComponent(olaKey),
          center: [centerLng, centerLat],
          zoom: 12.5,
          transformRequest: (url) => {
            if (url.includes("api.olamaps.io") && !url.includes("api_key=")) {
              const sep = url.includes("?") ? "&" : "?";
              return { url: url + sep + "api_key=" + encodeURIComponent(olaKey) };
            }
            return { url };
          },
        });
        mapInstance.addControl(new window.maplibregl.NavigationControl(), "top-right");

        const bounds = new window.maplibregl.LngLatBounds();
        bounds.extend([centerLng, centerLat]);

        new window.maplibregl.Marker({ color: "#191716" })
          .setLngLat([centerLng, centerLat])
          .setPopup(new window.maplibregl.Popup({ offset: 20 }).setText("Pickup / Delivery: " + centerLabel))
          .addTo(mapInstance);

        let count = 0;
        items.forEach((r) => {
          if (r.latitude == null || r.longitude == null) return;
          bounds.extend([r.longitude, r.latitude]);
          count += 1;
          new window.maplibregl.Marker({ color: "#c23b22" })
            .setLngLat([r.longitude, r.latitude])
            .setPopup(new window.maplibregl.Popup({ offset: 20 }).setHTML(buildPopupHtml(r)))
            .addTo(mapInstance);
        });
        if (count > 0) {
          mapInstance.fitBounds(bounds, { padding: 55, maxZoom: 14 });
        }
        return;
      }

      if (typeof window.L !== "undefined") {
        mapKind = "leaflet";
        mapInstance = window.L.map(mapEl).setView([centerLat, centerLng], 12);
        window.L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
          attribution: "&copy; OpenStreetMap contributors",
          maxZoom: 19,
        }).addTo(mapInstance);

        const bounds = [[centerLat, centerLng]];
        window.L.circleMarker([centerLat, centerLng], {
          radius: 8,
          fillColor: "#191716",
          color: "#fff",
          weight: 2.5,
          fillOpacity: 1,
        })
          .addTo(mapInstance)
          .bindPopup("<strong>Your location:</strong> " + centerLabel);

        items.forEach((r) => {
          if (r.latitude == null || r.longitude == null) return;
          const pos = [r.latitude, r.longitude];
          bounds.push(pos);
          window.L.marker(pos).addTo(mapInstance).bindPopup(buildPopupHtml(r));
        });
        if (bounds.length > 1) mapInstance.fitBounds(window.L.latLngBounds(bounds).pad(0.15));
      }
    }

    listBtn.addEventListener("click", () => {
      listBtn.classList.add("is-active");
      mapBtn.classList.remove("is-active");
      listWrap.hidden = false;
      mapWrap.hidden = true;
    });

    mapBtn.addEventListener("click", () => {
      mapBtn.classList.add("is-active");
      listBtn.classList.remove("is-active");
      listWrap.hidden = true;
      mapWrap.hidden = false;
      initMap();
      window.setTimeout(() => {
        if (!mapInstance) return;
        if (mapKind === "ola" && mapInstance.resize) mapInstance.resize();
        else if (mapKind === "leaflet" && mapInstance.invalidateSize) mapInstance.invalidateSize();
      }, 120);
    });
  });
})();
