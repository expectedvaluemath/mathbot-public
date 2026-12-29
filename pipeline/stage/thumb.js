// The long video's thumbnail: a scene that shows the puzzle happening, or one big object, and up to four words. See thumb.py.
import * as THREE from 'three';
import {RoomEnvironment} from 'three/addons/environments/RoomEnvironment.js';
import {RoundedBoxGeometry} from 'three/addons/geometries/RoundedBoxGeometry.js';
import {EffectComposer} from 'three/addons/postprocessing/EffectComposer.js';
import {RenderPass} from 'three/addons/postprocessing/RenderPass.js';
import {UnrealBloomPass} from 'three/addons/postprocessing/UnrealBloomPass.js';
import {OutputPass} from 'three/addons/postprocessing/OutputPass.js';

const PI = Math.PI, V = (x, y) => new THREE.Vector2(x, y);
const mat = (color, o = {}) => new THREE.MeshPhysicalMaterial({color, roughness: .3, side: THREE.DoubleSide, ...o});
const gloss = (color, o) => mat(color, {clearcoat: 1, clearcoatRoughness: .12, ...o});
const gold = () => mat('#f5a90f', {metalness: 1, roughness: .2}), steel = () => mat('#b9c3d0', {metalness: 1, roughness: .22});
const add = (parent, geo, m, x = 0, y = 0, z = 0) => {
  const o = new THREE.Mesh(geo, m);
  o.position.set(x, y, z);
  o.castShadow = o.receiveShadow = true;
  parent.add(o);
  return o;
};
const box = (w, h, d, r) => new RoundedBoxGeometry(w, h, d, 8, r);
const lathe = points => new THREE.LatheGeometry(new THREE.SplineCurve(points).getPoints(80), 96);
const tube = (points, r) => new THREE.TubeGeometry(new THREE.CatmullRomCurve3(points.map(p => new THREE.Vector3(...p))), 90, r, 20);
const disc = (r, h) => new THREE.CylinderGeometry(r, r, h, 96);
function face(draw, w, h) {  // a flat picture drawn on a canvas, w x h units
  const c = document.createElement('canvas');
  c.width = 200 * w; c.height = 200 * h;
  const g = c.getContext('2d');
  g.scale(200, 200); g.textAlign = 'center'; g.textBaseline = 'middle';
  draw(g);
  const t = new THREE.CanvasTexture(c);
  t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 8;
  return new THREE.Mesh(new THREE.PlaneGeometry(w, h), new THREE.MeshPhysicalMaterial({map: t, transparent: true, roughness: .4}));
}
const write = (g, text, x, y, size, color) => { g.font = `900 ${size}px "Inter Display", Inter, sans-serif`; g.fillStyle = color; g.fillText(text, x, y); };

