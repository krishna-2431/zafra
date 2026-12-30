(function () {
  const KITCHEN_SVG =
    '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.1"><path d="M3 9l2-5h14l2 5"/><path d="M4 9v11h16V9"/></svg>';
  const DEST_SVG =
    '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.1"><path d="M3 9.5L12 3l9 6.5V20a1 1 0 0 1-1 1H4a1 1 0 0 1-1-1z"/></svg>';
  const SCOOTER_SVG =
    '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 2L6 19l6-4 6 4L12 2z" fill="currentColor" stroke="#fff" stroke-width="1.4"/></svg>';

  function buildPinEl(cls, svg, extraRotate) {
    const el = document.createElement("div");
    el.className = "map-pin-icon " + cls;
    el.innerHTML = svg;
    if (extraRotate != null) {
      el.style.transform = "rotate(" + extraRotate + "deg)";
      el.style.transition = "transform 350ms ease-out";
    }
    return el;
  }

  function computeBearing(lat1, lng1, lat2, lng2) {
    const p1 = (lat1 * Math.PI) / 180;
    const p2 = (lat2 * Math.PI) / 180;
    const dl = ((lng2 - lng1) * Math.PI) / 180;
    const y = Math.sin(dl) * Math.cos(p2);
    const x = Math.cos(p1) * Math.sin(p2) - Math.sin(p1) * Math.cos(p2) * Math.cos(dl);
    return ((Math.atan2(y, x) * 180) / Math.PI + 360) % 360;
  }

  function prefersReducedMotion() {
    return Boolean(window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches);
  }

  function createAnimator(getCurrent, applyPos) {
    let rafId = null;
    return function animateTo(targetLat, targetLng, targetHeading) {
      if (rafId) cancelAnimationFrame(rafId);
      const start = getCurrent();
      const heading =
        typeof targetHeading === "number" && !Number.isNaN(targetHeading)
          ? targetHeading
          : computeBearing(start[0], start[1], targetLat, targetLng);

      if (prefersReducedMotion() || (Math.abs(start[0] - targetLat) < 1e-6 && Math.abs(start[1] - targetLng) < 1e-6)) {
        applyPos(targetLat, targetLng, heading);
        return;
      }
      const started = performance.now();
      const duration = 750;
      function frame(now) {
        const raw = Math.min(1, (now - started) / duration);
        const t = 1 - Math.pow(1 - raw, 3);
        const lat = start[0] + (targetLat - start[0]) * t;
        const lng = start[1] + (targetLng - start[1]) * t;
        applyPos(lat, lng, heading);
        if (raw < 1) rafId = requestAnimationFrame(frame);
        else rafId = null;
      }
      rafId = requestAnimationFrame(frame);
    };
  }

  function createOlaMap(mapEl, geo) {
    const apiKey = geo.ola_maps_api_key;
    const restPos = [geo.restaurant.lng, geo.restaurant.lat];
    const destPos = [geo.destination.lng, geo.destination.lat];
    let riderCoord = geo.rider ? [geo.rider.lat, geo.rider.lng] : [geo.restaurant.lat, geo.restaurant.lng];
    const traveledCoords = [[geo.restaurant.lng, geo.restaurant.lat]];
    if (geo.rider) traveledCoords.push([geo.rider.lng, geo.rider.lat]);

    const map = new window.maplibregl.Map({
      container: mapEl,
      style: "https://api.olamaps.io/tiles/vector/v1/styles/default-light-standard/style.json?api_key=" + encodeURIComponent(apiKey),
      center: restPos,
      zoom: 13,
      transformRequest: (url) => {
        if (url.includes("api.olamaps.io") && !url.includes("api_key=")) {
          const sep = url.includes("?") ? "&" : "?";
          return { url: url + sep + "api_key=" + encodeURIComponent(apiKey) };
        }
        return { url };
      },
    });
    map.addControl(new window.maplibregl.NavigationControl(), "top-right");

    const kitchenEl = buildPinEl("map-pin-kitchen", KITCHEN_SVG);
    new window.maplibregl.Marker({ element: kitchenEl })
      .setLngLat(restPos)
      .setPopup(new window.maplibregl.Popup({ offset: 20 }).setText(geo.restaurant.name + " (Kitchen)"))
      .addTo(map);

    const destEl = buildPinEl("map-pin-dest", DEST_SVG);
    new window.maplibregl.Marker({ element: destEl })
      .setLngLat(destPos)
      .setPopup(new window.maplibregl.Popup({ offset: 20 }).setText(geo.destination.label + " (Delivery)"))
      .addTo(map);

    const riderInner = buildPinEl("map-pin-rider", SCOOTER_SVG, geo.rider ? geo.rider.heading || 0 : 0);
    const riderWrap = document.createElement("div");
    riderWrap.appendChild(riderInner);
    const riderMarker = new window.maplibregl.Marker({ element: riderWrap })
      .setLngLat([riderCoord[1], riderCoord[0]])
      .setPopup(new window.maplibregl.Popup({ offset: 20 }).setText("Delivery Partner"))
      .addTo(map);

    let routeCoords = [
      [riderCoord[1], riderCoord[0]],
      destPos,
    ];
    let layersReady = false;

    function syncSources() {
      if (!layersReady) return;
      const rem = map.getSource("zafra-remaining");
      const trav = map.getSource("zafra-traveled");
      if (rem) rem.setData({ type: "Feature", geometry: { type: "LineString", coordinates: routeCoords } });
      if (trav) trav.setData({ type: "Feature", geometry: { type: "LineString", coordinates: traveledCoords } });
    }

    map.on("load", () => {
      map.addSource("zafra-remaining", {
        type: "geojson",
        data: { type: "Feature", geometry: { type: "LineString", coordinates: routeCoords } },
      });
      map.addLayer({
        id: "zafra-remaining-line",
        type: "line",
        source: "zafra-remaining",
        paint: { "line-color": "#c23b22", "line-width": 4, "line-dasharray": [2, 2], "line-opacity": 0.8 },
      });
      map.addSource("zafra-traveled", {
        type: "geojson",
        data: { type: "Feature", geometry: { type: "LineString", coordinates: traveledCoords } },
      });
      map.addLayer({
        id: "zafra-traveled-line",
        type: "line",
        source: "zafra-traveled",
        paint: { "line-color": "#1d7a42", "line-width": 4, "line-opacity": 0.92 },
      });
      layersReady = true;
      fitAll();
    });

    function fitAll() {
      const bounds = new window.maplibregl.LngLatBounds();
      bounds.extend(restPos);
      bounds.extend(destPos);
      bounds.extend([riderCoord[1], riderCoord[0]]);
      map.fitBounds(bounds, { padding: 52, maxZoom: 16 });
    }

    const animate = createAnimator(
      () => riderCoord,
      (lat, lng, heading) => {
        riderCoord = [lat, lng];
        riderMarker.setLngLat([lng, lat]);
        riderInner.style.transform = "rotate(" + heading.toFixed(1) + "deg)";
      }
    );

    return {
      renderer: "ola",
      fitAll,
      setRoute(points) {
        if (!Array.isArray(points) || points.length < 2) return;
        routeCoords = points.map((p) => [p[1], p[0]]);
        syncSources();
      },
      moveRider(lat, lng, heading) {
        traveledCoords.push([lng, lat]);
        if (routeCoords.length <= 2) routeCoords = [[lng, lat], destPos];
        syncSources();
        animate(lat, lng, heading);
      },
    };
  }

  function createLeafletMap(mapEl, geo) {
    const restPos = [geo.restaurant.lat, geo.restaurant.lng];
    const destPos = [geo.destination.lat, geo.destination.lng];
    let riderCoord = geo.rider ? [geo.rider.lat, geo.rider.lng] : restPos.slice();

    const map = window.L.map(mapEl, { zoomControl: true }).setView(restPos, 13);
    window.L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
      attribution: "&copy; OpenStreetMap contributors",
      maxZoom: 19,
    }).addTo(map);

    const kitchenIcon = window.L.divIcon({
      className: "",
      html: '<div class="map-pin-icon map-pin-kitchen">' + KITCHEN_SVG + "</div>",
      iconSize: [32, 32],
      iconAnchor: [16, 16],
    });
    const destIcon = window.L.divIcon({
      className: "",
      html: '<div class="map-pin-icon map-pin-dest">' + DEST_SVG + "</div>",
      iconSize: [32, 32],
      iconAnchor: [16, 16],
    });
    const riderIcon = window.L.divIcon({
      className: "",
      html:
        '<div class="map-pin-icon map-pin-rider" data-rider-arrow style="transform:rotate(' +
        (geo.rider ? geo.rider.heading || 0 : 0) +
        'deg);transition:transform 350ms ease-out;">' +
        SCOOTER_SVG +
        "</div>",
      iconSize: [38, 38],
      iconAnchor: [19, 19],
    });

    window.L.marker(restPos, { icon: kitchenIcon })
      .addTo(map)
      .bindPopup("<strong>" + geo.restaurant.name + "</strong><br>Kitchen");
    window.L.marker(destPos, { icon: destIcon })
      .addTo(map)
      .bindPopup("<strong>" + geo.destination.label + "</strong><br>Delivery address");

    const routeLine = window.L.polyline([riderCoord, destPos], {
      color: "#c23b22",
      weight: 3.5,
      dashArray: "7 8",
      opacity: 0.78,
    }).addTo(map);
    const traveledLine = window.L.polyline([restPos, riderCoord], {
      color: "#1d7a42",
      weight: 4,
      opacity: 0.92,
    }).addTo(map);
    const riderMarker = window.L.marker(riderCoord, { icon: riderIcon }).addTo(map).bindPopup("Delivery Partner");

    function fitAll() {
      map.fitBounds(window.L.latLngBounds([restPos, destPos, riderCoord]).pad(0.22));
    }
    fitAll();

    const animate = createAnimator(
      () => riderCoord,
      (lat, lng, heading) => {
        riderCoord = [lat, lng];
        riderMarker.setLatLng([lat, lng]);
        const iconEl = riderMarker.getElement();
        if (iconEl) {
          const arrow = iconEl.querySelector("[data-rider-arrow]");
          if (arrow) arrow.style.transform = "rotate(" + heading.toFixed(1) + "deg)";
        }
      }
    );

    return {
      renderer: "leaflet",
      fitAll,
      setRoute(points) {
        if (!Array.isArray(points) || points.length < 2) return;
        routeLine.setLatLngs(points.map((p) => [p[0], p[1]]));
      },
      moveRider(lat, lng, heading) {
        const pts = traveledLine.getLatLngs();
        pts.push(window.L.latLng(lat, lng));
        traveledLine.setLatLngs(pts);
        if (routeLine.getLatLngs().length <= 2) {
          routeLine.setLatLngs([[lat, lng], destPos]);
        }
        animate(lat, lng, heading);
      },
    };
  }

  function create(mapEl, geo) {
    if (!mapEl || !geo) return null;
    if (geo.ola_maps_api_key && typeof window.maplibregl !== "undefined") {
      try {
        return createOlaMap(mapEl, geo);
      } catch (_err) {
        // Fall through to Leaflet if Ola Maps script/style fails.
      }
    }
    if (typeof window.L !== "undefined") {
      return createLeafletMap(mapEl, geo);
    }
    return null;
  }

  async function loadRoute(orderId, mapHandle) {
    if (!orderId || !mapHandle || !window.Zafra || !window.Zafra.api) return null;
    try {
      const res = await window.Zafra.api("/api/orders/" + orderId + "/route");
      if (res && res.data && res.data.route && Array.isArray(res.data.route.points)) {
        mapHandle.setRoute(res.data.route.points);
        return res.data.route;
      }
    } catch (_e) {}
    return null;
  }

  window.ZafraMap = { create, loadRoute };
})();
