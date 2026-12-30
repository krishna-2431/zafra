(function () {
  document.addEventListener("DOMContentLoaded", () => {
    const listBtn = document.getElementById("view-list-btn");
    const mapBtn = document.getElementById("view-map-btn");
    const listWrap = document.getElementById("restaurants-list-wrap");
    const mapWrap = document.getElementById("restaurants-map-wrap");
    const dataEl = document.getElementById("restaurants-map-data");
    if (!listBtn || !mapBtn || !listWrap || !mapWrap || !dataEl) return;

    let mapInstance = null;

    function initMap() {
      if (mapInstance || typeof window.L === "undefined") return;
      const items = JSON.parse(dataEl.textContent) || [];
      mapInstance = L.map("restaurants-map").setView([12.9716, 77.5946], 12);
      L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
        attribution: "&copy; OpenStreetMap contributors",
        maxZoom: 19,
      }).addTo(mapInstance);

      const bounds = [];
      items.forEach((r) => {
        if (r.latitude == null || r.longitude == null) return;
        const pos = [r.latitude, r.longitude];
        bounds.push(pos);
        const rating = r.avg_rating != null ? " · ★ " + r.avg_rating : "";
        L.marker(pos)
          .addTo(mapInstance)
          .bindPopup(
            "<strong>" + r.name + "</strong><br>" +
            r.cuisine + " · " + r.area + rating + "<br>" +
            '<a href="/restaurants/' + r.id + '" style="color:#c23b22;font-weight:700;">Open Menu →</a>'
          );
      });
      if (bounds.length) mapInstance.fitBounds(L.latLngBounds(bounds).pad(0.15));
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
      window.setTimeout(() => mapInstance && mapInstance.invalidateSize(), 120);
    });
  });
})();