// Each builds its object around the origin, about 4 units across, and turns it to its best side.
const make = {
  die(G) {
    add(G, box(2, 2, 2, .28), gloss('#c4101c'));
    const spots = {1: [[0, 0]], 2: [[-1, 1], [1, -1]], 3: [[-1, 1], [0, 0], [1, -1]], 4: [[-1, 1], [1, 1], [-1, -1], [1, -1]],
      5: [[-1, 1], [1, 1], [0, 0], [-1, -1], [1, -1]], 6: [[-1, 1], [1, 1], [-1, 0], [1, 0], [-1, -1], [1, -1]]};
    const turn = {1: [0, PI], 2: [-PI / 2, 0], 3: [0, PI / 2], 4: [0, -PI / 2], 5: [PI / 2, 0], 6: [0, 0]};  // opposite faces add up to 7
    for (const v in spots) {
      const side = new THREE.Group();
      side.rotation.set(...turn[v], 0);
      for (const [a, b] of spots[v]) {
        const dot = add(side, new THREE.SphereGeometry(.2, 40, 24), mat('#fff', {roughness: .45}), a * .53, b * .53, 1);
        dot.scale.z = .12; dot.castShadow = false;
      }
      G.add(side);
    }
    G.rotation.set(.5, -.62, .12);
  },
  coin(G) {
    add(G, disc(1.9, .3), mat('#ffb21c', {metalness: .45, roughness: .35})).rotation.x = PI / 2;
    for (const s of [-1, 1]) add(G, new THREE.TorusGeometry(1.74, .12, 20, 96), gold(), 0, 0, s * .15);
    const f = face(g => write(g, '$', 1.5, 1.6, 2.5, '#7a4700'), 3, 3); f.position.z = .17; G.add(f);
    G.rotation.set(.12, -.5, .1);
  },
  heads(G) {  // five tossed coins, all heads: a big one in front of four
    for (const [x, y, k] of [[0, 0, 1], [-1.75, 1.45, .72], [1.75, 1.45, .72], [-1.75, -1.45, .72], [1.75, -1.45, .72]]) {
      const c = new THREE.Group();
      c.position.set(x, y, k < 1 ? -.7 : 0); c.scale.setScalar(k); c.rotation.set(.1, -.3, x * -.08); G.add(c);
      add(c, disc(1.5, .26), mat('#ffb21c', {metalness: .45, roughness: .35})).rotation.x = PI / 2;
      add(c, new THREE.TorusGeometry(1.38, .1, 20, 96), gold(), 0, 0, .13);
      const f = face(g => write(g, 'H', 1.25, 1.33, 1.9, '#7a4700'), 2.5, 2.5); f.position.z = .15; c.add(f);
    }
  },
  trophy(G) {
    const cup = new THREE.Group(); cup.position.y = -.2; G.add(cup);
    add(cup, lathe([V(.16, -.55), V(.2, -.3), V(.55, -.05), V(.95, .45), V(1.08, 1.1), V(1.12, 1.65)]), gold());
    add(cup, new THREE.TorusGeometry(1.12, .06, 20, 96), gold(), 0, 1.65).rotation.x = PI / 2;
    add(cup, lathe([V(.62, -1.15), V(.5, -1.05), V(.2, -.9), V(.15, -.7), V(.16, -.55)]), gold());
    add(cup, new THREE.SphereGeometry(.24, 40, 24), gold(), 0, -.6).scale.y = .6;
    add(cup, disc(.72, .5), gloss('#17181d'), 0, -1.4);
    for (const s of [-1, 1]) add(cup, tube([[1.08, 1.35], [1.5, 1.45], [1.75, 1.1], [1.55, .55], [1.1, .3], [.82, .25]].map(([x, y]) => [s * x, y, 0]), .085), gold());
    G.rotation.set(.16, -.35, -.2);
  },
  box(G) {
    add(G, box(2.3, 1.7, 2.3, .1), gloss('#5b2bd6'), 0, -.35); add(G, box(2.5, .5, 2.5, .1), gloss('#6d3cf0'), 0, .75);
    for (const r of [0, PI / 2]) { const s = new THREE.Group(); s.rotation.y = r; G.add(s); add(s, box(.42, 1.72, 2.34, .03), gold(), 0, -.35); add(s, box(.42, .54, 2.54, .03), gold(), 0, .75); }
    for (const s of [-1, 1]) { const o = add(G, new THREE.TorusGeometry(.36, .1, 20, 60), gold(), s * .36, 1.3); o.rotation.z = s * -.4; o.scale.x = 1.25; }
    G.rotation.set(.38, -.6, .06);
  },
  pizza(G) {
    add(G, disc(1.95, .16), mat('#c9813a', {roughness: .7})).rotation.x = PI / 2;
    add(G, disc(1.75, .1), mat('#ffc64a', {roughness: .45}), 0, 0, .08).rotation.x = PI / 2;
    add(G, new THREE.TorusGeometry(1.82, .17, 20, 96), mat('#b8691f', {roughness: .6}), 0, 0, .05);
    for (let i = 0; i < 12; i++) { const r = i < 4 ? .62 : 1.32, a = (i < 4 ? i / 4 : (i - 4) / 8) * 2 * PI + .39; add(G, disc(.26, .07), gloss('#8f0f08', {roughness: .5}), r * Math.cos(a), r * Math.sin(a), .15).rotation.x = PI / 2; }
    for (let i = 0; i < 4; i++) add(G, new THREE.BoxGeometry(3.6, .035, .02), mat('#8a4a14'), 0, 0, .135).rotation.z = i * PI / 4;
    G.rotation.set(-.5, -.3, .1);
  },
  calculator(G) {
    add(G, box(2.5, 3.7, .45, .2), gloss('#2a2f3a')); add(G, box(2.1, .8, .1, .05), mat('#b9d6a3', {roughness: .25}), 0, 1.25, .22);
    [...'789÷456×123-0.=+'].forEach((k, i) => {
      const x = (i % 4 - 1.5) * .54, y = .45 - Math.floor(i / 4) * .58, key = '÷×-+='.includes(k);
      add(G, box(.44, .46, .2, .08), gloss(key ? '#ff8a00' : '#e9e6df'), x, y, .28);
      const f = face(g => write(g, k, .22, .24, .32, key ? '#fff' : '#17181d'), .44, .46); f.position.set(x, y, .39); G.add(f);
    });
    G.rotation.set(-.12, -.45, .1);
  },
  envelope(G) {
    add(G, box(3.5, 2.3, .22, .1), gloss('#f4f1ea'));
    const flap = new THREE.Shape([V(-1.7, 1.1), V(1.7, 1.1), V(0, -.25)]);
    add(G, new THREE.ExtrudeGeometry(flap, {depth: .05, bevelSize: .04, bevelThickness: .03, bevelSegments: 6}), gloss('#dcd6c8'), 0, 0, .12);
    add(G, disc(.42, .14), gloss('#c4101c'), 0, -.15, .24).rotation.x = PI / 2;
    const f = face(g => write(g, '!', .4, .43, .62, '#fff'), .8, .8); f.position.set(0, -.15, .32); G.add(f);
    G.rotation.set(.1, -.42, .1);
  },
  person(G) {
    add(G, new THREE.SphereGeometry(.72, 64, 48), gloss('#ffa928'), 0, 1.25);
    add(G, lathe([V(0, .55), V(.5, .48), V(.85, .15), V(1, -.5), V(1.02, -1.5), V(.9, -1.72), V(0, -1.75)]), gloss('#ffa928'));
    G.rotation.set(.08, 0, 0);
  },
  pill(G) {
    for (const [s, c] of [[1, '#c4101c'], [-1, '#f4f1ea']]) { add(G, new THREE.CylinderGeometry(.85, .85, 1.1, 96, 1, true), gloss(c), 0, s * .55); add(G, new THREE.SphereGeometry(.85, 64, 48), gloss(c), 0, s * 1.1); }
    G.rotation.set(.3, 0, -.75);
  },
  pin(G) {
    add(G, lathe([V(0, 1.75), V(.8, 1.72), V(.86, 1.55), V(.7, 1.4), V(.45, 1.2), V(.42, .5), V(.6, .3), V(1.05, .1), V(1.1, -.05), V(0, -.1)]), gloss('#c4101c'));
    add(G, new THREE.CylinderGeometry(.075, .01, 1.9, 24), steel(), 0, -1.05);
    G.rotation.set(.35, 0, -.5);
  },
  dial(G) {
    add(G, disc(1.85, .3), gloss('#f4f1ea')).rotation.x = PI / 2; add(G, new THREE.TorusGeometry(1.88, .17, 24, 96), gold());
    for (let i = 0; i < 40; i++) { const a = i * PI / 20, l = i % 4 ? .14 : .3; add(G, new THREE.BoxGeometry(i % 4 ? .035 : .07, l, .04), mat('#17181d'), Math.sin(a) * (1.62 - l / 2), Math.cos(a) * (1.62 - l / 2), .16); }
    const n = new THREE.Group(); n.position.z = .25; n.rotation.z = -.7; G.add(n);
    add(n, new THREE.ExtrudeGeometry(new THREE.Shape([V(-.12, -.4), V(.12, -.4), V(.02, 1.4), V(-.02, 1.4)]), {depth: .06, bevelEnabled: false}), gloss('#c4101c'));
    add(G, new THREE.SphereGeometry(.2, 40, 24), steel(), 0, 0, .28);
    G.rotation.set(.05, -.42, .05);
  },
  horn(G) {
    const points = [...Array(161)].map((_, i) => { const x = 1 + 9 * (i / 160) ** 1.6; return V(1.25 / x, (x - 1) * .42 - 1.9); });
    add(G, new THREE.LatheGeometry(points, 128), gloss('#1f8fb0')); add(G, new THREE.TorusGeometry(1.25, .05, 20, 96), steel(), 0, -1.9).rotation.x = PI / 2;
    add(G, new THREE.CircleGeometry(1.21, 96), gloss('#ff9d1c'), 0, -1.86).rotation.x = PI / 2;
    G.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), new THREE.Vector3(.8, .3, -.52).normalize());
  },
};

