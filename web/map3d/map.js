/* BiteCount Auto 3D pest map.
 *
 * Loads hotspots.json (see HOTSPOT-CONTRACT.md) and renders it in 3D
 * with Three.js. No build step, no npm, no API keys. Three.js is
 * vendored in vendor/ so the map works even if the venue Wi-Fi has no
 * internet. The ground texture is the one exception: it tries
 * OpenStreetMap tiles and falls back to a flat green ground when the
 * tiles cannot load.
 *
 * Coordinate conversion, the one place it lives: hotspots.json stores
 * local ENU metres (x east, y north, z up). Three.js is right handed
 * with Y up, so: three.x = local.x, three.y = local.z, three.z = -local.y.
 * North is negative Z in the scene.
 *
 * No em dashes anywhere in this file, by team rule.
 */

(function () {
  "use strict";

  var LEVEL_COLORS = {
    severe: 0xd92b2b,
    treat: 0xe8721c,
    monitor: 0xe8b400,
    clear: 0x2e9e5b,
    unknown: 0x8a8a8a
  };
  var LEVEL_CSS = {
    severe: "#d92b2b",
    treat: "#e8721c",
    monitor: "#e8b400",
    clear: "#2e9e5b",
    unknown: "#8a8a8a"
  };
  var SURVEYED_COLOR = 0x9aa0a6;

  var state = {
    data: null,
    selectedId: null,
    osmOn: true,
    osmTexture: null,
    osmLoaded: false
  };

  var scene, camera, renderer, controls, raycaster, pointer;
  var groundMesh = null, groundBase = null;
  var pinMeshes = [];
  var labelSprites = [];

  var container = document.getElementById("map-container");
  var errorBox = document.getElementById("map-error");

  function showError(msg) {
    errorBox.textContent = msg;
    errorBox.classList.remove("hidden");
  }

  function showToast(msg) {
    var toast = document.getElementById("toast");
    toast.textContent = msg;
    toast.classList.remove("hidden");
    setTimeout(function () { toast.classList.add("hidden"); }, 3000);
  }

  // ENU local metres to Three.js scene coordinates.
  function toScene(local) {
    return new THREE.Vector3(local.x, local.z, -local.y);
  }

  function pinHeight(rate) {
    if (rate == null) return 2;
    return 3 + Math.min(rate, 60) * 0.25;
  }

  function makeTextSprite(text, subtext) {
    var canvas = document.createElement("canvas");
    canvas.width = 256;
    canvas.height = subtext ? 80 : 56;
    var ctx = canvas.getContext("2d");
    ctx.fillStyle = "rgba(10, 14, 20, 0.82)";
    ctx.fillRect(0, 0, canvas.width, canvas.height);
    ctx.fillStyle = "#ffffff";
    ctx.font = "bold 26px system-ui, sans-serif";
    ctx.fillText(text, 12, 34);
    if (subtext) {
      ctx.font = "20px system-ui, sans-serif";
      ctx.fillStyle = "#ffd23f";
      ctx.fillText(subtext, 12, 64);
    }
    var tex = new THREE.CanvasTexture(canvas);
    var mat = new THREE.SpriteMaterial({ map: tex, depthTest: false, transparent: true });
    var sprite = new THREE.Sprite(mat);
    var aspect = canvas.width / canvas.height;
    sprite.scale.set(14, 14 / aspect, 1);
    sprite.renderOrder = 10;
    return sprite;
  }

  function buildScene(data) {
    scene = new THREE.Scene();
    scene.background = new THREE.Color(0x0e1420);
    scene.fog = new THREE.Fog(0x0e1420, 400, 900);

    camera = new THREE.PerspectiveCamera(
      55, container.clientWidth / container.clientHeight, 0.1, 2000);

    renderer = new THREE.WebGLRenderer({ antialias: true });
    renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    renderer.setSize(container.clientWidth, container.clientHeight);
    container.appendChild(renderer.domElement);

    controls = new THREE.OrbitControls(camera, renderer.domElement);
    controls.enableDamping = true;
    controls.dampingFactor = 0.08;
    controls.maxPolarAngle = Math.PI * 0.49;
    controls.autoRotateSpeed = 1.0;

    raycaster = new THREE.Raycaster();
    pointer = new THREE.Vector2();

    var ambient = new THREE.AmbientLight(0xffffff, 0.75);
    scene.add(ambient);
    var sun = new THREE.DirectionalLight(0xffffff, 0.9);
    sun.position.set(60, 120, -40);
    scene.add(sun);

    // Bounds in ENU metres from all located points.
    var pts = [];
    data.hotspots.forEach(function (h) { pts.push(h.local); });
    data.surveyed.forEach(function (s) { pts.push(s.local); });
    pts.push({ x: 0, y: 0, z: 0 }); // origin
    var xs = pts.map(function (p) { return p.x; });
    var ys = pts.map(function (p) { return p.y; });
    var minX = Math.min.apply(null, xs), maxX = Math.max.apply(null, xs);
    var minY = Math.min.apply(null, ys), maxY = Math.max.apply(null, ys);
    var spanX = Math.max(maxX - minX, 20);
    var spanY = Math.max(maxY - minY, 20);
    var cx = (minX + maxX) / 2, cy = (minY + maxY) / 2;

    // Base ground: a large flat green slab, always present.
    var baseSize = Math.max(spanX, spanY) * 2.2 + 60;
    groundBase = new THREE.Mesh(
      new THREE.PlaneGeometry(baseSize, baseSize),
      new THREE.MeshLambertMaterial({ color: 0x3d7a44 })
    );
    groundBase.rotation.x = -Math.PI / 2;
    groundBase.position.set(cx, -0.05, -cy);
    scene.add(groundBase);

    // Textured ground over the surveyed bbox, once OSM tiles load.
    groundMesh = new THREE.Mesh(
      new THREE.PlaneGeometry(spanX * 1.15, spanY * 1.15),
      new THREE.MeshLambertMaterial({ color: 0x4c8a52 })
    );
    groundMesh.rotation.x = -Math.PI / 2;
    groundMesh.position.set(cx, 0, -cy);
    scene.add(groundMesh);

    // Grid lines every 10 m, for scale.
    var grid = new THREE.GridHelper(baseSize, Math.round(baseSize / 10), 0xffffff, 0xffffff);
    grid.material.transparent = true;
    grid.material.opacity = 0.12;
    grid.position.set(cx, 0.02, -cy);
    scene.add(grid);

    // Origin marker: the frame origin pocketnav must share.
    var originPole = new THREE.Mesh(
      new THREE.CylinderGeometry(0.25, 0.25, 6, 8),
      new THREE.MeshLambertMaterial({ color: 0xffffff })
    );
    originPole.position.set(0, 3, 0);
    scene.add(originPole);
    var originLabel = makeTextSprite("ORIGIN", "frame origin");
    originLabel.position.set(0, 9, 0);
    scene.add(originLabel);

    // North arrow at the north edge of the bbox.
    var arrow = new THREE.Mesh(
      new THREE.ConeGeometry(1.6, 5, 4),
      new THREE.MeshLambertMaterial({ color: 0xffffff })
    );
    arrow.rotation.x = -Math.PI / 2;
    arrow.position.set(minX - 6, 0.5, -(maxY + 6));
    scene.add(arrow);
    var northLabel = makeTextSprite("N", null);
    northLabel.scale.set(6, 6, 1);
    northLabel.position.set(minX - 6, 4, -(maxY + 10));
    scene.add(northLabel);

    // Hotspot pins.
    data.hotspots.forEach(function (h) {
      var level = (h.activity && h.activity.level) || "unknown";
      var rate = h.activity ? h.activity.impulsesPerMin : null;
      var color = LEVEL_COLORS[level] || LEVEL_COLORS.unknown;
      var pos = toScene(h.local);
      var group = new THREE.Group();
      group.position.copy(pos);
      group.userData.hotspotId = h.id;

      var height = pinHeight(rate);
      var column = new THREE.Mesh(
        new THREE.CylinderGeometry(0.9, 1.4, height, 12),
        new THREE.MeshLambertMaterial({ color: color })
      );
      column.position.y = height / 2;
      column.userData.hotspotId = h.id;
      group.add(column);

      var head = new THREE.Mesh(
        new THREE.SphereGeometry(1.8, 16, 12),
        new THREE.MeshLambertMaterial({ color: color })
      );
      head.position.y = height + 1.2;
      head.userData.hotspotId = h.id;
      group.add(head);

      // Error ring on the ground: position uncertainty, not spray radius.
      var ring = new THREE.Mesh(
        new THREE.RingGeometry(Math.max(h.radiusM - 0.4, 0.5), h.radiusM, 40),
        new THREE.MeshBasicMaterial({ color: color, transparent: true, opacity: 0.55, side: THREE.DoubleSide })
      );
      ring.rotation.x = -Math.PI / 2;
      ring.position.y = 0.06;
      ring.userData.hotspotId = h.id;
      group.add(ring);

      var label = makeTextSprite(h.id, rate == null ? "no count" : rate + " / min");
      label.position.y = height + 6;
      group.add(label);
      labelSprites.push(label);

      scene.add(group);
      pinMeshes.push(column, head, ring);
    });

    // Surveyed points: small grey discs, no pin.
    data.surveyed.forEach(function (s) {
      var pos = toScene(s.local);
      var disc = new THREE.Mesh(
        new THREE.CylinderGeometry(1.2, 1.2, 0.3, 16),
        new THREE.MeshLambertMaterial({ color: SURVEYED_COLOR })
      );
      disc.position.set(pos.x, 0.15, pos.z);
      scene.add(disc);
      var label = makeTextSprite(s.label, "surveyed");
      label.scale.set(10, 10 * 80 / 256, 1);
      label.position.set(pos.x, 3.5, pos.z);
      scene.add(label);
      labelSprites.push(label);
    });

    // Camera: angled overview of the whole area.
    var dist = Math.max(spanX, spanY) * 1.6 + 30;
    camera.position.set(cx + dist * 0.55, dist * 0.75, -cy + dist * 0.75);
    controls.target.set(cx, 0, -cy);
    controls.update();

    renderer.domElement.addEventListener("pointerdown", onPick);
    window.addEventListener("resize", onResize);
    animate();

    loadOsmGround(data, minX, maxX, minY, maxY);
  }

  function onResize() {
    if (!camera || !renderer) return;
    camera.aspect = container.clientWidth / container.clientHeight;
    camera.updateProjectionMatrix();
    renderer.setSize(container.clientWidth, container.clientHeight);
  }

  function animate() {
    requestAnimationFrame(animate);
    controls.update();
    renderer.render(scene, camera);
  }

  function onPick(event) {
    // Ignore drags: only treat a short, still tap as a pick.
    var startX = event.clientX, startY = event.clientY;
    var up = function (ev) {
      renderer.domElement.removeEventListener("pointerup", up);
      if (Math.abs(ev.clientX - startX) > 6 || Math.abs(ev.clientY - startY) > 6) return;
      var rect = renderer.domElement.getBoundingClientRect();
      pointer.x = ((ev.clientX - rect.left) / rect.width) * 2 - 1;
      pointer.y = -((ev.clientY - rect.top) / rect.height) * 2 + 1;
      raycaster.setFromCamera(pointer, camera);
      var hits = raycaster.intersectObjects(pinMeshes, false);
      if (hits.length) {
        selectHotspot(hits[0].object.userData.hotspotId);
      }
    };
    renderer.domElement.addEventListener("pointerup", up);
  }

  // ---- OpenStreetMap ground texture (best effort, with fallback) ----

  function lonToTileX(lon, z) {
    return Math.floor((lon + 180) / 360 * Math.pow(2, z));
  }
  function latToTileY(lat, z) {
    var rad = lat * Math.PI / 180;
    return Math.floor((1 - Math.log(Math.tan(rad) + 1 / Math.cos(rad)) / Math.PI) / 2 * Math.pow(2, z));
  }

  function loadOsmGround(data, minX, maxX, minY, maxY) {
    if (!state.osmOn) return;
    var lats = [], lons = [];
    data.hotspots.forEach(function (h) { lats.push(h.lat); lons.push(h.lon); });
    data.surveyed.forEach(function (s) { lats.push(s.lat); lons.push(s.lon); });
    if (!lats.length) return;
    var north = Math.max.apply(null, lats), south = Math.min.apply(null, lats);
    var west = Math.min.apply(null, lons), east = Math.max.apply(null, lons);

    var z = 18, x0, x1, y0, y1;
    for (z = 18; z >= 15; z--) {
      x0 = lonToTileX(west, z); x1 = lonToTileX(east, z);
      y0 = latToTileY(north, z); y1 = latToTileY(south, z);
      if ((x1 - x0 + 1) * (y1 - y0 + 1) <= 64) break;
    }
    var cols = x1 - x0 + 1, rows = y1 - y0 + 1;
    var canvas = document.createElement("canvas");
    canvas.width = cols * 256;
    canvas.height = rows * 256;
    var ctx = canvas.getContext("2d");
    var loaded = 0, failed = false;
    var total = cols * rows;
    var done = false;

    var timeout = setTimeout(function () {
      if (!done) { done = true; /* keep the flat green ground */ }
    }, 6000);

    function checkDone() {
      if (done) return;
      if (loaded === total) {
        done = true;
        clearTimeout(timeout);
        var tex = new THREE.CanvasTexture(canvas);
        tex.anisotropy = 4;
        state.osmTexture = tex;
        groundMesh.material.map = tex;
        groundMesh.material.color.set(0xffffff);
        groundMesh.material.needsUpdate = true;
        state.osmLoaded = true;
        document.getElementById("osm-attr").classList.remove("hidden");
      }
    }

    for (var tx = x0; tx <= x1; tx++) {
      for (var ty = y0; ty <= y1; ty++) {
        (function (tx, ty) {
          var img = new Image();
          img.crossOrigin = "anonymous";
          img.onload = function () {
            ctx.drawImage(img, (tx - x0) * 256, (ty - y0) * 256);
            loaded++;
            checkDone();
          };
          img.onerror = function () {
            if (!failed) {
              failed = true;
              done = true;
              clearTimeout(timeout);
              /* one tile failed: keep the flat green ground */
            }
          };
          img.src = "https://tile.openstreetmap.org/" + z + "/" + tx + "/" + ty + ".png";
        })(tx, ty);
      }
    }
  }

  // ---- UI: list, detail, badges ----

  function fmtTime(isoStr) {
    if (!isoStr) return "unknown";
    var d = new Date(isoStr);
    if (isNaN(d.getTime())) return isoStr;
    return d.toLocaleString(undefined, {
      weekday: "short", hour: "numeric", minute: "2-digit"
    });
  }

  function el(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text != null) e.textContent = text;
    return e;
  }

  function buildList(data) {
    var list = document.getElementById("hotspot-list");
    list.innerHTML = "";
    var sorted = data.hotspots.slice().sort(function (a, b) {
      var ra = a.activity ? a.activity.impulsesPerMin : -1;
      var rb = b.activity ? b.activity.impulsesPerMin : -1;
      return rb - ra;
    });
    if (!sorted.length) {
      list.innerHTML = "<li class=\"empty\">No hotspots yet. Drop photos and " +
        "audio into incoming/ and run ingest.py.</li>";
    }
    sorted.forEach(function (h) {
      var level = (h.activity && h.activity.level) || "unknown";
      var li = document.createElement("li");
      var btn = document.createElement("button");
      btn.type = "button";
      btn.className = "hotspot-row";
      btn.dataset.id = h.id;
      var rate = h.activity ? h.activity.impulsesPerMin + " / min" : "no count";
      var sp = h.species ? " · " + h.species.common : "";
      // Hotspot JSON is data, never markup: build nodes, set textContent.
      var dot = el("span", "row-dot");
      dot.style.background = LEVEL_CSS[level];
      var main = el("span", "row-main");
      main.append(el("strong", "", h.id), " " + (h.label ? h.label : ""),
        document.createElement("br"),
        el("span", "row-sub", rate + " · " + level + sp));
      btn.append(dot, main, el("span", "row-badge", h.dataLabel));
      btn.addEventListener("click", function () { selectHotspot(h.id); });
      li.appendChild(btn);
      list.appendChild(li);
    });

    var ulist = document.getElementById("unlocated-list");
    ulist.innerHTML = "";
    if (!data.unlocated.length) {
      ulist.innerHTML = "<li class=\"empty\">None. Every session got a pin.</li>";
    }
    data.unlocated.forEach(function (u) {
      var li = document.createElement("li");
      li.className = "unlocated-row";
      li.textContent = (u.file || "session") + ": " + (u.reason || "no location");
      ulist.appendChild(li);
    });

    var badge = document.getElementById("source-badge");
    if (data.source === "demo") {
      badge.textContent = "DEMO DATA";
      badge.className = "badge badge-demo";
    } else {
      badge.textContent = "REAL DATA";
      badge.className = "badge badge-real";
    }
    document.getElementById("count-badge").textContent =
      data.hotspots.length + " hotspots, " + data.surveyed.length + " surveyed";
    var o = data.origin;
    document.getElementById("origin-note").textContent =
      "Frame origin: " + o.label + " (" + o.lat.toFixed(5) + ", " +
      o.lon.toFixed(5) + "). Local coordinates are ENU metres from this point. " +
      "PocketNav must use the same origin.";
  }

  function selectHotspot(id) {
    state.selectedId = id;
    var h = null;
    state.data.hotspots.forEach(function (x) { if (x.id === id) h = x; });
    if (!h) return;
    document.querySelectorAll(".hotspot-row").forEach(function (row) {
      row.classList.toggle("active", row.dataset.id === id);
      if (row.dataset.id === id) row.setAttribute("aria-current", "true");
      else row.removeAttribute("aria-current");
    });

    var level = (h.activity && h.activity.level) || "unknown";
    document.getElementById("detail-title").textContent = h.id;
    var chip = document.getElementById("detail-level");
    chip.textContent = level;
    chip.style.background = LEVEL_CSS[level];
    var dbadge = document.getElementById("detail-data");
    dbadge.textContent = h.dataLabel === "DEMO" ? "DEMO DATA" : "REAL DATA";
    dbadge.className = "badge " + (h.dataLabel === "DEMO" ? "badge-demo" : "badge-real");
    document.getElementById("detail-label").textContent = h.label || "No label";

    var photo = document.getElementById("detail-photo");
    if (h.photo) {
      photo.src = h.photo;
      photo.classList.remove("hidden");
    } else {
      photo.classList.add("hidden");
      photo.removeAttribute("src");
    }
    var vid = document.getElementById("detail-video");
    if (h.video) {
      // Literal link text; href only for http/https (relative paths
      // resolve against the page), never javascript: or data:.
      var link = el("a", "", h.video);
      var proto = "";
      try { proto = new URL(h.video, location.href).protocol; } catch (e) { proto = ""; }
      if (proto === "http:" || proto === "https:") link.href = h.video;
      vid.replaceChildren("Video: ", link);
      vid.classList.remove("hidden");
    } else {
      vid.classList.add("hidden");
    }

    var a = h.activity;
    var rateText = "no count";
    if (a) {
      rateText = a.impulsesPerMin + " / min";
      if (a.ciLow != null && a.ciHigh != null) {
        rateText += " (95% CI " + a.ciLow + " to " + a.ciHigh + ")";
      }
    }
    document.getElementById("detail-rate").textContent = rateText;
    document.getElementById("detail-count").textContent = a
      ? a.nImpulses + " impulses" : "n/a";
    document.getElementById("detail-duration").textContent = a
      ? a.durationS + " s analyzed" : "n/a";
    var sp = document.getElementById("detail-species");
    if (h.species) {
      sp.textContent = h.species.common + " (" + h.species.scientific + "), " +
        "confidence " + h.species.confidence + ", via " + h.species.model;
    } else {
      sp.textContent = "Not identified. Feeding sounds count activity only; " +
        "they cannot name a species.";
    }
    document.getElementById("detail-time").textContent = fmtTime(h.timestamp);
    document.getElementById("detail-latlon").textContent =
      h.lat.toFixed(6) + ", " + h.lon.toFixed(6);
    document.getElementById("detail-local").textContent =
      "x " + h.local.x + " m east, y " + h.local.y + " m north, z " + h.local.z + " m";
    document.getElementById("detail-radius").textContent =
      "+/- " + h.radiusM + " m";
    document.getElementById("detail-source").textContent = h.locationSource;
    document.getElementById("detail-gap").textContent = h.pairing
      ? h.pairing.timeGapS + " s between audio and photo" : "n/a (sidecar location)";

    document.getElementById("detail").classList.remove("hidden");
  }

  function copyWaypoint() {
    var h = null;
    state.data.hotspots.forEach(function (x) { if (x.id === state.selectedId) h = x; });
    if (!h) return;
    var waypoint = {
      hotspotId: h.id,
      target: { x: h.local.x, y: h.local.y, z: h.local.z },
      frame: "ENU",
      origin: state.data.origin,
      toleranceM: h.radiusM,
      level: h.activity ? h.activity.level : "unknown",
      species: h.species ? h.species.scientific : null
    };
    var text = JSON.stringify(waypoint, null, 2);
    function fallbackCopy() {
      var ta = document.createElement("textarea");
      ta.value = text;
      document.body.appendChild(ta);
      ta.select();
      try { document.execCommand("copy"); showToast("Waypoint JSON copied."); }
      catch (e) { showToast("Copy failed. Select the JSON in the console."); console.log(text); }
      document.body.removeChild(ta);
    }
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(
        function () { showToast("Waypoint JSON copied for PocketNav."); },
        fallbackCopy
      );
    } else {
      fallbackCopy();
    }
  }

  // ---- boot ----

  document.getElementById("btn-close-detail").addEventListener("click", function () {
    document.getElementById("detail").classList.add("hidden");
    state.selectedId = null;
    document.querySelectorAll(".hotspot-row").forEach(function (row) {
      row.classList.remove("active");
      row.removeAttribute("aria-current");
    });
  });
  document.getElementById("btn-waypoint").addEventListener("click", copyWaypoint);

  document.getElementById("btn-reset").addEventListener("click", function () {
    if (!state.data) return;
    // Rebuild is the simplest reliable reset: reload the page state.
    location.reload();
  });
  document.getElementById("btn-osm").addEventListener("click", function () {
    var btn = document.getElementById("btn-osm");
    state.osmOn = !state.osmOn;
    btn.setAttribute("aria-pressed", String(state.osmOn));
    btn.textContent = "Satellite ground: " + (state.osmOn ? "on" : "off");
    if (!state.osmOn && groundMesh) {
      groundMesh.material.map = null;
      groundMesh.material.color.set(0x4c8a52);
      groundMesh.material.needsUpdate = true;
      document.getElementById("osm-attr").classList.add("hidden");
    } else if (state.osmOn && state.osmLoaded && groundMesh && state.osmTexture) {
      groundMesh.material.map = state.osmTexture;
      groundMesh.material.color.set(0xffffff);
      groundMesh.material.needsUpdate = true;
      document.getElementById("osm-attr").classList.remove("hidden");
    } else if (state.osmOn) {
      location.reload();
    }
  });
  document.getElementById("btn-rotate").addEventListener("click", function () {
    if (!controls) return;
    var btn = document.getElementById("btn-rotate");
    var on = controls.autoRotate = !controls.autoRotate;
    btn.setAttribute("aria-pressed", String(on));
    btn.textContent = "Auto rotate: " + (on ? "on" : "off");
  });

  fetch("hotspots.json", { cache: "no-store" })
    .then(function (resp) {
      if (!resp.ok) throw new Error("hotspots.json returned " + resp.status);
      return resp.json();
    })
    .then(function (data) {
      if (data.version !== 1) {
        showError("hotspots.json version " + data.version +
          " is not supported by this map (expected 1). Regenerate it.");
        return;
      }
      state.data = data;
      buildList(data);
      if (!data.hotspots.length && !data.surveyed.length) {
        showError("No located points yet. Drop photos and audio into " +
          "incoming/ and run ingest.py, or load the demo with " +
          "python3 demo/generate_demo.py.");
        return;
      }
      try {
        buildScene(data);
      } catch (e) {
        showError("3D failed to start: " + e.message +
          ". The hotspot list on the right still works.");
      }
    })
    .catch(function (err) {
      showError("Could not load hotspots.json: " + err.message +
        ". Serve this folder over HTTP (see README) and make sure " +
        "hotspots.json exists.");
    });
})();
