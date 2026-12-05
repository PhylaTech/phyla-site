// Impact page globe: the citation map drawn on a slowly turning sphere.
// Same marks as the flat map it replaces (faint land, hairline borders and graticule,
// olive dots sized by citations, dashed olive threads back to Madison), now as arcs.
// Intro: the first time the figure scrolls into view the camera sits close over Madison,
// the threads draw outward, the camera pulls back, and the globe eases into a slow spin.
// Colours are read from the page's CSS tokens and re-read when the theme changes.
// Loaded on demand by impact.html; it throws if WebGL is missing so the page can fall
// back to the flat d3 map.

import * as THREE from './vendor/three.module.min.js';

const DEG = Math.PI / 180;
const MADISON = { lat: 43.0731, lon: -89.4012 };
const SPIN = (2 * Math.PI) / 90;           // one turn every 90 seconds
const FOV = 30;
const FILL = 0.86;                          // globe diameter as a share of the figure's short side
const ARC_DRAW = 0.9;                       // seconds for one thread to draw out
const clamp01 = (x) => (x < 0 ? 0 : x > 1 ? 1 : x);
const easeOut = (p) => 1 - Math.pow(1 - p, 4); // close to the site's cubic-bezier(0.22, 1, 0.36, 1)
const smooth = (a, b, x) => { const t = clamp01((x - a) / (b - a)); return t * t * (3 - 2 * t); };

// Matches three's SphereGeometry, so the land texture lines up with the dots and lines.
function toVec(lat, lon, r = 1) {
  const phi = (lon + 180) * DEG, th = lat * DEG;
  return new THREE.Vector3(-Math.cos(phi) * Math.cos(th) * r, Math.sin(th) * r, Math.sin(phi) * Math.cos(th) * r);
}

// CSS colour (any syntax the browser knows) -> { color, alpha, css }
const probe = document.createElement('canvas').getContext('2d');
function readColor(el, name, fallback) {
  const raw = getComputedStyle(el).getPropertyValue(name).trim() || fallback;
  probe.fillStyle = '#000';
  probe.fillStyle = raw;
  const s = probe.fillStyle;
  if (s[0] === '#') return { color: new THREE.Color(s), alpha: 1, css: s };
  const m = s.match(/[\d.]+/g).map(Number);
  return { color: new THREE.Color(m[0] / 255, m[1] / 255, m[2] / 255), alpha: m[3] ?? 1, css: s };
}

const ARC_VERT = /* glsl */`
  attribute float aT; attribute float aLen; attribute float aDelay; attribute float aPhase;
  varying float vT; varying float vLen; varying float vDelay; varying float vPhase;
  void main() {
    vT = aT; vLen = aLen; vDelay = aDelay; vPhase = aPhase;
    gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
  }`;
const ARC_FRAG = /* glsl */`
  uniform vec3 uColor; uniform float uOpacity; uniform float uClock; uniform float uDraw;
  varying float vT; varying float vLen; varying float vDelay; varying float vPhase;
  void main() {
    float p = clamp((uDraw - vDelay) / ${ARC_DRAW.toFixed(2)}, 0.0, 1.0);
    p = 1.0 - pow(1.0 - p, 3.0);
    if (vT > p) discard;
    float dash = step(fract(vLen * 30.0 + vPhase - uClock * 0.55), 0.38);
    float head = (1.0 - step(0.999, p)) * smoothstep(p - 0.12, p, vT);
    float a = uOpacity * max(dash, head);
    if (a < 0.01) discard;
    gl_FragColor = vec4(uColor, a);
  }`;

const DOT_VERT = /* glsl */`
  attribute float aDelay; attribute float aIndex;
  uniform float uDraw; uniform float uHover;
  varying vec2 vUv; varying float vA; varying float vHot;
  void main() {
    vUv = uv * 2.0 - 1.0;
    float p = clamp((uDraw - aDelay) / 0.45, 0.0, 1.0);
    float s = (1.0 - pow(1.0 - p, 3.0)) * (1.0 + 0.3 * sin(p * 3.14159));
    vA = p;
    vHot = 1.0 - step(0.5, abs(aIndex - uHover));
    gl_Position = projectionMatrix * modelViewMatrix * instanceMatrix * vec4(position.xy * s, 0.0, 1.0);
  }`;