// The glow behind each object: a colour it stands out from, and not the same for every video. Orange if not listed.
const glow = {die: '#0a4a58', pill: '#0a4a58', pin: '#0a4a58', envelope: '#5c1230', coin: '#0d3a78', heads: '#0d3a78', dial: '#0d3a78',
  trophy: '#4a1a78', person: '#4a1a78', calculator: '#4a1a78', pizza: '#0f5230'};

// Parts for the scenes below. The camera sees about 15 x 8.5 units; y = 0 is the floor and the words are at the top left.
const glowing = (color, by = 1.5) => new THREE.MeshBasicMaterial({color: new THREE.Color(color).multiplyScalar(by)});
const put = (parent, build, x, y, z, k = 1, turn = [0, 0, 0]) => {  // build: a function that fills a group
  const g = new THREE.Group(), o = new THREE.Group();
  build(g); o.add(g); o.position.set(x, y, z); o.scale.setScalar(k); o.rotation.set(...turn); parent.add(o);
  return o;
};
const lamp = (S, color, power, x, y, z) => { const l = new THREE.PointLight(color, power, 0, 1.6); l.position.set(x, y, z); S.add(l); };
const someone = color => G => {  // stands on y = 0, 3.7 tall
  add(G, new THREE.SphereGeometry(.72, 40, 28), gloss(color), 0, 3);
  add(G, lathe([V(0, 2.3), V(.5, 2.23), V(.85, 1.9), V(1, 1.25), V(1.02, .25), V(.9, .03), V(0, 0)]), gloss(color));
};
const pile = (n, seed = 1) => G => {  // n coins lying on each other
  for (let i = 0; i < n; i++) {
    const x = .07 * Math.sin(i * 2.4 + seed), z = .07 * Math.cos(i * 1.7 + seed), y = .13 + i * .27;
    add(G, new THREE.CylinderGeometry(.92, .92, .2, 48), mat('#ffb21c', {metalness: .5, roughness: .35}), x, y, z);
    for (const s of [-1, 1]) add(G, new THREE.TorusGeometry(.86, .06, 12, 48), gold(), x, y + s * .09, z).rotation.x = PI / 2;
  }
};
const arrow = color => G => {  // points up, 4 tall
  const g = new THREE.ExtrudeGeometry(new THREE.Shape([V(-.5, 0), V(.5, 0), V(.5, 2.2), V(1.25, 2.2), V(0, 4), V(-1.25, 2.2), V(-.5, 2.2)]),
    {depth: .5, bevelSize: .1, bevelThickness: .1, bevelSegments: 6});
  add(G, g, gloss(color), 0, 0, -.25);
};
const beam = (S, a, b, r, m) => {
  a = new THREE.Vector3(...a); b = new THREE.Vector3(...b);
  const o = add(S, new THREE.CylinderGeometry(r, r, a.distanceTo(b), 16), m);
  o.castShadow = false; o.position.copy(a).lerp(b, .5); o.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), b.sub(a).normalize());
};

