// 3D pictures of the real-life scenes. life.py decides what happens and when; this file only draws the
// state it is given, so the maths and the simulations live in one place.
import * as THREE from 'three';
import {RoomEnvironment} from 'three/addons/environments/RoomEnvironment.js';
import {EffectComposer} from 'three/addons/postprocessing/EffectComposer.js';
import {RenderPass} from 'three/addons/postprocessing/RenderPass.js';
import {UnrealBloomPass} from 'three/addons/postprocessing/UnrealBloomPass.js';
import {ShaderPass} from 'three/addons/postprocessing/ShaderPass.js';
import {OutputPass} from 'three/addons/postprocessing/OutputPass.js';
import {RoundedBoxGeometry} from 'three/addons/geometries/RoundedBoxGeometry.js';

// a touch of noise before rounding to 8 bits: smooth dark walls would show rings otherwise
const grain = {uniforms: {tDiffuse: {value: null}}, vertexShader: 'varying vec2 u; void main() { u = uv; gl_Position = vec4(position.xy, 0., 1.); }',
  fragmentShader: `uniform sampler2D tDiffuse; varying vec2 u;
    void main() { vec4 c = texture2D(tDiffuse, u); gl_FragColor = vec4(c.rgb + (fract(sin(dot(gl_FragCoord.xy, vec2(12.9898, 78.233))) * 43758.5453) - .5) / 90., 1.); }`};

const q = new URLSearchParams(location.search), W = +q.get('w'), H = +q.get('h'), tall = H > W;
const R = new THREE.WebGLRenderer({antialias: true, preserveDrawingBuffer: true});
R.setSize(W, H);
R.shadowMap.enabled = true;
R.shadowMap.type = THREE.PCFShadowMap;
R.toneMapping = THREE.ACESFilmicToneMapping;
document.body.append(R.domElement);
const roomLight = new THREE.PMREMGenerator(R).fromScene(new RoomEnvironment(), 0.04).texture;

let S, cam, composer, paint;
let seed = 7;
const rnd = () => (seed = seed * 16807 % 2147483647) / 2147483647;  // same picture every render
const clamp = t => Math.min(1, Math.max(0, t)), ease = t => (t = clamp(t), t * t * (3 - 2 * t));
const lerp = (a, b, t) => a + (b - a) * t;
const std = (color, o = {}) => new THREE.MeshStandardMaterial({color, roughness: .55, metalness: .05, ...o});
const put = (parent, geo, mat, x = 0, y = 0, z = 0) => {
  const m = new THREE.Mesh(geo, mat);
  m.position.set(x, y, z);
  m.castShadow = m.receiveShadow = true;
  parent.add(m);
  return m;
};
function label(text, color, size = 74, font = 'bold') {
  const c = document.createElement('canvas');
  c.width = c.height = 128;
  const g = c.getContext('2d');
  Object.assign(g, {fillStyle: color, font: `${font} ${size}px sans-serif`, textAlign: 'center', textBaseline: 'middle'});
  g.fillText(text, 64, 68);
  const t = new THREE.CanvasTexture(c);
  t.colorSpace = THREE.SRGBColorSpace;
  t.anisotropy = 8;
  return t;
}

function begin(fov, bloom = [.38, .5, .8]) {
  S = new THREE.Scene();
  S.background = new THREE.Color('#05070b');
  S.environment = roomLight;
  S.environmentIntensity = .3;
  cam = new THREE.PerspectiveCamera(fov, W / H, .1, 160);
  composer = new EffectComposer(R, new THREE.WebGLRenderTarget(W, H, {type: THREE.HalfFloatType, samples: 4}));
  composer.addPass(new RenderPass(S, cam));
  const glow = new UnrealBloomPass(new THREE.Vector2(W, H), ...bloom);
  composer.addPass(glow);
  glow.setSize(W / 2, H / 2);  // addPass resets it to full size; a blur looks the same at half and renders much faster
  composer.addPass(new OutputPass());
  composer.addPass(new ShaderPass(grain));
}

// ---------------- glass bridge ----------------

// the channel's character: a cream robot with a screen for a face (the same one as in samples/lock), facing -z
function person() {
  const g = new THREE.Group(), body = new THREE.Group();
  const suit = std('#c9bda6', {roughness: .4}), dark = std('#3a3f49', {roughness: .5}), accent = std('#d9631a', {roughness: .4});
  const black = std('#05060a', {roughness: .15}), lit = std('#000', {emissive: '#8feaff', emissiveIntensity: 1.3});
  g.add(body);
  put(body, new RoundedBoxGeometry(.46, .66, .34, 6, .15), suit, 0, .27, 0);
  put(body, new RoundedBoxGeometry(.14, .14, .04, 4, .02), accent, 0, .38, -.165);
  const head = new THREE.Group();
  head.position.y = .74;
  body.add(head);
  put(head, new THREE.CylinderGeometry(.06, .07, .12, 14), dark, 0, -.1, 0);
  put(head, new RoundedBoxGeometry(.5, .38, .36, 6, .11), suit, 0, .12, 0);
  put(head, new RoundedBoxGeometry(.4, .27, .06, 5, .03), black, 0, .12, -.165);
  for (const s of [-1, 1]) {
    put(head, new THREE.CapsuleGeometry(.03, .045, 6, 12), lit, s * .085, .14, -.19);
    put(head, new RoundedBoxGeometry(.05, .14, .14, 4, .025), accent, s * .26, .12, 0);
  }
  put(head, new THREE.CylinderGeometry(.01, .01, .12, 8), dark, 0, .36, 0);
  put(head, new THREE.SphereGeometry(.038, 16, 12), accent, 0, .43, 0);
  const limb = (x, y, r, l, mat, endGeo, endMat, endZ) => {
    const a = new THREE.Group(), b = new THREE.Group();
    a.position.set(x, y, 0);
    put(a, new THREE.CapsuleGeometry(r, l, 6, 14), mat, 0, -l / 2 - r * .4, 0);
    b.position.y = -l - r * .9;
    a.add(b);
    put(b, new THREE.CapsuleGeometry(r * .88, l, 6, 14), mat, 0, -l / 2 - r * .3, 0);
    put(b, endGeo, endMat, 0, -l - r, endZ);
    body.add(a);
    return [a, b];
  };
  const hand = new THREE.SphereGeometry(.068, 14, 10), shoe = new RoundedBoxGeometry(.15, .1, .28, 3, .045);
  const arms = [-1, 1].map(s => limb(s * .285, .47, .055, .22, dark, hand, accent, 0));
  const legs = [-1, 1].map(s => limb(s * .115, -.02, .085, .28, dark, shoe, accent, -.05));
  return {g, body, head, arms, legs};
}

function pose(P, p, t) {
  // p: x, y, z in bridge units, u: progress of the current hop, jump: 0..1 height, turn: tumbling, op: 0 = gone
  const fly = p.y < 0 ? 0 : p.jump, fall = p.y < 0 ? 1 : 0, hop = p.u > 0 && p.u < 1;
  const crouch = hop ? Math.max(0, 1 - p.u / .18, 1 - (1 - p.u) / .18) * Math.min(1, p.u / .04) : 0;
  P.g.visible = p.y > -9;
  P.g.position.set(...at(p.x, p.y * (fall ? 1.6 : 2.0) + .04, p.z));
  P.g.rotation.set(-1.0 * p.turn * fall, hop ? -.35 * p.dir * ease(p.u / .3) * ease((1 - p.u) / .3) : 0, .35 * p.turn * fall);
  P.body.position.y = .98 - .24 * crouch + .012 * Math.sin(t * 2.6);
  P.body.rotation.x = -.34 * crouch - .16 * fly;
  const knee = .95 * crouch + .75 * fly;
  P.legs.forEach(([hip, shin], i) => {
    const s = i ? 1 : -1;
    hip.rotation.set(knee * .95 + fly * s * .35 + fall * Math.sin(t * 15 + i * 3) * .5, 0, s * .04);
    shin.rotation.x = -knee * 1.75 - fall * .6;
  });
  P.arms.forEach(([upper, fore], i) => {
    const s = i ? 1 : -1;
    upper.rotation.set(-crouch * .95 + fly * 1.9 + fall * 2.4, 0, s * (.13 + fly * .55 + fall * (.5 + .3 * Math.sin(t * 17 + i))));
    fore.rotation.x = .25 + crouch * .4 + fly * .35;
  });
  P.head.rotation.set(-.12, p.look * .6, 0);
}