const DOT_FRAG = /* glsl */`
  uniform vec3 uColor; uniform float uFill;
  varying vec2 vUv; varying float vA; varying float vHot;
  void main() {
    float d = length(vUv);
    float aa = fwidth(d);
    if (d > 1.0 + aa) discard;
    float edge = 1.0 - smoothstep(1.0 - aa, 1.0 + aa, d);
    float rimW = max(aa * 1.4, 0.12);
    float rim = smoothstep(1.0 - rimW - aa, 1.0 - rimW, d);
    float fill = mix(uFill, 0.92, vHot);
    float a = mix(fill, 1.0, rim) * edge * vA;
    if (a < 0.01) discard;
    gl_FragColor = vec4(uColor, a);
  }`;

const PULSE_VERT = /* glsl */`
  attribute float aPhase; attribute float aGrow; attribute float aDelay;
  uniform float uClock; uniform float uDraw; uniform float uOn;
  varying vec2 vUv; varying float vA;
  void main() {
    float prog = fract(uClock / 2.6 + aPhase);
    vUv = uv * 2.0 - 1.0;
    vA = (1.0 - prog) * 0.5 * uOn * step(aDelay, uDraw);
    gl_Position = projectionMatrix * modelViewMatrix * instanceMatrix * vec4(position.xy * (1.0 + prog * aGrow), 0.0, 1.0);
  }`;
const PULSE_FRAG = /* glsl */`
  uniform vec3 uColor;
  varying vec2 vUv; varying float vA;
  void main() {
    float d = length(vUv);
    float aa = fwidth(d);
    float ring = 1.0 - smoothstep(aa * 0.6, aa * 1.6, abs(d - (1.0 - aa * 1.2)));
    float a = ring * vA;
    if (a < 0.01) discard;
    gl_FragColor = vec4(uColor, a);
  }`;

/**
 * Mount the globe in `container` (a positioned element).
 * opts: institutions [{name, lat, lon, citations}], world (world-atlas topojson or null),
 *       d3, topojson, reduceMotion, tooltip (element), labelledBy (id), land (bool, default true)
 * Returns { replay(), refreshColors(), setLand(bool), destroy() }.
 */