// Each shows a puzzle in the middle of happening and returns what differs from the usual stage.
const scenes = {
  dice(S) {  // thrown at the viewer
    [[4.2, 3.6, 2, 1, .4, .5], [.7, 1.2, 3, .85, 1, .2], [6.1, .9, 1, .7, .3, 2], [2.6, 5.6, -2, .62, 2, 1], [-2.4, .8, 1.5, .62, .2, .8], [6.4, 5.9, -2, .6, 1.2, 2.4],
      [-5.2, .9, 1, .7, .9, 1.9], [3.6, .7, -1, .55, 0, 1], [1.6, 3.6, -3, .5, 2.1, .3], [-3.4, 1.1, -4, .5, 1.5, 1.2]]
      .forEach(([x, y, z, k, a, b]) => put(S, make.die, x, y, z, k, [a, b, a * b]));
    return {floor: '#0f6b50'};
  },
  stacks(S) {  // two players with a few coins, and the house with a tower
    put(S, someone('#4da3ff'), -5.5, 0, 0, .75); put(S, pile(2), -3.9, 0, 1, .8); put(S, someone('#ff5a5a'), -1.9, 0, 0, .75); put(S, pile(2, 5), -.3, 0, 1, .8);
    put(S, pile(20, 2), 4.4, 0, 0, 1.6); lamp(S, '#ffd21f', 30, 4, 3, 5);
    return {floor: '#4a1f9c'};
  },
  underdog(S) {  // the small one has the trophy, the giant came second
    for (const [x, h, n, c] of [[1.4, 1.9, 1, '#f4b400'], [5, .9, 2, '#aab4c4']]) {
      add(S, box(3.5, h, 3, .08), gloss(c), x, h / 2);
      const f = face(g => write(g, n, .5, .52, .9, '#17181d'), 1, 1); f.scale.setScalar(h * .75); f.position.set(x, h / 2, 1.52); S.add(f);
    }
    put(S, someone('#ffd21f'), .8, 1.9, .3, .5); put(S, make.trophy, 2.2, 2.75, .5, .42, [0, 0, .2]); put(S, someone('#ff4a4a'), 5, .9, 0, 1.32);
    return {floor: '#12479c'};
  },
  doors(S) {  // a long row of closed doors, one of them open and glowing
    const row = new THREE.Group(); S.add(row);
    add(row, new THREE.BoxGeometry(60, 9, .3), mat('#2a3f8f', {roughness: .8}), 0, 4.5, -.4);
    for (let i = -4; i < 6; i++) {
      const x = i * 2.6, open = i === 1;
      add(row, box(2.05, 4, .2, .04), gloss('#f4f1ea'), x, 2, -.2);
      add(row, new THREE.PlaneGeometry(1.7, 3.75), open ? glowing('#ffd21f', 2.2) : mat('#0b1030'), x, 1.9, -.08).castShadow = false;
      const hinge = new THREE.Group(); hinge.position.set(x - .85, 0, 0); hinge.rotation.y = open ? -1.15 : 0; row.add(hinge);
      add(hinge, box(1.7, 3.75, .12, .04), gloss('#e0402f'), .85, 1.9);
      for (const y of [1.05, 2.75]) add(hinge, box(1.15, 1.3, .08, .05), gloss('#f0563f'), .85, y, .05);
      add(hinge, new THREE.SphereGeometry(.12, 24, 16), gold(), 1.48, 1.85, .14);
    }
    row.rotation.y = -.42; row.position.set(1.2, 0, -.5); lamp(S, '#ffd21f', 40, 3.6, 2, 3);
    return {floor: '#152a6b', eye: [-1.2, 4.6, 15], at: [.3, 3.3, 0]};
  },
  crowd(S) {  // a sea of people, three of them picked out
    const picked = ['2,3', '6,2', '9,4'];
    for (let r = 0; r < 11; r++) for (let c = 0; c < 15; c++) {
      const on = picked.includes(`${c},${r}`), x = (c - 7) * 1.35 + (r % 2) * .67, z = 5 - r * 1.6;
      put(S, someone(on ? '#ffd21f' : '#4d6bb5'), x, 0, z, on ? .56 : .42);
      if (on) lamp(S, '#ffd21f', 7, x, 2.6, z + 1);
    }
    return {floor: '#12307a', eye: [0, 9, 17], at: [0, 2.2, 0]};
  },
  shrinking(S) {  // the money melts away, step by step
    [11, 8, 6, 4, 2, 1].forEach((n, i) => put(S, pile(n, i), -5.7 + i * 2.25, 0, 0, 1));
    return {floor: '#8c1532'};
  },
  arrows(S) {  // two go up, but the big one goes down
    put(S, arrow('#25d366'), -4.9, .1, 0, .8, [0, .3, 0]); put(S, arrow('#25d366'), -1.8, .1, 0, .8, [0, .3, 0]);
    put(S, arrow('#ff3b30'), 3.9, 6.6, 0, 1.6, [0, -.3, PI]); lamp(S, '#ff5040', 25, 4, 1, 5);
    return {floor: '#123a8c'};
  },
  friends(S) {  // everyone is linked to the same popular one
    const hub = [2.5, 1.9, 0];
    put(S, someone('#ffd21f'), 2.5, 0, 0, 1.05);
    for (const [x, z, k] of [[-5.4, 1, .6], [-2.3, 3, .6], [-1.6, -4, .6], [5.5, 2.5, .6], [6.4, -3, .6]]) { put(S, someone('#4da3ff'), x, 0, z, k); beam(S, hub, [x, 1.1, z], .07, glowing('#ffd21f', 1.6)); }
    return {floor: '#5a1fa0'};
  },
  slices(S) {  // a whole pizza, then half, a quarter, an eighth ...
    let x = -4.6;
    [[1, 1.75], [2, 1.75], [4, 1.75], [8, 1.75], [16, 1.75]].forEach(([n, R], i) => {
      const a = 2 * PI / n, from = n === 1 ? 0 : PI / 2 - a / 2, g = new THREE.Group(), half = n < 3 ? R : R * Math.sin(a / 2);
      const wedge = (r, h, m, z) => { const s = new THREE.Shape(); if (n > 1) s.moveTo(0, 0), s.lineTo(r * Math.cos(from), r * Math.sin(from)); s.absarc(0, 0, r, from, from + a); add(g, new THREE.ExtrudeGeometry(s, {depth: h, bevelEnabled: false, curveSegments: 64}), m, 0, 0, z); };
      wedge(R, .22, mat('#b8691f', {roughness: .6}), 0); wedge(R * .88, .1, mat('#ffc64a', {roughness: .45}), .2);
      for (let k = 0; k < 16 / n; k++) { const t = from + (k + .5) * PI / 8, d = (k % 2 ? .45 : .7) * R; add(g, disc(n > 8 ? .12 : .23, .07), gloss('#a8160d'), d * Math.cos(t), d * Math.sin(t), .33).rotation.x = PI / 2; }
      if (i) x += half + .3;
      g.rotation.x = -PI / 2 + .35; g.position.set(x, .5, 2.6); S.add(g); x += half;
    });
    return {floor: '#0f6b50', eye: [0, 9.5, 14], at: [0, 1.5, 0]};
  },
  hill(S) {  // blindfolded on a steep slope
    const h = x => 3.5 * Math.exp(-((x - 5) ** 2) / 12), g = new THREE.PlaneGeometry(40, 16, 200, 80); g.rotateX(-PI / 2);
    const p = g.attributes.position;
    for (let i = 0; i < p.count; i++) p.setY(i, h(p.getX(i)) * Math.exp(-(p.getZ(i) ** 2) / 40));
    g.computeVertexNormals();
    add(S, g, mat('#35b34a', {roughness: .8}), 0, .02);
    put(S, G => { someone('#ffd21f')(G); add(G, new THREE.CylinderGeometry(.75, .75, .32, 48), mat('#101014', {roughness: .6}), 0, 3.1); }, 4.2, h(4.2) - .1, .3, .68, [0, 0, .16]);
    return {floor: '#1b7fd1'};
  },
  loops(S) {  // strings tied into a tangle of loops
    ['#ff3b30', '#ffd21f', '#25d366', '#2fa8ff', '#ff7ad9'].forEach((c, i) => {
      const at = [[-.1, 1.6], [2.1, 2.7], [4.3, 1.6], [5, 3.7], [-2.8, 1.5]][i], pts = [...Array(24)].map((_, k) => { const t = k * PI / 12, r = 1.55 + .22 * Math.sin(3 * t + i);
        return new THREE.Vector3(at[0] + r * Math.cos(t), at[1] + r * .85 * Math.sin(t), .75 * Math.sin(2 * t + i * 1.3) + .8); });
      add(S, new THREE.TubeGeometry(new THREE.CatmullRomCurve3(pts, true), 200, .2, 20, true), gloss(c));
    });
    return {floor: '#16306f'};
  },
  steps(S) {  // footprints that shrink on the way to a wall
    const w = new THREE.Group(); w.rotation.y = -PI / 2; w.position.set(5, 6, 0); S.add(w);
    add(w, new THREE.BoxGeometry(26, 12, .5), mat('#8d8379', {roughness: 1}), 0, 0, -.31);
    let seed = 7; const rnd = () => (seed = seed * 16807 % 2147483647) / 2147483647;
    for (let r = 0; r < 24; r++) for (let k = 0; k < 22; k++) {
      const c = new THREE.Color('#b0402a').offsetHSL((rnd() - .5) * .02, (rnd() - .5) * .15, (rnd() - .5) * .1);
      add(w, box(1.18, .43, .3, .04), mat(c, {roughness: .8}), (k - 10.75 + (r % 2) * .5) * 1.25, (r - 11.5) * .5, -.1 + rnd() * .04);
    }
    const half = [[0, -.3], [.5, -.34], [.95, -.27], [1.5, -.4], [2.1, -.46], [2.6, -.3], [2.78, .05], [2.6, .34], [2.1, .42], [1.5, .3], [.95, .24], [.5, .3], [0, .28], [-.2, 0], [0, -.3]];
    const sole = new THREE.Shape(new THREE.SplineCurve(half.map(p => V(...p))).getPoints(120));
    for (let i = 0, x = -7.5, k = 1.55; i < 10; i++, x += (4.93 - x) * .36, k *= .62) {
      const z = 1.9 + (i % 2 ? -1 : 1) * .62 * k;
      const o = put(S, G => {
        add(G, new THREE.ExtrudeGeometry(sole, {depth: .03, bevelSize: .03, bevelThickness: .02}), glowing('#ffc400')).castShadow = false;
        for (const t of [.12, .42, 1.35, 1.62, 1.89, 2.16, 2.43]) add(G, new THREE.BoxGeometry(.08, t < 1 ? .42 : .58, .02), mat('#a35a00'), t, -.02, .075).castShadow = false;
      }, x, .03, z, k, [-PI / 2, 0, 0]);
      if (i % 2) o.scale.y = -k;
      if (i < 6) lamp(S, '#ff9a00', 2.5 * k * k, x + 1.3 * k, .8 * k, z);
    }
    lamp(S, '#ffc400', 14, 4.3, .5, 1.9);
    return {floor: '#16408c', eye: [-1.2, 14, 12.5], at: [-.35, 0, -.9]};
  },
};