const DZ = 1.9, LANE = 1.05 / .77;  // metres per step and per unit of sideways distance in life.py
const deep = z => z < 1 ? lerp(1.9, .5 - DZ, z) : .5 - z * DZ;
const at = (x, y, z) => [x * LANE, y, deep(z)];

function bridge({steps: n}) {
  begin(tall ? 58 : 42);
  S.fog = new THREE.FogExp2('#070b16', .03);
  const steel = std('#3d4452', {metalness: .7, roughness: .5}), len = n * DZ + 3, end = deep(n + 1);
  for (const x of [-2, -.12, .12, 2]) put(S, new THREE.BoxGeometry(.1, .16, len), steel, x, -.12, 1 - len / 2);
  const bulbs = new THREE.InstancedMesh(new THREE.SphereGeometry(.075, 16, 12),
    new THREE.MeshStandardMaterial({color: '#ffcf8a', emissive: '#ff9d2e', emissiveIntensity: 3.2}), 4 * n + 4);
  for (let i = 0; i < 2 * n + 2; i++) for (const s of [0, 1])
    bulbs.setMatrixAt(2 * i + s, new THREE.Matrix4().makeTranslation(s ? 2.12 : -2.12, .03, .3 - i * DZ / 2));
  S.add(bulbs);
  const deck = std('#4a2b1c', {roughness: .7}), lip = std('#f0a33a', {emissive: '#f0a33a', emissiveIntensity: .5});
  for (const [z, edge] of [[3.6, 1.1], [end - 1.9, end + .6]]) {
    put(S, new RoundedBoxGeometry(6, .5, 5, 4, .08), deck, 0, -.3, z);
    put(S, new THREE.BoxGeometry(6, .05, .07), lip, 0, -.02, edge);
  }
  const slab = new RoundedBoxGeometry(1.7, .07, 1.45, 3, .03), panes = {};
  const rimGeo = new THREE.EdgesGeometry(new THREE.BoxGeometry(1.7, .07, 1.45));
  for (let i = 1; i <= n; i++) for (const s of [-1, 1]) {
    const g = new THREE.Group();
    g.position.set(...at(.77 * s, 0, i));
    const m = put(g, slab, std('#5fb4f0', {roughness: .06, transparent: true, opacity: .32, envMapIntensity: 2.6}));
    m.castShadow = false;
    g.add(new THREE.LineSegments(rimGeo, new THREE.LineBasicMaterial({color: '#bfe6ff', transparent: true, opacity: .65})));
    S.add(g);
    panes[i + ',' + s] = {g, m: m.material};
  }
  const signs = [-1, 1].map(s => {
    const m = new THREE.Sprite(new THREE.SpriteMaterial({map: label('?', '#ffffff', 100), depthWrite: false, fog: false}));
    S.add(m);
    return [m, s];
  });
  const dust = new Float32Array(1500).map((_, i) => [(rnd() - .5) * 30, (rnd() - .4) * 14, 6 - rnd() * 45][i % 3]);
  const dustGeo = new THREE.BufferGeometry();
  dustGeo.setAttribute('position', new THREE.BufferAttribute(dust, 3));
  S.add(new THREE.Points(dustGeo, new THREE.PointsMaterial({color: '#9db8e8', size: .035, transparent: true, opacity: .5})));
  for (let i = 0; i < 9; i++) for (const s of [-1, 1]) {
    const h = !tall && s > 0 && i > 2 ? 5 : 9 + rnd() * 8,  // low where they would hide the far end from the side
      x = s * (8 + rnd() * 3), y = h / 2 - 9, z = 2 - i * 5;
    put(S, new THREE.BoxGeometry(1.4, h, 1.4), std('#141b2d', {roughness: .9}), x, y, z);
    put(S, new THREE.BoxGeometry(.05, h * .8, .05), new THREE.MeshBasicMaterial({color: i % 2 ? '#1d5a78' : '#7a4a16'}), x - s * .75, y, z + .7).castShadow = false;
  }
  S.add(new THREE.HemisphereLight('#6f8fd0', '#1a0f08', .55));
  const key = new THREE.SpotLight('#ffe2b8', 120, 60, .5, .6, 1.6), rim = new THREE.DirectionalLight('#58a8ff', 1.1);
  key.castShadow = true;
  key.shadow.mapSize.set(1024, 1024);
  key.shadow.bias = -.0004;
  rim.position.set(6, 5, -12);  // on the camera's side in the wide view, so the glass doesn't flash it back
  const flood = new THREE.DirectionalLight('#ffe2b8', .9);  // evens out the light when the whole bridge is in view
  flood.position.set(3, 10, 6);
  S.add(key, key.target, rim, flood);
  const P = person();
  S.add(P.g);
  const shards = [...Array(46)].map(() => {
    const sh = new THREE.Shape(), a = rnd() * 6.28, s = .09 + rnd() * .17, k = 3 + (rnd() * 2 | 0);
    for (let j = 0; j < k; j++) {
      const b = a + j / k * 6.28 + rnd() * .5, r = s * (.6 + rnd() * .7);
      sh[j ? 'lineTo' : 'moveTo'](Math.cos(b) * r, Math.sin(b) * r);
    }
    return {geo: new THREE.ExtrudeGeometry(sh, {depth: .03, bevelEnabled: false}), x: (rnd() - .5) * 1.6, z: (rnd() - .5) * 1.35,
      v: [(rnd() - .5) * 2.2, rnd() * 2.4, (rnd() - .5) * 2.2], r: [rnd() * 9 - 4, rnd() * 9 - 4]};
  });
  const shardMat = std('#8ccff5', {roughness: .05, transparent: true, opacity: .75, envMapIntensity: 2.2, emissive: '#2f7fb8', emissiveIntensity: .25, side: 2});
  const bursts = {};  // one set of shards per broken pane, made when first needed
  const blue = new THREE.Color('#5fb4f0'), glassGlow = new THREE.Color('#2a6fa8'), tint = new THREE.Color();

  paint = st => {
    const f = st.cam.z, over = st.cam.over;
    pose(P, st.p, st.t);
    for (const [m, s] of signs) m.material.opacity = st.marks, m.position.set(...at(.95 * s, .75 + .06 * Math.sin(st.t * 2 + s), 1));
    let shake = 0;
    for (const key_ in panes) {
      const {g, m} = panes[key_], [col, k] = st.glow[key_] || ['#5fb4f0', 0], since = st.broken[key_];
      tint.set(col);
      m.color.copy(blue).lerp(tint, k);
      m.emissive.copy(glassGlow).lerp(tint, k);
      m.emissiveIntensity = .18 + .5 * k;
      g.visible = since === undefined;
      const on = bursts[key_];
      if (since === undefined || since > 1.5) { if (on) on.visible = false; continue; }
      shake = Math.max(shake, Math.exp(-5 * since));
      if (!on) {
        bursts[key_] = new THREE.Group();
        for (const s of shards) put(bursts[key_], s.geo, shardMat).castShadow = false;
        bursts[key_].position.copy(g.position);
        S.add(bursts[key_]);
      }
      bursts[key_].visible = true;
      bursts[key_].children.forEach((m_, i) => {
        const {x, z, v, r} = shards[i];
        m_.position.set(x + v[0] * since, v[1] * since - 4.9 * since * since, z + v[2] * since);
        m_.rotation.set(1.57 + r[0] * since, r[1] * since, r[0] * since * .7);
      });
    }
    const sway = .5 * Math.sin(st.t * .3), cz = deep(f), L = n * DZ;
    const sx = .08 * shake * Math.sin(st.t * 71), sy = .08 * shake * Math.cos(st.t * 63);
    const near = {pos: [sway, tall ? 4.1 : 3.0, cz + (tall ? 5.4 : 5.1)], look: [0, tall ? .1 : .55, cz - 3.4]};
    const far = tall ? {pos: [sway * 2, .52 * L, .3 * L], look: [0, 0, -.33 * L]}
      : {pos: [.62 * L + sway * 2, .46 * L, .16 * L], look: [0, .07 * L, -.46 * L]};  // wide: seen from the side, so the bridge fills the frame
    const mix = i => k => lerp(near[k][i], far[k][i], over);
    cam.position.set(mix(0)('pos') + sx, mix(1)('pos') + sy, mix(2)('pos'));
    cam.lookAt(mix(0)('look'), mix(1)('look'), mix(2)('look'));
    S.fog.density = lerp(.03, .008, over);
    flood.intensity = lerp(.25, 1.3, over);
    key.position.set(2.5, 9, cz + 1.6);
    key.target.position.set(0, 0, cz - 4.4);
  };
}

