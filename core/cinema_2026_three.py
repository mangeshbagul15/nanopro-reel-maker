"""
Studio V33 / V35 / V37 / V38 — True Three.js WebGL2 3D + Screen-Space HUD Compositor
=====================================================================================
Renders genuine 3D PBR geometries, metallic/glass materials, volumetric light cones,
animated 3D excavator cranes, rotating hologram rings, X-ray cutaway wafers, and
synchronized microstep animations offline using bundled `core/assets/three.min.js`.
"""

from __future__ import annotations

import html
import json
import re
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict

from core.config import DEFAULT_WATERMARK

_THREE_JS_PATH = Path(__file__).resolve().parent / "assets" / "three.min.js"

_ACCENT_HEX: Dict[str, str] = {
    "crimson": "#F43F5E",
    "rose": "#F43F5E",
    "amber": "#F59E0B",
    "gold": "#FBBF24",
    "cyan": "#38BDF8",
    "emerald": "#10B981",
    "purple": "#A855F7",
    "mint": "#34D399",
}


@lru_cache(maxsize=1)
def _load_three_js() -> str:
    if _THREE_JS_PATH.exists():
        return _THREE_JS_PATH.read_text(encoding="utf-8")
    return ""


def _esc(val: Any) -> str:
    return html.escape(str(val if val is not None else ""))


