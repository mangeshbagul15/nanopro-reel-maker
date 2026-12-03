"""
Studio V33-V38 — 2026 Cinema Style Router + Bespoke VisionOS Glass (V34) & Kurzgesagt 3D Pop (V36)
====================================================================================================
- V33 / V35 / V37 / V38 delegate to `core.cinema_2026_three.build_three_cinema_html` (Three.js 3D PBR + HUD).
- V34 (VisionOS Spatial Glass) & V36 (Kurzgesagt 3D Cel-Shaded Vector Pop) render natively at crisp
  Vector/Canvas2D precision with full microstep choreography (`1/3 -> 2/3 -> 3/3`).
"""

from __future__ import annotations

import html
import json
from typing import Any, Dict

from core.config import DEFAULT_WATERMARK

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


def _esc(val: Any) -> str:
    return html.escape(str(val if val is not None else ""))


_HTML_TEMPLATE = """<!DOCTYPE html>
<html><head><meta charset="utf-8"/>
<style>
*{box-sizing:border-box;margin:0;padding:0}
html,body{width:__W__px;height:__H__px;overflow:hidden;background:#050811;color:#F8FAFC;font-family:'Segoe UI',Inter,-apple-system,sans-serif;position:relative}
#sceneCv{position:absolute;inset:0;width:100%;height:100%;display:block}
.top-hud{position:absolute;top:__TOP_PAD__px;left:__SIDE_PAD__px;right:__SIDE_PAD__px;z-index:10;pointer-events:none;display:flex;flex-direction:column;gap:__GAP__px}
.segbar{display:grid;grid-template-columns:repeat(__TOT__,1fr);gap:6px;opacity:.88}
.seg{height:4px;border-radius:99px;background:rgba(255,255,255,.14)}
.seg.done{background:#10B981}
.seg.act{background:linear-gradient(90deg,__ACC%,#FFFFFF);box-shadow:0 0 10px __ACC%}
.wm-row{display:flex;justify-content:space-between;align-items:center}
.step-pill{padding:5px 14px;border-radius:999px;background:rgba(8,14,28,.76);border:1.3px solid __ACC__88;font:800 __STEP_FS__px Consolas,monospace;letter-spacing:.7px;color:__ACC__;opacity:.94}
.wmpill{padding:6px 16px;border-radius:999px;background:rgba(8,14,28,.78);backdrop-filter:blur(10px);border:1.4px solid rgba(255,255,255,.22);font:800 __WM_FS__px 'Segoe UI',sans-serif;letter-spacing:.3px;color:rgba(248,250,252,.94)}
.kara-wrap{position:absolute;left:__SIDE_PAD__px;right:__SIDE_PAD__px;bottom:__KARA_BOT__px;z-index:12;text-align:center;pointer-events:none}
.kara{display:inline-block;max-width:92%;padding:10px 22px;border-radius:16px;background:rgba(4,8,18,.70);backdrop-filter:blur(10px);border:1px solid rgba(255,255,255,.12);font:800 __KARA_FS__px/1.35 'Segoe UI',sans-serif;color:#E2E8F0;text-shadow:0 2px 10px rgba(0,0,0,.9)}
</style></head>
<body>
<canvas id="sceneCv" width="__W__" height="__H__"></canvas>
<div class="top-hud">
  <div class="segbar">__SEGS__</div>
  <div class="wm-row"><span class="step-pill" id="stepPill">MICROSTEP</span><span class="wmpill">__WM__</span></div>
</div>
__KARA_BLOCK__
<script>
(function(){
const S = __STATE_JSON__;
const cv = document.getElementById('sceneCv');
const ctx = cv.getContext('2d');
const stepPill = document.getElementById('stepPill');
const kar = document.getElementById('kara');

const clamp = (v,a,b) => Math.max(a, Math.min(b, v));
const lerp = (a,b,t) => a + (b-a)*t;
const easeOut = t => 1 - Math.pow(1 - clamp(t,0,1), 3);
const segP = (p, a, b) => clamp((p - a) / Math.max(0.001, b - a), 0, 1);

function rr(x,y,w,h,r,fill,stroke,lw){
  ctx.beginPath();
  ctx.roundRect(x,y,w,h,r);
  if(fill){ ctx.fillStyle=fill; ctx.fill(); }
  if(stroke){ ctx.strokeStyle=stroke; ctx.lineWidth=lw||2; ctx.stroke(); }
}

function glowHex(x,y,r,hex,a){
  ctx.save();
  ctx.globalAlpha = a === undefined ? 0.55 : a;
  ctx.globalCompositeOperation = 'lighter';
  const g = ctx.createRadialGradient(x,y,0,x,y,r);
  g.addColorStop(0, hex);
  g.addColorStop(0.45, hex + '66');
  g.addColorStop(1, 'transparent');
  ctx.fillStyle = g;
  ctx.beginPath(); ctx.arc(x,y,r,0,Math.PI*2); ctx.fill();
  ctx.restore();
}

function drawSparkStar(x,y,sz,col,rot){
  ctx.save(); ctx.translate(x,y); if(rot) ctx.rotate(rot);
  ctx.fillStyle = col; ctx.beginPath();
  ctx.moveTo(0,-sz); ctx.quadraticCurveTo(sz*0.18,-sz*0.18,sz,0);
  ctx.quadraticCurveTo(sz*0.18,sz*0.18,0,sz);
  ctx.quadraticCurveTo(-sz*0.18,sz*0.18,-sz,0);
  ctx.quadraticCurveTo(-sz*0.18,-sz*0.18,0,-sz);
  ctx.closePath(); ctx.fill(); ctx.restore();
}

function drawPadlock3D(cx,cy,sz,col,lockedAmt){
  glowHex(cx,cy,sz*1.8,col,0.48);
  ctx.strokeStyle = col; ctx.lineWidth = Math.max(5, sz*0.19);
  ctx.beginPath(); ctx.arc(cx, cy-sz*0.22 - (1-lockedAmt)*sz*0.22, sz*0.34, Math.PI, 0); ctx.stroke();
  const bg = ctx.createLinearGradient(cx-sz*0.5, cy-sz*0.1, cx+sz*0.5, cy+sz*0.7);
  bg.addColorStop(0, '#FEF08A'); bg.addColorStop(0.5, col); bg.addColorStop(1, '#92400E');
  rr(cx-sz*0.54, cy-sz*0.14, sz*1.08, sz*0.88, sz*0.18, bg, '#FEF3C7', 2.2);
  ctx.fillStyle = '#451A03';
  ctx.beginPath(); ctx.arc(cx, cy+sz*0.20, sz*0.13, 0, Math.PI*2); ctx.fill();
  ctx.fillRect(cx-sz*0.06, cy+sz*0.24, sz*0.12, sz*0.24);
}

// =========================================================================
// V34 — APPLE VISIONOS / LINEAR SPATIAL GLASSMORPHISM 3D (MICROSTEP CHOREOGRAPHY)
// =========================================================================
function drawGlassCard3D(x, y, w, h, tiltDeg, glowCol, bodyAlpha){
  ctx.save();
  ctx.translate(x + w*0.5, y + h*0.5);
  ctx.transform(1, tiltDeg*0.008, -tiltDeg*0.004, 1, 0, 0);
  ctx.translate(-w*0.5, -h*0.5);

  ctx.shadowColor = 'rgba(0,0,0,0.82)';
  ctx.shadowBlur = 55;
  ctx.shadowOffsetY = 30;
  ctx.fillStyle = 'rgba(0,0,0,0.55)';
  ctx.beginPath(); ctx.roundRect(0,0,w,h,36); ctx.fill();
  ctx.shadowColor = 'transparent';

  // Thick Cupertino Extruded Aluminum Chamfer Rim (Bottom-Left 7px Silver Thickness)
  const rim = ctx.createLinearGradient(0,0,w,h);
  rim.addColorStop(0, 'rgba(255,255,255,0.75)');
  rim.addColorStop(0.45, 'rgba(148,163,184,0.32)');
  rim.addColorStop(1, 'rgba(255,255,255,0.45)');
  ctx.fillStyle = 'rgba(180,195,215,0.28)';
  ctx.beginPath(); ctx.roundRect(-7, 7, w, h, 36); ctx.fill();

  const gf = ctx.createLinearGradient(0, 0, w*0.85, h);
  gf.addColorStop(0, 'rgba(68,78,96,' + (bodyAlpha||0.74) + ')');
  gf.addColorStop(0.45, 'rgba(28,34,46,' + (bodyAlpha||0.82) + ')');
  gf.addColorStop(1, 'rgba(15,19,27,' + (bodyAlpha||0.88) + ')');
  ctx.fillStyle = gf;
  ctx.beginPath(); ctx.roundRect(0,0,w,h,36); ctx.fill();

  ctx.save();
  ctx.clip();
  const sh = ctx.createLinearGradient(0,0,w*0.72,h*0.92);
  sh.addColorStop(0, 'rgba(255,255,255,0.18)');
  sh.addColorStop(0.47, 'rgba(255,255,255,0.03)');
  sh.addColorStop(0.50, 'rgba(255,255,255,0)');
  ctx.fillStyle = sh;
  ctx.beginPath(); ctx.moveTo(0,0); ctx.lineTo(w*0.64,0); ctx.lineTo(w*0.26,h); ctx.lineTo(0,h); ctx.closePath(); ctx.fill();
  if(glowCol){ glowHex(w*0.24, h*0.5, w*0.44, glowCol, 0.24); }
  ctx.restore();

  ctx.strokeStyle = rim; ctx.lineWidth = 2.8;
  ctx.beginPath(); ctx.roundRect(0,0,w,h,36); ctx.stroke();
  ctx.restore();
}

function renderV34SpatialGlass(W, H, P){
  // Brushed Obsidian Studio Backdrop + Subtle Diagonal Specular Grain
  const bg = ctx.createLinearGradient(0, 0, W*0.45, H);
  bg.addColorStop(0, '#141922'); bg.addColorStop(0.5, '#090C12'); bg.addColorStop(1, '#040508');
  ctx.fillStyle = bg; ctx.fillRect(0,0,W,H);
  ctx.strokeStyle = 'rgba(255,255,255,0.02)'; ctx.lineWidth = 2;
  for(let b=-H; b<W+H; b+=28){ ctx.beginPath(); ctx.moveTo(b,0); ctx.lineTo(b+H*0.3,H); ctx.stroke(); }
  glowHex(W*0.5, H*0.16, W*0.55, '#94A3B8', 0.16);

  // Header
  ctx.save(); ctx.textAlign='center';
  ctx.fillStyle = S.acc; ctx.font = '800 22px Consolas'; ctx.fillText(S.kicker.toUpperCase(), W*0.5, H*0.095, W*0.88);
  ctx.fillStyle = '#FFFFFF'; ctx.font = '900 58px Segoe UI'; ctx.fillText((S.hw+' '+S.ha).toUpperCase(), W*0.5, H*0.135, W*0.88);
  ctx.restore();

  // Microstep Animations
  const s1 = easeOut(segP(P, 0.00, 0.35));
  const s2 = easeOut(segP(P, 0.25, 0.60));
  const s3 = easeOut(segP(P, 0.50, 0.84));
  const sp = Math.sin(P * Math.PI);

  // 1. TOP SPATIAL CARD (Spring Tilt + Alert Pill + Animated Ring Gauge)
  const tX = W*0.09, tY = H*0.195 - 12*sp + (1-s1)*24, tW = W*0.82, tH = H*0.155;
  drawGlassCard3D(tX, tY, tW, tH, -4.5 + 1.8*sp, '#F43F5E', 0.74);
  ctx.save(); ctx.translate(tX, tY);
  glowHex(tW*0.36, tH*0.52, tW*0.34, '#F43F5E', 0.38*s1);
  rr(tW*0.06, tH*0.30, tW*0.58, tH*0.40, 99, 'rgba(38,10,16,0.90)', '#FB7185', 2.4);
  ctx.fillStyle='#FFE4E6'; ctx.font='700 27px Segoe UI'; ctx.textAlign='center';
  ctx.fillText((S.badge || 'SLA 06:00 BREACH +42m').slice(0,26), tW*0.35, tH*0.56, tW*0.52);
  const gx = tW*0.81, gy = tH*0.50, gr = tH*0.32;
  ctx.strokeStyle='rgba(255,255,255,0.12)'; ctx.lineWidth=11;
  ctx.beginPath(); ctx.arc(gx, gy, gr, 0, Math.PI*2); ctx.stroke();
  glowHex(gx, gy, gr*2.2, S.acc, 0.50*s1);
  ctx.strokeStyle = S.acc; ctx.lineCap='round';
  ctx.beginPath(); ctx.arc(gx, gy, gr, -Math.PI/2, -Math.PI/2 + Math.PI*2*(0.15 + 0.72*s1)); ctx.stroke();
  ctx.restore();

  // 2. MIDDLE HERO CARD (Animated Signal Beam ORACLE -> GLUE -> MISSING FILE + Padlock Snap + MERGE ZERO DUPES)
  const mX = W*0.09, mY = H*0.385 + 8*sp, mW = W*0.80, mH = H*0.265;
  drawGlassCard3D(mX, mY, mW, mH, -4.5 + 1.4*sp, '#F59E0B', 0.78);
  ctx.save(); ctx.translate(mX, mY);
  const nodes = [S.left || 'ORACLE', S.mid || 'GLUE', S.fault || 'MISSING FILE'];
  const ny = mH*0.24;
  ctx.strokeStyle='rgba(255,255,255,0.22)'; ctx.lineWidth=3;
  ctx.beginPath(); ctx.moveTo(mW*0.18, ny); ctx.lineTo(mW*0.80, ny); ctx.stroke();
  // Animated Glowing Beam Advancing Across Pipeline Nodes (Microstep 2)
  ctx.strokeStyle='#FFFFFF'; ctx.lineWidth=4;
  ctx.beginPath(); ctx.moveTo(mW*0.18, ny); ctx.lineTo(lerp(mW*0.18, mW*0.80, s2), ny); ctx.stroke();
  nodes.forEach((lbl, i)=>{
    const nx = mW*(0.18 + i*0.31);
    const active = s2 >= (i*0.35);
    glowHex(nx, ny, active?54:24, i===2 ? '#F43F5E' : '#E2E8F0', active?0.55:0.18);
    ctx.fillStyle = active ? 'rgba(255,255,255,0.28)' : 'rgba(255,255,255,0.08)';
    ctx.beginPath(); ctx.arc(nx, ny, 28, 0, Math.PI*2); ctx.fill();
    ctx.strokeStyle='rgba(255,255,255,0.55)'; ctx.lineWidth=1.5; ctx.stroke();
    ctx.fillStyle = active ? '#FFFFFF' : '#94A3B8';
    ctx.beginPath(); ctx.arc(nx, ny, active?12:8, 0, Math.PI*2); ctx.fill();
    ctx.fillStyle='#E2E8F0'; ctx.font='600 21px Segoe UI'; ctx.textAlign='center';
    ctx.fillText(String(lbl).slice(0,14), nx, ny+68, mW*0.27);
  });
  drawGlassCard3D(mW*0.07, mH*0.56, mW*0.23, mH*0.34, -2, '#F59E0B', 0.56);
  drawPadlock3D(mW*0.185, mH*0.72, 34, '#F59E0B', s2);
  ctx.restore();

  // Overhanging Dark Obsidian Z-Depth Foreground Card ("MERGE ZERO DUPES") Sliding Forward
  const zX = W*0.40 + (1-s3)*40, zY = mY + mH*0.52 + 10*sp, zW = W*0.55, zH = H*0.095;
  ctx.save(); ctx.globalAlpha = clamp(0.25 + 0.75*s3, 0, 1);
  drawGlassCard3D(zX, zY, zW, zH, -3.5, '#38BDF8', 0.92);
  const actWord = (S.action || 'MERGE').split(/[^A-Za-z0-9_]+/)[0].slice(0,9) || 'MERGE';
  ctx.font='800 28px Segoe UI'; ctx.textAlign='center';
  ctx.fillStyle='#FBBF24'; ctx.fillText(actWord, zX+zW*0.22, zY+zH*0.57, zW*0.28);
  ctx.fillStyle='#FFFFFF'; ctx.fillText('ZERO', zX+zW*0.53, zY+zH*0.57);
  ctx.fillStyle='#38BDF8'; ctx.fillText('DUPES', zX+zW*0.80, zY+zH*0.57);
  ctx.restore();

  // 3. BOTTOM STACKED SPATIAL PROGRESS CARDS (60% -> 100% RECOVERED)
  const bX = W*0.11, bY = H*0.695 - 6*sp, bW = W*0.78, bH = H*0.155;
  drawGlassCard3D(bX+18, bY+34, bW-36, bH-16, -4, null, 0.50);
  drawGlassCard3D(bX+9, bY+17, bW-18, bH-8, -4, null, 0.62);
  drawGlassCard3D(bX, bY, bW, bH, -4, '#10B981', 0.82);
  ctx.save(); ctx.translate(bX, bY);
  const pct = Math.round(lerp(S.p_from, S.p_to, s3));
  rr(bW*0.07, bH*0.22, bW*0.86, 16, 8, 'rgba(255,255,255,0.10)');
  const bwFill = (bW*0.86) * (pct/100);
  glowHex(bW*0.07 + bwFill*0.5, bH*0.26, 95, '#34D399', 0.58);
  rr(bW*0.07, bH*0.22, bwFill, 16, 8, '#34D399');
  ctx.fillStyle='#FFFFFF'; ctx.font='700 28px Segoe UI'; ctx.textAlign='left';
  ctx.fillText('CHECKPOINT', bW*0.07, bH*0.60);
  ctx.fillStyle='#CBD5E1'; ctx.font='600 26px Segoe UI';
  ctx.fillText(S.p_from + '% → ' + pct + '% RECOVERED', bW*0.07, bH*0.82);
  ctx.restore();
}

// =========================================================================
// V36 — KURZGESAGT x 2026 3D CEL-SHADED VECTOR MOTION POP (CHUNKY VOLUMETRIC PIPES)
// =========================================================================
function drawVolumetricPipe(pts, thick, cDark, cMid, cLight){
  ctx.save(); ctx.lineCap='round'; ctx.lineJoin='round';
  const trace = () => {
    ctx.beginPath(); ctx.moveTo(pts[0][0], pts[0][1]);
    if(pts.length===2) ctx.lineTo(pts[1][0], pts[1][1]);
    else if(pts.length===3) ctx.quadraticCurveTo(pts[1][0], pts[1][1], pts[2][0], pts[2][1]);
    else for(let i=1;i<pts.length;i++) ctx.lineTo(pts[i][0], pts[i][1]);
  };
  trace(); ctx.strokeStyle=cDark; ctx.lineWidth=thick; ctx.stroke();
  trace(); ctx.strokeStyle=cMid; ctx.lineWidth=thick*0.74; ctx.stroke();
  trace(); ctx.strokeStyle=cLight; ctx.lineWidth=thick*0.26; ctx.stroke();
  ctx.restore();
}

function renderV36VectorPop(W, H, P){
  const bg = ctx.createLinearGradient(0,0,0,H);
  bg.addColorStop(0,'#1B1C4F'); bg.addColorStop(0.55,'#111338'); bg.addColorStop(1,'#090B24');
  ctx.fillStyle = bg; ctx.fillRect(0,0,W,H);
  [[0.12,0.22,12],[0.38,0.26,9],[0.76,0.28,11],[0.88,0.44,10],[0.20,0.68,14],[0.84,0.72,11]].forEach(([sx,sy,ss],idx)=>{
    drawSparkStar(W*sx, H*sy, ss*(0.65+0.35*Math.sin(P*8+idx)), '#60A5FA88', 0);
  });

  // Big Glowing Display Title
  glowHex(W*0.5, H*0.135, W*0.42, '#38BDF8', 0.30);
  ctx.fillStyle='#FFFFFF'; ctx.font='900 72px Segoe UI'; ctx.textAlign='center';
  ctx.fillText(S.hw.toUpperCase(), W*0.5, H*0.125, W*0.88);
  ctx.fillText(S.ha.toUpperCase(), W*0.5, H*0.165, W*0.88);

  const s1 = easeOut(segP(P, 0.00, 0.34)); // Pipe fracture + MISSING FILE tag
  const s2 = easeOut(segP(P, 0.28, 0.62)); // Mascot leans & flips toggle switch!
  const s3 = easeOut(segP(P, 0.50, 0.84)); // Mint liquid fills bypass + SLA SAVED pops!

  // CHUNKY 72px CORAL-RED PIPE WITH HOLLOW BROKEN 3D CROSS-SECTION
  const shake = (1-s2)*6*Math.sin(P*32);
  drawVolumetricPipe([[-30, H*0.43+shake], [W*0.35, H*0.355+shake]], 68, '#9F1239', '#FB7185', '#FFE4E6');
  drawVolumetricPipe([[W*0.53, H*0.315], [W*1.04, H*0.21]], 68, '#9F1239', '#FB7185', '#FFE4E6');
  // Dark Hollow Inner Pipe Opening
  ctx.fillStyle='#4C0519'; ctx.strokeStyle='#FDA4AF'; ctx.lineWidth=3;
  ctx.beginPath(); ctx.ellipse(W*0.35, H*0.355+shake, 22, 34, -0.2, 0, Math.PI*2); ctx.fill(); ctx.stroke();
  ctx.beginPath(); ctx.ellipse(W*0.53, H*0.315, 22, 34, -0.2, 0, Math.PI*2); ctx.fill(); ctx.stroke();

  // Tilted White Bubble Tag: "MISSING FILE"
  const pipeFault = (S.fault && !String(S.fault).includes('%') && !String(S.fault).includes('OK')) ? String(S.fault).slice(0,14) : 'MISSING FILE';
  ctx.save(); ctx.translate(W*0.25, H*0.275); ctx.rotate(-0.22); ctx.scale(s1, s1);
  rr(-130,-30,260,60,15,'#FFF1F2','#FECDD3',2.5);
  rr(-114,-17,34,34,8,'#F43F5E');
  ctx.fillStyle='#881337'; ctx.font='900 23px Segoe UI'; ctx.textAlign='left';
  ctx.fillText(pipeFault, -66, 9, 175);
  ctx.restore();

  // LARGE EXPRESSIVE 3D SHADED ENGINEER MASCOT LEANING INTO SWITCH CONSOLE
  const mx = W*0.64 - s2*18, my = H*0.425 + s2*10;
  const tg = ctx.createRadialGradient(mx-18, my+32, 12, mx, my+65, 92);
  tg.addColorStop(0,'#FDE047'); tg.addColorStop(0.55,'#F59E0B'); tg.addColorStop(1,'#92400E');
  rr(mx-64, my+24, 128, 132, 46, tg);
  ctx.strokeStyle='#2DD4BF'; ctx.lineWidth=16;
  ctx.beginPath(); ctx.arc(mx, my-28, 68, Math.PI*0.94, Math.PI*2.06); ctx.stroke();
  const hg = ctx.createRadialGradient(mx-16, my-44, 10, mx, my-26, 58);
  hg.addColorStop(0,'#FFE8D6'); hg.addColorStop(0.7,'#F4B69C'); hg.addColorStop(1,'#C47D63');
  ctx.fillStyle=hg; ctx.beginPath(); ctx.arc(mx, my-26, 54, 0, Math.PI*2); ctx.fill();
  ctx.fillStyle='#1E1B4B'; ctx.beginPath(); ctx.arc(mx-4, my-46, 52, Math.PI*0.95, Math.PI*2.02); ctx.fill();
  ctx.strokeStyle='#1E1B4B'; ctx.lineWidth=5; ctx.lineCap='round';
  ctx.beginPath(); ctx.arc(mx-20, my-22, 8, Math.PI, 0); ctx.stroke();
  ctx.beginPath(); ctx.arc(mx+18, my-22, 8, Math.PI, 0); ctx.stroke();
  ctx.fillStyle='#1E1B4B'; ctx.beginPath(); ctx.arc(mx-1, my-4, 14, 0, Math.PI); ctx.fill();
  glowHex(mx-58, my-24, 36, '#2DD4BF', 0.48);
  ctx.fillStyle='#14B8A6'; ctx.beginPath(); ctx.arc(mx-58, my-24, 21, 0, Math.PI*2); ctx.fill();
  ctx.fillStyle='#5EEAD4'; ctx.beginPath(); ctx.arc(mx+58, my-24, 21, 0, Math.PI*2); ctx.fill();

  // EXTRUDED 3D SWITCH BOX + CHUNKY GLOWING TOGGLE FLIPS
  const bx = W*0.47, by = H*0.51;
  ctx.fillStyle='#0F172A'; rr(bx-140, by-42, 280, 128, 22, '#1E293B', '#475569', 3);
  rr(bx-140, by-62, 280, 100, 22, '#334155', '#64748B', 3);
  glowHex(bx-54, by-18, 44, '#34D399', 0.4 + 0.45*s2);
  rr(bx-82, by-38 + (1-s2)*14, 56, 38, 10, '#34D399', '#A7F3D0', 2.5);
  glowHex(bx+54, by-12, 44, '#F43F5E', 0.65 - 0.3*s2);
  rr(bx+26, by-24 - s2*14, 56, 38, 10, '#FB7185', '#FFE4E6', 2.5);
  // Bent Arm & Hands Clicking Switches
  ctx.strokeStyle='#F59E0B'; ctx.lineWidth=30; ctx.lineCap='round';
  ctx.beginPath(); ctx.moveTo(mx-48, my+48); ctx.quadraticCurveTo(mx-95, my+54, bx-54, by-24+(1-s2)*10); ctx.stroke();
  ctx.beginPath(); ctx.moveTo(mx+34, my+60); ctx.quadraticCurveTo(mx+10, my+98, bx+52, by-6-s2*10); ctx.stroke();
  ctx.fillStyle='#FFD6BA';
  ctx.beginPath(); ctx.arc(bx-54, by-24+(1-s2)*10, 17, 0, Math.PI*2); ctx.arc(bx+52, by-6-s2*10, 17, 0, Math.PI*2); ctx.fill();

  // CHUNKY 72px U-TURN MINT RECOVERY PIPE + SURGING FLUID STREAM (Microstep 3)
  glowHex(W*0.54, H*0.64, W*0.44, '#34D399', 0.25 + 0.35*s3);
  drawVolumetricPipe([[bx-90, by+42], [W*0.16, H*0.66], [W*0.48, H*0.70]], 68, '#047857', '#34D399', '#CCFBF1');
  drawVolumetricPipe([[W*0.48, H*0.70], [W*0.68, H*0.60], [W*1.04, H*0.47]], 68, '#0369A1', '#2DD4BF', '#E0F2FE');
  for(let f=0; f<5; f++){
    const ft = clamp(s3*1.2 - f*0.16, 0, 1);
    if(ft > 0.02){
      const fx = lerp(W*0.24, W*0.98, ft);
      const fy = ft < 0.38 ? lerp(H*0.63, H*0.70, ft/0.38) : lerp(H*0.70, H*0.48, (ft-0.38)/0.62);
      glowHex(fx, fy, 36, '#A7F3D0', 0.85);
      ctx.fillStyle='#FFFFFF'; ctx.beginPath(); ctx.arc(fx, fy, 11, 0, Math.PI*2); ctx.fill();
    }
  }

  // Tilted Pill: CHECKPOINT 60%->100%
  const pct = Math.round(lerp(S.p_from, S.p_to, s3));
  ctx.save(); ctx.translate(W*0.72, H*0.655); ctx.rotate(-0.34); ctx.scale(0.6+0.4*s3, 0.6+0.4*s3);
  rr(-155,-28,310,56,15,'#F8FAFC','#BAE6FD',2.5);
  ctx.fillStyle='#0F172A'; ctx.font='900 22px Segoe UI'; ctx.textAlign='center';
  ctx.fillText('CHECKPOINT ' + S.p_from + '%→' + pct + '%', 0, 8, 290);
  ctx.restore();

  // BOTTOM RADIANT GOLD-TO-MINT STADIUM PILL: "05:54 SLA SAVED ✓"
  glowHex(W*0.50, H*0.82, W*0.38, '#34D399', 0.25 + 0.45*s3);
  const pillG = ctx.createLinearGradient(W*0.17, 0, W*0.83, 0);
  pillG.addColorStop(0,'#F59E0B'); pillG.addColorStop(0.36,'#FBBF24'); pillG.addColorStop(0.39,'#34D399'); pillG.addColorStop(1,'#6EE7B7');
  ctx.save(); ctx.translate(W*0.50, H*0.82); ctx.scale(0.85+0.15*s3, 0.85+0.15*s3);
  rr(-W*0.33, -39, W*0.66, 78, 39, pillG, '#FEF3C7', 3);
  ctx.fillStyle='#090B24'; ctx.font='900 32px Segoe UI'; ctx.textAlign='center';
  ctx.fillText('05:54   SLA SAVED ✓', 0, 11);
  ctx.restore();
}

// Master Deterministic Frame Hook
window.__setStudioProgress = function(wp, lp){
  const cw = cv.clientWidth || __W__, ch = cv.clientHeight || __H__;
  if(cv.width !== cw || cv.height !== ch){ cv.width = cw; cv.height = ch; }
  const W = cv.width, H = cv.height;
  const P = clamp(Number(lp)||0, 0, 1);
  const Wp = clamp(Number(wp)||0, 0, 1);
  ctx.clearRect(0,0,W,H);

  const vW = 1080, vH = 1920;
  const sc = Math.min(W/vW, H/vH);
  const ox = (W - vW*sc)*0.5, oy = (H - vH*sc)*0.5;
  ctx.fillStyle='#050811'; ctx.fillRect(0,0,W,H);
  ctx.save(); ctx.translate(ox, oy); ctx.scale(sc, sc);

  if(S.style === 'v34_spatial_glass') renderV34SpatialGlass(vW, vH, P);
  else renderV36VectorPop(vW, vH, P);

  ctx.restore();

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
};
window.__setStudioProgress(0.55, 0.55);
})();
</script></body></html>"""