// ---------------- objects in front of a wall, placed in the same coordinates as the flat scenes ----------------

const FRAME = tall ? 16 : 8, DIST = tall ? 30 : 18;

function wall() {
  begin(2 * Math.atan(FRAME / 2 / DIST) * 180 / Math.PI, [.22, .4, 1.05]);  // at z = 0 one unit here is one unit on screen
  cam.position.set(0, 0, DIST);
  cam.userData.far = DIST;
  const back = put(S, new THREE.PlaneGeometry(60, 60), std('#0a0f1c', {roughness: .95, envMapIntensity: .1}), 0, 0, -.9);
  back.castShadow = false;
  const key = new THREE.SpotLight('#ffe9cc', tall ? 840 : 430, 0, .62, .8, 1.7);
  key.position.set(-10, 13, DIST * .7);  // steep, so shiny faces don't mirror it
  key.castShadow = true;
  key.shadow.mapSize.set(2048, 2048);
  key.shadow.bias = -.0006;
  const rim = new THREE.DirectionalLight('#6aa8ff', .9);
  rim.position.set(8, 3, 3);
  S.add(key, rim, new THREE.HemisphereLight('#93a9d8', '#20140a', .55));
  return back;  // scenes whose things rest on the wall move it right behind them, so each shadow touches its owner
}

// puts o where it looks centred over (x, y) at any depth: perspective would push what is nearer away from the middle
const over = (o, x, y, z) => o.position.set(x * (1 - z / DIST), y * (1 - z / DIST), z);

function crowd({icon, n}) {
  const back = wall();
  const O = new THREE.Object3D(), tint = new THREE.Color();
  const mat = () => std('#ffffff', {roughness: .6});
  const parts = [];  // [mesh, x, y, z] in units of the figure's size
  const part = (geo, m, x, y, z) => {
    const mesh = new THREE.InstancedMesh(geo, m, n);
    mesh.castShadow = mesh.receiveShadow = true;
    mesh.frustumCulled = false;
    S.add(mesh);
    parts.push([mesh, x, y, z, m.userData.tinted !== false]);  // its own colour is multiplied by the group's
  };
  const plain = c => { const m = std(c); m.userData.tinted = false; return m; };
  if (icon === 'email') {
    part(new RoundedBoxGeometry(.96, .66, .12, 3, .05), mat(), 0, 0, 0);
    const v = new THREE.Shape([[-.44, .29], [.44, .29], [0, -.06]].map(p => new THREE.Vector2(...p)));
    part(new THREE.ExtrudeGeometry(v, {depth: .03, bevelEnabled: true, bevelSize: .015, bevelThickness: .015}), std('#a9a9a9'), 0, 0, .07);
  } else if (icon === 'box') {
    part(new RoundedBoxGeometry(.8, .55, .6, 3, .04), mat(), 0, -.14, 0);
    part(new RoundedBoxGeometry(.9, .2, .68, 3, .05), mat(), 0, .25, 0);
  } else {
    const legs = new THREE.CapsuleGeometry(.075, .2, 4, 10);
    part(new THREE.CapsuleGeometry(.21, .16, 6, 16), mat(), 0, -.05, 0);
    part(legs, mat(), -.085, -.36, 0);
    part(legs, mat(), .085, -.36, 0);
    part(new RoundedBoxGeometry(.4, .3, .28, 4, .09), plain('#c9bda6'), 0, .34, 0);
    part(new RoundedBoxGeometry(.32, .21, .06, 3, .03), plain('#05060a'), 0, .34, .125);
    for (const x of [-.07, .07]) part(new THREE.CapsuleGeometry(.024, .035, 4, 8), plain('#bdf3ff'), x, .355, .15);
  }
  paint = st => {
    back.position.z = -.35 * Math.min(...st.items.map(q => q[2]));
    st.items.forEach(([x, y, size, color, walk], i) => {
      tint.set(color);
      for (const [mesh, dx, dy, dz, tinted] of parts) {
        const lean = walk * .16 * Math.sin(st.t * 11 + i);
        O.position.set(x + size * (dx * Math.cos(lean) - dy * Math.sin(lean)), y + size * (dy * Math.cos(lean) + dx * Math.sin(lean)), size * dz);
        O.rotation.set(0, icon === 'person' ? .25 * Math.sin(i * 1.7) : 0, lean);
        O.scale.setScalar(size);
        O.updateMatrix();
        mesh.setMatrixAt(i, O.matrix);
        if (tinted) mesh.setColorAt(i, tint);
      }
    });
    for (const [mesh, , , , tinted] of parts) {
      mesh.instanceMatrix.needsUpdate = true;
      if (tinted) mesh.instanceColor.needsUpdate = true;
    }
  };
}

function coins({n}) {
  const back = wall();
  const lamp = S.children.find(o => o.isSpotLight), high = tall ? 20 : 13;  // high enough that no coin mirrors it
  lamp.position.set(0, high, DIST);  // as far away as the camera, so a tossed coin's shadow can stay exactly on its circle
  lamp.intensity *= tall ? 1.67 : 1.13;
  const gold = std('#e0922a', {metalness: .6, roughness: .5, envMapIntensity: 2}), silver = std('#98a3b4', {metalness: .6, roughness: .5, envMapIntensity: 2});
  const face = (t, m) => new THREE.MeshStandardMaterial({map: label(t, '#1a1206'), transparent: true, roughness: .5});
  const H_ = face('H'), T_ = face('T'), all = [...Array(n)].map(() => {
    const g = new THREE.Group();
    const half = (mat, letter, s) => {
      put(g, new THREE.CylinderGeometry(1, 1, .09, 48), mat, 0, 0, s * .045).rotation.x = Math.PI / 2;
      put(g, new THREE.TorusGeometry(.93, .06, 12, 48), mat, 0, 0, s * .09);
      const l = put(g, new THREE.PlaneGeometry(1.25, 1.25), letter, 0, 0, s * .1);
      l.castShadow = false;
      if (s < 0) l.rotation.x = Math.PI;
    };
    half(gold, H_, 1);
    half(silver, T_, -1);
    S.add(g);
    const ring = put(S, new THREE.TorusGeometry(1, .02, 8, 48), std('#3a4252'));
    return {g, ring};
  });
  paint = st => st.items.forEach(([x, y, r, angle, lift, shown], i) => {
    const {g, ring} = all[i];
    g.visible = !!shown;
    back.position.z = -.16 * r;
    const z = Math.max(r * Math.abs(Math.sin(angle)), DIST * lift / (high + lift));  // clear of the wall as it turns; as near as puts its shadow on the circle
    over(g, x, y + lift, z);
    g.scale.setScalar(r);
    g.rotation.x = angle;
    over(ring, x, y, -.16 * r);
    ring.scale.setScalar(r);
  });
}

