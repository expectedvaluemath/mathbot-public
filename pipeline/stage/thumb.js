// The long video's thumbnail: one big glossy object on a dark glow, and up to four words. See thumb.py.
import * as THREE from 'three';
import {RoomEnvironment} from 'three/addons/environments/RoomEnvironment.js';
import {RoundedBoxGeometry} from 'three/addons/geometries/RoundedBoxGeometry.js';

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

const lines = words => {  // up to 3 words: one a line; more: balanced over two or three lines
  if (words.length <= 3) return words;
  const n = words.length < 5 ? 2 : 3, size = Math.ceil(words.length / n);
  return [...Array(n)].map((_, i) => words.slice(i * size, (i + 1) * size).join(' ')).filter(Boolean);
};

window.draw = async ({text, object, picture}) => {
  await document.fonts.load('900 100px "Inter Display"');
  const T = document.querySelector('#text');
  T.replaceChildren(...lines(text.toUpperCase().split(/\s+/).filter(Boolean)).map(l => Object.assign(document.createElement('div'), {textContent: l})));
  T.style.fontSize = Math.min(168, 168 * 590 / T.offsetWidth, 168 * 620 / T.offsetHeight) + 'px';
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
  const S = new THREE.Scene(), cam = new THREE.PerspectiveCamera(28, 1280 / 720, .1, 100), G = new THREE.Group();
  S.environment = new THREE.PMREMGenerator(R).fromScene(new RoomEnvironment(), .02).texture;
  S.environmentIntensity = .6;
  const key = new THREE.DirectionalLight('#fff3e0', 2.6), rim = new THREE.DirectionalLight('#ff9a3c', 2);
  key.position.set(-5, 8, 9); rim.position.set(7, 3, -4);
  key.castShadow = true; key.shadow.mapSize.set(2048, 2048); key.shadow.normalBias = .03;
  S.add(key, rim, G);
  make[object](G);
  cam.position.z = 16;
  // fit it into the right half: 3.35 units either side of x = 3.5 would touch the words and the edge
  const b = new THREE.Box3().setFromObject(G, true), size = b.getSize(new THREE.Vector3()), k = Math.min(5.6 / size.x, 6 / size.y);
  const holder = new THREE.Group(); S.add(holder); holder.add(G);
  G.position.sub(b.getCenter(new THREE.Vector3()));
  holder.scale.setScalar(k); holder.position.x = 3.45;
  R.render(S, cam);
};
window.objects = Object.keys(make);
window.ready = true;