function scene(R, S, name) {
  const {floor, eye = [0, 4.6, 16], at = [0, 2.7, 0]} = scenes[name](S), cam = new THREE.PerspectiveCamera(30, 1280 / 720, .1, 200);
  const back = new THREE.Color(floor);
  add(S, new THREE.PlaneGeometry(200, 200), mat(floor, {roughness: .7})).rotation.x = -PI / 2;
  S.background = back.clone().multiplyScalar(.55); S.fog = new THREE.Fog(S.background, 20, 42);
  const key = new THREE.SpotLight('#fff', 110, 0, .7, .6, 1.4);
  key.position.set(-6, 16, 11); key.target.position.set(1, 0, 0); key.castShadow = true;
  key.shadow.mapSize.set(2048, 2048); key.shadow.normalBias = .03; key.shadow.radius = 6;
  S.add(key, key.target);
  S.environmentIntensity = .35;
  cam.position.set(...eye); cam.lookAt(...at);
  const c = new EffectComposer(R, new THREE.WebGLRenderTarget(2560, 1440, {type: THREE.HalfFloatType, samples: 4}));
  for (const pass of [new RenderPass(S, cam), new UnrealBloomPass(V(1280, 720), .35, .5, 1.6), new OutputPass()]) c.addPass(pass);
  c.render();
}