function dice({n}) {
  const back = wall();
  const ivory = std('#bfbab0', {roughness: .7}), ink = std('#15171d', {roughness: .4}), pip = new THREE.SphereGeometry(.09, 18, 12);
  const grid = {1: [[0, 0]], 2: [[-1, 1], [1, -1]], 3: [[-1, 1], [0, 0], [1, -1]], 4: [[-1, 1], [1, 1], [-1, -1], [1, -1]],
    5: [[-1, 1], [1, 1], [0, 0], [-1, -1], [1, -1]], 6: [[-1, 1], [1, 1], [-1, 0], [1, 0], [-1, -1], [1, -1]]};
  // turning the whole die by turn[v] brings face v to the front; opposite faces add up to 7
  const turn = {1: [0, 0], 2: [Math.PI / 2, 0], 3: [0, -Math.PI / 2], 4: [0, Math.PI / 2], 5: [-Math.PI / 2, 0], 6: [0, Math.PI]};
  const all = [...Array(n)].map(() => {
    const g = new THREE.Group();
    put(g, new RoundedBoxGeometry(1, 1, 1, 5, .13), ivory);
    for (const v in grid) {
      const side = new THREE.Group();
      side.rotation.set(-turn[v][0], -turn[v][1], 0);
      for (const [a, b] of grid[v]) {
        const dot = put(side, pip, ink, a * .26, b * .26, .5);
        dot.scale.z = .22;
        dot.castShadow = false;  // the dots left bright spots in the die's own shadow
      }
      g.add(side);
    }
    S.add(g);
    return g;
  });
  const showing = v => new THREE.Quaternion().setFromEuler(new THREE.Euler(...turn[v], 0));
  const roll = new THREE.Quaternion(), axis = new THREE.Vector3();
  paint = st => st.items.forEach(([x, y, size, value, from, u, lift], i) => {  // from the last face to the next, plus two whole turns
    back.position.z = -size / 2;
    over(all[i], x, y + lift, lift + .37 * size * Math.min(1, 16 * u * (1 - u)));  // a tumbling die's corners need more room than its faces
    all[i].scale.setScalar(size);
    axis.set(1, i % 2 ? .6 : -.6, .3).normalize();
    all[i].quaternion.copy(showing(from).slerp(showing(value), u)).premultiply(roll.setFromAxisAngle(axis, 4 * Math.PI * u));
  });
}

function loot({n}) {
  const back = wall();
  const wood = c => std(c, {roughness: .5}), geo = new RoundedBoxGeometry(.86, .5, .7, 3, .05), top = new RoundedBoxGeometry(.94, .2, .78, 3, .06);
  const star = new THREE.Shape();
  for (let i = 0; i < 10; i++) star[i ? 'lineTo' : 'moveTo'](...[Math.cos, Math.sin].map(f => f(Math.PI / 2 + i * Math.PI / 5) * (i % 2 ? .2 : .46)));
  const starGeo = new THREE.ExtrudeGeometry(star, {depth: .1, bevelSize: .03, bevelThickness: .03}), starMat = std('#3fcf7f', {emissive: '#3fcf7f', emissiveIntensity: 1.6});
  const full = new THREE.Color('#d98a24'), empty = new THREE.Color('#262c38');
  const all = [...Array(n)].map(() => {
    const g = new THREE.Group(), lid = new THREE.Group(), m = wood('#d98a24');
    put(g, geo, m, 0, -.2, 0);
    lid.position.set(0, .1, -.36);
    put(lid, top, m, 0, .06, .36);
    const s = put(g, starGeo, starMat, 0, .1, .1);
    g.add(lid);
    S.add(g);
    return {g, lid, s, m};
  });
  paint = st => st.items.forEach(([x, y, size, open, win], i) => {
    const {g, lid, s, m} = all[i];
    back.position.z = -.5 * size;
    g.position.set(x, y, 0);
    g.scale.setScalar(size);
    g.rotation.x = .22;
    lid.rotation.x = -1.9 * open;
    m.color.copy(full).lerp(empty, win ? 0 : open);
    s.visible = !!win && open > .05;
    s.position.y = .1 + .42 * open;
    s.scale.setScalar(Math.max(.01, open));
    s.rotation.y = 2.2 * st.t;
  });
}

// ---------------- one-object scenes: a dial, pizzas, a calculator, a hill, a rubber sheet, a pin board ----------------

// text of any length on a flat card, h units tall
function tag(text, h, color = '#e8e6e3', font = 'bold') {
  const c = document.createElement('canvas'), g = c.getContext('2d'), f = `${font} 80px sans-serif`;
  g.font = f;
  c.width = Math.ceil(g.measureText(text).width) + 16;
  c.height = 112;
  Object.assign(g, {font: f, fillStyle: color, textBaseline: 'middle'});
  g.fillText(text, 8, 60);
  const t = new THREE.CanvasTexture(c);
  t.colorSpace = THREE.SRGBColorSpace;
  t.anisotropy = 8;
  const m = new THREE.Mesh(new THREE.PlaneGeometry(h * c.width / c.height, h), new THREE.MeshBasicMaterial({map: t, transparent: true, depthWrite: false}));
  m.renderOrder = 2;
  return m;
}

// a dark table or floor at y = 0 under a warm lamp, seen from pos towards look
function studio(pos, look, fov = 35) {
  begin(fov, [.2, .4, 1.05]);
  cam.position.set(...pos);
  cam.lookAt(...look);
  cam.userData.far = Math.hypot(...pos.map((x, i) => x - look[i]));
  put(S, new THREE.PlaneGeometry(200, 200), std('#0b101c', {roughness: .9, envMapIntensity: .2}), 0, 0, 0).rotation.x = -Math.PI / 2;
  S.fog = new THREE.Fog('#05070b', 22, 60);
  const key = new THREE.SpotLight('#ffe9cc', 700, 0, .7, .8, 1.7), rim = new THREE.DirectionalLight('#6aa8ff', .8);
  key.position.set(-7, 14, 7);
  key.castShadow = true;
  key.shadow.mapSize.set(2048, 2048);
  key.shadow.bias = -.0006;
  rim.position.set(8, 5, -6);
  S.add(key, key.target, rim, new THREE.HemisphereLight('#93a9d8', '#20140a', .5));
  return key;
}

// Surface detail worked out per pixel from the position on the object, so it stays sharp at any distance. bump: how deep the
// relief is, scale: how fine. paint (GLSL, optional) may change `col` using n (noise 0..1), p (position) and steep (0 flat, 1 wall).
function textured(mat, bump, scale, paint = '') {
  mat.onBeforeCompile = sh => {
    sh.vertexShader = sh.vertexShader.replace('#include <common>', '#include <common>\nvarying vec3 vAt; varying vec3 vUp;')
      .replace('#include <begin_vertex>', '#include <begin_vertex>\nvAt = position; vUp = normal;');
    sh.fragmentShader = sh.fragmentShader.replace('#include <common>', `#include <common>
      varying vec3 vAt; varying vec3 vUp;
      float h3(vec3 p) { p = fract(p * .3183099 + .1); p *= 17.; return fract(p.x * p.y * p.z * (p.x + p.y + p.z)); }
      float n3(vec3 x) { vec3 i = floor(x), f = fract(x); f = f * f * (3. - 2. * f);
        return mix(mix(mix(h3(i), h3(i + vec3(1,0,0)), f.x), mix(h3(i + vec3(0,1,0)), h3(i + vec3(1,1,0)), f.x), f.y),
          mix(mix(h3(i + vec3(0,0,1)), h3(i + vec3(1,0,1)), f.x), mix(h3(i + vec3(0,1,1)), h3(i + vec3(1,1,1)), f.x), f.y), f.z); }
      float fbm(vec3 p) { return .5 * n3(p) + .3 * n3(p * 2.1) + .2 * n3(p * 4.3); }`)
      .replace('#include <color_fragment>', `#include <color_fragment>
        { vec3 p = vAt, col = diffuseColor.rgb; float n = fbm(p * float(${scale})), steep = 1. - normalize(vUp).y; ${paint} diffuseColor.rgb = col; }`)
      .replace('#include <normal_fragment_maps>', `#include <normal_fragment_maps>
        { float b = fbm(vAt * float(${scale})) * float(${bump});
          vec3 px = dFdx(vViewPosition), py = dFdy(vViewPosition), r1 = cross(py, normal), r2 = cross(normal, px);
          float det = dot(px, r1);
          normal = normalize(abs(det) * normal - sign(det) * (dFdx(b) * r1 + dFdy(b) * r2)); }`);
  };
  mat.customProgramCacheKey = () => [bump, scale, paint].join();
  return mat;
}

