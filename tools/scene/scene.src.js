/* Nuvont Capital: 3D background of the website.
 *
 * A canyon of slanted-roof towers that the camera climbs through as the page is
 * scrolled, plus a layered 3D version of the brand mark. Decorative only: it
 * carries no data and no figures. No network calls, no storage.
 *
 * Source file. Run `npm install && npm run bundle` in tools/scene to rebuild
 * assets/js/scene.js from it.
 */
import {
  WebGLRenderer, Scene, PerspectiveCamera, Color, FogExp2, HemisphereLight,
  DirectionalLight, BoxGeometry, InstancedMesh, MeshStandardMaterial, Object3D,
  Shape, ExtrudeGeometry, Mesh, Group, BufferGeometry, Float32BufferAttribute,
  Points, PointsMaterial, PlaneGeometry, MeshBasicMaterial, GridHelper,
  AdditiveBlending, MathUtils
} from "three";

(function () {
  "use strict";

  var root = document.documentElement;
  var canvas = document.getElementById("stage");
  if (!canvas) { return; }

  // Where the camera starts and ends on each page. One journey across the site.
  var JOURNEY = {
    home: [0.00, 0.30], philosophy: [0.30, 0.52], research: [0.52, 0.72],
    team: [0.72, 0.88], contact: [0.88, 1.00], legal: [0.04, 0.10], missing: [0.00, 0.03]
  };
  var page = document.body.getAttribute("data-scene") || "home";
  var leg = JOURNEY[page] || JOURNEY.home;

  var reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  var small = Math.min(window.innerWidth, window.innerHeight) < 700;
  var cores = navigator.hardwareConcurrency || 4;
  var light = small || cores <= 2;

  var renderer;
  try {
    renderer = new WebGLRenderer({ canvas: canvas, antialias: !light, alpha: false, powerPreference: "high-performance" });
  } catch (error) {
    root.classList.add("no-3d");
    return;
  }
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, light ? 1.5 : 2));

  var GREEN = 0x063631;
  var scene = new Scene();
  scene.background = new Color(GREEN);
  scene.fog = new FogExp2(GREEN, 0.0105);

  var camera = new PerspectiveCamera(56, 1, 0.5, 700);
  scene.add(camera);

  scene.add(new HemisphereLight(0x8fb6b0, 0x03231f, 1.15));
  var sun = new DirectionalLight(0xf4eee6, 2.1);
  sun.position.set(-40, 80, 30);
  scene.add(sun);
  var rim = new DirectionalLight(0x64908b, 1.1);
  rim.position.set(60, 25, -40);
  scene.add(rim);

  // Same random numbers on every visit, so the city never reshuffles.
  function rng(seed) {
    return function () {
      seed |= 0; seed = (seed + 0x6D2B79F5) | 0;
      var t = Math.imul(seed ^ (seed >>> 15), 1 | seed);
      t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  }
  var rand = rng(20251207);

  function center(z) { return Math.sin(z * 0.028) * 15 + Math.sin(z * 0.011) * 9; }

  function towerShape(slopeX, slopeZ) {
    var geometry = new BoxGeometry(1, 1, 1);
    geometry.translate(0, 0.5, 0);
    var position = geometry.attributes.position;
    for (var i = 0; i < position.count; i++) {
      if (position.getY(i) > 0.9) {
        position.setY(i, 1 + slopeX * (0.5 - position.getX(i)) + slopeZ * (0.5 - position.getZ(i)));
      }
    }
    var flat = geometry.toNonIndexed();
    flat.computeVertexNormals();
    return flat;
  }

  // Thin floor lines every few metres and a slow brightening towards the top.
  var towerMaterial = new MeshStandardMaterial({ color: 0xffffff, roughness: 0.82, metalness: 0.06, flatShading: true });
  towerMaterial.onBeforeCompile = function (shader) {
    shader.vertexShader = shader.vertexShader
      .replace("void main() {", "varying float vFloorY;\nvoid main() {")
      .replace("#include <begin_vertex>",
        "#include <begin_vertex>\nvFloorY = (modelMatrix * instanceMatrix * vec4(transformed, 1.0)).y;");
    shader.fragmentShader = shader.fragmentShader
      .replace("void main() {", "varying float vFloorY;\nvoid main() {")
      .replace("#include <color_fragment>",
        "#include <color_fragment>\n" +
        "float floorLine = 1.0 - smoothstep(0.0, 0.05, fract(vFloorY / 3.4));\n" +
        "diffuseColor.rgb = mix(diffuseColor.rgb, vec3(0.96, 0.93, 0.88) * 0.5, floorLine * 0.2);\n" +
        "diffuseColor.rgb *= 0.78 + 0.32 * smoothstep(0.0, 90.0, vFloorY);");
  };

  var palette = [0x044f48, 0x063631, 0x427872, 0x0a5c54, 0x64908b, 0x053d37].map(function (hex) { return new Color(hex); });
  var variants = [towerShape(0.1, 0), towerShape(-0.11, 0.04), towerShape(0.03, 0.12)];
  var perVariant = variants.map(function () { return []; });

  var depth = light ? 330 : 440;
  var step = light ? 11 : 9;
  for (var z = 46; z > -depth; z -= step) {
    for (var x = -96; x <= 96; x += step) {
      var cx = center(z);
      var off = Math.abs(x + (rand() - 0.5) * 3 - cx);
      if (off < 11) { continue; }
      if (rand() < 0.16) { continue; }
      var height = 9 + Math.pow(rand(), 2.2) * 62 + Math.min(off, 70) * 0.34;
      perVariant[Math.floor(rand() * 3)].push({
        x: x + (rand() - 0.5) * 3.2, z: z + (rand() - 0.5) * 3.2,
        w: 4 + rand() * 4.2, d: 4 + rand() * 4.2, h: height,
        color: palette[Math.floor(rand() * palette.length)]
      });
    }
  }
  var dummy = new Object3D();
  variants.forEach(function (geometry, v) {
    var list = perVariant[v];
    var mesh = new InstancedMesh(geometry, towerMaterial, list.length);
    list.forEach(function (t, i) {
      dummy.position.set(t.x, 0, t.z);
      dummy.scale.set(t.w, t.h, t.d);
      dummy.updateMatrix();
      mesh.setMatrixAt(i, dummy.matrix);
      mesh.setColorAt(i, t.color);
    });
    mesh.instanceMatrix.needsUpdate = true;
    if (mesh.instanceColor) { mesh.instanceColor.needsUpdate = true; }
    scene.add(mesh);
  });

  var ground = new Mesh(new PlaneGeometry(900, 900), new MeshBasicMaterial({ color: 0x042b27 }));
  ground.rotation.x = -Math.PI / 2;
  ground.position.set(0, -0.02, -170);
  scene.add(ground);
  var grid = new GridHelper(900, 120, 0x427872, 0x427872);
  grid.material.transparent = true;
  grid.material.opacity = 0.16;
  grid.position.set(0, 0.03, -170);
  scene.add(grid);

  // Drifting specks of light.
  var specks = light ? 140 : 260;
  var speckData = new Float32Array(specks * 3);
  for (var s = 0; s < specks; s++) {
    var sz = 30 - rand() * 380;
    speckData[s * 3] = center(sz) + (rand() - 0.5) * 60;
    speckData[s * 3 + 1] = 2 + rand() * 70;
    speckData[s * 3 + 2] = sz;
  }
  var speckGeometry = new BufferGeometry();
  speckGeometry.setAttribute("position", new Float32BufferAttribute(speckData, 3));
  var motes = new Points(speckGeometry, new PointsMaterial({
    color: 0xf4eee6, size: 0.55, transparent: true, opacity: 0.5, depthWrite: false, blending: AdditiveBlending
  }));
  scene.add(motes);

  // The brand mark: the two shapes of the logo, built as a stack of thin layers.
  var BLADE = [[3559, 0], [1104, 1553], [0, 2791], [1374, 2334], [3556, 3]];
  var SHARD = [[3556, 3], [2948, 1379], [3184, 2192], [3667, 1549], [3559, 0]];
  function outline(points) {
    var shape = new Shape();
    points.forEach(function (p, i) {
      var px = (p[0] - 1834) / 3668, py = (1396 - p[1]) / 3668;
      if (i === 0) { shape.moveTo(px, py); } else { shape.lineTo(px, py); }
    });
    return shape;
  }
  var markShapes = [outline(BLADE), outline(SHARD)];
  var layerGeometry = new ExtrudeGeometry(markShapes, { depth: 0.02, bevelEnabled: false });
  var mark = new Group();
  var LAYERS = light ? 8 : 14;
  var front = new Color(0xf4eee6), back = new Color(0x427872);
  for (var k = 0; k < LAYERS; k++) {
    var mix = k / (LAYERS - 1);
    var tone = front.clone().lerp(back, Math.pow(mix, 0.8));
    var layer = new Mesh(layerGeometry, new MeshStandardMaterial({
      color: tone, emissive: tone, emissiveIntensity: 0.62,
      roughness: 0.5, metalness: 0.1,
      transparent: k > 0, opacity: k === 0 ? 1 : 0.9 - mix * 0.35
    }));
    layer.position.z = -k * 0.036;
    mark.add(layer);
  }
  camera.add(mark);

  // Layout of the mark for the current screen and page.
  function placeMark(progress, aspect) {
    var home = page === "home";
    var portrait = aspect < 0.85;
    var sc, px, py, pz;
    if (home) {
      sc = portrait ? 3.4 : 5.6;
      px = portrait ? 0.4 : 3.1 - progress * 2.2;
      py = portrait ? 2.8 - progress * 2 : 0.15 + progress * 1.4;
      pz = -12 - progress * 10;
    } else {
      sc = portrait ? 1.9 : 2.7;
      px = portrait ? 1.7 : 4.8;
      py = portrait ? 3.3 : 1.7;
      pz = -12;
    }
    return { sc: sc, px: px, py: py, pz: pz };
  }

  var pointer = { x: 0, y: 0, sx: 0, sy: 0 };
  window.addEventListener("pointermove", function (event) {
    if (event.pointerType === "touch") { return; }
    pointer.x = (event.clientX / window.innerWidth) * 2 - 1;
    pointer.y = (event.clientY / window.innerHeight) * 2 - 1;
  }, { passive: true });

  var menuTarget = 0, menuMix = 0;
  window.addEventListener("nuvont:menu", function (event) {
    menuTarget = event.detail && event.detail.open ? 1 : 0;
    if (reduced) { menuMix = menuTarget; draw(); }
  });

  function scrollProgress() {
    var room = document.documentElement.scrollHeight - window.innerHeight;
    return room > 0 ? MathUtils.clamp(window.scrollY / room, 0, 1) : 0;
  }

  function ease(t) { return t * t * (3 - 2 * t); }

  var travel = leg[0];
  var clock = 0;

  function aim(t, spin) {
    var u = ease(MathUtils.clamp(t, 0, 1));
    var zz = MathUtils.lerp(34, -330, u);
    var yy = MathUtils.lerp(9, 74, Math.pow(u, 1.25));
    var xx = center(zz) * 0.7;
    var lz = zz - 46;
    camera.position.set(xx, yy, zz);
    camera.lookAt(center(lz) * 0.7 + spin * 40, yy * 0.55 + 6, lz);
  }

  function draw() {
    var progress = scrollProgress();
    var aspect = window.innerWidth / Math.max(window.innerHeight, 1);
    var wanted = reduced ? leg[0] : MathUtils.lerp(leg[0], leg[1], progress);
    var spin = menuMix * 0.55;
    aim(reduced ? wanted : travel, spin);
    camera.position.x += Math.sin(clock * 0.21) * 0.35 + pointer.sx * 1.4;
    camera.position.y += Math.cos(clock * 0.17) * 0.25 - pointer.sy * 0.8;

    var place = placeMark(progress, aspect);
    mark.scale.setScalar(place.sc * (1 + menuMix * 0.18));
    mark.position.set(place.px, place.py, place.pz);
    mark.rotation.y = (reduced ? -0.4 : -0.55 + Math.sin(clock * 0.35) * 0.35) + pointer.sx * 0.55 + menuMix * 0.7;
    mark.rotation.x = -pointer.sy * 0.28;
    mark.rotation.z = 0;

    if (!reduced) { motes.position.y = (clock * 0.7) % 6 - 3; }
    renderer.render(scene, camera);
    return wanted;
  }

  function resize() {
    var w = window.innerWidth, h = window.innerHeight;
    renderer.setSize(w, h, false);
    canvas.style.width = "100%";
    canvas.style.height = "100%";
    camera.aspect = w / h;
    camera.fov = w / h < 0.85 ? 66 : 56;
    camera.updateProjectionMatrix();
    draw();
  }
  window.addEventListener("resize", resize);

  var last = 0, frameGap = light ? 1000 / 30 : 1000 / 60 - 2;
  function loop(now) {
    requestAnimationFrame(loop);
    if (document.hidden) { return; }
    var delta = now - last;
    if (delta < frameGap) { return; }
    last = now;
    var dt = Math.min(delta / 1000, 0.1);
    clock += dt;
    pointer.sx += (pointer.x - pointer.sx) * (1 - Math.exp(-dt * 3));
    pointer.sy += (pointer.y - pointer.sy) * (1 - Math.exp(-dt * 3));
    menuMix += (menuTarget - menuMix) * (1 - Math.exp(-dt * 4));
    var wanted = MathUtils.lerp(leg[0], leg[1], scrollProgress());
    travel += (wanted - travel) * (1 - Math.exp(-dt * 3.2));
    draw();
  }

  canvas.addEventListener("webglcontextlost", function (event) {
    event.preventDefault();
    root.classList.remove("scene-on");
    root.classList.add("no-3d");
  });

  resize();
  root.classList.add("scene-on");
  if (!reduced) { requestAnimationFrame(loop); }
}());