_THREE_TEMPLATE = """<!DOCTYPE html>
<html><head><meta charset="utf-8"/>
<style>
*{box-sizing:border-box;margin:0;padding:0}
html,body{width:__W__px;height:__H__px;overflow:hidden;background:__BODY_BG__;color:#F8FAFC;font-family:'Segoe UI',Inter,-apple-system,sans-serif;position:relative}
#glCv,#hudCv{position:absolute;inset:0;width:100%;height:100%;display:block}
#hudCv{z-index:3;pointer-events:none}
.top-hud{position:absolute;top:__TOP_PAD__px;left:__SIDE_PAD__px;right:__SIDE_PAD__px;z-index:10;pointer-events:none;display:flex;flex-direction:column;gap:__GAP__px}
.segbar{display:grid;grid-template-columns:repeat(__TOT__,1fr);gap:6px;opacity:.88}
.seg{height:4px;border-radius:99px;background:rgba(255,255,255,.14)}
.seg.done{background:#10B981}
.seg.act{background:linear-gradient(90deg,__ACC%,#FFFFFF);box-shadow:0 0 10px __ACC%}
.wm-row{display:flex;justify-content:space-between;align-items:center}
.step-pill{padding:5px 14px;border-radius:999px;background:rgba(8,14,28,.76);border:1.3px solid __ACC__88;font:800 __STEP_FS__px Consolas,monospace;letter-spacing:.7px;color:__ACC__;opacity:.94}
.wmpill{padding:6px 16px;border-radius:999px;background:rgba(8,14,28,.78);border:1.4px solid rgba(255,255,255,.24);font:800 __WM_FS__px 'Segoe UI',sans-serif;letter-spacing:.3px;color:rgba(248,250,252,.94)}
.kara-wrap{position:absolute;left:__SIDE_PAD__px;right:__SIDE_PAD__px;bottom:__KARA_BOT__px;z-index:12;text-align:center;pointer-events:none}
.kara{display:inline-block;max-width:92%;padding:10px 22px;border-radius:16px;background:rgba(4,8,18,.72);border:1px solid rgba(255,255,255,.14);font:800 __KARA_FS__px/1.35 'Segoe UI',sans-serif;color:#E2E8F0;text-shadow:0 2px 10px rgba(0,0,0,.9)}
</style></head>
<body>
<canvas id="glCv" width="__W__" height="__H__"></canvas>
<canvas id="hudCv" width="__W__" height="__H__"></canvas>
<div class="top-hud">
  <div class="segbar">__SEGS__</div>
  <div class="wm-row"><span class="step-pill" id="stepPill">MICROSTEP</span><span class="wmpill">__WM__</span></div>
</div>
__KARA_BLOCK__
<script>__THREE_JS__</script>
<script>
(function(){
const S = __STATE_JSON__;
const W = __W__, H = __H__;
const glCv = document.getElementById('glCv');
const hudCv = document.getElementById('hudCv');
const hctx = hudCv.getContext('2d');
const stepPill = document.getElementById('stepPill');
const kar = document.getElementById('kara');

const clamp = (v,a,b) => Math.max(a, Math.min(b, v));
const lerp = (a,b,t) => a + (b-a)*t;
const easeOut = t => 1 - Math.pow(1 - clamp(t,0,1), 3);
const segP = (p, a, b) => clamp((p - a) / Math.max(0.001, b - a), 0, 1);

// Create Procedural Radial Glow Texture for 3D Additive Light Sprites
function makeGlowTex(hex, innerHex){
  const c = document.createElement('canvas'); c.width = 128; c.height = 128;
  const g = c.getContext('2d');
  const rg = g.createRadialGradient(64,64,2,64,64,62);
  rg.addColorStop(0, innerHex || '#FFFFFF');
  rg.addColorStop(0.28, hex);
  rg.addColorStop(1, 'rgba(0,0,0,0)');
  g.fillStyle = rg; g.fillRect(0,0,128,128);
  return new THREE.CanvasTexture(c);
}

// Create Wood Grain Procedural Texture for Diorama Tabletop
function makeWoodTex(){
  const c = document.createElement('canvas'); c.width = 512; c.height = 512;
  const g = c.getContext('2d');
  const lg = g.createLinearGradient(0,0,512,512);
  lg.addColorStop(0,'#4A2A15'); lg.addColorStop(0.5,'#2E190C'); lg.addColorStop(1,'#190D06');
  g.fillStyle = lg; g.fillRect(0,0,512,512);
  g.strokeStyle = 'rgba(20,8,2,0.34)'; g.lineWidth = 3;
  for(let y=0;y<512;y+=14){
    g.beginPath(); g.moveTo(0,y);
    g.bezierCurveTo(170, y+Math.sin(y)*8, 340, y-Math.cos(y)*8, 512, y);
    g.stroke();
  }
  return new THREE.CanvasTexture(c);
}

// Create Striped Boom Gate Texture
function makeStripeTex(){
  const c = document.createElement('canvas'); c.width = 256; c.height = 64;
  const g = c.getContext('2d');
  g.fillStyle = '#EF4444'; g.fillRect(0,0,256,64);
  g.fillStyle = '#F8FAFC';
  for(let x=-64;x<320;x+=48){
    g.beginPath(); g.moveTo(x,0); g.lineTo(x+24,0); g.lineTo(x+44,64); g.lineTo(x+20,64); g.closePath(); g.fill();
  }
  return new THREE.CanvasTexture(c);
}

// Three.js Renderer Setup
const renderer = new THREE.WebGLRenderer({ canvas: glCv, antialias: true, alpha: true, preserveDrawingBuffer: true });
renderer.setSize(W, H, false);
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFSoftShadowMap;
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 1.18;

const scene = new THREE.Scene();
const isPort = (W < H);
const fov = isPort ? 52 : 34;
const zMul = isPort ? 1.56 : 1.0;
const cam = new THREE.PerspectiveCamera(fov, W/H, 0.1, 160);

function proj(v3){
  const v = v3.clone().project(cam);
  return { x: (v.x*0.5 + 0.5)*W, y: (-v.y*0.5 + 0.5)*H, z: v.z };
}

function addGlowSprite(x,y,z,scale,hex,op){
  const mat = new THREE.SpriteMaterial({ map: makeGlowTex(hex), transparent: true, blending: THREE.AdditiveBlending, opacity: op||0.75, depthWrite: false });
  const sp = new THREE.Sprite(mat);
  sp.position.set(x,y,z); sp.scale.set(scale,scale,1);
  scene.add(sp);
  return sp;
}

function addPtLight(x,y,z,hex,inten,dist){
  const l = new THREE.PointLight(hex, inten, dist);
  l.position.set(x,y,z);
  scene.add(l);
  return l;
}

// Track dynamic labels & update callbacks populated per style
const dynamicHooks = [];
let labelSpecs = [];

// =========================================================================
// 1. V33 — PIXAR / SPLINE 3D ISOMETRIC WORLD (REAL 3D SCENE + MICROSTEPS)
// =========================================================================
if(S.style === 'v33_spline_3d_world' || S.style === 'banking_pastel_etl' || S.style === 'banking_reference_world'){
  const pastelBanking = S.style === 'banking_pastel_etl' || S.style === 'banking_reference_world';
  const referenceBanking = S.style === 'banking_reference_world';
  scene.background = new THREE.Color(pastelBanking ? 0xf5f9ff : 0x060b16);
  scene.fog = new THREE.FogExp2(pastelBanking ? 0xeaf4ff : 0x060b16, pastelBanking ? 0.010 : 0.022);
  scene.add(new THREE.AmbientLight(pastelBanking ? 0xdceeff : 0x88b4ff, pastelBanking ? 1.25 : 0.72));
  const key = new THREE.DirectionalLight(0xffffff, pastelBanking ? 2.15 : 1.45);
  key.position.set(8, 14, 9); key.castShadow = true;
  key.shadow.mapSize.set(1024,1024);
  scene.add(key);

  // Glossy studio floor; banking mode uses the supplied white/pastel reference language.
  const floor = new THREE.Mesh(
    new THREE.PlaneGeometry(42, 42),
    new THREE.MeshStandardMaterial({ color: pastelBanking ? 0xe8f2fb : 0x09101f, metalness: pastelBanking ? 0.18 : 0.52, roughness: pastelBanking ? 0.34 : 0.48 })
  );
  floor.rotation.x = -Math.PI/2; floor.position.y = -0.02; floor.receiveShadow = true;
  scene.add(floor);

  const kind = S.kind;
  if(kind === 'breach_clock'){
    const pLight = new THREE.PointLight(0xf43f5e, 3.8, 18); pLight.position.set(-1.2, 3.5, 2.0); scene.add(pLight);
    const cLight = new THREE.PointLight(0x38bdf8, 2.2, 14); cLight.position.set(-3.2, 2.2, 1.5); scene.add(cLight);

    // 4 Glossy Server Rack Towers with Glowing Cyan LEDs
    const racks = [];
    for(let i=0;i<4;i++){
      const grp = new THREE.Group();
      const cab = new THREE.Mesh(new THREE.BoxGeometry(0.95, 2.3, 0.95), new THREE.MeshStandardMaterial({color:0x131d33, metalness:0.7, roughness:0.3}));
      cab.position.y = 1.15; cab.castShadow = true; grp.add(cab);
      for(let l=0;l<5;l++){
        const led = new THREE.Mesh(new THREE.BoxGeometry(0.62, 0.06, 0.05), new THREE.MeshBasicMaterial({color: (i===2&&l===3)?0xf43f5e:0x22d3ee}));
        led.position.set(0, 0.45+l*0.36, 0.49); grp.add(led);
      }
      grp.position.set(-3.6 + i*1.25, 0, -1.6 + i*0.25);
      scene.add(grp); racks.push(grp);
    }

    // Giant 3D Glowing Crimson/Amber Breach Clock
    const clockGrp = new THREE.Group();
    const bezel = new THREE.Mesh(new THREE.TorusGeometry(1.45, 0.14, 24, 64), new THREE.MeshStandardMaterial({color:0xff4d30, emissive:0xe11d48, emissiveIntensity:1.5, metalness:0.5, roughness:0.2}));
    const face = new THREE.Mesh(new THREE.CylinderGeometry(1.40, 1.40, 0.18, 48), new THREE.MeshStandardMaterial({color:0x160911, metalness:0.4, roughness:0.4}));
    face.rotation.x = Math.PI/2;
    clockGrp.add(bezel, face);
    const hrHand = new THREE.Mesh(new THREE.BoxGeometry(0.09, 0.72, 0.08), new THREE.MeshBasicMaterial({color:0xfde68a}));
    hrHand.position.set(0, 0.30, 0.14);
    const minPivot = new THREE.Group(); minPivot.position.set(0,0,0.16);
    const minHand = new THREE.Mesh(new THREE.BoxGeometry(0.06, 1.05, 0.06), new THREE.MeshBasicMaterial({color:0xffffff}));
    minHand.position.y = 0.46; minPivot.add(minHand);
    clockGrp.add(hrHand, minPivot);
    clockGrp.position.set(-1.3, 2.35, -0.3);
    clockGrp.rotation.y = 0.25;
    scene.add(clockGrp);
    addGlowSprite(-1.3, 2.35, -0.3, 4.6, '#F43F5E', 0.45);

    // 3D Stylized Pixar SRE Character Standing Right
    const charGrp = new THREE.Group();
    const legMat = new THREE.MeshStandardMaterial({color:0x1e3a5f, roughness:0.6});
    const l1 = new THREE.Mesh(new THREE.CylinderGeometry(0.14,0.13,0.9,16), legMat); l1.position.set(-0.18, 0.45, 0);
    const l2 = l1.clone(); l2.position.x = 0.18;
    const torso = new THREE.Mesh(new THREE.CylinderGeometry(0.36,0.40,1.05,20), new THREE.MeshStandardMaterial({color:0x27344a, roughness:0.5}));
    torso.position.y = 1.38; torso.castShadow = true;
    const head = new THREE.Mesh(new THREE.SphereGeometry(0.32,24,24), new THREE.MeshStandardMaterial({color:0xf3bfa0, roughness:0.45}));
    head.position.y = 2.18;
    const hair = new THREE.Mesh(new THREE.SphereGeometry(0.33,20,20,0,Math.PI*2,0,Math.PI*0.55), new THREE.MeshStandardMaterial({color:0x1c1917, roughness:0.7}));
    hair.position.set(0, 2.24, -0.02); hair.rotation.x = -0.3;
    charGrp.add(l1, l2, torso, head, hair);
    charGrp.position.set(2.35, 0, 0.95); charGrp.rotation.y = -0.5;
    scene.add(charGrp);

    const baseCam = new THREE.Vector3(0.1, 4.6, 10.2*zMul);
    dynamicHooks.push((P) => {
      // Microstep 1 (0..0.35): Camera glides in + racks light up
      // Microstep 2 (0.35..0.75): Clock sweeps past 06:00 toward 06:42
      // Microstep 3 (0.75..1.00): P1 bubbles pop & pulse
      const fly = easeOut(segP(P, 0, 0.45));
      cam.position.set(lerp(1.4, baseCam.x, fly), lerp(5.6, baseCam.y, fly), lerp(12.2*zMul, baseCam.z, fly));
      cam.lookAt(-0.1, 1.55, 0.0);
      minPivot.rotation.z = -(0.4 + 2.8 * easeOut(segP(P, 0.15, 0.85)));
      pLight.intensity = 3.2 + 1.5*Math.sin(P*Math.PI*8);
      charGrp.position.y = 0.04 * Math.sin(P*Math.PI*4);

      labelSpecs = [];
      const cp = proj(clockGrp.position.clone().add(new THREE.Vector3(0, -1.9, 0)));
      labelSpecs.push({ x: cp.x, y: cp.y, txt: '06:' + String(Math.round(lerp(5, 42, segP(P, 0.15, 0.85)))).padStart(2,'0') + '  ·  ' + S.fault, bg:'rgba(80,10,22,0.92)', bd:'#F43F5E', fg:'#FFFFFF', sc: 1 });
      if(P > 0.30){
        [[0.0, 2.85, 0.3], [-0.75, 2.55, 0.45], [0.75, 2.50, 0.6]].forEach(([dx,dy,th]) => {
          const ap = easeOut(segP(P, th, th+0.2));
          if(ap > 0.05){
            const bp = proj(charGrp.position.clone().add(new THREE.Vector3(dx, dy, 0)));
            labelSpecs.push({ x: bp.x, y: bp.y - 10*Math.sin(P*10+dx), txt: 'P1', bg:'#B91C1C', bd:'#FCA5A5', fg:'#FFFFFF', sc: ap });
          }
        });
      }
    });
  } else if(kind === 'decision_matrix'){
    // SCENE 3: SRE DECISION MATRIX — 3 Illuminated 3D Pedestals (1. RESTART | 2. CHECKPOINT | 3. ROLLBACK)
    addPtLight(-2.6, 3.2, 2.2, 0x38bdf8, 3.2, 14);
    addPtLight(0.0, 3.8, 2.5, 0x10b981, 4.4, 16);
    addPtLight(2.6, 3.2, 2.2, 0xa855f7, 3.2, 14);

    const pillars = [
      { x: -2.65, h: 1.55, col: 0x38bdf8, em: 0x0284c7, title: S.left || '1. RESTART', sub: 'LATE FILE · ~3m' },
      { x: 0.0, h: 2.35, col: 0x34d399, em: 0x059669, title: S.mid || '2. CHECKPOINT', sub: 'OFFSET #03 · 0 DUPES' },
      { x: 2.65, h: 1.75, col: 0xc084fc, em: 0x7e22ce, title: S.right || '3. ROLLBACK', sub: 'CORRUPT -> v418' },
    ];
    const pMeshes = pillars.map((pl, idx) => {
      const grp = new THREE.Group();
      const box = new THREE.Mesh(
        new THREE.BoxGeometry(1.55, pl.h, 1.35),
        new THREE.MeshStandardMaterial({color: 0x0f1c33, emissive: pl.em, emissiveIntensity: idx===1?0.75:0.45, metalness:0.55, roughness:0.25})
      );
      box.position.y = pl.h*0.5; box.castShadow = true; grp.add(box);
      const topTrim = new THREE.Mesh(new THREE.BoxGeometry(1.62, 0.12, 1.42), new THREE.MeshBasicMaterial({color: pl.col}));
      topTrim.position.y = pl.h + 0.05; grp.add(topTrim);
      const gem = new THREE.Mesh(
        new THREE.OctahedronGeometry(0.36, 0),
        new THREE.MeshStandardMaterial({color: pl.col, emissive: pl.em, emissiveIntensity:1.4, roughness:0.15})
      );
      gem.position.y = pl.h + 0.72; grp.add(gem);
      grp.position.set(pl.x, 0, idx===1 ? 0.45 : -0.35);
      scene.add(grp);
      return { grp, gem, pl };
    });
    const selRing = new THREE.Mesh(new THREE.TorusGeometry(1.18, 0.07, 16, 48), new THREE.MeshBasicMaterial({color:0x6ee7b7}));
    selRing.rotation.x = Math.PI/2; selRing.position.set(0, 0.12, 0.45);
    scene.add(selRing);

    dynamicHooks.push((P) => {
      const fly = easeOut(segP(P, 0, 0.42));
      cam.position.set(lerp(-1.0, 0.0, fly), lerp(6.2, 4.9, fly), lerp(12.2*zMul, 10.4*zMul, fly));
      cam.lookAt(0, 1.35, 0);

      labelSpecs = [];
      pMeshes.forEach((it, idx) => {
        const rise = easeOut(segP(P, idx*0.20, idx*0.20 + 0.35));
        it.grp.scale.set(1, Math.max(0.08, rise), 1);
        it.gem.rotation.y = P*2.4 + idx;
        it.gem.position.y = it.pl.h + 0.72 + 0.12*Math.sin(P*8 + idx);
        const topP = proj(new THREE.Vector3(it.pl.x, it.pl.h + 1.35, idx===1?0.45:-0.35));
        const subP = proj(new THREE.Vector3(it.pl.x, 0.45, idx===1?0.95:0.25));
        labelSpecs.push({ x: topP.x, y: topP.y, txt: it.pl.title, bg:'rgba(8,18,38,0.94)', bd:'#'+it.pl.col.toString(16).padStart(6,'0'), fg:'#FFFFFF', sc: rise });
        labelSpecs.push({ x: subP.x, y: subP.y, txt: it.pl.sub, bg:'rgba(5,12,24,0.88)', bd:'#475569', fg:'#CBD5E1', sc: rise });
      });
      const ringFocus = segP(P, 0.45, 0.85);
      selRing.scale.setScalar(1.0 + 0.15*Math.sin(P*10));
      selRing.position.x = lerp(-2.65, 0.0, easeOut(ringFocus));
    });
  } else if(kind === 'checkpoint_lab'){
    // SCENE 4: CHECKPOINT RECOVERY — PART 1..3 Safe -> Skip Broken -> Glowing Green Control-M Bypass -> MERGE ZERO DUPES -> 100%
    addPtLight(-2.8, 3.0, 1.5, 0x38bdf8, 3.5, 16);
    addPtLight(0.2, 2.8, 1.8, 0x10b981, 4.5, 18);

    const oraCyl = new THREE.Mesh(new THREE.CylinderGeometry(0.95, 0.95, 1.9, 32), new THREE.MeshStandardMaterial({color:0x1d4ed8, metalness:0.6, roughness:0.25}));
    oraCyl.position.set(-3.2, 0.95, -1.0); oraCyl.castShadow = true; scene.add(oraCyl);

    // Floating Angled 3D Control-M Glass Console Slab
    const conBox = new THREE.Mesh(new THREE.BoxGeometry(3.2, 1.85, 0.18), new THREE.MeshStandardMaterial({color:0x0c243a, emissive:0x047857, emissiveIntensity:0.6, metalness:0.4, roughness:0.2}));
    conBox.position.set(-0.2, 2.25, -0.4); conBox.rotation.y = 0.18; conBox.castShadow = true; scene.add(conBox);
    const conTrim = new THREE.LineSegments(new THREE.EdgesGeometry(conBox.geometry), new THREE.LineBasicMaterial({color:0x6ee7b7}));
    conTrim.position.copy(conBox.position); conTrim.rotation.copy(conBox.rotation); scene.add(conTrim);

    // Bridge Highway + Emerald Checkpoint Cubes Streaming Into Target Snowflake
    const deck = new THREE.Mesh(new THREE.BoxGeometry(7.8, 0.24, 1.25), new THREE.MeshStandardMaterial({color:0x162b3a, metalness:0.55, roughness:0.35}));
    deck.position.set(0.1, 0.55, 0.45); deck.rotation.y = -0.24; scene.add(deck);

    const targetBox = new THREE.Mesh(new THREE.BoxGeometry(1.15, 2.0, 1.15), new THREE.MeshStandardMaterial({color:0x064e3b, emissive:0x10b981, emissiveIntensity:0.7, metalness:0.5, roughness:0.3}));
    targetBox.position.set(3.2, 1.0, 1.25); targetBox.castShadow = true; scene.add(targetBox);

    const cubes = [];
    for(let k=0;k<4;k++){
      const cb = new THREE.Mesh(new THREE.BoxGeometry(0.45,0.45,0.45), new THREE.MeshStandardMaterial({color:0x34d399, emissive:0x10b981, emissiveIntensity:1.25}));
      cb.castShadow = true; scene.add(cb); cubes.push(cb);
    }

    dynamicHooks.push((P) => {
      const fly = easeOut(segP(P, 0, 0.42));
      cam.position.set(lerp(-0.9, 0.0, fly), lerp(6.2, 4.9, fly), lerp(12.4*zMul, 10.4*zMul, fly));
      cam.lookAt(0, 1.25, 0.2);

      const flow = easeOut(segP(P, 0.18, 0.92));
      cubes.forEach((cb, k) => {
        const u = clamp(0.15 + ((flow*0.85 + k*0.22) % 0.85), 0.1, 0.96);
        cb.position.set(lerp(-3.0, 3.0, u), 0.92, lerp(-0.4, 1.1, u));
        cb.rotation.y = P*2.6 + k;
      });
      const pct = Math.round(lerp(S.p_from, S.p_to, easeOut(segP(P, 0.25, 0.86))));
      const cP = proj(conBox.position.clone().add(new THREE.Vector3(0, 0.15, 0.2)));
      const pP = proj(oraCyl.position.clone().add(new THREE.Vector3(0, 1.65, 0)));
      const tP = proj(targetBox.position.clone().add(new THREE.Vector3(0, 1.45, 0)));
      const gP = proj(new THREE.Vector3(1.1, 0.2, 1.4));
      labelSpecs = [
        { x: pP.x, y: pP.y, txt: S.left || 'PART 1..3 ✓', bg:'rgba(10,30,65,0.94)', bd:'#38BDF8', fg:'#FFFFFF', sc: 1 },
        { x: cP.x, y: cP.y, txt: 'CKPT #03  ·  ' + S.p_from + '% → ' + pct + '%', bg:'rgba(6,44,32,0.95)', bd:'#6EE7B7', fg:'#FFFFFF', sc: 1 },
        { x: tP.x, y: tP.y, txt: S.right || 'PART 4..5 ✓', bg:'rgba(6,78,59,0.95)', bd:'#34D399', fg:'#FFFFFF', sc: 1 },
        { x: gP.x, y: gP.y, txt: 'MERGE  ·  ZERO DUPES ✓', bg:'rgba(6,44,32,0.95)', bd:'#34D399', fg:'#A7F3D0', sc: easeOut(segP(P, 0.50, 0.85)) },
      ];
    });
  } else if(kind === 'snapshot_rollback'){
    // SCENE 5: ATOMIC ROLLBACK — Corrupt v419 BAD Ring Rewound to v418 CLEAN + Golden BOD Gate Lock Pod
    addPtLight(-1.8, 2.6, 1.5, 0xa855f7, 4.2, 16);
    addPtLight(2.1, 2.2, 1.8, 0xfbbf24, 3.6, 14);

    const cleanDisc = new THREE.Mesh(
      new THREE.CylinderGeometry(1.42, 1.42, 0.32, 48),
      new THREE.MeshStandardMaterial({color:0x10b981, emissive:0x059669, emissiveIntensity:1.15, metalness:0.35, roughness:0.22})
    );
    cleanDisc.position.set(-1.35, 0.55, 0.2); cleanDisc.castShadow = true; scene.add(cleanDisc);
    addGlowSprite(-1.35, 0.65, 0.2, 4.0, '#10B981', 0.55);

    const badGrp = new THREE.Group();
    for(let a=0;a<3;a++){
      const seg = new THREE.Mesh(
        new THREE.CylinderGeometry(1.36, 1.36, 0.28, 18, 1, false, a*2.1, 1.72),
        new THREE.MeshStandardMaterial({color:0xef4444, emissive:0x991b1b, emissiveIntensity:1.25, roughness:0.3})
      );
      seg.position.set(Math.cos(a*2.1)*0.14, 0, Math.sin(a*2.1)*0.14);
      badGrp.add(seg);
    }
    badGrp.position.set(-1.35, 2.75, 0.2); scene.add(badGrp);

    const beam = new THREE.Mesh(new THREE.CylinderGeometry(0.12, 0.12, 2.2, 16), new THREE.MeshBasicMaterial({color:0xd8b4fe, transparent:true, opacity:0.92}));
    beam.position.set(-1.35, 1.65, 0.2); scene.add(beam);
    addGlowSprite(-1.35, 1.65, 0.2, 2.9, '#A855F7', 0.78);

    // Golden 3D BOD HOLD Guard Vault on Right
    const bodPod = new THREE.Mesh(new THREE.BoxGeometry(1.55, 1.35, 1.35), new THREE.MeshStandardMaterial({color:0x291a05, emissive:0xb45309, emissiveIntensity:0.7, metalness:0.6, roughness:0.3}));
    bodPod.position.set(2.25, 0.72, 0.35); bodPod.castShadow = true; scene.add(bodPod);
    const bodRim = new THREE.LineSegments(new THREE.EdgesGeometry(bodPod.geometry), new THREE.LineBasicMaterial({color:0xfbbf24}));
    bodRim.position.copy(bodPod.position); scene.add(bodRim);

    dynamicHooks.push((P) => {
      const fly = easeOut(segP(P, 0, 0.45));
      cam.position.set(lerp(0.9, 0.0, fly), lerp(6.1, 4.9, fly), lerp(12.2*zMul, 10.2*zMul, fly));
      cam.lookAt(0.1, 1.25, 0.1);
      badGrp.position.y = 2.75 + 0.42*easeOut(segP(P, 0.18, 0.75));
      badGrp.rotation.y = P * 0.9;
      cleanDisc.rotation.y = -P * 1.1;
      const beamVis = easeOut(segP(P, 0.22, 0.55));
      beam.scale.set(beamVis, 1, beamVis);

      const bP = proj(badGrp.position.clone().add(new THREE.Vector3(0, 0.72, 0)));
      const cP = proj(cleanDisc.position.clone().add(new THREE.Vector3(0, 0.38, 1.35)));
      const gP = proj(bodPod.position.clone().add(new THREE.Vector3(0, 1.15, 0)));
      labelSpecs = [
        { x: bP.x, y: bP.y, txt: S.left || 'v419 BAD -$4.2M', bg:'rgba(127,29,29,0.95)', bd:'#FCA5A5', fg:'#FFFFFF', sc: 1 },
        { x: cP.x, y: cP.y, txt: S.right || 'v418 CLEAN ✓', bg:'rgba(6,78,59,0.95)', bd:'#6EE7B7', fg:'#FFFFFF', sc: easeOut(segP(P, 0.35, 0.72)) },
        { x: gP.x, y: gP.y, txt: '🔒 ' + (S.fault || 'BOD HELD'), bg:'rgba(36,22,4,0.95)', bd:'#FBBF24', fg:'#FEF3C7', sc: easeOut(segP(P, 0.45, 0.85)) },
      ];
    });
  } else if(kind === 'parallel_victory'){
    // SCENE 6: 05:54 AM SLA SAVED — 4x Parallel Speed Lanes Overtaking Slow Serial -> Finish Arch -> BOD OPEN ✓
    addPtLight(0.0, 3.0, 1.5, 0x10b981, 4.8, 22);
    addPtLight(-2.6, 2.0, 2.0, 0xf43f5e, 2.2, 12);

    // Slow Red Serial Track Left (stalled behind)
    const serTrack = new THREE.Mesh(new THREE.BoxGeometry(0.16, 0.06, 9.2), new THREE.MeshBasicMaterial({color:0xef4444}));
    serTrack.position.set(-2.55, 0.08, 0.2); scene.add(serTrack);
    const serCube = new THREE.Mesh(new THREE.BoxGeometry(0.46, 0.46, 0.46), new THREE.MeshStandardMaterial({color:0xef4444, emissive:0x991b1b, emissiveIntensity:1.1}));
    scene.add(serCube);

    // 4 Glowing Emerald Parallel Speed Lanes
    const cubes = [];
    for(let l=0;l<4;l++){
      const track = new THREE.Mesh(new THREE.BoxGeometry(0.16, 0.06, 10.5), new THREE.MeshBasicMaterial({color:0x34d399}));
      track.position.set(-0.65 + l*0.88, 0.08, 0.2); scene.add(track);
      const cb = new THREE.Mesh(new THREE.BoxGeometry(0.48, 0.48, 0.48), new THREE.MeshStandardMaterial({color:0x34d399, emissive:0x10b981, emissiveIntensity:1.4, metalness:0.2, roughness:0.15}));
      cb.castShadow = true; scene.add(cb); cubes.push({ mesh: cb, lane: l });
    }
    const archMat = new THREE.MeshStandardMaterial({color:0xa7f3d0, emissive:0x10b981, emissiveIntensity:1.35});
    const pL = new THREE.Mesh(new THREE.BoxGeometry(0.14, 1.8, 0.14), archMat); pL.position.set(-1.05, 0.9, -1.7);
    const pR = pL.clone(); pR.position.set(2.45, 0.9, -1.7);
    const topBar = new THREE.Mesh(new THREE.BoxGeometry(3.7, 0.62, 0.16), archMat); topBar.position.set(0.70, 1.72, -1.7);
    scene.add(pL, pR, topBar);

    dynamicHooks.push((P) => {
      const fly = easeOut(segP(P, 0, 0.45));
      cam.position.set(lerp(0.8, 0.0, fly), lerp(6.2, 4.9, fly), lerp(12.2*zMul, 10.2*zMul, fly));
      cam.lookAt(0.0, 1.15, -0.2);
      serCube.position.set(-2.55, 0.34, lerp(3.4, 1.4, P));
      cubes.forEach((c) => {
        const u = ((P*1.75 + c.lane*0.20) % 1);
        c.mesh.position.set(-0.65 + c.lane*0.88, 0.36, lerp(4.2, -4.4, u));
        c.mesh.rotation.y = P * 2.5 + c.lane;
      });

      const serP = proj(serCube.position.clone().add(new THREE.Vector3(0, 0.65, 0)));
      const aP = proj(topBar.position);
      const bP = proj(new THREE.Vector3(0.7, 0.3, 2.2));
      labelSpecs = [
        { x: serP.x, y: serP.y, txt: S.left || 'SERIAL: 06:42 ✕', bg:'rgba(127,29,29,0.94)', bd:'#FCA5A5', fg:'#FFFFFF', sc: 1 },
        { x: aP.x, y: aP.y, txt: '05:54 AM · SLA SAVED ✓', bg:'rgba(6,44,32,0.96)', bd:'#34D399', fg:'#FFFFFF', sc: easeOut(segP(P, 0.25, 0.65)) },
        { x: bP.x, y: bP.y, txt: '4x SHARDS · +6m BUFFER · BOD OPEN ✓', bg:'rgba(6,78,59,0.95)', bd:'#6EE7B7', fg:'#A7F3D0', sc: easeOut(segP(P, 0.55, 0.88)) },
      ];
    });
  } else {
    // SCENE 2 (pipeline_trap): Oracle Cylinder -> Moving Data Cubes -> Laser Shield + Sparks -> Snowflake & AWS w/ Golden Padlocks
    addPtLight(-3.2, 3.2, 1.5, 0x38bdf8, 3.8, 18);
    addPtLight(0.5, 2.5, 1.0, 0xf43f5e, 4.2, 16);

    const oraGrp = new THREE.Group();
    const cyl = new THREE.Mesh(new THREE.CylinderGeometry(1.05, 1.05, 2.2, 36), new THREE.MeshStandardMaterial({color:0x1d4ed8, metalness:0.65, roughness:0.25}));
    cyl.position.y = 1.1; cyl.castShadow = true; oraGrp.add(cyl);
    for(let r=0;r<3;r++){
      const ring = new THREE.Mesh(new THREE.TorusGeometry(1.08, 0.05, 12, 36), new THREE.MeshBasicMaterial({color:0x38bdf8}));
      ring.rotation.x = Math.PI/2; ring.position.y = 0.45 + r*0.65; oraGrp.add(ring);
    }
    oraGrp.position.set(-3.4, 0, -1.6); scene.add(oraGrp);

    const bridgeDeck = new THREE.Mesh(new THREE.BoxGeometry(8.2, 0.24, 1.25), new THREE.MeshStandardMaterial({color:0x1e293b, metalness:0.6, roughness:0.35}));
    bridgeDeck.position.set(0.2, 0.72, 0.1); bridgeDeck.rotation.y = -0.35; bridgeDeck.castShadow = true; scene.add(bridgeDeck);
    for(let p=-2;p<=2;p++){
      const col = new THREE.Mesh(new THREE.CylinderGeometry(0.12, 0.14, 0.72, 12), new THREE.MeshStandardMaterial({color:0x334155}));
      col.position.set(0.2 + p*1.65*Math.cos(-0.35), 0.35, 0.1 - p*1.65*Math.sin(-0.35)); scene.add(col);
    }

    if(referenceBanking){
      const platformMat = new THREE.MeshStandardMaterial({color:0xdbeafe, roughness:0.28, metalness:0.12});
      [[-3.35,0.12,-1.55],[3.15,0.12,1.25],[0.35,0.16,0.05]].forEach((pos, pi) => {
        const platform = new THREE.Mesh(new THREE.BoxGeometry(pi===2?2.15:1.8, 0.24, pi===2?1.55:1.35), platformMat);
        platform.position.set(pos[0],pos[1],pos[2]); platform.castShadow=true; platform.receiveShadow=true; scene.add(platform);
        const edge = new THREE.Mesh(new THREE.BoxGeometry(pi===2?2.0:1.65, 0.035, pi===2?1.42:1.22), new THREE.MeshBasicMaterial({color:[0x22d3ee,0xa78bfa,0x34d399][pi]}));
        edge.position.set(pos[0],pos[1]+0.14,pos[2]); scene.add(edge);
      });
      const processor = new THREE.Mesh(new THREE.BoxGeometry(1.55,1.65,1.28), new THREE.MeshStandardMaterial({color:0x172033, metalness:0.72, roughness:0.22, emissive:0x0b3150, emissiveIntensity:0.65}));
      processor.position.set(0.35,1.55,0.2); processor.castShadow=true; scene.add(processor);
      const screen = new THREE.Mesh(new THREE.PlaneGeometry(0.82,0.48), new THREE.MeshBasicMaterial({color:0x67e8f9, transparent:true, opacity:0.9}));
      screen.position.set(0.35,1.7,0.86); screen.rotation.y=0.08; scene.add(screen);
      addGlowSprite(0.35,1.7,0.9,1.25,'#22D3EE',0.42);
    }

    const cubes = [];
    for(let k=0;k<5;k++){
      const cb = new THREE.Mesh(new THREE.BoxGeometry(0.46, 0.46, 0.46), new THREE.MeshStandardMaterial({color:0x22d3ee, emissive:0x0ea5e9, emissiveIntensity:1.15, transparent:true, opacity:0.9, roughness:0.15}));
      cb.castShadow = true; scene.add(cb); cubes.push(cb);
    }

    const shield = new THREE.Mesh(new THREE.BoxGeometry(0.12, 1.85, 2.2), new THREE.MeshBasicMaterial({color:0xef4444, transparent:true, opacity:0.65}));
    shield.position.set(0.45, 1.55, 0.25); shield.rotation.y = -0.35; scene.add(shield);
    addGlowSprite(0.45, 1.55, 0.25, 3.8, '#EF4444', 0.65);

    // 3D Flying Orange Collision Sparks
    const sparks = [];
    for(let s=0;s<8;s++){
      const sp = new THREE.Mesh(new THREE.SphereGeometry(0.08, 8, 8), new THREE.MeshBasicMaterial({color:0xfdba74}));
      scene.add(sp); sparks.push(sp);
    }

    const snf = new THREE.Mesh(new THREE.BoxGeometry(1.15, 2.1, 1.15), new THREE.MeshStandardMaterial({color:0x172554, emissive:0x0c4a6e, emissiveIntensity:0.6, metalness:0.6, roughness:0.3}));
    snf.position.set(3.4, 1.05, 1.45); snf.castShadow = true; scene.add(snf);
    const aws = new THREE.Mesh(new THREE.BoxGeometry(1.3, 0.9, 1.0), new THREE.MeshStandardMaterial({color:0x1f2937, metalness:0.5, roughness:0.35}));
    aws.position.set(2.9, 1.4, -2.0); aws.castShadow = true; scene.add(aws);

    // Banking ETL glass routes: transparent tubes, luminous checkpoints and
    // records travelling through each route independently.
    const pipePaths = [
      new THREE.CatmullRomCurve3([new THREE.Vector3(-3.0,1.0,-0.9), new THREE.Vector3(-1.7,1.8,-0.4), new THREE.Vector3(-0.2,1.4,0.0), new THREE.Vector3(2.6,1.5,1.0)]),
      new THREE.CatmullRomCurve3([new THREE.Vector3(-2.8,0.45,-1.2), new THREE.Vector3(-1.4,0.8,0.2), new THREE.Vector3(0.5,0.72,0.4), new THREE.Vector3(2.4,1.05,-1.1)])
    ];
    const pipeColors = [0x22d3ee, 0xa78bfa];
    const pipePackets = [];
    pipePaths.forEach((curve, pi) => {
      const tube = new THREE.Mesh(
        new THREE.TubeGeometry(curve, 40, 0.075, 10, false),
        new THREE.MeshPhysicalMaterial({color:pipeColors[pi], emissive:pipeColors[pi], emissiveIntensity:0.7, transparent:true, opacity:0.34, roughness:0.12, metalness:0.08, transmission:0.35})
      );
      scene.add(tube);
      for(let n=0;n<4;n++){
        const packet = new THREE.Mesh(new THREE.SphereGeometry(0.115, 12, 12), new THREE.MeshBasicMaterial({color:pipeColors[pi]}));
        scene.add(packet); pipePackets.push({mesh:packet, curve, offset:n*0.23, pi});
      }
      [0.22,0.52,0.82].forEach((u) => {
        const node = new THREE.Mesh(new THREE.SphereGeometry(0.13, 16, 16), new THREE.MeshBasicMaterial({color:pipeColors[pi]}));
        node.position.copy(curve.getPointAt(u)); scene.add(node);
        addGlowSprite(node.position.x,node.position.y,node.position.z,0.42,pi===0?'#22D3EE':'#A78BFA',0.34);
      });
    });

    dynamicHooks.push((P) => {
      const fly = easeOut(segP(P, 0, 0.45));
      const camTight = referenceBanking ? 0.82 : (pastelBanking ? 0.78 : 1.0);
      cam.position.set(lerp(-0.8, 0.0, fly), lerp(referenceBanking ? 5.4 : 6.6, referenceBanking ? 4.5 : 5.2, fly), lerp(12.8*zMul*camTight, 10.6*zMul*camTight, fly));
      cam.lookAt(0.1, referenceBanking ? 0.25 : 1.15, 0.0);

      cubes.forEach((cb, k) => {
        const u = ((P*1.3 + k*0.20) % 1) * 0.48;
        cb.position.set(lerp(-3.2, 3.4, u), 1.12, lerp(-1.2, 1.4, u));
        cb.rotation.y = P*2.4 + k;
      });
      pipePackets.forEach((item, k) => {
        const u = (P*1.35 + item.offset + item.pi*0.16) % 1;
        item.mesh.position.copy(item.curve.getPointAt(u));
        item.mesh.scale.setScalar(0.72 + 0.28*Math.sin(P*Math.PI*2 + k));
      });
      const shPop = easeOut(segP(P, 0.22, 0.52));
      shield.scale.set(1, shPop, 1);
      sparks.forEach((sp, s) => {
        const ang = s*0.78 + P*10;
        const rad = ((P*1.8 + s*0.12)%1) * 1.1;
        sp.position.set(0.25 - Math.abs(Math.cos(ang))*rad*0.7, 1.2 + Math.sin(ang)*rad*0.6, 0.2 + Math.sin(ang*1.5)*0.5);
        sp.visible = P > 0.25;
      });

      const oP = proj(oraGrp.position.clone().add(new THREE.Vector3(0, 2.6, 0)));
      const sP = proj(snf.position.clone().add(new THREE.Vector3(0, 1.4, 0)));
      const aP = proj(aws.position.clone().add(new THREE.Vector3(0, 0.9, 0)));
      const shP = proj(shield.position);
      labelSpecs = [
        { x: oP.x, y: oP.y, txt: S.left || 'ORACLE', bg:'rgba(10,25,60,0.92)', bd:'#38BDF8', fg:'#FFFFFF', sc: 1 },
        { x: shP.x, y: shP.y, txt: S.fault || 'FILE MISSING!', bg:'rgba(127,29,29,0.95)', bd:'#FCA5A5', fg:'#FFFFFF', sc: shPop },
        { x: sP.x, y: sP.y, txt: '🔒 ' + (S.right || 'SNOWFLAKE'), bg:'rgba(15,23,42,0.92)', bd:'#F59E0B', fg:'#FFFFFF', sc: 1 },
        { x: aP.x, y: aP.y, txt: '🔒 ' + (S.mid || 'AWS GLUE'), bg:'rgba(15,23,42,0.92)', bd:'#F59E0B', fg:'#FDE68A', sc: 1 },
      ];
    });
  }
}

// =========================================================================
// 2. V35 — SCI-FI HOLOGRAM WAR ROOM (UNREAL / TONY STARK HUD)
// =========================================================================
else if(S.style === 'v35_hologram_warroom'){
  scene.background = new THREE.Color(0x03060f);
  scene.fog = new THREE.FogExp2(0x03060f, 0.025);
  scene.add(new THREE.AmbientLight(0x5588cc, 0.65));

  // Glossy Dark War Room Floor + Concentric Ceiling Dome
  const floor = new THREE.Mesh(new THREE.PlaneGeometry(36,36), new THREE.MeshStandardMaterial({color:0x060b16, metalness:0.88, roughness:0.18}));
  floor.rotation.x = -Math.PI/2; scene.add(floor);
  for(let c=0;c<3;c++){
    const dome = new THREE.Mesh(new THREE.TorusGeometry(3.5 - c*0.7, 0.10, 16, 48), new THREE.MeshStandardMaterial({color:0x1e293b, emissive:0x0284c7, emissiveIntensity:0.4}));
    dome.rotation.x = Math.PI/2; dome.position.y = 6.2 - c*0.35; scene.add(dome);
  }

  // Mechanical Circular Floor Projector Emitter
  const emitter = new THREE.Mesh(new THREE.CylinderGeometry(1.75, 2.0, 0.32, 48), new THREE.MeshStandardMaterial({color:0x1e293b, metalness:0.85, roughness:0.2}));
  emitter.position.y = 0.16; scene.add(emitter);
  const emRing = new THREE.Mesh(new THREE.TorusGeometry(1.35, 0.07, 16, 48), new THREE.MeshBasicMaterial({color:0x38bdf8}));
  emRing.rotation.x = Math.PI/2; emRing.position.y = 0.34; scene.add(emRing);

  // Volumetric Multi-Color Cones Shooting Upward
  const coneCyan = new THREE.Mesh(new THREE.ConeGeometry(3.2, 5.2, 32, 1, true), new THREE.MeshBasicMaterial({color:0x22d3ee, transparent:true, opacity:0.14, side:THREE.DoubleSide, blending:THREE.AdditiveBlending, depthWrite:false}));
  coneCyan.rotation.x = Math.PI; coneCyan.position.set(-0.3, 2.9, 0); scene.add(coneCyan);
  const coneRed = new THREE.Mesh(new THREE.ConeGeometry(2.6, 4.8, 32, 1, true), new THREE.MeshBasicMaterial({color:0xf43f5e, transparent:true, opacity:0.12, side:THREE.DoubleSide, blending:THREE.AdditiveBlending, depthWrite:false}));
  coneRed.rotation.x = Math.PI; coneRed.position.set(0.3, 2.7, 0); scene.add(coneRed);

  // Colored Reflection Lights on Floor
  addPtLight(-1.5, 1.2, 2.5, 0x22d3ee, 4, 14);
  addPtLight(0, 3.4, 1.5, 0xf43f5e, 4.5, 14);
  addPtLight(2.0, 1.8, 1.8, 0xa855f7, 3.8, 12);

  // Massive Rotating Crimson Holographic Target Rings
  const isSolved = (S.kind === 'checkpoint_lab' || S.kind === 'parallel_victory');
  const ringCol = isSolved ? 0x10b981 : 0xef4444;
  const rOuter = new THREE.Mesh(new THREE.TorusGeometry(2.15, 0.075, 16, 64), new THREE.MeshBasicMaterial({color:ringCol}));
  rOuter.position.set(0, 3.45, 0); scene.add(rOuter);
  const rInner = new THREE.Mesh(new THREE.TorusGeometry(1.92, 0.03, 12, 48, Math.PI*1.4), new THREE.MeshBasicMaterial({color: isSolved?0xa7f3d0:0xfca5a5}));
  rInner.position.set(0, 3.45, 0); scene.add(rInner);

  // 3D Wireframe Pipeline Cylinder with Flared Flange Collars
  const pipeGrp = new THREE.Group();
  const wfMat = new THREE.MeshBasicMaterial({color:0x67e8f9, wireframe:true, transparent:true, opacity:0.85});
  const pLeft = new THREE.Mesh(new THREE.CylinderGeometry(0.45, 0.45, 2.2, 16, 8), wfMat);
  pLeft.position.y = -1.2;
  const pRight = new THREE.Mesh(new THREE.CylinderGeometry(0.45, 0.45, 2.2, 16, 8), isSolved ? wfMat : new THREE.MeshBasicMaterial({color:0xf87171, wireframe:true}));
  pRight.position.y = 1.2;
  pipeGrp.add(pLeft, pRight);
  pipeGrp.position.set(0, 3.45, 0); pipeGrp.rotation.z = -Math.PI*0.26;
  scene.add(pipeGrp);
  const burst = addGlowSprite(0, 3.45, 0.2, 2.8, isSolved ? '#34D399' : '#FFFFFF', 0.85);

  // Violet Rewind Beam -> Emerald 3D "v418 CLEAN" Disc
  const rewBeam = new THREE.Mesh(new THREE.CylinderGeometry(0.08, 0.08, 2.9, 12), new THREE.MeshBasicMaterial({color:0xc084fc, transparent:true, opacity:0.88}));
  rewBeam.position.set(1.15, 2.55, 0.35); rewBeam.rotation.z = 0.72; scene.add(rewBeam);
  const cleanCoin = new THREE.Mesh(new THREE.CylinderGeometry(0.75, 0.75, 0.26, 36), new THREE.MeshStandardMaterial({color:0x10b981, emissive:0x059669, emissiveIntensity:1.3, roughness:0.2}));
  cleanCoin.rotation.x = Math.PI/2.3; cleanCoin.position.set(2.05, 1.75, 0.75); scene.add(cleanCoin);
  addGlowSprite(2.05, 1.75, 0.75, 2.4, '#10B981', 0.65);

  dynamicHooks.push((P) => {
    cam.position.set(0, 3.4 + 0.3*Math.sin(P*Math.PI), lerp(12.2*zMul, 11.0*zMul, easeOut(P)));
    cam.lookAt(0, 3.65, 0);
    // Microstep 1: Emitter cones brighten (0..0.3)
    const pwr = easeOut(segP(P, 0, 0.35));
    coneCyan.material.opacity = 0.16 * pwr;
    coneRed.material.opacity = 0.14 * pwr;
    // Microstep 2: Rings spin & wireframe pipe rotates (0.2..0.7)
    rOuter.rotation.z = P * 0.6;
    rInner.rotation.z = -P * 1.4;
    pipeGrp.rotation.x = P * 0.8;
    burst.scale.setScalar(2.0 + 1.1*Math.sin(P*Math.PI*10));
    // Microstep 3: Violet rewind laser shoots & materializes v418 CLEAN disc (0.55..1.0)
    const rVis = easeOut(segP(P, 0.45, 0.82));
    rewBeam.scale.set(rVis, 1, rVis);
    cleanCoin.scale.setScalar(0.2 + 0.8*rVis);
    cleanCoin.rotation.z = P * 1.5;

    const rP = proj(new THREE.Vector3(-0.7, 4.35, 0));
    const fP = proj(new THREE.Vector3(1.1, 3.25, 0));
    const cP = proj(cleanCoin.position);
    labelSpecs = [
      { x: rP.x, y: rP.y, txt: isSolved ? 'SLA SAVED  05:54 ✓' : 'P1 SLA BREACH  06:' + String(Math.round(12+30*P)).padStart(2,'0'), bg:'rgba(30,8,16,0.9)', bd: isSolved?'#34D399':'#F43F5E', fg:'#FFFFFF', sc: 1 },
      { x: fP.x, y: fP.y, txt: isSolved ? 'CHECKPOINT 100% ✓' : (S.fault || 'FILE FAIL'), bg:'rgba(10,16,32,0.88)', bd: isSolved?'#34D399':'#FCA5A5', fg:'#FFFFFF', sc: easeOut(segP(P, 0.2, 0.5)) },
      { x: cP.x, y: cP.y, txt: S.right ? S.right.slice(0,12) : 'v418 CLEAN', bg:'rgba(6,78,59,0.95)', bd:'#6EE7B7', fg:'#FFFFFF', sc: rVis },
    ];
  });
}

// =========================================================================
// 3. V37 — 3D TILT-SHIFT MINIATURE DIORAMA FACTORY (CRANE ACTUALLY MOVES!)
// =========================================================================
else if(S.style === 'v37_miniature_diorama'){
  scene.background = new THREE.Color(0x160d07);
  scene.fog = new THREE.FogExp2(0x160d07, 0.018);
  scene.add(new THREE.AmbientLight(0xffdfb0, 0.55));
  const deskSpot = new THREE.SpotLight(0xffcf88, 2.2, 32, 0.65, 0.55);
  deskSpot.position.set(5.5, 11.5, 6.0); deskSpot.castShadow = true;
  deskSpot.shadow.mapSize.set(1024,1024);
  scene.add(deskSpot);

  // Warm Walnut Wooden Tabletop
  const table = new THREE.Mesh(new THREE.PlaneGeometry(36, 36), new THREE.MeshStandardMaterial({ map: makeWoodTex(), roughness: 0.72, metalness: 0.05 }));
  table.rotation.x = -Math.PI/2; table.position.y = -0.35; table.receiveShadow = true;
  scene.add(table);

  // Chamfered Dark Slate Miniature Diorama Tray
  const board = new THREE.Mesh(new THREE.BoxGeometry(9.2, 0.45, 7.6), new THREE.MeshStandardMaterial({color:0x1b2029, roughness:0.85, metalness:0.15}));
  board.position.y = -0.12; board.receiveShadow = true; board.castShadow = true;
  scene.add(board);

  // Armored ORACLE Metallic Vault Building (Back-Left)
  const vault = new THREE.Group();
  const vBody = new THREE.Mesh(new THREE.BoxGeometry(2.35, 1.85, 2.15), new THREE.MeshStandardMaterial({color:0x78716c, metalness:0.55, roughness:0.42}));
  vBody.position.y = 0.95; vBody.castShadow = true; vault.add(vBody);
  const vDoor = new THREE.Mesh(new THREE.BoxGeometry(1.15, 1.15, 0.16), new THREE.MeshStandardMaterial({color:0x334155, metalness:0.8, roughness:0.25}));
  vDoor.position.set(0.15, 0.65, 1.09); vault.add(vDoor);
  const vWheel = new THREE.Mesh(new THREE.TorusGeometry(0.28, 0.05, 10, 24), new THREE.MeshStandardMaterial({color:0xcbd5e1, metalness:0.9, roughness:0.2}));
  vWheel.position.set(0.15, 0.72, 1.20); vault.add(vWheel);
  vault.position.set(-2.5, 0.1, -1.7);
  scene.add(vault);
  addPtLight(-2.2, 0.8, -0.3, 0x22d3ee, 3.0, 7);

  // Ribbed Main Conveyor Track (Vault -> Barrier) + Green U-Turn Express Loop -> Tunnel
  const convMat = new THREE.MeshStandardMaterial({color:0x1e293b, roughness:0.75});
  const mainConv = new THREE.Mesh(new THREE.BoxGeometry(1.05, 0.16, 4.6), convMat);
  mainConv.position.set(-1.3, 0.18, 0.55); mainConv.rotation.y = 0.48; mainConv.receiveShadow = true;
  scene.add(mainConv);

  const greenLoop = new THREE.Mesh(new THREE.RingGeometry(1.18, 1.92, 36, 1, 0, Math.PI*1.15), new THREE.MeshStandardMaterial({color:0x065f46, emissive:0x10b981, emissiveIntensity:0.65, side:THREE.DoubleSide, roughness:0.35}));
  greenLoop.rotation.x = -Math.PI/2; greenLoop.rotation.z = -Math.PI*0.65; greenLoop.position.set(0.35, 0.14, 1.55);
  scene.add(greenLoop);
  addPtLight(0.6, 1.2, 2.2, 0x10b981, 3.2, 9);

  // Domed Tunnel on Left
  const tunnel = new THREE.Mesh(new THREE.CylinderGeometry(0.62, 0.62, 1.1, 20, 1, false, 0, Math.PI), new THREE.MeshStandardMaterial({color:0x57534e, roughness:0.8}));
  tunnel.rotation.z = Math.PI/2; tunnel.rotation.y = 0.7; tunnel.position.set(-2.3, 0.25, 1.6);
  scene.add(tunnel);

  // Red Neon Gantry + Physical Striped Boom Barrier Gate (pivots!)
  const gatePillar = new THREE.Mesh(new THREE.BoxGeometry(0.32, 0.75, 0.32), new THREE.MeshStandardMaterial({color:0xea580c, roughness:0.4}));
  gatePillar.position.set(-1.25, 0.45, 1.15); scene.add(gatePillar);
  const boomPivot = new THREE.Group(); boomPivot.position.set(-1.2, 0.72, 1.15);
  const boomArm = new THREE.Mesh(new THREE.BoxGeometry(1.85, 0.14, 0.12), new THREE.MeshBasicMaterial({map: makeStripeTex()}));
  boomArm.position.x = 0.92; boomPivot.add(boomArm);
  scene.add(boomPivot);

  // 3 Flashing Amber Warning Beacons + Traffic Cones
  const beaconLights = [];
  [[-1.8, -0.3], [-2.9, 0.6], [0.2, -0.7]].forEach(([bx, bz]) => {
    const b = new THREE.Mesh(new THREE.CylinderGeometry(0.12, 0.16, 0.22, 14), new THREE.MeshBasicMaterial({color:0xfbbf24}));
    b.position.set(bx, 0.22, bz); scene.add(b);
    const bl = new THREE.PointLight(0xf59e0b, 1.8, 4.5); bl.position.set(bx, 0.5, bz); scene.add(bl);
    beaconLights.push(bl);
  });
  [[-2.8, 2.2], [2.4, 2.4]].forEach(([cx, cz]) => {
    const cone = new THREE.Mesh(new THREE.ConeGeometry(0.14, 0.35, 12), new THREE.MeshStandardMaterial({color:0xf97316}));
    cone.position.set(cx, 0.25, cz); scene.add(cone);
  });

  // Glowing Cyan Conveyor Cubes + Hero "CHECKPOINT" Cube Lifted by Crane!
  const convCubes = [];
  for(let k=0;k<2;k++){
    const cb = new THREE.Mesh(new THREE.BoxGeometry(0.46, 0.46, 0.46), new THREE.MeshStandardMaterial({color:0x22d3ee, emissive:0x06b6d4, emissiveIntensity:1.2, transparent:true, opacity:0.9}));
    cb.castShadow = true; scene.add(cb); convCubes.push(cb);
  }
  const heroCube = new THREE.Mesh(new THREE.BoxGeometry(0.55, 0.55, 0.55), new THREE.MeshStandardMaterial({color:0x2dd4bf, emissive:0x14b8a6, emissiveIntensity:1.3, roughness:0.15}));
  heroCube.castShadow = true; scene.add(heroCube);

  // 3D YELLOW TRACKED EXCAVATOR CRANE (Rotates & Lifts Hero Cube onto Green Track!)
  const craneBase = new THREE.Group();
  craneBase.position.set(2.55, 0.1, -0.2);
  const treads = new THREE.Mesh(new THREE.BoxGeometry(1.15, 0.28, 1.45), new THREE.MeshStandardMaterial({color:0x1e293b, roughness:0.8}));
  treads.position.y = 0.16; craneBase.add(treads);
  const cabTurret = new THREE.Group(); cabTurret.position.y = 0.32;
  const cab = new THREE.Mesh(new THREE.BoxGeometry(0.92, 0.65, 1.05), new THREE.MeshStandardMaterial({color:0xfacc15, roughness:0.35, metalness:0.2}));
  cab.position.y = 0.32; cab.castShadow = true; cabTurret.add(cab);
  const arm1 = new THREE.Mesh(new THREE.BoxGeometry(0.22, 1.85, 0.22), new THREE.MeshStandardMaterial({color:0xeab308, roughness:0.35}));
  arm1.position.set(-0.3, 1.15, 0.6); arm1.rotation.z = 0.55; arm1.rotation.x = 0.45; cabTurret.add(arm1);
  craneBase.add(cabTurret);
  scene.add(craneBase);

  dynamicHooks.push((P) => {
    const pan = Math.sin(P*Math.PI);
    cam.position.set(lerp(0.4, -0.1, pan), lerp(8.6, 7.8, pan), lerp(11.8*zMul, 10.6*zMul, pan));
    cam.lookAt(0, 0.35, 0.35);

    // Microstep 1 (0..0.3): Cubes roll down main conveyor toward barrier
    const roll = easeOut(segP(P, 0, 0.45));
    convCubes[0].position.set(lerp(-2.0, -1.25, roll), 0.48, lerp(-0.5, 0.35, roll));
    convCubes[1].position.set(lerp(-2.2, -1.65, roll), 0.48, lerp(-0.9, -0.15, roll));

    // Microstep 2 (0.2..0.5): Boom gate slams down + warning beacons blink
    boomPivot.rotation.z = lerp(0.55, 0.0, easeOut(segP(P, 0.15, 0.42)));
    beaconLights.forEach((bl, idx) => { bl.intensity = 1.2 + 2.2*Math.abs(Math.sin(P*14 + idx)); });

    // Microstep 3 (0.45..0.85): Yellow Crane pivots & swings CHECKPOINT cube from barrier to green track!
    const swing = easeOut(segP(P, 0.42, 0.85));
    cabTurret.rotation.y = lerp(-0.25, 1.15, swing);
    const arcY = 0.65 + 1.45*Math.sin(swing*Math.PI);
    const trackOut = easeOut(segP(P, 0.82, 1.0));
    heroCube.position.set(lerp(-0.55, 1.45, swing) - trackOut*1.6, lerp(arcY, 0.52, trackOut), lerp(0.85, 1.75, swing) + trackOut*0.5);
    heroCube.rotation.y = swing * 1.4;

    const vP = proj(vault.position.clone().add(new THREE.Vector3(0, 2.2, 0)));
    const gP = proj(gatePillar.position.clone().add(new THREE.Vector3(0.7, 1.35, 0)));
    const cP = proj(heroCube.position.clone().add(new THREE.Vector3(0, 0.72, 0)));
    const sP = proj(new THREE.Vector3(1.55, 0.45, 2.75));
    const dFault = (S.fault && !String(S.fault).includes('%') && !String(S.fault).includes('OK')) ? String(S.fault).slice(0,14) : 'FILE MISSING!';
    labelSpecs = [
      { x: vP.x, y: vP.y, txt: 'ORACLE VAULT', bg:'rgba(15,23,42,0.94)', bd:'#BAE6FD', fg:'#FFFFFF', sc: 1 },
      { x: gP.x, y: gP.y, txt: dFault, bg:'rgba(127,29,29,0.94)', bd:'#FCA5A5', fg:'#FFFFFF', sc: easeOut(segP(P, 0.18, 0.42)) },
      { x: cP.x, y: cP.y, txt: 'CHECKPOINT', bg:'rgba(6,60,72,0.92)', bd:'#2DD4BF', fg:'#FFFFFF', sc: easeOut(segP(P, 0.42, 0.65)) },
      { x: sP.x, y: sP.y, txt: 'SLA SAVED 05:54 ✓', bg:'rgba(6,78,59,0.95)', bd:'#6EE7B7', fg:'#FFFFFF', sc: easeOut(segP(P, 0.65, 0.92)) },
    ];
  });
}

// =========================================================================
// 4. V38 — APPLE CHIP HARDWARE X-RAY CUTAWAY + GOLDEN CIRCUIT BLUEPRINT
// =========================================================================
else {
  scene.background = new THREE.Color(0x040b18);
  scene.add(new THREE.AmbientLight(0x88ccff, 0.75));
  addPtLight(-2.5, 1.2, 3.0, 0xfbbf24, 3.6, 16);
  addPtLight(2.8, 3.2, 3.0, 0x38bdf8, 3.8, 18);

  // Outer Translucent Ice-Blue 3D Glass Silicon Cube Shell + Luminous Chamfer Edges
  const dieGrp = new THREE.Group();
  const outerGeo = new THREE.BoxGeometry(3.2, 3.2, 3.2);
  const outerGlass = new THREE.Mesh(outerGeo, new THREE.MeshPhysicalMaterial({color:0x7dd3fc, transparent:true, opacity:0.12, roughness:0.1, metalness:0.1}));
  const outerEdges = new THREE.LineSegments(new THREE.EdgesGeometry(outerGeo), new THREE.LineBasicMaterial({color:0x7dd3fc}));
  dieGrp.add(outerGlass, outerEdges);

  // Upper Crimson Internal 3D PCB Wafer ("BAD RUN_ID")
  const badGeo = new THREE.BoxGeometry(2.65, 0.44, 2.65);
  const badSlab = new THREE.Mesh(badGeo, new THREE.MeshStandardMaterial({color:0xe11d48, emissive:0x9f1239, emissiveIntensity:0.85, transparent:true, opacity:0.82}));
  badSlab.position.y = 0.58;
  const badEdge = new THREE.LineSegments(new THREE.EdgesGeometry(badGeo), new THREE.LineBasicMaterial({color:0xfda4af}));
  badEdge.position.y = 0.58;
  // White-Hot Fracture Crack Line Across Top Wafer
  const crackGeo = new THREE.BoxGeometry(2.1, 0.08, 0.08);
  const crack = new THREE.Mesh(crackGeo, new THREE.MeshBasicMaterial({color:0xffffff}));
  crack.position.set(0, 0.83, 0); crack.rotation.y = 0.55;
  dieGrp.add(badSlab, badEdge, crack);

  // Lower Emerald + Gold Internal 3D PCB Wafer ("v418 SNAPSHOT")
  const goodGeo = new THREE.BoxGeometry(2.65, 0.48, 2.65);
  const goodSlab = new THREE.Mesh(goodGeo, new THREE.MeshStandardMaterial({color:0x10b981, emissive:0x047857, emissiveIntensity:0.9, transparent:true, opacity:0.86}));
  goodSlab.position.y = -0.58;
  const goodEdge = new THREE.LineSegments(new THREE.EdgesGeometry(goodGeo), new THREE.LineBasicMaterial({color:0x6ee7b7}));
  goodEdge.position.y = -0.58;
  // Golden Bridge Trace Ribbon
  const goldRibbon = new THREE.Mesh(new THREE.BoxGeometry(2.45, 0.12, 0.38), new THREE.MeshBasicMaterial({color:0xfde047}));
  goldRibbon.position.set(0, -0.32, 0.15);
  dieGrp.add(goodSlab, goodEdge, goldRibbon);

  // Animated Horizontal X-Ray Scan Laser Plane Sweeping Through Cube
  const scanPlane = new THREE.Mesh(new THREE.PlaneGeometry(3.55, 3.55), new THREE.MeshBasicMaterial({color:0x38bdf8, transparent:true, opacity:0.28, side:THREE.DoubleSide, blending:THREE.AdditiveBlending, depthWrite:false}));
  scanPlane.rotation.x = Math.PI/2;
  dieGrp.add(scanPlane);

  // Two Satellite 3D SMD Chiplets ("BOD HOLD", "ZERO DUPES")
  const chipL = new THREE.Mesh(new THREE.BoxGeometry(0.55, 0.18, 0.55), new THREE.MeshStandardMaterial({color:0xfbbf24, emissive:0xd97706, emissiveIntensity:0.9}));
  chipL.position.set(-2.3, -2.0, 1.1);
  const chipR = new THREE.Mesh(new THREE.BoxGeometry(0.55, 0.18, 0.55), new THREE.MeshStandardMaterial({color:0x38bdf8, emissive:0x0284c7, emissiveIntensity:0.9}));
  chipR.position.set(2.3, -0.3, 0.9);
  scene.add(dieGrp, chipL, chipR);

  dynamicHooks.push((P) => {
    cam.position.set(0, 4.0, 10.4*zMul); cam.lookAt(0, -0.15, 0);
    // Gentle 3D Apple Hardware rotation + X-ray scan beam sweep
    dieGrp.rotation.y = 0.65 + 0.25 * Math.sin(P*Math.PI);
    dieGrp.rotation.x = 0.12;
    badSlab.position.y = 0.58 + 0.14*Math.sin(P*Math.PI);
    badEdge.position.y = badSlab.position.y;
    crack.position.y = badSlab.position.y + 0.25;
    scanPlane.position.y = lerp(1.55, -1.55, (P*1.25)%1);
    dieGrp.updateMatrixWorld(true);
    cam.updateMatrixWorld(true);

    const bP = proj(dieGrp.localToWorld(new THREE.Vector3(1.45, badSlab.position.y, 1.35)));
    const gP = proj(dieGrp.localToWorld(new THREE.Vector3(1.45, -0.58, 1.35)));
    const lP = proj(chipL.position.clone().add(new THREE.Vector3(0, -0.85, 0)));
    const rP = proj(chipR.position.clone().add(new THREE.Vector3(-0.3, -1.4, 0)));
    labelSpecs = [
      { x: bP.x, y: bP.y, txt: S.left ? S.left.slice(0,14) : 'BAD RUN_ID', bg:'rgba(127,29,29,0.92)', bd:'#FDA4AF', fg:'#FFFFFF', sc: 1 },
      { x: gP.x, y: gP.y, txt: S.right ? S.right.slice(0,14) : 'v418 SNAPSHOT', bg:'rgba(6,78,59,0.94)', bd:'#6EE7B7', fg:'#FFFFFF', sc: 1 },
      { x: lP.x, y: lP.y, txt: 'BOD HOLD', bg:'rgba(24,18,6,0.95)', bd:'#FBBF24', fg:'#FEF3C7', sc: easeOut(segP(P, 0.35, 0.7)) },
      { x: rP.x, y: rP.y, txt: 'ZERO DUPES ✓', bg:'rgba(6,22,42,0.95)', bd:'#38BDF8', fg:'#E0F2FE', sc: easeOut(segP(P, 0.55, 0.9)) },
    ];
  });
}

// =========================================================================
// SCREEN-SPACE HIGH-DPI TYPOGRAPHY & BANKING ASSET COMPONENTS
// =========================================================================
function drawBankingAsset(P){
  const kind = S.asset_kind || 'pipeline';
  const x = W*0.50, y = H*0.285, s = Math.min(W,H)*0.145;
  const pulse = 1 + 0.06*Math.sin(P*Math.PI*2);
  hctx.save(); hctx.translate(x,y); hctx.scale(pulse,pulse);
  hctx.lineWidth = Math.max(4, W*0.006); hctx.lineJoin='round'; hctx.lineCap='round';
  const cyan='#38DDF4', mint='#55E0B1', violet='#A78BFA', amber='#F7B84B', ink='#19324B', red='#F06B67';
  hctx.fillStyle='rgba(255,255,255,.72)'; hctx.strokeStyle='rgba(64,107,137,.35)';
  hctx.beginPath(); hctx.roundRect(-s*1.25,-s*0.88,s*2.5,s*1.76,s*0.22); hctx.fill(); hctx.stroke();
  const cyl = (cx,cy,col) => { hctx.fillStyle=col; hctx.strokeStyle=ink; hctx.beginPath(); hctx.ellipse(cx,cy-s*.28,s*.38,s*.12,0,0,Math.PI*2); hctx.fill(); hctx.stroke(); hctx.beginPath(); hctx.rect(cx-s*.38,cy-s*.28,s*.76,s*.56); hctx.fill(); hctx.stroke(); hctx.beginPath(); hctx.ellipse(cx,cy+s*.28,s*.38,s*.12,0,0,Math.PI*2); hctx.fill(); hctx.stroke(); };
  if(kind==='database'||kind==='staging'){ cyl(-s*.42,0,kind==='staging'?mint:cyan); }
  else if(kind==='schema'||kind==='join'||kind==='mapping'){
    hctx.strokeStyle=violet; for(let i=0;i<4;i++){ const a=i*Math.PI/2+P*.5; const nx=Math.cos(a)*s*.62, ny=Math.sin(a)*s*.48; hctx.beginPath();hctx.moveTo(0,0);hctx.lineTo(nx,ny);hctx.stroke();hctx.fillStyle=cyan;hctx.fillRect(nx-s*.11,ny-s*.11,s*.22,s*.22); } hctx.fillStyle=amber;hctx.fillRect(-s*.16,-s*.16,s*.32,s*.32);
  }
  else if(kind==='index'||kind==='filter'){ hctx.strokeStyle=cyan; for(let i=0;i<4;i++){ hctx.beginPath(); hctx.moveTo(-s*.72,-s*.42+i*s*.28); hctx.lineTo(s*.55,-s*.42+i*s*.28); hctx.stroke(); } hctx.fillStyle=amber; hctx.beginPath();hctx.moveTo(s*.58,-s*.18);hctx.lineTo(s*.88,0);hctx.lineTo(s*.58,s*.18);hctx.closePath();hctx.fill(); }
  else if(kind==='aggregate'||kind==='reconcile'){ hctx.strokeStyle=ink; for(let i=0;i<5;i++){ const bh=s*(.18+.1*(.5+.5*Math.sin(P*Math.PI*2+i))); hctx.fillStyle=i%2?mint:cyan;hctx.fillRect(-s*.72+i*s*.30,s*.45-bh,s*.18,bh); } hctx.strokeStyle=amber;hctx.beginPath();hctx.moveTo(-s*.75,s*.15);hctx.lineTo(-s*.25,s*.03);hctx.lineTo(s*.1,s*.2);hctx.lineTo(s*.72,-s*.28);hctx.stroke(); }
  else if(kind==='extract'||kind==='load'){ const cols=[cyan,mint,violet]; for(let i=0;i<3;i++){ const bx=-s*.72+i*s*.55; hctx.fillStyle=cols[i];hctx.strokeStyle=ink;hctx.roundRect(bx,-s*.22,s*.38,s*.44,s*.08);hctx.fill();hctx.stroke(); if(i<2){hctx.strokeStyle=amber;hctx.beginPath();hctx.moveTo(bx+s*.4,0);hctx.lineTo(bx+s*.53,0);hctx.stroke();hctx.fillStyle=amber;hctx.beginPath();hctx.moveTo(bx+s*.52,-s*.09);hctx.lineTo(bx+s*.67,0);hctx.lineTo(bx+s*.52,s*.09);hctx.fill();}} }
  else if(kind==='gears'){ hctx.strokeStyle=violet; for(let j=0;j<2;j++){ const gx=(j? s*.28:-s*.28), gy=(j? s*.16:-s*.12), rr=j?s*.28:s*.36; hctx.beginPath();hctx.arc(gx,gy,rr,0,Math.PI*2);hctx.stroke(); for(let i=0;i<8;i++){const a=i*Math.PI/4+P*(j?-.8:.8);hctx.beginPath();hctx.moveTo(gx+Math.cos(a)*rr,gy+Math.sin(a)*rr);hctx.lineTo(gx+Math.cos(a)*(rr+s*.13),gy+Math.sin(a)*(rr+s*.13));hctx.stroke();}} }
  else if(kind==='cdc'){ hctx.strokeStyle=cyan;hctx.beginPath();hctx.arc(0,0,s*.52,P,Math.PI*1.65+P);hctx.stroke();hctx.strokeStyle=mint;hctx.beginPath();hctx.arc(0,0,s*.52,Math.PI+P,Math.PI*2.55+P);hctx.stroke();hctx.fillStyle=amber;hctx.font='900 '+Math.round(s*.28)+'px Segoe UI';hctx.textAlign='center';hctx.fillText('CDC',0,s*.1); }
  else if(kind==='badge'){ hctx.fillStyle=mint;hctx.strokeStyle=ink;hctx.roundRect(-s*.72,-s*.28,s*1.44,s*.56,s*.15);hctx.fill();hctx.stroke();hctx.fillStyle=ink;hctx.font='900 '+Math.round(s*.2)+'px Segoe UI';hctx.textAlign='center';hctx.fillText('BATCH RUN  ✓',0,s*.07); }
  else if(kind==='comparison'){ hctx.fillStyle='#DCEBFA';hctx.strokeStyle=ink;hctx.roundRect(-s*.72,-s*.42,s*.62,s*.84,s*.08);hctx.fill();hctx.stroke();hctx.fillStyle='#E8F8EF';hctx.strokeStyle=ink;hctx.roundRect(s*.1,-s*.42,s*.62,s*.84,s*.08);hctx.fill();hctx.stroke();hctx.fillStyle=ink;hctx.font='800 '+Math.round(s*.17)+'px Segoe UI';hctx.textAlign='center';hctx.fillText('FULL',-s*.41,s*.06);hctx.fillText('INCR',s*.41,s*.06);hctx.strokeStyle=amber;hctx.beginPath();hctx.moveTo(-s*.05,0);hctx.lineTo(s*.05,0);hctx.stroke(); }
  else if(['materialized_view','stored_procedure','pii_mask','data_warehouse','code'].includes(kind)){ hctx.fillStyle='#E9F4FF';hctx.strokeStyle=ink;hctx.roundRect(-s*.68,-s*.5,s*1.36,s*.98,s*.08);hctx.fill();hctx.stroke();hctx.fillStyle=kind==='pii_mask'?violet:cyan;hctx.fillRect(-s*.52,-s*.32,s*.9,s*.12);for(let i=0;i<3;i++){hctx.fillStyle=i%2?mint:amber;hctx.fillRect(-s*.5,-s*.05+i*s*.18,s*(.48+.18*Math.sin(P*3+i)),s*.07);} if(kind==='pii_mask'){hctx.fillStyle=ink;hctx.font='900 '+Math.round(s*.28)+'px Segoe UI';hctx.fillText('****',s*.25,s*.3);} }
  else if(kind==='trigger'){ hctx.strokeStyle=cyan;hctx.beginPath();hctx.arc(0,0,s*.42,0,Math.PI*2);hctx.stroke();hctx.strokeStyle=amber;hctx.beginPath();hctx.moveTo(0,-s*.3);hctx.lineTo(-s*.12,s*.02);hctx.lineTo(s*.08,s*.02);hctx.lineTo(-s*.05,s*.33);hctx.stroke();hctx.fillStyle=red;hctx.font='900 '+Math.round(s*.17)+'px Segoe UI';hctx.textAlign='center';hctx.fillText('AUDIT',0,s*.68); }
  else if(kind==='sequence'){ hctx.strokeStyle=violet;for(let i=0;i<3;i++){hctx.fillStyle=[cyan,mint,amber][i];hctx.fillRect(-s*.7+i*s*.42,s*.25-i*s*.25,s*.34,s*.2);hctx.strokeRect(-s*.7+i*s*.42,s*.25-i*s*.25,s*.34,s*.2);}hctx.strokeStyle=ink;hctx.beginPath();hctx.moveTo(-s*.7,s*.25);hctx.lineTo(s*.58,-s*.3);hctx.stroke(); }
  else if(kind==='scheduler'||kind==='sla_stopwatch'){ hctx.strokeStyle=cyan;hctx.beginPath();hctx.arc(0,0,s*.5,0,Math.PI*2);hctx.stroke();hctx.strokeStyle=amber;hctx.beginPath();hctx.moveTo(0,0);hctx.lineTo(0,-s*.3);hctx.lineTo(s*.23,s*.14);hctx.stroke();hctx.fillStyle=ink;hctx.font='800 '+Math.round(s*.17)+'px Segoe UI';hctx.textAlign='center';hctx.fillText(kind==='scheduler'?'BATCH':'SLA',0,s*.7); }
  else if(kind==='kafka_stream'){ hctx.fillStyle='#DCEBFA';hctx.strokeStyle=ink;hctx.roundRect(-s*.65,-s*.25,s*1.3,s*.5,s*.12);hctx.fill();hctx.stroke();for(let i=0;i<4;i++){hctx.fillStyle=i%2?mint:cyan;hctx.beginPath();hctx.arc(-s*.42+i*s*.28,0,s*.08,0,Math.PI*2);hctx.fill();}hctx.strokeStyle=amber;hctx.beginPath();hctx.moveTo(-s*.72,s*.45);hctx.lineTo(s*.72,s*.45);hctx.stroke(); }
  else if(kind==='dlq'){ hctx.fillStyle='#FFD9D8';hctx.strokeStyle=red;hctx.roundRect(-s*.58,-s*.52,s*1.16,s*.9,s*.12);hctx.fill();hctx.stroke();hctx.fillStyle=red;hctx.font='900 '+Math.round(s*.22)+'px Segoe UI';hctx.textAlign='center';hctx.fillText('DLQ',0,-s*.2);hctx.strokeStyle=ink;hctx.beginPath();hctx.moveTo(-s*.3,s*.02);hctx.lineTo(s*.3,s*.28);hctx.moveTo(s*.3,s*.02);hctx.lineTo(-s*.3,s*.28);hctx.stroke(); }
  else if(kind==='lineage'){ hctx.strokeStyle=cyan;for(let i=0;i<3;i++){const xx=-s*.55+i*s*.55;hctx.fillStyle=[cyan,mint,violet][i];hctx.fillRect(xx-s*.12,-s*.12,s*.24,s*.24);if(i<2){hctx.beginPath();hctx.moveTo(xx+s*.12,0);hctx.lineTo(xx+s*.43,0);hctx.stroke();}} }
  else if(['validator','constraint','fk_chain'].includes(kind)){hctx.fillStyle='#E8F8EF';hctx.strokeStyle=mint;hctx.roundRect(-s*.62,-s*.5,s*1.24,s*.95,s*.08);hctx.fill();hctx.stroke();hctx.strokeStyle=ink;for(let i=0;i<3;i++){hctx.beginPath();hctx.moveTo(-s*.42,-s*.23+i*s*.25);hctx.lineTo(-s*.3,-s*.12+i*s*.25);hctx.lineTo(-s*.08,-s*.36+i*s*.25);hctx.stroke();hctx.fillStyle=ink;hctx.fillRect(s*.02,-s*.28+i*s*.25,s*.5,s*.06);}}
  else if(['dedup','schema_drift','query_cache'].includes(kind)){hctx.fillStyle='#E9F4FF';hctx.strokeStyle=ink;for(let i=0;i<3;i++){hctx.fillRect(-s*.58+i*s*.18,-s*.36+i*s*.13,s*.84,s*.16);hctx.strokeRect(-s*.58+i*s*.18,-s*.36+i*s*.13,s*.84,s*.16);}hctx.fillStyle=kind==='schema_drift'?amber:cyan;hctx.beginPath();hctx.arc(s*.45,-s*.3,s*.14,0,Math.PI*2);hctx.fill();}
  else if(['hash_join','merge_join','nested_loop'].includes(kind)){hctx.strokeStyle=cyan;hctx.beginPath();hctx.moveTo(-s*.65,-s*.35);hctx.lineTo(-s*.18,0);hctx.lineTo(-s*.65,s*.35);hctx.moveTo(s*.65,-s*.35);hctx.lineTo(s*.18,0);hctx.lineTo(s*.65,s*.35);hctx.stroke();hctx.fillStyle=amber;hctx.fillRect(-s*.1,-s*.1,s*.2,s*.2);}
  else if(['transaction','audit','reconcile_report'].includes(kind)){hctx.fillStyle='#F7FBFF';hctx.strokeStyle=ink;hctx.roundRect(-s*.65,-s*.5,s*1.3,s*.98,s*.06);hctx.fill();hctx.stroke();hctx.fillStyle=kind==='reconcile_report'?mint:cyan;hctx.fillRect(-s*.48,-s*.3,s*.92,s*.12);for(let i=0;i<3;i++){hctx.fillStyle=i===2?amber:ink;hctx.fillRect(-s*.46,-s*.02+i*s*.17,s*(.7-.1*i),s*.06);}}
  else if(['interview','trap','protip','replay','share'].includes(kind)){hctx.fillStyle=kind==='trap'?amber:kind==='protip'?mint:violet;hctx.strokeStyle=ink;hctx.beginPath();hctx.arc(0,0,s*.5,0,Math.PI*2);hctx.fill();hctx.stroke();hctx.fillStyle='white';hctx.font='900 '+Math.round(s*.3)+'px Segoe UI';hctx.textAlign='center';hctx.fillText(kind==='interview'?'?':kind==='trap'?'!':kind==='protip'?'i':kind==='replay'?'↻':'➤',0,s*.12);}
  else if(kind==='retry'){ hctx.strokeStyle=cyan;hctx.beginPath();hctx.arc(0,0,s*.55,P*.4,Math.PI*1.8+P*.4);hctx.stroke();hctx.fillStyle=cyan;hctx.beginPath();hctx.moveTo(s*.45,-s*.22);hctx.lineTo(s*.78,-s*.22);hctx.lineTo(s*.62,s*.04);hctx.fill(); }
  else if(kind==='warning'||kind==='trap'){ hctx.fillStyle=kind==='trap'?amber:'#FFD36B';hctx.strokeStyle=red;hctx.beginPath();hctx.moveTo(0,-s*.6);hctx.lineTo(s*.62,s*.5);hctx.lineTo(-s*.62,s*.5);hctx.closePath();hctx.fill();hctx.stroke();hctx.fillStyle=ink;hctx.font='900 '+Math.round(s*.5)+'px Segoe UI';hctx.textAlign='center';hctx.fillText('!',0,s*.26); }
  else if(kind==='code'||kind==='view'||kind==='mask'||kind==='logs'){ hctx.fillStyle='#DCEBFA';hctx.strokeStyle=ink;hctx.fillRect(-s*.66,-s*.52,s*1.32,s*1.04);hctx.strokeRect(-s*.66,-s*.52,s*1.32,s*1.04);hctx.fillStyle=kind==='code'?violet:cyan;for(let i=0;i<4;i++)hctx.fillRect(-s*.48,-s*.28+i*s*.2,s*(.55+.15*Math.sin(P*3+i)),s*.07); }
  else if(kind==='question'||kind==='protip'||kind==='save'){ hctx.fillStyle=kind==='save'?violet:amber;hctx.strokeStyle=ink;hctx.beginPath();hctx.arc(0,0,s*.52,0,Math.PI*2);hctx.fill();hctx.stroke();hctx.fillStyle='white';hctx.font='900 '+Math.round(s*.55)+'px Segoe UI';hctx.textAlign='center';hctx.fillText(kind==='question'?'?':kind==='save'?'✓':'i',0,s*.2); }
  else { hctx.strokeStyle=mint;hctx.beginPath();hctx.moveTo(-s*.72,0);hctx.lineTo(s*.72,0);hctx.stroke(); }
  hctx.fillStyle=ink; hctx.font='800 '+Math.round(s*.17)+'px Segoe UI'; hctx.textAlign='center'; hctx.fillText((S.asset_label||kind).slice(0,26),0,s*.78);
  hctx.restore();
}

// =========================================================================
// SCREEN-SPACE HIGH-DPI TYPOGRAPHY & CIRCUIT BLUEPRINT HUD OVERLAY
// =========================================================================
function drawHud(P, Wp){
  hctx.clearRect(0, 0, W, H);

  if(S.style === 'banking_reference_world') drawBankingAsset(P);

  // Lower component board keeps the vertical reel visually dense and makes the
  // topic flow readable instead of leaving a large empty lower half.
  if(S.style === 'banking_reference_world'){
    const by = H*0.705, bh = H*0.145, bw = W*0.86, bx = (W-bw)*0.5;
    hctx.save();
    hctx.globalAlpha = 0.96;
    hctx.beginPath(); hctx.roundRect(bx, by, bw, bh, 22);
    hctx.fillStyle = 'rgba(235,246,252,0.92)'; hctx.fill();
    hctx.strokeStyle = S.acc + 'AA'; hctx.lineWidth = 3; hctx.stroke();
    hctx.fillStyle = '#12304D'; hctx.font = '900 '+Math.round(W*0.019)+'px Segoe UI';
    hctx.textAlign = 'left'; hctx.fillText((S.asset_label || 'DATA FLOW').slice(0,24), bx+24, by+34);
    const labs = [String(S.left||'SOURCE'), String(S.mid||'TRANSFORM'), String(S.right||'TARGET')];
    const cols = ['#28BEDC','#8A5DE5','#36C39D'];
    const cy = by + bh*0.62, gap = bw/3;
    for(let i=0;i<3;i++){
      const cx = bx + gap*(i+0.5), lift = Math.sin((P*6.283)+i*1.7)*7;
      const cw = gap*0.72, ch = bh*0.42;
      hctx.save(); hctx.translate(cx, cy+lift);
      hctx.beginPath(); hctx.roundRect(-cw/2,-ch/2,cw,ch,14);
      hctx.fillStyle = '#FFFFFF'; hctx.fill(); hctx.strokeStyle = cols[i]; hctx.lineWidth = 3; hctx.stroke();
      hctx.fillStyle = cols[i] + '33'; hctx.fillRect(-cw/2+10,-ch/2+10,cw-20,8);
      hctx.fillStyle = '#183650'; hctx.font = '900 '+Math.round(W*0.017)+'px Segoe UI'; hctx.textAlign='center';
      hctx.fillText(labs[i].slice(0,18),0,7);
      hctx.fillStyle = '#6C8298'; hctx.font = '700 '+Math.round(W*0.012)+'px Consolas';
      hctx.fillText(i===0?'INGEST':(i===1?'VALIDATE':'DELIVER'),0,ch/2-10);
      hctx.restore();
      if(i<2){
        const x0=bx+gap*(i+0.86), x1=bx+gap*(i+1.14), ay=cy;
        hctx.strokeStyle=cols[i]+'CC'; hctx.lineWidth=5; hctx.beginPath(); hctx.moveTo(x0,ay); hctx.lineTo(x1,ay); hctx.stroke();
        const q=(P*1.3+i*.31)%1, px=x0+(x1-x0)*q;
        hctx.fillStyle='#FFFFFF'; hctx.strokeStyle=cols[i]; hctx.lineWidth=3; hctx.beginPath(); hctx.arc(px,ay,8,0,Math.PI*2); hctx.fill(); hctx.stroke();
        hctx.fillStyle=cols[i]; hctx.beginPath(); hctx.moveTo(x1,ay); hctx.lineTo(x1-14,ay-8); hctx.lineTo(x1-14,ay+8); hctx.closePath(); hctx.fill();
      }
    }
    hctx.restore();
  }

  // V38 Radiating 45-Degree Bundled Gold & Cyan PCB Traces Under 3D Cube
  if(S.style === 'v38_xray_circuit'){
    const cx = W*0.5, cy = H*0.50;
    hctx.save();
    for(let i=0;i<16;i++){
      const gold = i%2===0, col = gold ? '#FBBF24' : '#38BDF8';
      const side = i<8 ? -1 : 1, lane = (i%8)-3.5;
      for(let sub=0;sub<2;sub++){
        const off = sub*10;
        const x0 = cx+side*60, y0 = cy+lane*38+off;
        const x1 = cx+side*(220+Math.abs(lane)*24), y1 = y0+lane*34;
        const x2 = side<0 ? -10 : W+10, y2 = y1+(lane>=0?135:-135);
        hctx.strokeStyle = col + '44'; hctx.lineWidth = 2.0;
        hctx.beginPath(); hctx.moveTo(x0,y0); hctx.lineTo(x1,y1); hctx.lineTo(x2,y2); hctx.stroke();
        if(sub===0){
          const u = (P*1.5 + i*0.13)%1;
          const px = u<0.5 ? lerp(x0,x1,u*2) : lerp(x1,x2,(u-0.5)*2);
          const py = u<0.5 ? lerp(y0,y1,u*2) : lerp(y1,y2,(u-0.5)*2);
          hctx.fillStyle='#FFFFFF'; hctx.beginPath(); hctx.arc(px,py,3.5,0,Math.PI*2); hctx.fill();
        }
      }
    }
    hctx.restore();
  }

  // Clean Top Cinematic Title Header
  hctx.save();
  hctx.textAlign = 'center';
  const topY = H * 0.088;
  hctx.fillStyle = S.acc;
  hctx.font = '800 ' + Math.round(W*0.022) + 'px Consolas';
  hctx.fillText(S.kicker.toUpperCase(), W*0.5, topY + 12, W*0.88);
  hctx.fillStyle = (S.style === 'banking_pastel_etl' || S.style === 'banking_reference_world') ? '#12304D' : '#FFFFFF';
  hctx.font = '900 ' + Math.round(W*0.058) + 'px Segoe UI';
  hctx.fillText((S.hw + ' ' + S.ha).toUpperCase(), W*0.5, topY + 68, W*0.90);
  hctx.restore();

  // Draw projected callouts with a deterministic mobile-safe layout pass.
  const occupied = [];
  labelSpecs.forEach((sp) => {
    const sc = sp.sc === undefined ? 1 : sp.sc;
    if(sc < 0.05) return;
    hctx.save();
    hctx.scale(sc, sc);
    hctx.font = '900 ' + Math.max(18, Math.round(W*0.022)) + 'px Segoe UI';
    const maxW = W*0.42;
    const raw = String(sp.txt || '').replace(/\s+/g,' ').trim();
    const words = raw.split(' '); const lines=[]; let line='';
    words.forEach((word) => { const test=line ? line+' '+word : word; if(hctx.measureText(test).width > maxW-34 && line){ lines.push(line); line=word; } else line=test; });
    if(line) lines.push(line);
    while(lines.length>2){ lines[1]=lines[1].slice(0, Math.max(4, lines[1].length-1))+'…'; lines.pop(); }
    const tw = Math.min(maxW, Math.max(110, Math.max(...lines.map(x=>hctx.measureText(x).width))+34));
    const th = lines.length>1 ? 58 : 44;
    let px = Math.max(tw*0.5+8, Math.min(W-tw*0.5-8, Number(sp.x)||W*0.5));
    let py = Math.max(th*0.5+86, Math.min(H*0.70, Number(sp.y)||H*0.5));
    let tries=0;
    while(occupied.some((r)=>Math.abs(px-r.x)<(tw+r.w)*0.5+10 && Math.abs(py-r.y)<(th+r.h)*0.5+10) && tries<8){ py += th+12; if(py>H*0.70) py=H*0.70; tries++; }
    occupied.push({x:px,y:py,w:tw,h:th});
    hctx.translate(px, py);
    hctx.beginPath(); hctx.roundRect(-tw*0.5, -th*0.5, tw, th, 14);
    hctx.fillStyle = sp.bg; hctx.fill();
    hctx.strokeStyle = sp.bd; hctx.lineWidth = 2.2; hctx.stroke();
    hctx.fillStyle = sp.fg; hctx.textAlign = 'center';
    lines.forEach((txt,i)=>hctx.fillText(txt, 0, lines.length===1 ? 8 : (-8+i*19), tw-20));
    hctx.restore();
  });

  // Sleek Floating Production Runbook / SQL Command Strip (Right Above Subtitles)
  if(S.code_line && S.style === 'v33_spline_3d_world'){
    const cmdA = easeOut(segP(P, 0.18, 0.48));
    if(cmdA > 0.05){
      hctx.save();
      hctx.globalAlpha = cmdA;
      const boxW = Math.min(W*0.86, 860), boxY = H*0.795;
      hctx.beginPath(); hctx.roundRect((W-boxW)*0.5, boxY, boxW, 56, 16);
      hctx.fillStyle = 'rgba(5, 11, 24, 0.86)'; hctx.fill();
      hctx.strokeStyle = S.acc + 'AA'; hctx.lineWidth = 1.8; hctx.stroke();
      hctx.fillStyle = '#E2E8F0';
      hctx.font = '700 ' + Math.round(W*0.019) + 'px Consolas, monospace';
      hctx.textAlign = 'center';
      hctx.fillText(S.code_line, W*0.5, boxY + 35, boxW - 44);
      hctx.restore();
    }
  }

  // Update Microstep Indicator Badge
  if(stepPill){
    const stepIdx = P < 0.34 ? 1 : (P < 0.68 ? 2 : 3);
    const ms = (S.steps && S.steps[stepIdx-1]) ? S.steps[stepIdx-1] : ('MICROSTEP ' + stepIdx + '/3');
    stepPill.textContent = stepIdx + '/3 · ' + ms.toUpperCase();
  }
  if(kar && S.nar){
    const words = S.nar.split(/\\s+/);
    const hi = Math.min(words.length-1, Math.floor(Wp * words.length));
    const start = Math.floor(hi / 7) * 7;
    kar.innerHTML = words.slice(start, start+7).map((w, k) =>
      (start+k === hi ? `<span style="color:${S.acc};text-decoration:underline">${w}</span>` : w)
    ).join(' ');
  }
}

window.__setStudioProgress = function(wp, lp){
  // The browser renderer passes measured voice/word progress first and
  // absolute scene time second. Drive object choreography from the former so
  // packets, gates and camera beats land on the spoken narration.
  const P = clamp(Number(wp)||0, 0, 1);
  const Wp = P;
  dynamicHooks.forEach(fn => fn(P));
  renderer.render(scene, cam);
  drawHud(P, Wp);
};
window.__setStudioProgress(0.55, 0.55);
})();
</script></body></html>"""