const lines = words => {  // up to 3 words: one a line; more: balanced over two or three lines
  if (words.length <= 3) return words;
  const n = words.length < 5 ? 2 : 3, size = Math.ceil(words.length / n);
  return [...Array(n)].map((_, i) => words.slice(i * size, (i + 1) * size).join(' ')).filter(Boolean);
};

window.draw = async ({text, object, picture}) => {
  await document.fonts.load('900 100px "Inter Display"');
  const T = document.querySelector('#text');
  const words = text.toUpperCase().split(/\s+/).filter(Boolean), wide = object in scenes;
  document.body.className = wide ? 'scene' : '';
  T.replaceChildren(...(wide && words.length === 3 ? [words.slice(0, 2).join(' '), words[2]] : lines(words)).map(l => Object.assign(document.createElement('div'), {textContent: l})));
  T.style.fontSize = Math.min(168, 168 * (wide ? 800 : 590) / T.offsetWidth, 168 * (wide ? 290 : 620) / T.offsetHeight) + 'px';
  if (glow[object]) document.documentElement.style.setProperty('--glow', glow[object]);
  if (!object) {
    const img = Object.assign(new Image(), {id: 'pic', src: picture});
    document.body.prepend(img);
    return img.decode();
  }
  const R = new THREE.WebGLRenderer({antialias: true, alpha: true, preserveDrawingBuffer: true});
  R.setPixelRatio(2); R.setSize(1280, 720);
  R.toneMapping = THREE.ACESFilmicToneMapping;
  R.shadowMap.enabled = true;
  document.body.prepend(R.domElement);
  const S = new THREE.Scene();
  S.environment = new THREE.PMREMGenerator(R).fromScene(new RoomEnvironment(), .02).texture;
  if (wide) return scene(R, S, object);
  const cam = new THREE.PerspectiveCamera(28, 1280 / 720, .1, 100), G = new THREE.Group();
  S.environmentIntensity = .6;
  const key = new THREE.DirectionalLight('#fff3e0', 2.6), rim = new THREE.DirectionalLight('#ff9a3c', 2);
  key.position.set(-5, 8, 9); rim.position.set(7, 3, -4);
  key.castShadow = true; key.shadow.mapSize.set(2048, 2048); key.shadow.normalBias = .03;
  S.add(key, rim, G);
  make[object](G);
  cam.position.z = 16;
  // fit it into the right half: 3.3 units either side of x = 3.5 would touch the words and the edge
  const b = new THREE.Box3().setFromObject(G, true), size = b.getSize(new THREE.Vector3()), k = Math.min(6 / size.x, 6.7 / size.y);
  const holder = new THREE.Group(); S.add(holder); holder.add(G);
  G.position.sub(b.getCenter(new THREE.Vector3()));
  holder.scale.setScalar(k); holder.position.x = 3.45;
  R.render(S, cam);
};
window.objects = [...Object.keys(make), ...Object.keys(scenes)];
window.ready = true;
