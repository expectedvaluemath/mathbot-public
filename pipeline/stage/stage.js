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

function person() {
  const g = new THREE.Group(), body = new THREE.Group();
  const suit = std('#0f8a70', {roughness: .75}), dark = std('#0f5f51', {roughness: .8}), skin = std('#e9bf98');
  const white = std('#cfcdc6'), hair = std('#241a16', {roughness: .9});
  g.add(body);
  put(body, new THREE.CapsuleGeometry(.235, .36, 8, 20), suit, 0, .27, 0).scale.z = .78;
  for (const s of [-1, 1]) put(body, new THREE.CapsuleGeometry(.018, .42, 4, 8), white, s * .205, .27, .095);
  const head = new THREE.Group();
  head.position.y = .74;
  body.add(head);
  put(head, new THREE.SphereGeometry(.205, 28, 20), skin, 0, .1, 0);
  put(head, new THREE.SphereGeometry(.222, 28, 20, 0, Math.PI * 2, 0, Math.PI * .62), hair, 0, .115, .018).rotation.x = .42;
  put(head, new THREE.CylinderGeometry(.08, .09, .14, 14), skin, 0, -.09, 0);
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
  const arms = [-1, 1].map(s => limb(s * .285, .47, .07, .2, suit, hand, skin, 0));
  const legs = [-1, 1].map(s => limb(s * .115, -.02, .098, .27, dark, shoe, white, -.05));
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
}

function crowd({icon, n}) {
  wall();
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
    part(new THREE.SphereGeometry(.155, 20, 16), plain('#e9bf98'), 0, .33, 0);
    part(new THREE.SphereGeometry(.166, 20, 12, 0, 6.3, 0, 1.45), plain('#241a16'), 0, .345, -.015);
  }
  paint = st => {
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
  wall();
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
    g.position.set(x, y + lift, .3 + lift * .9);
    g.scale.setScalar(r);
    g.rotation.x = angle;
    ring.position.set(x, y, -.6);
    ring.scale.setScalar(r);
  });
}

function dice({n}) {
  wall();
  const ivory = std('#d9d4c8', {roughness: .7}), ink = std('#15171d', {roughness: .4}), pip = new THREE.SphereGeometry(.09, 18, 12);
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
      for (const [a, b] of grid[v]) put(side, pip, ink, a * .26, b * .26, .5).scale.z = .22;
      g.add(side);
    }
    S.add(g);
    return g;
  });
  const showing = v => new THREE.Quaternion().setFromEuler(new THREE.Euler(...turn[v], 0));
  const roll = new THREE.Quaternion(), axis = new THREE.Vector3();
  paint = st => st.items.forEach(([x, y, size, value, from, u, lift], i) => {  // from the last face to the next, plus two whole turns
    all[i].position.set(x, y + lift, .2 + lift);
    all[i].scale.setScalar(size);
    axis.set(1, i % 2 ? .6 : -.6, .3).normalize();
    all[i].quaternion.copy(showing(from).slerp(showing(value), u)).premultiply(roll.setFromAxisAngle(axis, 4 * Math.PI * u));
  });
}

function loot({n}) {
  wall();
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

const build = {glass_bridge: bridge, crowd, coins, dice, loot_boxes: loot};
window.setup = (kind, opts) => {
  S?.traverse(o => { o.geometry?.dispose(); [o.material].flat().forEach(m => m?.dispose()); });
  composer?.dispose();
  seed = 7;
  build[kind](opts);
};
window.draw = state => {
  paint(state);
  composer.render();
  return R.domElement.toDataURL('image/jpeg', .96).slice(23);
};
window.ready = true;