# ---------------------------------------------------------------------------
# Shared 9:16 canvas stage wiring: canvas.html (document shell + CSS/HUD frame)
# and canvas.js (the WebGL/HUD engine) live in core/assets. They are inlined
# back into one document so the offline Playwright renderer executes them with
# zero network access. Behaviour is byte-identical to the inline template.
# ---------------------------------------------------------------------------
_CANVAS_DIR = Path(__file__).resolve().parent / "assets"
_THREE_TEMPLATE_INLINE = _THREE_TEMPLATE


def _load_canvas_assets() -> str:
    try:
        shell = (_CANVAS_DIR / "canvas.html").read_text(encoding="utf-8")
        js = (_CANVAS_DIR / "canvas.js").read_text(encoding="utf-8")
        if shell and js and "__CANVAS_JS__" in shell:
            return shell.replace("__CANVAS_JS__", js)
    except Exception:
        pass
    return _THREE_TEMPLATE_INLINE


_THREE_TEMPLATE = _load_canvas_assets()


def build_three_cinema_html(
    scene: Dict[str, Any],
    w: int,
    h: int,
    tone: str = "auto_2026_director",
) -> str:
    """Builds a Three.js WebGL2 + projected Screen-Space HUD document for V33/V35/V37/V38."""
    vd = dict(scene.get("visual_data") or {})
    style_key = str(vd.get("style_key") or scene.get("visual_type") or "v33_spline_3d_world")
    acc_key = str(vd.get("accent_color") or "cyan").lower()
    acc = _ACCENT_HEX.get(acc_key, "#38BDF8")
    wm = _esc(vd.get("watermark") or DEFAULT_WATERMARK)
    idx = int(vd.get("_scene_idx", 0))
    tot = max(1, int(vd.get("_total_scenes", 6)))
    hide_subs = bool(vd.get("_hide_internal_subs", False))
    sc_ratio = min(w, h) / 1080.0

    # 3 microstep labels synced inside top-left pill
    kind = str(vd.get("stage_kind") or "pipeline_trap")
    microsteps = {
        "breach_clock": ["SCAN BATCH RACKS", "CLOCK BREACH +42m", "P1 ESCALATION"],
        "pipeline_trap": ["ORACLE CUBE STREAM", "MISSING FILE SHIELD", "SNOWFLAKE LOCKED"],
        "decision_matrix": ["RESTART (~3m)", "CHECKPOINT RESUME", "ATOMIC ROLLBACK"],
        "checkpoint_lab": ["OFFSET CKPT READ", "BYPASS & MERGE", "ZERO DUPES 100%"],
        "snapshot_rollback": ["ISOLATE v419 BAD", "REWIND LASER -> v418", "BOD HOLD SAFE"],
        "parallel_victory": ["SHARD 4x LANES", "SPEED BEAM RECON", "05:54 SLA SAVED"],
    }.get(kind, ["INGEST FLOW", "FAULT ISOLATION", "RECOVERY VERIFIED"])

    segs = "".join(
        f'<div class="seg {"done" if i < idx else ("act" if i == idx else "")}"></div>'
        for i in range(tot)
    )
    kara_block = "" if hide_subs else '<div class="kara-wrap"><div class="kara" id="kara"></div></div>'

    state_json = json.dumps({
        "style": style_key,
        "kind": kind,
        "acc": acc,
        "badge": str(vd.get("badge") or ""),
        "kicker": str(vd.get("kicker") or "2026 3D STUDIO"),
        "hw": str(vd.get("headline_white") or "System"),
        "ha": str(vd.get("headline_accent") or "Engine"),
        "left": str(vd.get("left_label") or "ORACLE"),
        "mid": str(vd.get("mid_label") or "AWS GLUE"),
        "right": str(vd.get("right_label") or "SNOWFLAKE"),
        "fault": str(vd.get("fault_label") or "MISSING FILE"),
        "asset_kind": str(vd.get("asset_kind") or "pipeline"),
        "asset_label": str(vd.get("asset_label") or "DATA ENGINEERING"),
        "p_from": float(vd.get("progress_from", 60)),
        "p_to": float(vd.get("progress_to", 100)),
        "action": str(vd.get("action_label") or "MERGE"),
        "code_line": "  |  ".join(str(x) for x in (vd.get("code_lines") or [])[:2])[:104],
        "steps": microsteps,
        "nar": str(scene.get("narration") or ""),
    }, ensure_ascii=False)

    doc = _THREE_TEMPLATE
    repls = {
        "__W__": str(w),
        "__H__": str(h),
        "__BODY_BG__": "#f5f9ff" if style_key in {"banking_pastel_etl", "banking_reference_world"} else "#050811",
        "__TOP_PAD__": str(int(26 * sc_ratio)),
        "__SIDE_PAD__": str(int(36 * sc_ratio)),
        "__GAP__": str(int(10 * sc_ratio)),
        "__TOT__": str(tot),
        "__ACC__": acc,
        "__STEP_FS__": str(max(12, int(15 * sc_ratio))),
        "__WM_FS__": str(max(13, int(17 * sc_ratio))),
        "__KARA_BOT__": str(int(58 * sc_ratio)),
        "__KARA_FS__": str(max(16, int(23 * sc_ratio))),
        "__SEGS__": segs,
        "__WM__": wm,
        "__KARA_BLOCK__": kara_block,
        "__THREE_JS__": _load_three_js(),
        "__STATE_JSON__": state_json,
    }
    for k, v in repls.items():
        doc = doc.replace(k, v)
    # Keep the AI-authored scene package as the single source of truth for the
    # UI preview and the final MP4. The WebGL world remains the camera/light/
    # depth stage, while the generated HTML/CSS/SVG/Lottie is mounted as a
    # perspective plane above it instead of being discarded by the 3D route.
    artifact_html = str(vd.get("html") or vd.get("web_code") or "").strip()
    if artifact_html:
        body_match = re.search(r"<body[^>]*>(.*?)</body>", artifact_html, flags=re.IGNORECASE | re.DOTALL)
        if body_match:
            artifact_html = body_match.group(1).strip()
    artifact_css = str(vd.get("css") or "").strip()
    artifact_svg = str(vd.get("svg") or vd.get("svg_code") or "").strip()
    artifact_lottie = vd.get("lottie")
    if not artifact_lottie and isinstance(scene.get("html_card_data"), dict):
        artifact_lottie = scene["html_card_data"].get("lottie")
    if artifact_html or artifact_css or artifact_svg or isinstance(artifact_lottie, (dict, list)):
        overlay = [
            '<style data-nanopro-artifact-style>',
            '#npArtifactPlane{position:absolute;left:7%;right:7%;top:15%;height:53%;z-index:4;perspective:1400px;pointer-events:none;overflow:visible}',
            '#npArtifactCard{position:absolute;inset:4%;overflow:hidden;border-radius:28px;transform-style:preserve-3d;transform:rotateX(5deg) rotateY(-4deg) translateZ(24px);background:rgba(7,15,31,.34);border:1px solid rgba(148,163,184,.26);box-shadow:0 30px 80px rgba(0,0,0,.42), inset 0 1px 0 rgba(255,255,255,.14);backdrop-filter:blur(3px);transition:transform .12s linear,opacity .12s linear}',
            '#npArtifactCard>*{max-width:100%!important}',
            '#npArtifactCard svg{filter:drop-shadow(0 10px 20px rgba(0,0,0,.28));}',
            '#npArtifactSvg{position:absolute;inset:0;display:flex;align-items:center;justify-content:center;opacity:.42;mix-blend-mode:screen}',
            '#npArtifactSvg svg{width:100%;height:100%;}',
            '#npArtifactLottie{position:absolute;right:4%;bottom:4%;width:30%;height:24%;opacity:.9;filter:drop-shadow(0 0 18px rgba(56,189,248,.42));}',
            '#npArtifactLottie svg{width:100%;height:100%;}',
            '</style>',
            '<div id="npArtifactPlane"><div id="npArtifactCard">',
        ]
        if artifact_html:
            overlay.append(artifact_html)
        if artifact_svg and "<svg" not in artifact_html.lower():
            overlay.append(f'<div id="npArtifactSvg">{artifact_svg}</div>')
        if isinstance(artifact_lottie, (dict, list)):
            overlay.append('<div id="npArtifactLottie"></div>')
        overlay.append('</div></div>')
        if artifact_css:
            overlay.append(f'<style data-nanopro-artifact-css>{artifact_css}</style>')
        if isinstance(artifact_lottie, (dict, list)):
            runtime_path = _CANVAS_DIR / "lottie.min.js"
            try:
                runtime = runtime_path.read_text(encoding="utf-8")
            except OSError:
                runtime = ""
            overlay.extend([
                f'<script data-nanopro-lottie-runtime>{runtime}</script>',
                f'<script type="application/json" id="npArtifactLottieData">{json.dumps(artifact_lottie, ensure_ascii=False)}</script>',
            ])
        overlay.append('''<script data-nanopro-artifact-sync>(function(){
const plane=document.getElementById('npArtifactPlane'), card=document.getElementById('npArtifactCard');
const lottieHost=document.getElementById('npArtifactLottie'), raw=document.getElementById('npArtifactLottieData');
let player=null;
try{ if(lottieHost&&raw&&window.bodymovin){ player=bodymovin.loadAnimation({container:lottieHost,renderer:'svg',loop:false,autoplay:false,animationData:JSON.parse(raw.textContent||'{}'),rendererSettings:{preserveAspectRatio:'xMidYMid meet'}}); } }catch(e){}
const original=window.__setStudioProgress;
window.__setStudioProgress=function(p,t){
  const q=Math.max(0,Math.min(1,Number(p)||0)), sway=Math.sin(q*Math.PI*2)*3;
  if(plane){ plane.style.opacity=String(Math.min(1,Math.max(0,(q+.10)*1.25))); plane.style.transform='translateY('+(Math.sin(q*Math.PI)*10)+'px)'; }
  if(card){ card.style.transform='rotateX('+(5+sway*.35)+'deg) rotateY('+(-4+sway*.55)+'deg) translateZ('+(24+q*16)+'px)'; }
  if(player){ const a=Number(player.firstFrame||0), b=Number(player.totalFrames||player.getDuration(true)*30||1); player.goToAndStop(a+(b-a)*q,true); }
  if(typeof original==='function') original(p,t);
};
})();</script>''')
        doc = doc.replace('</body>', ''.join(overlay) + '</body>', 1)
    return doc