// legs and arms of person() swinging: phase in radians, amount 0 (standing) to 1
function walk(P, phase, amount = 1) {
  const s = Math.sin(phase) * amount;
  P.body.position.y = .98 + .03 * Math.abs(Math.cos(phase)) * amount;
  P.legs.forEach(([hip, shin], i) => { const k = i ? s : -s; hip.rotation.x = .55 * k; shin.rotation.x = -.5 * amount * Math.max(0, -k) - .05; });
  P.arms.forEach(([upper, fore], i) => { upper.rotation.set((i ? -.45 : .45) * s, 0, (i ? 1 : -1) * .12); fore.rotation.x = .25; });
}

function dial({max, R: r, y, sectors, target, within, near}) {
  wall();
  const D = new THREE.Group(), flat = (m, z) => (m.position.z = z, m), spin = x => -x / max * 2 * Math.PI;  // values run clockwise from the top
  D.position.y = y;
  S.add(D);
  put(D, new THREE.CylinderGeometry(r * 1.06, r * 1.1, .4, 96), std('#8a5a2b', {roughness: .45, metalness: .5}), 0, 0, -.25).rotation.x = Math.PI / 2;
  put(D, new THREE.TorusGeometry(r * 1.04, .09, 20, 120), std('#c98d3c', {metalness: .8, roughness: .4, envMapIntensity: 1.2}), 0, 0, 0);
  put(D, new THREE.CircleGeometry(r, 96), std('#141b2b', {roughness: .7}), 0, 0, 0);
  const band = (from, to, r0, r1, mat, z) => put(D, new THREE.RingGeometry(r0, r1, Math.max(2, Math.ceil(96 * (to - from))), 1,
    Math.PI / 2 - to * 2 * Math.PI, (to - from) * 2 * Math.PI), mat, 0, 0, z);
  const tip = r * .85, grids = [];
  if (sectors.length) {
    let a = 0;
    for (const {label: name, share, color} of sectors) {
      band(a, a + share, 0, r * .98, std(color, {roughness: .6}), .01);
      const mid = (a + share / 2) * 2 * Math.PI, t = tag(name, r * .2, '#ffffff');
      const room = Math.min(r * .5, 2 * Math.PI * r * .66 * share * .85);
      t.scale.setScalar(Math.min(1, room / t.geometry.parameters.width));
      t.position.set(Math.sin(mid) * r * .68, Math.cos(mid) * r * .68, .03);
      D.add(t);
      const peg = put(D, new THREE.SphereGeometry(r * .03, 16, 12), std('#e8e6e3', {metalness: .5}), Math.sin(a * 2 * Math.PI) * r * .95, Math.cos(a * 2 * Math.PI) * r * .95, .05);
      peg.receiveShadow = false;
      a += share;
    }
  } else {
    // marks at 1/100, 1/1000 and 1/10,000 of the dial, the finer ones only around `near`; paint() keeps them the same width on screen
    const say = x => String(+x.toFixed(6));
    for (let level = 0; level < (near === null ? 1 : 3); level++) {
      const step = max / 100 / 10 ** level, mid = level ? Math.round(near / step) : 50, xs = [];
      for (let i = mid - 50; i < mid + 50; i++) if (!level || i % 10) xs.push(i * step);
      const mesh = new THREE.InstancedMesh(new THREE.PlaneGeometry(1, 1), new THREE.MeshBasicMaterial({color: '#b9c0cc', transparent: true}), xs.length);
      mesh.frustumCulled = false;
      D.add(flat(mesh, .02));
      const texts = level ? [] : xs.filter((_, i) => i % 10 === 0).map(x => [x, tag(say(x), 1)]);
      if (near !== null && level < 2) for (let i = Math.floor(near / step) - 3; i < Math.floor(near / step) + 5; i++)
        texts.push([i * step, tag(say(i * step), 1), true]);
      for (const [, t] of texts) D.add(flat(t, .03));
      grids.push({level, xs, mesh, texts});
    }
  }
  if (target !== null) band((target - within) / max, (target + within) / max, r * .3, tip, new THREE.MeshBasicMaterial({color: '#3fcf7f', transparent: true, opacity: .55}), .015);
  const needle = new THREE.Group(), blade = new THREE.Shape([[-.13, -r * .2], [.13, -r * .2], [0, tip]].map(p => new THREE.Vector2(...p)));
  const metal = std('#f0a33a', {roughness: .35, metalness: .3, emissive: '#f0a33a', emissiveIntensity: .25});
  const hand = put(needle, new THREE.ExtrudeGeometry(blade, {depth: .06, bevelEnabled: false}), metal, 0, 0, .14);
  put(needle, new THREE.CylinderGeometry(r * .09, r * .1, .22, 40), std('#e8e6e3', {metalness: .6, roughness: .3}), 0, 0, .16).rotation.x = Math.PI / 2;
  D.add(needle);
  const dots = [...Array(12)].map(() => { const m = put(D, new THREE.SphereGeometry(r * .028, 16, 12), std('#3fcf7f', {emissive: '#3fcf7f', emissiveIntensity: .7})); return m; });
  const O = new THREE.Object3D();
  paint = st => {
    const z = st.zoom, th = spin(st.at), k = clamp(Math.log(z) / Math.log(8));
    needle.rotation.z = th;
    hand.castShadow = z < 4;  // a shadow map is too coarse for a close-up
    cam.zoom = z;
    cam.position.set(-Math.sin(th) * tip * k, y * k + Math.cos(th) * tip * k, DIST);
    const turn = Math.atan2(Math.sin(th), Math.cos(th));
    cam.rotation.set(0, 0, turn * ease(Math.log(z) / Math.log(40)));  // turned so the needle points up
    cam.updateProjectionMatrix();
    for (const {level, xs, mesh, texts} of grids) {
      const grow = 1 / z, shown = level ? ease((Math.log10(z) - (level === 1 ? .9 : 1.7)) / .35) : 1;
      mesh.visible = shown > 0;
      mesh.material.opacity = shown;
      xs.forEach((x, i) => {
        const a = spin(x), len = Math.min((i % 10 || level ? .045 : .08) * r, [1.5, 1, .6][level] * grow);
        O.position.set(-Math.sin(a) * (tip + len / 2), Math.cos(a) * (tip + len / 2), 0);
        O.rotation.z = a;
        O.scale.set((level === 0 && i % 10 === 0 ? .05 : .028) * grow, len, 1);
        O.updateMatrix();
        mesh.setMatrixAt(i, O.matrix);
      });
      mesh.instanceMatrix.needsUpdate = true;
      for (const [x, t, close] of texts) {
        const a = spin(x), size = close ? (tall ? .75 : .5) * grow : r * .13;
        const show = close ? ease((Math.log10(z) - level - .75) / .25) * (level ? 1 : 1 - ease((Math.log10(z) - 1.7) / .3)) : 1 - ease(Math.log10(z) / .7);
        const far = close ? tip + (level ? 1.5 : 2) * grow : r * .72;
        t.visible = show > 0;
        t.material.opacity = show;
        t.position.set(-Math.sin(a) * far, Math.cos(a) * far, .03);
        t.rotation.z = close ? a : 0;
        t.scale.setScalar(size);
      }
    }
    dots.forEach((m, i) => {
      m.visible = i < st.marks.length && z < 3;
      if (m.visible) m.position.set(-Math.sin(spin(st.marks[i])) * r * .97, Math.cos(spin(st.marks[i])) * r * .97, .08);
    });
  };
}