export function mountGlobe(container, opts) {
  const { institutions = [], world = null, d3, topojson, tooltip = null, labelledBy } = opts;
  let reduce = !!opts.reduceMotion;
  let showLand = opts.land !== false;

  // Colour management off: CSS hex values go straight to the screen, and alpha blends
  // the way the 2D map's SVG did.
  THREE.ColorManagement.enabled = false;
  let renderer;
  try {
    renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true, powerPreference: 'low-power' });
  } catch (e) {
    throw new Error('WebGL unavailable');
  }
  renderer.outputColorSpace = THREE.LinearSRGBColorSpace;
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
  renderer.setClearColor(0x000000, 0);
  const canvas = renderer.domElement;
  canvas.className = 'globe-canvas';
  canvas.setAttribute('role', 'img');
  if (labelledBy) canvas.setAttribute('aria-labelledby', labelledBy);
  container.appendChild(canvas);

  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(FOV, 2, 0.1, 30);
  const globe = new THREE.Group();
  scene.add(globe);

  // ── Sphere with the land drawn into its texture ──
  const texCanvas = document.createElement('canvas');
  const texW = Math.min(renderer.capabilities.maxTextureSize, 2048);
  texCanvas.width = texW; texCanvas.height = texW / 2;
  const texture = new THREE.CanvasTexture(texCanvas);
  texture.anisotropy = Math.min(4, renderer.capabilities.getMaxAnisotropy());
  const sphere = new THREE.Mesh(new THREE.SphereGeometry(1, 96, 64), new THREE.MeshBasicMaterial({ map: texture }));
  globe.add(sphere);

  const land = world && topojson ? topojson.feature(world, world.objects.land) : null;
  const borders = world && topojson ? topojson.mesh(world, world.objects.countries) : null;

  // ── Hairlines: borders and coastlines, graticule ──
  function lineGeometry(multiLines, r, stepRad) {
    const pts = [];
    for (const line of multiLines) {
      for (let i = 0; i < line.length - 1; i++) {
        const a = line[i], b = line[i + 1];
        const dist = d3.geoDistance(a, b);
        const n = Math.max(1, Math.ceil(dist / stepRad));
        const interp = n > 1 ? d3.geoInterpolate(a, b) : null;
        let prev = a;
        for (let k = 1; k <= n; k++) {
          const next = k === n ? b : interp(k / n);
          const p = toVec(prev[1], prev[0], r), q = toVec(next[1], next[0], r);
          pts.push(p.x, p.y, p.z, q.x, q.y, q.z);
          prev = next;
        }
      }
    }
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.Float32BufferAttribute(pts, 3));
    return g;
  }
  const lineMat = () => new THREE.LineBasicMaterial({ transparent: true, depthWrite: false });
  const graticule = new THREE.LineSegments(
    lineGeometry(d3.geoGraticule10().coordinates, 1.0006, 2 * DEG), lineMat());
  globe.add(graticule);
  let borderLines = null;
  if (borders) {
    borderLines = new THREE.LineSegments(lineGeometry(borders.coordinates, 1.001, 1.5 * DEG), lineMat());
    globe.add(borderLines);
  }

  // Limb: a hairline circle on the silhouette, so the globe reads against the paper.
  const limbPts = [];
  for (let i = 0; i < 128; i++) { const a = (i / 128) * Math.PI * 2; limbPts.push(Math.cos(a), Math.sin(a), 0); }
  const limbGeo = new THREE.BufferGeometry();
  limbGeo.setAttribute('position', new THREE.Float32BufferAttribute(limbPts, 3));
  const limb = new THREE.LineLoop(limbGeo, new THREE.LineBasicMaterial({ transparent: true, depthTest: false, depthWrite: false }));
  limb.renderOrder = 5;
  scene.add(limb);

  // ── Institutions ──
  const insts = institutions.filter((d) => Number.isFinite(d.lat) && Number.isFinite(d.lon));
  const maxCit = Math.max(1, ...insts.map((d) => d.citations || 0));
  const rOf = (c) => d3.scaleSqrt().domain([1, maxCit]).range([0.011, 0.06])(Math.max(1, c || 1));
  const home = toVec(MADISON.lat, MADISON.lon);

  // Threads from Madison: great circles lifted into arcs, all in one draw call.
  // Each thread gets its own dash phase, so neighbouring threads don't line their dashes up.
  const arcPos = [], arcT = [], arcLen = [], arcDelay = [], arcPhase = [];
  let seed = 7;
  const rand = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
  const arrival = new Map();
  insts.forEach((d) => {
    const b = toVec(d.lat, d.lon);
    const w = home.angleTo(b);
    if (w < 1.2 * DEG) { arrival.set(d, 0.2); return; }
    const delay = 0.35 + 1.5 * (w / Math.PI);
    arrival.set(d, delay + ARC_DRAW);
    const h = 0.02 + 0.2 * (w / Math.PI);
    const n = Math.max(12, Math.ceil((w / Math.PI) * 96));
    const sinW = Math.sin(w);
    const at = (t) => {
      const p = home.clone().multiplyScalar(Math.sin((1 - t) * w) / sinW)
        .add(b.clone().multiplyScalar(Math.sin(t * w) / sinW));
      return p.multiplyScalar(1 + h * Math.sin(Math.PI * t));
    };
    const phase = rand();
    let prev = at(0), len = 0;
    for (let i = 1; i <= n; i++) {
      const t = i / n, next = at(t), seg = prev.distanceTo(next);
      arcPos.push(prev.x, prev.y, prev.z, next.x, next.y, next.z);
      arcT.push((i - 1) / n, t);
      arcLen.push(len, len + seg);
      arcDelay.push(delay, delay);
      arcPhase.push(phase, phase);
      len += seg; prev = next;
    }
  });
  const arcGeo = new THREE.BufferGeometry();
  arcGeo.setAttribute('position', new THREE.Float32BufferAttribute(arcPos, 3));
  arcGeo.setAttribute('aT', new THREE.Float32BufferAttribute(arcT, 1));
  arcGeo.setAttribute('aLen', new THREE.Float32BufferAttribute(arcLen, 1));
  arcGeo.setAttribute('aDelay', new THREE.Float32BufferAttribute(arcDelay, 1));
  arcGeo.setAttribute('aPhase', new THREE.Float32BufferAttribute(arcPhase, 1));
  const arcUniforms = { uColor: { value: new THREE.Color() }, uOpacity: { value: 0.32 }, uClock: { value: 0 }, uDraw: { value: 0 } };
  const arcs = new THREE.LineSegments(arcGeo, new THREE.ShaderMaterial({
    vertexShader: ARC_VERT, fragmentShader: ARC_FRAG, uniforms: arcUniforms,
    transparent: true, depthWrite: false,
  }));
  arcs.renderOrder = 2;
  globe.add(arcs);

  // Dots: one quad per institution laid flat on the surface, drawn as a disc with a rim.
  // Biggest first so small dots sit on top of large ones.
  const order = insts.slice().sort((a, b) => (b.citations || 0) - (a.citations || 0));
  const quad = new THREE.PlaneGeometry(2, 2);
  const dotGeo = quad.clone();
  dotGeo.setAttribute('aDelay', new THREE.InstancedBufferAttribute(new Float32Array(order.map((d) => arrival.get(d))), 1));
  dotGeo.setAttribute('aIndex', new THREE.InstancedBufferAttribute(new Float32Array(order.map((_, i) => i)), 1));
  const dotUniforms = { uColor: { value: new THREE.Color() }, uFill: { value: 0.55 }, uDraw: { value: 0 }, uHover: { value: -1 } };
  const dots = new THREE.InstancedMesh(dotGeo, new THREE.ShaderMaterial({
    vertexShader: DOT_VERT, fragmentShader: DOT_FRAG, uniforms: dotUniforms,
    transparent: true, depthWrite: false,
  }), order.length);
  const m4 = new THREE.Matrix4(), q = new THREE.Quaternion(), zAxis = new THREE.Vector3(0, 0, 1);
  const place = (d, r, lift) => {
    const n = toVec(d.lat, d.lon);
    q.setFromUnitVectors(zAxis, n);
    return m4.compose(n.clone().multiplyScalar(lift), q, new THREE.Vector3(r, r, r));
  };
  order.forEach((d, i) => dots.setMatrixAt(i, place(d, rOf(d.citations), 1.003)));
  dots.renderOrder = 3;
  globe.add(dots);

  // Pulse rings on the busiest institutions, as on the flat map.
  const busy = order.filter((d) => (d.citations || 0) >= 10);
  const pulseGeo = quad.clone();
  pulseGeo.setAttribute('aPhase', new THREE.InstancedBufferAttribute(new Float32Array(busy.map((_, i) => ((i * 0.3) % 2.6) / 2.6)), 1));
  pulseGeo.setAttribute('aGrow', new THREE.InstancedBufferAttribute(new Float32Array(busy.map((d) => 0.04 / rOf(d.citations))), 1));
  pulseGeo.setAttribute('aDelay', new THREE.InstancedBufferAttribute(new Float32Array(busy.map((d) => arrival.get(d) + 0.4)), 1));
  const pulseUniforms = { uColor: { value: new THREE.Color() }, uClock: { value: 0 }, uDraw: { value: 0 }, uOn: { value: reduce ? 0 : 1 } };
  const pulses = new THREE.InstancedMesh(pulseGeo, new THREE.ShaderMaterial({
    vertexShader: PULSE_VERT, fragmentShader: PULSE_FRAG, uniforms: pulseUniforms,
    transparent: true, depthWrite: false,
  }), Math.max(1, busy.length));
  busy.forEach((d, i) => pulses.setMatrixAt(i, place(d, rOf(d.citations), 1.002)));
  pulses.count = busy.length;
  pulses.renderOrder = 3;
  globe.add(pulses);

  // ── Colours from the page's tokens ──
  function refreshColors() {
    const paper = readColor(container, '--paper-pale', '#f8f9f4');
    const olive = readColor(container, '--olive', '#5e6b43');
    const hair = readColor(container, '--viz-hairline', 'rgba(92,84,76,0.22)');
    const faint = readColor(container, '--viz-hairline-faint', 'rgba(92,84,76,0.10)');
    const strong = readColor(container, '--ink-hairline-strong', 'rgba(92,84,76,0.32)');

    const ctx = texCanvas.getContext('2d');
    ctx.fillStyle = paper.css;
    ctx.fillRect(0, 0, texCanvas.width, texCanvas.height);
    if (land && showLand) {
      const proj = d3.geoEquirectangular().scale(texCanvas.width / (2 * Math.PI)).translate([texCanvas.width / 2, texCanvas.height / 2]);
      ctx.beginPath();
      d3.geoPath(proj, ctx)(land);
      ctx.fillStyle = faint.css;
      ctx.fill();
    }
    texture.needsUpdate = true;

    graticule.material.color.copy(faint.color);
    graticule.material.opacity = faint.alpha;
    if (borderLines) {
      borderLines.material.color.copy(hair.color);
      borderLines.material.opacity = hair.alpha;
      borderLines.visible = showLand;
    }
    limb.material.color.copy(strong.color);
    limb.material.opacity = strong.alpha;
    arcUniforms.uColor.value.copy(olive.color);
    dotUniforms.uColor.value.copy(olive.color);
    pulseUniforms.uColor.value.copy(olive.color);
    dirty = true;
  }

  // ── Camera: close over Madison, then pulled back to frame the whole globe ──
  const baseYaw = -Math.atan2(home.x, home.z);
  let width = 1, height = 1, dNear = 2, dFar = 4.5;
  function resize() {
    width = Math.max(1, container.clientWidth);
    height = Math.max(1, container.clientHeight);
    renderer.setSize(width, height, false);
    camera.aspect = width / height;
    camera.updateProjectionMatrix();
    const halfV = (FOV / 2) * DEG;
    const halfH = Math.atan(Math.tan(halfV) * camera.aspect);
    const half = Math.min(halfV, halfH);
    dFar = 1 / Math.sin(FILL * half);
    dNear = 1 + 0.26 / Math.tan(half);
    dirty = true;
  }

  // ── State ──
  let t = 0;            // seconds since the intro started
  let started = false;
  let spin = 0, spinVel = 0, dragVel = 0;
  let clock = 0, last = 0, raf = 0, inView = false, visible = false, dirty = true;
  let hover = -1, dragging = false, dragX = 0, dragT = 0, moved = 0;
  let wall = 0, idleUntil = 0, curDist = 4;  // wall: seconds rendered; auto-spin waits until idleUntil after a drag

  function frame(dt) {
    if (started) t += dt;
    const p = easeOut(clamp01((t - 0.5) / 2.6));
    const dist = dNear + (dFar - dNear) * p;
    curDist = dist;
    wall += dt;
    const el = (MADISON.lat + (18 - MADISON.lat) * p) * DEG;
    camera.position.set(0, Math.sin(el) * dist, Math.cos(el) * dist);
    camera.lookAt(0, 0, 0);

    if (!reduce) {
      const resting = hover >= 0 || dragging || wall < idleUntil;
      const target = resting ? 0 : SPIN * smooth(2.0, 4.2, t);
      spinVel += (target - spinVel) * Math.min(1, dt * 2.5);
      clock += dt;
    }
    spin += spinVel * dt;
    if (!dragging) spin += dragVel * dt;
    dragVel *= Math.pow(0.12, dt);   // a flick coasts to a stop, like a desk globe
    if (Math.abs(dragVel) < 1e-4) dragVel = 0;
    globe.rotation.y = baseYaw + spin;

    // Silhouette circle for a perspective camera at this distance.
    const dir = camera.position.clone().normalize();
    limb.position.copy(dir).multiplyScalar(1 / dist);
    const rr = Math.sqrt(1 - 1 / (dist * dist)) * 1.001;
    limb.scale.set(rr, rr, rr);
    limb.lookAt(camera.position);

    arcUniforms.uDraw.value = dotUniforms.uDraw.value = pulseUniforms.uDraw.value = t;
    arcUniforms.uClock.value = pulseUniforms.uClock.value = clock;
    dotUniforms.uHover.value = hover;
    renderer.render(scene, camera);
    dirty = false;
  }

  const animating = () => !reduce || dirty || dragging || dragVel !== 0;
  function loop(now) {
    raf = 0;
    if (!visible) return;
    const dt = last ? Math.min(0.05, (now - last) / 1000) : 0;
    last = now;
    if (animating()) frame(dt);
    raf = requestAnimationFrame(loop);
  }
  function run() { if (!raf && visible) { last = 0; raf = requestAnimationFrame(loop); } }

  // Start the intro the first time most of the figure is on screen; render only while visible.
  const seen = new IntersectionObserver((entries) => {
    for (const e of entries) {
      inView = e.isIntersecting;
      visible = inView && !document.hidden;
      if (e.isIntersecting && e.intersectionRatio >= 0.4 && !started) {
        started = true;
        if (reduce) t = 99;
      }
      if (visible) run();
    }
  }, { threshold: [0, 0.4] });
  seen.observe(container);
  const onVis = () => { visible = inView && !document.hidden; if (visible) { dirty = true; run(); } };
  document.addEventListener('visibilitychange', onVis);

  const sized = new ResizeObserver(() => { resize(); run(); });
  sized.observe(container);

  // Theme: the toggle sets data-theme on <html>; "system" follows the media query.
  const themeObs = new MutationObserver(() => requestAnimationFrame(refreshColors));
  themeObs.observe(document.documentElement, { attributes: true, attributeFilter: ['data-theme', 'class'] });
  const darkQuery = window.matchMedia('(prefers-color-scheme: dark)');
  const onScheme = () => refreshColors();
  darkQuery.addEventListener('change', onScheme);

  // ── Hover tooltips, and drag to turn the globe on its fixed pole axis ──
  // Like a desk globe: only side-to-side movement counts, and it turns the globe about the
  // north-south axis. The axis never tilts. The point under the pointer follows it.
  const ray = new THREE.Raycaster();
  const ndc = new THREE.Vector2();
  function pick(clientX, clientY) {
    const rect = canvas.getBoundingClientRect();
    ndc.set(((clientX - rect.left) / rect.width) * 2 - 1, -((clientY - rect.top) / rect.height) * 2 + 1);
    ray.setFromCamera(ndc, camera);
    const ground = ray.intersectObject(sphere)[0];
    const limit = ground ? ground.distance + 0.01 : Infinity;
    const hits = ray.intersectObject(dots).filter((h) => h.distance <= limit && dotUniforms.uDraw.value >= arrival.get(order[h.instanceId]));
    if (!hits.length) return -1;
    // Smallest dot under the pointer wins, so small institutions near big ones stay reachable.
    hits.sort((a, b) => rOf(order[a.instanceId].citations) - rOf(order[b.instanceId].citations));
    return hits[0].instanceId;
  }
  function showTip(i, clientX, clientY) {
    if (!tooltip) return;
    if (i < 0) { tooltip.style.opacity = '0'; return; }
    const d = order[i];
    tooltip.textContent = '';
    const title = document.createElement('div'); title.className = 'tt-title';
    title.textContent = String(d.name || '').replace(/<[^>]+>/g, '');
    const field = document.createElement('div'); field.className = 'tt-field';
    field.textContent = d.citations + ' citing work' + (d.citations === 1 ? '' : 's');
    tooltip.append(title, field);
    const rect = container.getBoundingClientRect();
    const x = Math.min(clientX - rect.left + 12, rect.width - tooltip.offsetWidth - 8);
    tooltip.style.left = Math.max(8, x) + 'px';
    tooltip.style.top = Math.max(8, clientY - rect.top - 10) + 'px';
    tooltip.style.opacity = '1';
  }
  function setHover(i, x, y) {
    if (i !== hover) dirty = true;
    hover = i;
    canvas.style.cursor = dragging ? 'grabbing' : i >= 0 ? 'pointer' : 'grab';
    showTip(i, x, y);
  }
  // Radians of turn per pixel of drag: one over the globe's on-screen radius.
  function radPerPx() {
    const halfV = (FOV / 2) * DEG;
    const rPx = (height / 2) * Math.tan(Math.asin(1 / curDist)) / Math.tan(halfV);
    return 1 / Math.max(60, rPx);
  }
  canvas.addEventListener('pointermove', (e) => {
    if (dragging) {
      const dx = e.clientX - dragX;
      const now = performance.now();
      const dts = Math.max(0.008, (now - dragT) / 1000);
      dragX = e.clientX; dragT = now; moved += Math.abs(dx);
      const a = dx * radPerPx();
      spin += a;
      dragVel = dragVel * 0.6 + (a / dts) * 0.4;   // smoothed, so the release speed is the flick speed
      dirty = true;
      return;
    }
    if (e.pointerType === 'mouse') setHover(pick(e.clientX, e.clientY), e.clientX, e.clientY);
  });
  canvas.addEventListener('pointerdown', (e) => {
    if (e.button !== undefined && e.button !== 0) return;
    moved = 0;
    dragging = true; dragX = e.clientX; dragT = performance.now(); dragVel = 0; spinVel = 0;
    canvas.setPointerCapture(e.pointerId);
    setHover(-1, 0, 0);
    run();
  });
  const endDrag = (e) => {
    if (dragging) {
      dragging = false;
      canvas.style.cursor = 'grab';
      if (performance.now() - dragT > 80) dragVel = 0;   // held still before letting go: no coast
      idleUntil = wall + 3;                               // leave the chosen region in view a moment
    }
    // A tap (touch) or a click without a drag shows that institution.
    if (e.type === 'pointerup' && moved < 6) {
      const i = pick(e.clientX, e.clientY);
      setHover(i, e.clientX, e.clientY);
    }
  };
  // Keyboard: left and right arrows turn the globe when it has focus.
  canvas.tabIndex = 0;
  canvas.addEventListener('keydown', (e) => {
    if (e.key !== 'ArrowLeft' && e.key !== 'ArrowRight') return;
    e.preventDefault();
    dragVel += (e.key === 'ArrowLeft' ? -1 : 1) * 1.2;
    idleUntil = wall + 3;
    dirty = true; run();
  });
  canvas.addEventListener('pointerup', endDrag);
  canvas.addEventListener('pointercancel', endDrag);
  canvas.addEventListener('pointerleave', (e) => { if (!dragging && e.pointerType === 'mouse') setHover(-1, 0, 0); });
  canvas.style.cursor = 'grab';

  resize();
  refreshColors();
  frame(0);

  return {
    replay() {
      t = 0; spin = 0; spinVel = 0; dragVel = 0; started = true;
      if (reduce) t = 99;
      dirty = true; run();
    },
    setReduceMotion(on) {
      reduce = !!on;
      pulseUniforms.uOn.value = reduce ? 0 : 1;
      if (reduce) { t = Math.max(t, 99); spinVel = 0; }
      dirty = true; run();
    },
    setLand(on) { showLand = !!on; refreshColors(); run(); },
    refreshColors() { refreshColors(); run(); },
    destroy() {
      cancelAnimationFrame(raf);
      seen.disconnect(); sized.disconnect(); themeObs.disconnect();
      darkQuery.removeEventListener('change', onScheme);
      document.removeEventListener('visibilitychange', onVis);
      renderer.dispose();
      canvas.remove();
    },
  };
}