def build_cinema_2026_html(
    scene: Dict[str, Any],
    w: int,
    h: int,
    tone: str = "auto_2026_director",
) -> str:
    """Routes V33/V35/V37/V38 to Three.js WebGL2 3D engine and V34/V36 to Glass/Vector Pop."""
    vd = dict(scene.get("visual_data") or {})
    style_key = str(vd.get("style_key") or scene.get("visual_type") or "v33_spline_3d_world")
    if style_key in ("v33_spline_3d_world", "v35_hologram_warroom", "v37_miniature_diorama", "v38_xray_circuit"):
        from core.cinema_2026_three import build_three_cinema_html
        return build_three_cinema_html(scene, w, h, tone=tone)

    acc_key = str(vd.get("accent_color") or "cyan").lower()
    acc = _ACCENT_HEX.get(acc_key, "#38BDF8")
    wm = _esc(vd.get("watermark") or DEFAULT_WATERMARK)
    idx = int(vd.get("_scene_idx", 0))
    tot = max(1, int(vd.get("_total_scenes", 6)))
    hide_subs = bool(vd.get("_hide_internal_subs", False))
    sc_ratio = min(w, h) / 1080.0

    kind = str(vd.get("stage_kind") or "pipeline_trap")
    microsteps = (
        ["SLA RING ALERT", "PIPELINE LOCK", "CKPT RECOVERY"]
        if style_key == "v34_spatial_glass"
        else ["PIPE FRACTURE", "MASCOT FLIPS SWITCH", "BYPASS 05:54 SAVED"]
    )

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
        "kicker": str(vd.get("kicker") or "2026 STUDIO"),
        "hw": str(vd.get("headline_white") or "System"),
        "ha": str(vd.get("headline_accent") or "Engine"),
        "left": str(vd.get("left_label") or "ORACLE"),
        "mid": str(vd.get("mid_label") or "AWS GLUE"),
        "right": str(vd.get("right_label") or "SNOWFLAKE"),
        "fault": str(vd.get("fault_label") or "MISSING FILE"),
        "p_from": float(vd.get("progress_from", 60)),
        "p_to": float(vd.get("progress_to", 100)),
        "action": str(vd.get("action_label") or "MERGE"),
        "steps": microsteps,
        "nar": str(scene.get("narration") or ""),
    }, ensure_ascii=False)

    doc = _HTML_TEMPLATE
    repls = {
        "__W__": str(w),
        "__H__": str(h),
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
        "__STATE_JSON__": state_json,
    }
    for k, v in repls.items():
        doc = doc.replace(k, v)
    return doc