function pizza({plates, pieces}) {
  // pieces: [term, plate, from, to] in turns of a circle
  const cols = tall ? Math.min(2, plates) : plates, rows = Math.ceil(plates / cols), gap = 2.75;
  const spread = tall ? Math.max(cols * 1.75, rows * 1.05) : Math.max(cols * .88, 1.75);
  const back = tall ? 3.9 * spread + 2.5 : 3.5 * spread + 1.2;
  studio([0, back * .86, back * .52], [0, 0, tall ? .1 : .12 * rows], 35).intensity = 380;
  const spot = i => [((i % cols) - (Math.min(cols, plates - Math.floor(i / cols) * cols) - 1) / 2) * gap, (Math.floor(i / cols) - (rows - 1) / 2) * gap];
  const china = std('#7d838f', {roughness: .35}), rimMat = std('#f0a33a', {roughness: .5});
  for (let i = 0; i < plates; i++) {
    const [x, z] = spot(i);
    put(S, new THREE.CylinderGeometry(1.24, .95, .09, 72), china, x, .045, z);
    put(S, new THREE.TorusGeometry(1.2, .022, 10, 90), rimMat, x, .095, z).rotation.x = Math.PI / 2;
  }
  const cheese = textured(std('#eda93a', {roughness: .42}), .05, 9, 'col = mix(col, vec3(.55, .2, .04), smoothstep(.56, .74, n) * .75);'), sauce = std('#b53a1d', {roughness: .6}), crust = textured(std('#b06a28', {roughness: .8}), .06, 7, 'col = mix(col, vec3(.2, .08, .03), smoothstep(.5, .75, n) * .7);'),
    meat = textured(std('#8f2015', {roughness: .45}), .02, 22, 'col *= .7 + .6 * n;');
  const slices = pieces.map(([term, plate, a0, a1]) => {
    const g = new THREE.Group(), [x, z] = spot(plate), cut = a1 - a0 > .999 ? 0 : Math.min(.012, (a1 - a0) * .12), s = (a0 + cut / 2) * 2 * Math.PI, e = (a1 - cut / 2) * 2 * Math.PI;
    const wedge = (r, h, mat, up) => {
      const sh = new THREE.Shape();
      sh.moveTo(0, 0);
      sh.lineTo(r * Math.cos(s), r * Math.sin(s));
      sh.absarc(0, 0, r, s, e, false);
      const m = put(g, new THREE.ExtrudeGeometry(sh, {depth: h, bevelEnabled: false, curveSegments: 48}), mat, 0, up, 0);
      m.rotation.x = -Math.PI / 2;
    };
    wedge(1.0, .07, crust, .1);
    wedge(.93, .02, sauce, .17);
    wedge(.9, .02, cheese, .18);
    const edge = put(g, new THREE.TorusGeometry(.98, .075, 12, 64, e - s), crust, 0, .17, 0);
    edge.rotation.set(-Math.PI / 2, 0, s);
    for (let i = 0; i < 17; i++) {
      const q = Math.sqrt((i + .6) / 17) * .78, a = i * 2.39996 % (2 * Math.PI), room = Math.asin(Math.min(1, .115 / q));
      if (a - room > s && a + room < e) put(g, new THREE.CylinderGeometry(.095, .1, .025, 24), meat, Math.cos(a) * q, .212, -Math.sin(a) * q);
    }
    S.add(g);
    return {g, x, z, term};
  });
  paint = st => slices.forEach(({g, x, z, term}) => {
    const k = st.drop[term];
    g.visible = k > 0;
    g.position.set(x, 2.2 * (1 - k) ** 2, z + 1.2 * (1 - k) ** 2);
    g.rotation.x = .5 * (1 - k);
  });
}

function calculator() {
  const key = studio(tall ? [0, 8.2, 10.6] : [0, 6.8, 8.1], [0, tall ? .35 : 1.15, tall ? -.3 : 0], 38);
  key.intensity = 420;
  const G = new THREE.Group();
  G.rotation.x = .22;
  G.position.y = .75;
  S.add(G);
  put(G, new RoundedBoxGeometry(3.7, .5, 5.2, 6, .2), std('#2b3242', {roughness: .5, metalness: .3}), 0, 0, 0);
  put(G, new RoundedBoxGeometry(3.3, .1, 1.35, 4, .05), std('#0c1018', {roughness: .3}), 0, .25, -1.68);
  const c = document.createElement('canvas'), ctx = c.getContext('2d'), tex = new THREE.CanvasTexture(c);
  c.width = 1240;
  c.height = 460;
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.anisotropy = 8;
  const lcd = put(G, new THREE.PlaneGeometry(3.1, 1.15), new THREE.MeshBasicMaterial({map: tex, toneMapped: false}), 0, .306, -1.68);
  lcd.rotation.x = -Math.PI / 2;
  lcd.castShadow = lcd.receiveShadow = false;
  const names = [['sin', 'cos', 'exp', '\u00f7'], ['7', '8', '9', '\u00d7'], ['4', '5', '6', '\u2212'], ['1', '2', '3', '+'], ['C', '0', '.', '=']], keys = {};
  names.forEach((row, j) => row.forEach((name, i) => {
    const g = new THREE.Group(), op = i === 3, fn = j === 0 && !op;
    const mat = std(op ? '#d98a24' : fn ? '#46607f' : '#454e61', {roughness: .5});
    put(g, new RoundedBoxGeometry(.72, .22, .56, 4, .07), mat);
    const t = tag(name, .36, '#ffffff');
    t.rotation.x = -Math.PI / 2;
    t.position.y = .115;
    g.add(t);
    g.position.set((i - 1.5) * .84, .32, -.62 + j * .7);
    G.add(g);
    keys[name] = {g, mat};
  }));
  let shown;
  paint = st => {
    for (const name in keys) {
      const k = st.keys[name] || 0;
      keys[name].g.position.y = .32 - .09 * k;
      keys[name].mat.emissive.set('#f0a33a');
      keys[name].mat.emissiveIntensity = .55 * k;
    }
    if (shown !== st.small + '|' + st.big) {
      shown = st.small + '|' + st.big;
      ctx.fillStyle = '#9fb59a';
      ctx.fillRect(0, 0, c.width, c.height);
      const line = (text, size, y) => {
        ctx.font = `bold ${size}px monospace`;
        ctx.font = `bold ${size * Math.min(1, 1150 / ctx.measureText(text).width)}px monospace`;
        ctx.fillText(text, 1190, y);
      };
      Object.assign(ctx, {fillStyle: '#141c14', textAlign: 'right', textBaseline: 'middle'});
      line(st.small, 110, 105);
      line(st.big, 200, 305);
      tex.needsUpdate = true;
    }
    G.rotation.y = .1 * Math.sin(st.t * .4);
  };
}

function hill({n, half, heights, blindfold}) {
  begin(tall ? 46 : 34, [.25, .4, .95]);
  S.background = new THREE.Color('#1a2a48');
  S.fog = new THREE.Fog('#1a2a48', 13, 26);
  const geo = new THREE.PlaneGeometry(2 * half, 2 * half, n - 1, n - 1), pos = geo.attributes.position, tint = new THREE.Color();
  geo.rotateX(-Math.PI / 2);
  const lo = Math.min(...heights), hi = Math.max(...heights), colors = [];
  const at_ = (x, z) => {  // bilinear, like the ground the person stands on in life.py
    const u = clamp((x / half + 1) / 2) * (n - 1), w = clamp((z / half + 1) / 2) * (n - 1), i = Math.min(n - 2, Math.floor(u)), j = Math.min(n - 2, Math.floor(w));
    const h = (a, b) => heights[b * n + a];
    return lerp(lerp(h(i, j), h(i + 1, j), u - i), lerp(h(i, j + 1), h(i + 1, j + 1), u - i), w - j);
  };
  heights.forEach((h, i) => {
    pos.setY(i, h);
    tint.set('#17513a').lerp(new THREE.Color('#8fae55'), (h - lo) / (hi - lo)).multiplyScalar(.9 + .2 * rnd());
    colors.push(tint.r, tint.g, tint.b);
  });
  geo.setAttribute('color', new THREE.Float32BufferAttribute(colors, 3));
  geo.computeVertexNormals();
  // grass where the ground is gentle, bare earth and rock where it is steep
  put(S, geo, textured(new THREE.MeshStandardMaterial({vertexColors: true, roughness: .95}), .12, 3.2,
    `col *= .65 + .7 * n;
     float rough = steep + .25 * (n - .5);
     col = mix(col, vec3(.13, .085, .045) * (.6 + .9 * n), smoothstep(.13, .2, rough));
     col = mix(col, vec3(.17, .165, .16) * (.5 + 1.1 * n), smoothstep(.2, .27, rough));`));
  const blade = new THREE.BufferGeometry(), many = 45000, O = new THREE.Object3D(), green = new THREE.Color();
  blade.setAttribute('position', new THREE.Float32BufferAttribute([-.018, 0, 0, .018, 0, 0, .012, .12, .03, .018, 0, 0, -.018, 0, 0, .012, .12, .03], 3));  // both sides: a two-sided material would light the back from below
  blade.setAttribute('normal', new THREE.Float32BufferAttribute(Array(6).fill([0, 1, 0]).flat(), 3));  // lit like the ground it stands on
  const grass = new THREE.InstancedMesh(blade, std('#ffffff', {roughness: .9}), many);
  let grown = 0;
  for (let i = 0; i < many; i++) {
    const a = rnd() * 6.28, q = half * .95 * rnd() ** .7, x = Math.cos(a) * q, z = Math.sin(a) * q, y = at_(x, z);
    const lean = Math.hypot(at_(x + .1, z) - y, at_(x, z + .1) - y) / .1;
    if (rnd() < (lean - .35) * 3) continue;
    O.position.set(x, y - .01, z);
    O.rotation.y = rnd() * 6.28;
    O.scale.setScalar(.6 + .8 * rnd());
    O.updateMatrix();
    grass.setMatrixAt(grown, O.matrix);
    grass.setColorAt(grown++, green.set('#2c5a26').lerp(new THREE.Color('#7d9a45'), clamp((y - lo) / (hi - lo)) * .7 + .3 * rnd()));
  }
  grass.count = grown;
  grass.receiveShadow = true;
  S.add(grass);
  // height lines every so often, so the shape reads in the dark
  const lines = [], lvl = (hi - lo) / 12;
  const cross = (p, q, L) => { const k = (L - p[1]) / (q[1] - p[1]); return [lerp(p[0], q[0], k), L + .015, lerp(p[2], q[2], k)]; };
  for (let k = 0; k < geo.index.count; k += 3) {
    const v = [0, 1, 2].map(j => { const i = geo.index.getX(k + j); return [pos.getX(i), pos.getY(i), pos.getZ(i)]; });
    for (let L = Math.ceil((Math.min(v[0][1], v[1][1], v[2][1]) - lo) / lvl) * lvl + lo; L < Math.max(v[0][1], v[1][1], v[2][1]); L += lvl) {
      const hits = [[0, 1], [1, 2], [2, 0]].filter(([a, b]) => (v[a][1] < L) !== (v[b][1] < L)).map(([a, b]) => cross(v[a], v[b], L));
      if (hits.length === 2) lines.push(...hits[0], ...hits[1]);
    }
  }
  const lineGeo = new THREE.BufferGeometry();
  lineGeo.setAttribute('position', new THREE.Float32BufferAttribute(lines, 3));
  S.add(new THREE.LineSegments(lineGeo, new THREE.LineBasicMaterial({color: '#d9e6b0', transparent: true, opacity: .28})));
  const leaf = std('#1f6b45', {roughness: .9}), bark = std('#4a3220', {roughness: .9});
  for (let i = 0; i < 70; i++) {  // trees only further out, clear of the walk
    const a = rnd() * 6.28, q = lerp(5.6, half * .95, rnd()), x = Math.cos(a) * q, z = Math.sin(a) * q, s = .7 + .5 * rnd(), y = at_(x, z);
    if (z > 3.5) continue;  // not between the camera and the person
    put(S, new THREE.CylinderGeometry(.05 * s, .06 * s, .3 * s, 8), bark, x, y + .12 * s, z);
    for (const [w, up] of [[.34, .5], [.26, .75], [.17, .98]]) put(S, new THREE.ConeGeometry(w * s, .42 * s, 10), leaf, x, y + up * s, z);
  }
  const sun = new THREE.DirectionalLight('#ffdcae', 1.7), rim = new THREE.DirectionalLight('#6aa8ff', .8);
  sun.position.set(-8, 9, 3);
  sun.castShadow = true;
  sun.shadow.mapSize.set(2048, 2048);
  Object.assign(sun.shadow.camera, {left: -8, right: 8, top: 8, bottom: -8});
  sun.shadow.bias = -.001;
  rim.position.set(8, 5, -8);
  S.add(sun, rim, new THREE.HemisphereLight('#8fb0e8', '#1a2a18', .7));
  const P = person();
  P.g.scale.setScalar(.62);
  if (blindfold) put(P.head, new RoundedBoxGeometry(.54, .1, .47, 3, .03), std('#e8e6e3'), 0, .14, 0);
  S.add(P.g);
  const arrowMat = c => new THREE.MeshStandardMaterial({color: c, emissive: c, emissiveIntensity: .7});
  const arrows = [...Array(24)].map(() => {
    const g = new THREE.Group(), m = arrowMat('#f0a33a');
    put(g, new THREE.CylinderGeometry(.028, .028, 1, 10), m, 0, .5, 0);
    put(g, new THREE.ConeGeometry(.085, .22, 14), m, 0, 1.05, 0);
    S.add(g);
    return {g, m};
  });
  const steps = [...Array(60)].map(() => put(S, new THREE.SphereGeometry(.065, 14, 10), arrowMat('#f0a33a')));
  const up = new THREE.Vector3(0, 1, 0), dir = new THREE.Vector3();
  paint = st => {
    const [x, y, z, facing] = st.at;
    P.g.position.set(x, y, z);
    P.g.rotation.y = facing;
    walk(P, st.phase, st.walking);
    arrows.forEach(({g, m}, i) => {
      const a = st.arrows[i];
      g.visible = !!a && a[3] > .01;
      if (!g.visible) return;
      dir.set(a[0], a[2], a[1]).normalize();
      g.position.set(x + dir.x * .12, y + .1, z + dir.z * .12);
      g.quaternion.setFromUnitVectors(up, dir);
      g.scale.setScalar(a[3] * 1.15);
      m.color.set(a[4]);
      m.emissive.set(a[4]);
    });
    steps.forEach((m, i) => { const q = st.trail[i]; m.visible = !!q; if (q) m.position.set(q[0], q[1] + .05, q[2]); });
    const a = .5 + .22 * Math.sin(st.t * .16), far = lerp(tall ? 14.5 : 13, tall ? 8 : 7, st.close);
    const aim = [lerp(0, x, .35 + .65 * st.close), lerp(.3, y + .5, .35 + .65 * st.close), lerp(0, z, .35 + .65 * st.close)];
    cam.position.set(aim[0] + Math.sin(a) * far * .86, aim[1] + far * .36, aim[2] + Math.cos(a) * far * .93);
    cam.lookAt(...aim);
    cam.setViewOffset(W, H, 0, -H * (tall ? .02 : .12), W, H);  // lower in the frame: the text goes in the sky
  };
}

function rubber_sheet({y, arrows, grid}) {
  wall();
  const G = new THREE.Group(), W_ = new THREE.Group();
  G.position.set(0, y, 0);
  S.add(G);
  G.add(W_);
  W_.matrixAutoUpdate = false;
  // a face printed on the sheet makes the stretch easy to see
  const c = document.createElement('canvas'), g = c.getContext('2d'), N = 1024, u = N / (2 * grid);
  c.width = c.height = N;
  g.fillStyle = '#23405f';
  g.fillRect(0, 0, N, N);
  g.strokeStyle = 'rgba(232,230,227,.4)';
  for (let i = 0; i <= 2 * grid; i++) {
    g.lineWidth = i === grid ? 7 : 3;
    g.beginPath();
    g.moveTo(i * u, 0); g.lineTo(i * u, N); g.moveTo(0, i * u); g.lineTo(N, i * u);
    g.stroke();
  }
  g.fillStyle = 'rgba(240,163,58,.55)';
  g.beginPath(); g.arc(N / 2, N / 2, N * .27, 0, 7); g.fill();
  g.fillStyle = '#16283c';
  for (const s of [-1, 1]) { g.beginPath(); g.ellipse(N / 2 + s * N * .1, N * .43, N * .028, N * .045, 0, 0, 7); g.fill(); }
  g.strokeStyle = '#16283c';
  g.lineWidth = 16;
  g.lineCap = 'round';
  g.beginPath(); g.arc(N / 2, N * .5, N * .14, .35, Math.PI - .35); g.stroke();
  const map = new THREE.CanvasTexture(c);
  map.colorSpace = THREE.SRGBColorSpace;
  map.anisotropy = 8;
  put(W_, new THREE.BoxGeometry(2 * grid, 2 * grid, .06), new THREE.MeshStandardMaterial({map, roughness: .6, side: 2}), 0, 0, 0);
  const corners = [[-1, -1], [1, -1], [1, 1], [-1, 1]].map(p => {
    const k = new THREE.Group();
    put(k, new THREE.SphereGeometry(.14, 20, 14), std('#e0a04a', {metalness: .8, roughness: .3}), 0, 0, .05);
    S.add(k);
    return [k, p];
  });
  const rods = arrows.map(() => {
    const k = new THREE.Group(), m = std('#e8e6e3');
    const shaft = put(k, new THREE.CylinderGeometry(.045, .045, 1, 12), m), head = put(k, new THREE.ConeGeometry(.13, .32, 16), m);
    k.position.set(0, 0, .14);
    G.add(k);
    return {k, m, shaft, head};
  });
  const plain = new THREE.Color('#aeb3bd'), keep = new THREE.Color('#3fcf7f');
  paint = st => {
    const [a, b, c_, d] = st.m, s = st.size;
    W_.matrix.set(a * s, b * s, 0, 0, c_ * s, d * s, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1);
    for (const [k, [x, w]] of corners) k.position.set((a * x + b * w) * grid * s, (c_ * x + d * w) * grid * s + y, 0);
    rods.forEach(({k, m, shaft, head}, i) => {
      const [x, w, kept] = arrows[i], X = (a * x + b * w) * s, Y = (c_ * x + d * w) * s, len = Math.hypot(X, Y);
      k.visible = len > .02;
      k.rotation.z = Math.atan2(Y, X) - Math.PI / 2;
      const h = Math.min(.32 * Math.min(1, s * 1.3), len * .5);
      shaft.scale.set(h / .32, Math.max(.01, len - h), h / .32);
      shaft.position.y = (len - h) / 2;
      head.scale.setScalar(h / .32);
      head.position.y = len - h / 2;
      m.color.copy(plain).lerp(keep, kept * st.glow);
      m.emissive.copy(m.color);
      m.emissiveIntensity = lerp(.05, .8, kept * st.glow);
      m.opacity = kept ? 1 : 1 - .65 * st.glow;
      m.transparent = true;
    });
  };
}

function pin_board({w, h, y, xlabel, ylabel, n, strings}) {
  wall();
  const G = new THREE.Group();
  G.position.y = y;
  S.add(G);
  const c = document.createElement('canvas'), g = c.getContext('2d');
  c.width = c.height = 1024;
  g.fillStyle = '#a9743f';
  g.fillRect(0, 0, 1024, 1024);
  for (let i = 0; i < 9000; i++) {
    g.fillStyle = ['#8a5a2c', '#c08a52', '#6f4520', '#b57e48'][rnd() * 4 | 0];
    g.fillRect(rnd() * 1024, rnd() * 1024, 2 + rnd() * 7, 2 + rnd() * 5);
  }
  const cork = new THREE.CanvasTexture(c);
  cork.colorSpace = THREE.SRGBColorSpace;
  put(G, new THREE.BoxGeometry(w + .7, h + .7, .2), new THREE.MeshStandardMaterial({map: cork, color: '#8f8f8f', roughness: .95}), 0, 0, -.12);
  const oak = std('#5b3a20', {roughness: .5});
  for (const s of [-1, 1]) {
    put(G, new RoundedBoxGeometry(w + 1.1, .22, .4, 3, .05), oak, 0, s * (h / 2 + .42), -.05);
    put(G, new RoundedBoxGeometry(.22, h + 1.05, .4, 3, .05), oak, s * (w / 2 + .45), 0, -.05);
  }
  const note = (text, x, y_, turn) => {
    const t = tag(text, .36, '#15171d'), k = new THREE.Group(), room = (turn ? h : w) * .8 / t.geometry.parameters.width;
    t.scale.setScalar(Math.min(1, room));
    t.position.z = .02;
    put(k, new THREE.BoxGeometry(t.geometry.parameters.width * t.scale.x + .2, .4, .015), std('#e6dfcb', {roughness: .9}));
    k.add(t);
    k.position.set(x, y_, .02);
    k.rotation.z = turn;
    G.add(k);
  };
  note(xlabel, 0, -h / 2 - .08, 0);
  note(ylabel, -w / 2 - .08, 0, Math.PI / 2);
  const steel = std('#c9ccd2', {metalness: .8, roughness: .3}), red = std('#d8492f', {roughness: .35});
  const pins = [...Array(n)].map(() => {
    const k = new THREE.Group();
    put(k, new THREE.CylinderGeometry(.012, .012, .2, 6), steel, 0, 0, .06).rotation.x = Math.PI / 2;
    put(k, new THREE.SphereGeometry(.11, 18, 14), red, 0, 0, .2);
    G.add(k);
    return k;
  });
  const cords = [...Array(strings)].map(() => {
    const k = new THREE.Group(), m = std('#e8e6e3', {roughness: .7, transparent: true});
    const rope = put(k, new THREE.CylinderGeometry(.03, .03, 1, 8), m), ends = [0, 1].map(() => put(k, new THREE.SphereGeometry(.09, 16, 12), std('#e0a04a', {metalness: .7, roughness: .3})));
    G.add(k);
    return {k, m, rope, ends};
  });
  paint = st => {
    pins.forEach((k, i) => { const [x, y_, on] = st.pins[i]; k.visible = on > 0; k.position.set(x, y_, 1.6 * (1 - on)); });
    cords.forEach(({k, m, rope, ends}, i) => {
      const s = st.strings[i];
      k.visible = !!s;
      if (!s) return;
      const [x0, y0, x1, y1, live] = s, z = live ? .34 : .29;
      rope.position.set((x0 + x1) / 2, (y0 + y1) / 2, z);
      rope.rotation.z = Math.atan2(y1 - y0, x1 - x0) - Math.PI / 2;
      rope.scale.set(live ? 1.3 : .6, Math.hypot(x1 - x0, y1 - y0), live ? 1.3 : .6);
      m.color.set(live ? '#3fcf7f' : '#e8e6e3');
      m.emissive.set('#3fcf7f');
      m.emissiveIntensity = live ? .6 : 0;
      m.opacity = live ? 1 : .55;
      ends.forEach((e, j) => { e.visible = !!live; e.position.set(j ? x1 : x0, j ? y1 : y0, z); });
    });
  };
}

// ---------------- a scene written for one video (pipeline/custom.py) ----------------

function custom({code}) {
  const kit = {THREE, RoundedBoxGeometry, tall, W, H, wall, studio, person, walk, put, std, textured, tag, rnd, clamp, ease, lerp, get scene() { return S; }, get camera() { return cam; }};
  paint = new Function('kit', code)(kit);
  if (typeof paint !== 'function') throw new Error('the code must return paint(st)');
}

const build = {glass_bridge: bridge, crowd, coins, dice, loot_boxes: loot, dial, pizza, calculator, hill, rubber_sheet, pin_board, custom};
window.setup = (kind, opts) => {
  S?.traverse(o => { o.geometry?.dispose(); [o.material].flat().forEach(m => m?.dispose()); });
  composer?.dispose();
  seed = 7;
  build[kind](opts);
};
window.draw = state => {
  paint(state);
  // the camera drifts a little round what it looks at, so a scene whose action is over doesn't freeze.
  // Its place is put back afterwards: some scenes set it only once
  const far = state.sway && cam.userData.far, at0 = cam.position.clone(), to0 = cam.quaternion.clone();
  if (far) {
    const pivot = cam.getWorldDirection(new THREE.Vector3()).multiplyScalar(far).add(at0);
    const turn = new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(0, 1, 0), .06 * Math.sin(state.t * .55) / cam.zoom ** 2);
    cam.position.sub(pivot).applyQuaternion(turn).add(pivot);
    cam.quaternion.premultiply(turn);
  }
  composer.render();
  cam.position.copy(at0);
  cam.quaternion.copy(to0);
  return R.domElement.toDataURL('image/jpeg', .96).slice(23);
};
window.ready = true;
