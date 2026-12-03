"""
Studio V33-V38 — High-Craft 2026 Procedural 3D / Spatial / Hologram / Cel / Diorama / X-Ray Renderers
=====================================================================================================
Each of the 6 styles is its own full-bleed procedural Canvas2D/3D engine synchronized deterministically
at 30/60 FPS via `window.__setStudioProgress(wp, lp)` in Playwright Chromium.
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
.segbar{display:grid;grid-template-columns:repeat(__TOT__,1fr);gap:6px;opacity:.85}
.seg{height:4px;border-radius:99px;background:rgba(255,255,255,.14)}
.seg.done{background:#10B981}
.seg.act{background:linear-gradient(90deg,__ACC%,#FFFFFF);box-shadow:0 0 10px __ACC%}
.wm-row{display:flex;justify-content:flex-end;align-items:center}
.wmpill{padding:6px 16px;border-radius:999px;background:rgba(8,14,28,.72);backdrop-filter:blur(10px);border:1.4px solid rgba(255,255,255,.22);font:800 __WM_FS__px 'Segoe UI',sans-serif;letter-spacing:.3px;color:rgba(248,250,252,.92);box-shadow:0 6px 20px rgba(0,0,0,.4)}
.kara-wrap{position:absolute;left:__SIDE_PAD__px;right:__SIDE_PAD__px;bottom:__KARA_BOT__px;z-index:12;text-align:center;pointer-events:none}
.kara{display:inline-block;max-width:92%;padding:10px 22px;border-radius:16px;background:rgba(4,8,18,.68);backdrop-filter:blur(10px);border:1px solid rgba(255,255,255,.12);font:800 __KARA_FS__px/1.35 'Segoe UI',sans-serif;color:#E2E8F0;text-shadow:0 2px 10px rgba(0,0,0,.9)}
</style></head>
<body>
<canvas id="sceneCv" width="__W__" height="__H__"></canvas>
<div class="top-hud">
  <div class="segbar">__SEGS__</div>
  <div class="wm-row"><span class="wmpill">__WM__</span></div>
</div>
__KARA_BLOCK__
<script>
(function(){
const S = __STATE_JSON__;
const cv = document.getElementById('sceneCv');
const ctx = cv.getContext('2d');
const kar = document.getElementById('kara');

const clamp = (v,a,b) => Math.max(a, Math.min(b, v));
const lerp = (a,b,t) => a + (b-a)*t;
const easeOut = t => 1 - Math.pow(1 - clamp(t,0,1), 3);

function rr(x,y,w,h,r,fill,stroke,lw){
  ctx.beginPath();
  ctx.roundRect(x,y,w,h,r);
  if(fill){ ctx.fillStyle=fill; ctx.fill(); }
  if(stroke){ ctx.strokeStyle=stroke; ctx.lineWidth=lw||2; ctx.stroke(); }
}

function glowCircle(x,y,r,col,alpha){
  ctx.save();
  ctx.globalAlpha = alpha === undefined ? 1 : alpha;
  const g = ctx.createRadialGradient(x,y,0,x,y,r);
  g.addColorStop(0, col);
  g.addColorStop(0.35, col.replace('1)', '0.45)'));
  g.addColorStop(1, 'rgba(0,0,0,0)');
  ctx.fillStyle = g;
  ctx.beginPath(); ctx.arc(x,y,r,0,Math.PI*2); ctx.fill();
  ctx.restore();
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
  ctx.save();
  ctx.translate(x,y);
  if(rot) ctx.rotate(rot);
  ctx.fillStyle = col;
  ctx.beginPath();
  ctx.moveTo(0,-sz); ctx.quadraticCurveTo(sz*0.18,-sz*0.18,sz,0);
  ctx.quadraticCurveTo(sz*0.18,sz*0.18,0,sz);
  ctx.quadraticCurveTo(-sz*0.18,sz*0.18,-sz,0);
  ctx.quadraticCurveTo(-sz*0.18,-sz*0.18,0,-sz);
  ctx.closePath(); ctx.fill();
  ctx.restore();
}

// True 3D Isometric Extruded Cube / Slab with directional lighting + top specular rim
function drawIsoBlock(cx,cy,w,d,h,cTop,cLeft,cRight,cEdge,lw){
  const hw = w*0.5, hd = d*0.28;
  // Soft drop shadow beneath
  ctx.save();
  ctx.fillStyle = 'rgba(0,0,0,0.48)';
  ctx.beginPath();
  ctx.moveTo(cx, cy+hd+h+10);
  ctx.lineTo(cx+hw+8, cy+h+8);
  ctx.lineTo(cx, cy-hd+h+6);
  ctx.lineTo(cx-hw-8, cy+h+8);
  ctx.closePath(); ctx.fill();
  ctx.restore();

  // Left shaded face
  ctx.beginPath();
  ctx.moveTo(cx-hw, cy); ctx.lineTo(cx, cy+hd); ctx.lineTo(cx, cy+hd+h); ctx.lineTo(cx-hw, cy+h); ctx.closePath();
  ctx.fillStyle = cLeft; ctx.fill();
  if(cEdge){ ctx.strokeStyle=cEdge; ctx.lineWidth=lw||1.6; ctx.stroke(); }

  // Right shaded face
  ctx.beginPath();
  ctx.moveTo(cx+hw, cy); ctx.lineTo(cx, cy+hd); ctx.lineTo(cx, cy+hd+h); ctx.lineTo(cx+hw, cy+h); ctx.closePath();
  ctx.fillStyle = cRight; ctx.fill();
  if(cEdge){ ctx.stroke(); }

  // Top face
  ctx.beginPath();
  ctx.moveTo(cx, cy-hd); ctx.lineTo(cx+hw, cy); ctx.lineTo(cx, cy+hd); ctx.lineTo(cx-hw, cy); ctx.closePath();
  ctx.fillStyle = cTop; ctx.fill();
  if(cEdge){ ctx.stroke(); }

  // Specular front rim highlight
  ctx.save();
  ctx.strokeStyle = 'rgba(255,255,255,0.42)';
  ctx.lineWidth = 1.6;
  ctx.beginPath();
  ctx.moveTo(cx-hw+2, cy); ctx.lineTo(cx, cy+hd-1); ctx.lineTo(cx+hw-2, cy);
  ctx.stroke();
  ctx.restore();
}

// Glowing translucent cyan/emerald 3D Data Cube (Spline / Diorama style)
function drawGlowingCube(x,y,sz,colHex,lbl){
  const col = colHex || '#22D3EE';
  glowHex(x, y+sz*0.2, sz*1.4, col, 0.45);
  const gTop = ctx.createLinearGradient(x-sz*0.5, y-sz*0.3, x+sz*0.5, y+sz*0.3);
  gTop.addColorStop(0, '#E0F2FE');
  gTop.addColorStop(0.5, col);
  gTop.addColorStop(1, '#0284C7');
  drawIsoBlock(x, y, sz, sz, sz*0.52, gTop, col+'CC', '#0369A1CC', '#FFFFFFAA', 1.5);
  if(lbl){
    ctx.fillStyle = '#FFFFFF';
    ctx.font = '900 ' + Math.max(10, Math.round(sz*0.20)) + 'px Segoe UI';
    ctx.textAlign = 'center';
    ctx.fillText(lbl, x, y + sz*0.05);
  }
}

// Lit 3D Isometric Database Cylinder (Oracle / Source)
function drawDatabaseCylinder(cx,cy,rx,ry,h,accent,title){
  glowHex(cx, cy+h*0.6, rx*2.3, accent, 0.38);
  const bodyG = ctx.createLinearGradient(cx-rx, cy, cx+rx, cy);
  bodyG.addColorStop(0, '#09152B');
  bodyG.addColorStop(0.28, '#1B3A6B');
  bodyG.addColorStop(0.52, '#3B82F6');
  bodyG.addColorStop(0.82, '#102447');
  bodyG.addColorStop(1, '#060E1F');

  ctx.beginPath();
  ctx.ellipse(cx, cy+h, rx, ry, 0, 0, Math.PI);
  ctx.lineTo(cx-rx, cy);
  ctx.ellipse(cx, cy, rx, ry, 0, Math.PI, 0);
  ctx.closePath();
  ctx.fillStyle = bodyG; ctx.fill();
  ctx.strokeStyle = accent; ctx.lineWidth = 2.4; ctx.stroke();

  // Horizontal glowing disk ribs
  for(let r=1; r<=2; r++){
    const yy = cy + h*(r*0.33);
    ctx.beginPath();
    ctx.ellipse(cx, yy, rx*0.99, ry*0.95, 0, 0, Math.PI);
    ctx.strokeStyle = accent + 'AA'; ctx.lineWidth = 2; ctx.stroke();
  }
  // Specular cap
  const topG = ctx.createRadialGradient(cx-rx*0.25, cy-ry*0.2, 4, cx, cy, rx);
  topG.addColorStop(0, '#7DD3FC');
  topG.addColorStop(0.55, '#1E40AF');
  topG.addColorStop(1, '#0F172A');
  ctx.beginPath(); ctx.ellipse(cx, cy, rx, ry, 0, 0, Math.PI*2);
  ctx.fillStyle = topG; ctx.fill();
  ctx.strokeStyle = '#BAE6FD'; ctx.lineWidth = 2; ctx.stroke();

  // Title on cylinder face
  ctx.fillStyle = '#FFFFFF';
  ctx.font = '900 ' + Math.round(rx*0.30) + 'px Segoe UI';
  ctx.textAlign = 'center';
  ctx.fillText(String(title||'ORACLE').slice(0,11), cx, cy+ry*0.2);
}

// Isometric Lock Icon Badge
function drawPadlock3D(cx,cy,sz,col){
  glowHex(cx,cy,sz*1.7,col,0.45);
  ctx.strokeStyle = col; ctx.lineWidth = Math.max(4, sz*0.18);
  ctx.beginPath(); ctx.arc(cx, cy-sz*0.22, sz*0.34, Math.PI, 0); ctx.stroke();
  const bg = ctx.createLinearGradient(cx-sz*0.5, cy-sz*0.1, cx+sz*0.5, cy+sz*0.7);
  bg.addColorStop(0, '#FDE68A'); bg.addColorStop(0.5, col); bg.addColorStop(1, '#92400E');
  rr(cx-sz*0.52, cy-sz*0.14, sz*1.04, sz*0.86, sz*0.18, bg, '#FEF3C7', 2);
  ctx.fillStyle = '#451A03';
  ctx.beginPath(); ctx.arc(cx, cy+sz*0.20, sz*0.13, 0, Math.PI*2); ctx.fill();
  ctx.fillRect(cx-sz*0.06, cy+sz*0.24, sz*0.12, sz*0.24);
}

// Draw clean 2-tone cinematic header at top (with maxWidth safety so long titles never clip)
function drawTitleHeader(W, H, topY, kText, whiteText, accentText, accCol, styleTag){
  ctx.save();
  ctx.textAlign = 'center';
  const maxW = W * 0.88;
  if(styleTag === 'xray'){
    const tg = ctx.createLinearGradient(0, topY+20, 0, topY+120);
    tg.addColorStop(0, '#FFFBEB'); tg.addColorStop(0.5, '#FCD34D'); tg.addColorStop(1, '#B45309');
    ctx.fillStyle = '#FFFFFF';
    ctx.font = '900 ' + Math.round(W*0.062) + 'px Segoe UI';
    ctx.fillText(whiteText.toUpperCase(), W*0.5, topY + 52, maxW);
    ctx.fillStyle = tg;
    ctx.font = '900 ' + Math.round(W*0.065) + 'px Segoe UI';
    ctx.fillText(accentText.toUpperCase(), W*0.5, topY + 114, maxW);
  } else if(styleTag === 'kurz'){
    glowHex(W*0.5, topY+72, W*0.42, '#38BDF8', 0.28);
    ctx.fillStyle = '#FFFFFF';
    ctx.font = '900 ' + Math.round(W*0.068) + 'px Segoe UI';
    ctx.fillText(whiteText.toUpperCase(), W*0.5, topY + 58, maxW);
    ctx.fillStyle = '#F8FAFC';
    ctx.fillText(accentText.toUpperCase(), W*0.5, topY + 124, maxW);
  } else {
    ctx.fillStyle = accCol;
    ctx.font = '800 ' + Math.round(W*0.022) + 'px Consolas';
    ctx.fillText(kText.toUpperCase(), W*0.5, topY + 14, maxW);
    ctx.fillStyle = '#FFFFFF';
    ctx.font = '900 ' + Math.round(W*0.058) + 'px Segoe UI';
    ctx.fillText((whiteText + ' ' + accentText).toUpperCase(), W*0.5, topY + 72, maxW);
  }
  ctx.restore();
}

// =========================================================================
// 1. V33 — PIXAR / SPLINE 3D ISOMETRIC WORLD
// =========================================================================
function renderV33Spline(W, H, P){
  // Studio backdrop + atmospheric floor pools
  const bg = ctx.createRadialGradient(W*0.5, H*0.42, 40, W*0.5, H*0.48, H*0.65);
  bg.addColorStop(0, '#131D36'); bg.addColorStop(0.55, '#0B101E'); bg.addColorStop(1, '#05070E');
  ctx.fillStyle = bg; ctx.fillRect(0,0,W,H);

  // Subtle floor horizon glow & reflection grid
  glowHex(W*0.26, H*0.42, W*0.36, '#0EA5E9', 0.24);
  glowHex(W*0.75, H*0.56, W*0.36, '#F43F5E', 0.22);
  glowHex(W*0.50, H*0.76, W*0.44, '#10B981', 0.18);

  const cam = 1.0 + 0.045 * P;
  ctx.save();
  ctx.translate(W*0.5, H*0.52);
  ctx.scale(cam, cam);
  ctx.translate(-W*0.5, -H*0.52);

  drawTitleHeader(W, H, H*0.09, S.kicker, S.hw, S.ha, S.acc, 'spline');

  const kind = S.kind;
  if(kind === 'breach_clock'){
    // Server Rack Row on perspective dark studio floor
    for(let i=0;i<4;i++){
      const rx = W*(0.16 + i*0.16), ry = H*(0.52 - i*0.025);
      drawIsoBlock(rx, ry, 108, 95, 165, '#1E293B', '#0F172A', '#172554', '#38BDF866', 1.4);
      // Glowing cyan server LEDs on right face
      for(let l=0;l<6;l++){
        ctx.fillStyle = (i===2 && l===1) ? '#F43F5E' : '#22D3EE';
        ctx.fillRect(rx+10, ry+24+l*20, 26, 4);
      }
    }
    // Giant 3D Glowing Crimson/Amber Neon Clock
    const cx = W*0.42, cy = H*0.35, r = W*0.19;
    glowHex(cx, cy, r*2.1, '#F43F5E', 0.45);
    const ringG = ctx.createLinearGradient(cx-r, cy-r, cx+r, cy+r);
    ringG.addColorStop(0, '#FDBA74'); ringG.addColorStop(0.5, '#F97316'); ringG.addColorStop(1, '#F43F5E');
    ctx.fillStyle = 'rgba(20,8,14,0.85)';
    ctx.beginPath(); ctx.arc(cx,cy,r,0,Math.PI*2); ctx.fill();
    ctx.strokeStyle = ringG; ctx.lineWidth = 16; ctx.stroke();
    ctx.strokeStyle = 'rgba(255,230,210,0.6)'; ctx.lineWidth = 2;
    ctx.beginPath(); ctx.arc(cx,cy,r*0.86,0,Math.PI*2); ctx.stroke();
    // Hands
    const ang = -Math.PI/2 + Math.PI*2*(0.38 + 0.35*P);
    ctx.strokeStyle='#FFE4E6'; ctx.lineWidth=6; ctx.lineCap='round';
    ctx.beginPath(); ctx.moveTo(cx,cy); ctx.lineTo(cx+Math.cos(ang)*r*0.62, cy+Math.sin(ang)*r*0.62); ctx.stroke();
    ctx.beginPath(); ctx.moveTo(cx,cy); ctx.lineTo(cx, cy-r*0.42); ctx.stroke();
    ctx.fillStyle='#FFF'; ctx.font='900 32px Consolas'; ctx.textAlign='center';
    ctx.fillText('06:' + String(Math.round(12+30*P)).padStart(2,'0'), cx+r*0.35, cy-r*0.08);

    // 3D Stylized SRE Character on Right with Hoodie & P1 Speech Bubbles
    const px = W*0.79, py = H*0.48;
    glowHex(px, py-60, 140, '#F43F5E', 0.32);
    // Floor shadow
    ctx.fillStyle='rgba(0,0,0,0.55)'; ctx.beginPath(); ctx.ellipse(px, py+130, 56, 18, 0,0,Math.PI*2); ctx.fill();
    // Legs + Sneakers
    ctx.fillStyle='#1E3A5F'; rr(px-22, py+42, 18, 72, 8, '#1E3A5F'); rr(px+4, py+42, 18, 72, 8, '#1E3A5F');
    rr(px-26, py+108, 26, 14, 6, '#E2E8F0'); rr(px+2, py+108, 26, 14, 6, '#E2E8F0');
    // 3D Shaded Hoodie Body
    const hdG = ctx.createLinearGradient(px-40, py-30, px+40, py+55);
    hdG.addColorStop(0,'#475569'); hdG.addColorStop(0.5,'#1E293B'); hdG.addColorStop(1,'#0F172A');
    rr(px-34, py-36, 68, 86, 22, hdG, 'rgba(244,63,94,0.4)', 1.5);
    // 3D Shaded Head + Hair
    const fG = ctx.createRadialGradient(px-8, py-74, 4, px, py-66, 36);
    fG.addColorStop(0, '#FFDFC4'); fG.addColorStop(1, '#B87B5B');
    ctx.fillStyle=fG; ctx.beginPath(); ctx.arc(px, py-66, 28, 0, Math.PI*2); ctx.fill();
    ctx.fillStyle='#1C1917'; ctx.beginPath(); ctx.arc(px-2, py-82, 26, Math.PI*0.9, Math.PI*2.1); ctx.fill();
    // Glowing Red Floating P1 Speech Bubbles
    [[px-65, py-160, 0], [px-4, py-200, 0.4], [px+58, py-145, 0.8]].forEach(([bx,by,ph])=>{
      const dy = Math.sin(P*Math.PI*2 + ph)*10;
      glowHex(bx, by+dy, 52, '#EF4444', 0.45);
      rr(bx-32, by+dy-22, 64, 42, 10, '#991B1B', '#FDA4AF', 2);
      ctx.fillStyle='#FFF'; ctx.font='900 22px Segoe UI'; ctx.textAlign='center';
      ctx.fillText('P1', bx, by+dy+7);
    });
    // Bottom Breach Pill
    rr(W*0.24, H*0.69, W*0.52, 64, 32, 'rgba(28,8,14,0.92)', '#F43F5E', 2.4);
    ctx.fillStyle='#EF4444'; ctx.beginPath(); ctx.arc(W*0.30, H*0.69+32, 11, 0, Math.PI*2); ctx.fill();
    ctx.fillStyle='#FFF'; ctx.font='900 24px Segoe UI'; ctx.fillText('EOD SLA BREACH  ' + S.fault, W*0.53, H*0.69+40);
  } else if(kind === 'snapshot_rollback' || kind === 'parallel_victory'){
    // Left Half: Shattered v419 BAD Disc + Rewind Purple Laser -> Clean v418 Disc
    const lx = W*0.24, ly = H*0.35;
    const hover = Math.sin(P*Math.PI)*16;
    // Lower Green v418 Clean Disc
    glowHex(lx, ly+190, 165, '#10B981', 0.48);
    ctx.fillStyle='#059669'; ctx.beginPath(); ctx.ellipse(lx, ly+212, 108, 38, 0, 0, Math.PI*2); ctx.fill();
    ctx.fillStyle='#34D399'; ctx.beginPath(); ctx.ellipse(lx, ly+192, 108, 38, 0, 0, Math.PI*2); ctx.fill();
    ctx.strokeStyle='#A7F3D0'; ctx.lineWidth=3; ctx.stroke();
    ctx.fillStyle='#064E3B'; ctx.beginPath(); ctx.ellipse(lx, ly+192, 26, 10, 0, 0, Math.PI*2); ctx.fill();
    ctx.fillStyle='#A7F3D0'; ctx.font='900 22px Consolas'; ctx.textAlign='left';
    ctx.fillText(S.right || 'v418 CLEAN', lx+116, ly+198, 220);

    // Upper Fractured Red v419 Disc
    glowHex(lx, ly-hover, 150, '#F43F5E', 0.42);
    ctx.fillStyle='#991B1B'; ctx.beginPath(); ctx.ellipse(lx, ly-hover+15, 104, 36, 0, 0, Math.PI*2); ctx.fill();
    ctx.fillStyle='#EF4444'; ctx.beginPath(); ctx.ellipse(lx, ly-hover, 104, 36, 0, 0, Math.PI*2); ctx.fill();
    ctx.strokeStyle='#FCA5A5'; ctx.lineWidth=2.5; ctx.stroke();
    ctx.strokeStyle='#090D16'; ctx.lineWidth=6;
    ctx.beginPath(); ctx.moveTo(lx+10, ly-hover); ctx.lineTo(lx+58, ly-hover-16); ctx.lineTo(lx+92, ly-hover+14); ctx.stroke();
    ctx.fillStyle='#FCA5A5'; ctx.font='900 22px Consolas'; ctx.fillText(S.left || 'v419 BAD', lx+116, ly-hover+6, 220);

    // Neon Purple Rewind Laser Beam connecting centers
    glowHex(lx, ly+95, 110, '#A855F7', 0.65);
    ctx.strokeStyle='#C084FC'; ctx.lineWidth=14; ctx.beginPath(); ctx.moveTo(lx, ly-hover+10); ctx.lineTo(lx, ly+192); ctx.stroke();
    ctx.strokeStyle='#FFFFFF'; ctx.lineWidth=4; ctx.stroke();

    // Right/Lower Diagonal 4-Lane Emerald Speed Beams + 05:54 AM · SLA SAVED Arch
    for(let l=0;l<4;l++){
      const yA = H*(0.77 + l*0.044), yB = H*(0.55 + l*0.044);
      const lg = ctx.createLinearGradient(W*0.08, yA, W*0.95, yB);
      lg.addColorStop(0, 'rgba(16,185,129,0)'); lg.addColorStop(0.5, '#34D399'); lg.addColorStop(1, '#A7F3D0');
      ctx.strokeStyle=lg; ctx.lineWidth=5;
      ctx.beginPath(); ctx.moveTo(W*0.08, yA); ctx.lineTo(W*0.95, yB); ctx.stroke();
      const ct = (P*1.4 + l*0.23) % 1;
      drawGlowingCube(lerp(W*0.20, W*0.90, ct), lerp(yA, yB, ct) - 18, 38, '#34D399');
    }
    // Neon Finish Gantry shifted right so v418 CLEAN never overlaps
    ctx.strokeStyle='#A7F3D0'; ctx.lineWidth=3.5;
    ctx.beginPath(); ctx.moveTo(W*0.52, H*0.66); ctx.lineTo(W*0.52, H*0.54); ctx.lineTo(W*0.93, H*0.46); ctx.lineTo(W*0.93, H*0.58); ctx.stroke();
    rr(W*0.52, H*0.485, W*0.41, 52, 8, 'rgba(6,44,32,0.92)', '#34D399', 2);
    ctx.fillStyle='#FFFFFF'; ctx.font='900 21px Segoe UI'; ctx.textAlign='center';
    ctx.fillText('05:54 AM · SLA SAVED ✓', W*0.725, H*0.485+33, W*0.38);
  } else {
    // 3D Isometric Bridge Pipeline: Oracle Cylinder -> Moving Data Cubes -> Laser Shield -> AWS & Snowflake w/ Padlocks
    drawDatabaseCylinder(W*0.22, H*0.26, 86, 28, 120, '#38BDF8', S.left || 'ORACLE');

    // Diagonal Isometric Elevated Conveyor Highway
    const x1=W*0.24, y1=H*0.38, x2=W*0.84, y2=H*0.68;
    const xFork=W*0.53, yFork=H*0.52;
    ctx.strokeStyle='#1E293B'; ctx.lineWidth=54; ctx.lineCap='butt';
    ctx.beginPath(); ctx.moveTo(x1,y1); ctx.lineTo(x2,y2); ctx.stroke();
    ctx.beginPath(); ctx.moveTo(xFork,yFork); ctx.lineTo(W*0.86, H*0.33); ctx.stroke();
    // Glowing edge rails
    ctx.strokeStyle='#38BDF8'; ctx.lineWidth=3;
    ctx.beginPath(); ctx.moveTo(x1-12,y1-22); ctx.lineTo(x2-12,y2-22); ctx.stroke();
    ctx.beginPath(); ctx.moveTo(x1+12,y1+22); ctx.lineTo(x2+12,y2+22); ctx.stroke();

    const isFix = (kind === 'checkpoint_lab');
    // Moving 3D Cyan/Emerald Data Cubes along bridge
    for(let c=0;c<5;c++){
      const t = (P*1.25 + c*0.19) % 1;
      const limit = isFix ? 0.96 : 0.48;
      const u = t * limit;
      drawGlowingCube(lerp(x1,x2,u), lerp(y1,y2,u)-18, 42, isFix && u>0.5 ? '#34D399' : '#22D3EE');
    }

    if(!isFix){
      // Glowing Red MISSING FILE Laser Shield + Shatter Sparks!
      glowHex(xFork+12, yFork, 150, '#EF4444', 0.65);
      ctx.save();
      ctx.translate(xFork, yFork-45);
      ctx.fillStyle = 'rgba(239,68,68,0.28)';
      ctx.strokeStyle = '#FCA5A5'; ctx.lineWidth = 4;
      ctx.beginPath(); ctx.moveTo(-70,-50); ctx.lineTo(75,-85); ctx.lineTo(75,55); ctx.lineTo(-70,90); ctx.closePath();
      ctx.fill(); ctx.stroke();
      ctx.fillStyle='#FFFFFF'; ctx.font='900 22px Segoe UI'; ctx.textAlign='center';
      ctx.fillText(S.fault || 'MISSING FILE', 4, 8);
      ctx.restore();
      for(let s=0;s<14;s++){
        const a = s*0.45 + P*9, rad = 18 + ((P*80 + s*11)%65);
        ctx.fillStyle = s%2===0 ? '#FDBA74' : '#EF4444';
        ctx.beginPath(); ctx.arc(xFork-12+Math.cos(a)*rad, yFork+Math.sin(a)*rad*0.7, 4.5, 0, Math.PI*2); ctx.fill();
      }
      // Target Snowflake Towers + AWS Cloud with Golden Padlocks
      drawIsoBlock(W*0.80, H*0.64, 150, 120, 125, '#1E3A5F', '#0F172A', '#172554', '#38BDF8', 1.8);
      ctx.fillStyle='#BAE6FD'; ctx.font='800 18px Segoe UI'; ctx.textAlign='center'; ctx.fillText(S.right || 'SNOWFLAKE', W*0.80, H*0.64+8);
      drawPadlock3D(W*0.72, H*0.64, 34, '#F59E0B');

      // AWS Cloud Pod top-right
      glowHex(W*0.80, H*0.31, 110, '#F59E0B', 0.25);
      drawIsoBlock(W*0.80, H*0.32, 165, 115, 70, '#1F2937', '#111827', '#1E293B', '#F59E0B88', 1.8);
      ctx.fillStyle='#FDE68A'; ctx.font='900 22px Segoe UI'; ctx.fillText('AWS GLUE', W*0.80, H*0.32+6);
      drawPadlock3D(W*0.70, H*0.39, 34, '#F59E0B');
    } else {
      // Checkpoint Frosted Glass Terminal Screen 60% -> 100% + MERGE ZERO DUPES Gate
      const pct = Math.round(lerp(S.p_from, S.p_to, easeOut(P*1.1)));
      glowHex(W*0.45, H*0.46, 180, '#10B981', 0.42);
      rr(W*0.20, H*0.34, W*0.46, 175, 18, 'rgba(15,28,50,0.88)', '#6EE7B7', 2.5);
      ctx.fillStyle='#CBD5E1'; ctx.font='800 22px Segoe UI'; ctx.textAlign='center';
      ctx.fillText('Control-M & SQL Checkpoint', W*0.43, H*0.34+46);
      ctx.fillStyle='#34D399'; ctx.font='900 52px Consolas';
      ctx.fillText(S.p_from + '%  ->  ' + pct + '%', W*0.43, H*0.34+116);
      rr(W*0.62, H*0.58, W*0.28, 120, 14, 'rgba(6,44,32,0.86)', '#34D399', 2.4);
      ctx.fillStyle='#A7F3D0'; ctx.font='900 24px Consolas';
      ctx.fillText('MERGE', W*0.76, H*0.58+48);
      ctx.fillText('ZERO DUPES', W*0.76, H*0.58+82);
    }
  }
  ctx.restore();
}

// =========================================================================
// 2. V34 — APPLE VISIONOS / LINEAR SPATIAL GLASSMORPHISM 3D
// =========================================================================
function drawGlassCard3D(x, y, w, h, tiltDeg, glowCol, bodyAlpha){
  ctx.save();
  ctx.translate(x + w*0.5, y + h*0.5);
  ctx.transform(1, tiltDeg*0.008, -tiltDeg*0.004, 1, 0, 0);
  ctx.translate(-w*0.5, -h*0.5);

  // Deep Cupertino drop shadow
  ctx.shadowColor = 'rgba(0,0,0,0.72)';
  ctx.shadowBlur = 42;
  ctx.shadowOffsetY = 26;
  ctx.fillStyle = 'rgba(0,0,0,0.5)';
  ctx.beginPath(); ctx.roundRect(0,0,w,h,34); ctx.fill();
  ctx.shadowColor = 'transparent';

  // Extruded aluminum 3D edge thickness (bottom-left silver rim)
  const rim = ctx.createLinearGradient(0,0,w,h);
  rim.addColorStop(0, 'rgba(255,255,255,0.65)');
  rim.addColorStop(0.5, 'rgba(148,163,184,0.22)');
  rim.addColorStop(1, 'rgba(255,255,255,0.38)');
  ctx.fillStyle = 'rgba(148,163,184,0.24)';
  ctx.beginPath(); ctx.roundRect(-5, 5, w, h, 34); ctx.fill();

  // Frosted Obsidian Glass Face
  const gf = ctx.createLinearGradient(0, 0, w*0.8, h);
  gf.addColorStop(0, 'rgba(62,72,88,' + (bodyAlpha||0.72) + ')');
  gf.addColorStop(0.45, 'rgba(28,34,46,' + (bodyAlpha||0.78) + ')');
  gf.addColorStop(1, 'rgba(16,20,28,' + (bodyAlpha||0.86) + ')');
  ctx.fillStyle = gf;
  ctx.beginPath(); ctx.roundRect(0,0,w,h,34); ctx.fill();

  // Diagonal Glass Specular Reflection Sheen
  ctx.save();
  ctx.clip();
  const sh = ctx.createLinearGradient(0,0,w*0.7,h*0.9);
  sh.addColorStop(0, 'rgba(255,255,255,0.16)');
  sh.addColorStop(0.48, 'rgba(255,255,255,0.03)');
  sh.addColorStop(0.50, 'rgba(255,255,255,0)');
  ctx.fillStyle = sh;
  ctx.beginPath(); ctx.moveTo(0,0); ctx.lineTo(w*0.62,0); ctx.lineTo(w*0.28,h); ctx.lineTo(0,h); ctx.closePath(); ctx.fill();
  if(glowCol){ glowHex(w*0.22, h*0.5, w*0.42, glowCol, 0.20); }
  ctx.restore();

  // Crisp Cupertino Top-Left Aluminum Edge Bevel
  ctx.strokeStyle = rim; ctx.lineWidth = 2.6;
  ctx.beginPath(); ctx.roundRect(0,0,w,h,34); ctx.stroke();
  ctx.restore();
}

function renderV34SpatialGlass(W, H, P){
  // Brushed Obsidian Studio Background
  const bg = ctx.createLinearGradient(0, 0, W*0.4, H);
  bg.addColorStop(0, '#131820'); bg.addColorStop(0.5, '#090C11'); bg.addColorStop(1, '#040608');
  ctx.fillStyle = bg; ctx.fillRect(0,0,W,H);
  glowHex(W*0.5, H*0.18, W*0.55, '#94A3B8', 0.14);

  drawTitleHeader(W, H, H*0.09, S.kicker, S.hw, S.ha, '#94A3B8', 'glass');

  const sp = Math.sin(P * Math.PI);
  const float1 = -10 * sp, float2 = 8 * sp, float3 = -6 * sp;

  // TOP FLOATING SPATIAL GLASS PANEL (Alert Capsule + Glowing Circular Ring)
  const tX = W*0.09, tY = H*0.21 + float1, tW = W*0.82, tH = H*0.155;
  drawGlassCard3D(tX, tY, tW, tH, -4.5 + 1.5*sp, '#F43F5E', 0.72);
  ctx.save();
  ctx.translate(tX, tY);
  // Glowing red pill capsule
  glowHex(tW*0.36, tH*0.52, tW*0.34, '#F43F5E', 0.38);
  rr(tW*0.06, tH*0.30, tW*0.58, tH*0.40, 99, 'rgba(38,10,16,0.88)', '#FB7185', 2.4);
  ctx.fillStyle='#FFE4E6'; ctx.font='700 28px Segoe UI'; ctx.textAlign='center';
  ctx.fillText((S.badge || 'SLA 06:00 BREACH +42m').slice(0,26), tW*0.35, tH*0.56);
  // Circular Luminous VisionOS Ring Gauge
  const gx = tW*0.81, gy = tH*0.50, gr = tH*0.32;
  ctx.strokeStyle='rgba(255,255,255,0.12)'; ctx.lineWidth=11;
  ctx.beginPath(); ctx.arc(gx, gy, gr, 0, Math.PI*2); ctx.stroke();
  glowHex(gx, gy, gr*2.2, S.acc, 0.50);
  ctx.strokeStyle = S.acc; ctx.lineCap='round';
  ctx.beginPath(); ctx.arc(gx, gy, gr, -Math.PI/2, -Math.PI/2 + Math.PI*2*(0.28 + 0.56*P)); ctx.stroke();
  ctx.restore();

  // MIDDLE HERO SPATIAL GLASS CARD (Connected Luminous Nodes + 3D Amber Padlock + Overlapping Obsidian Sub-card)
  const mX = W*0.09, mY = H*0.40 + float2, mW = W*0.80, mH = H*0.265;
  drawGlassCard3D(mX, mY, mW, mH, -4.5 + 1.2*sp, '#F59E0B', 0.76);
  ctx.save();
  ctx.translate(mX, mY);
  // 3 Luminous Spatial Pipeline Orbs
  const nodes = [S.left || 'ORACLE', S.mid || 'GLUE', S.fault || 'MISSING FILE'];
  const ny = mH*0.24;
  ctx.strokeStyle='rgba(255,255,255,0.45)'; ctx.lineWidth=2.5;
  ctx.beginPath(); ctx.moveTo(mW*0.18, ny); ctx.lineTo(mW*0.80, ny); ctx.stroke();
  nodes.forEach((lbl, i)=>{
    const nx = mW*(0.18 + i*0.31);
    glowHex(nx, ny, 48, i===2 ? '#F43F5E' : '#E2E8F0', 0.45);
    ctx.fillStyle='rgba(255,255,255,0.22)'; ctx.beginPath(); ctx.arc(nx, ny, 28, 0, Math.PI*2); ctx.fill();
    ctx.strokeStyle='rgba(255,255,255,0.5)'; ctx.lineWidth=1.5; ctx.stroke();
    ctx.fillStyle='#FFFFFF'; ctx.beginPath(); ctx.arc(nx, ny, 11, 0, Math.PI*2); ctx.fill();
    ctx.fillStyle='#E2E8F0'; ctx.font='600 22px Segoe UI'; ctx.textAlign='center';
    ctx.fillText(String(lbl).slice(0,14), nx, ny+68);
  });
  // Amber Glass 3D Padlock Tile bottom-left
  drawGlassCard3D(mW*0.07, mH*0.56, mW*0.23, mH*0.34, -2, '#F59E0B', 0.55);
  drawPadlock3D(mW*0.185, mH*0.72, 34, '#F59E0B');
  ctx.restore();

  // Overhanging Dark Obsidian Z-Depth Foreground Card ("MERGE ZERO DUPES")
  const zX = W*0.40, zY = mY + mH*0.52 + float2*1.3, zW = W*0.55, zH = H*0.095;
  drawGlassCard3D(zX, zY, zW, zH, -3.5, '#38BDF8', 0.90);
  const actWord = (S.action || 'MERGE').split(/[^A-Za-z0-9_]+/)[0].slice(0,9) || 'MERGE';
  ctx.font='800 28px Segoe UI'; ctx.textAlign='center';
  ctx.fillStyle='#FBBF24'; ctx.fillText(actWord, zX+zW*0.22, zY+zH*0.57, zW*0.28);
  ctx.fillStyle='#FFFFFF'; ctx.fillText('ZERO', zX+zW*0.53, zY+zH*0.57);
  ctx.fillStyle='#38BDF8'; ctx.fillText('DUPES', zX+zW*0.80, zY+zH*0.57);

  // BOTTOM STACKED SPATIAL PROGRESS CARDS (Z-Depth Layered Stack + Glowing Emerald Bar)
  const bX = W*0.11, bY = H*0.70 + float3, bW = W*0.78, bH = H*0.155;
  drawGlassCard3D(bX+18, bY+34, bW-36, bH-16, -4, null, 0.50);
  drawGlassCard3D(bX+9, bY+17, bW-18, bH-8, -4, null, 0.62);
  drawGlassCard3D(bX, bY, bW, bH, -4, '#10B981', 0.80);
  ctx.save();
  ctx.translate(bX, bY);
  const pct = Math.round(lerp(S.p_from, S.p_to, easeOut(P*1.2)));
  rr(bW*0.07, bH*0.22, bW*0.86, 16, 8, 'rgba(255,255,255,0.10)');
  const bwFill = (bW*0.86) * (pct/100);
  glowHex(bW*0.07 + bwFill*0.5, bH*0.26, 95, '#34D399', 0.55);
  rr(bW*0.07, bH*0.22, bwFill, 16, 8, '#34D399');
  ctx.fillStyle='#FFFFFF'; ctx.font='700 28px Segoe UI'; ctx.textAlign='left';
  ctx.fillText('CHECKPOINT', bW*0.07, bH*0.60);
  ctx.fillStyle='#CBD5E1'; ctx.font='600 26px Segoe UI';
  ctx.fillText(S.p_from + '% → ' + pct + '% RECOVERED', bW*0.07, bH*0.82);
  ctx.restore();
}

// =========================================================================
// 3. V35 — SCI-FI HOLOGRAM WAR ROOM (UNREAL / TONY STARK HUD)
// =========================================================================
function renderV35HologramWarroom(W, H, P){
  // Deep Command Bridge Interior
  ctx.fillStyle = '#03060E'; ctx.fillRect(0,0,W,H);

  // Upper Metallic Dome Ceiling Aperture
  for(let r=0;r<4;r++){
    ctx.strokeStyle = 'rgba(56,189,248,' + (0.08 + r*0.03) + ')';
    ctx.lineWidth = 14 - r*2;
    ctx.beginPath(); ctx.ellipse(W*0.5, H*0.04, W*(0.46-r*0.06), H*(0.11-r*0.02), 0, 0, Math.PI*2); ctx.stroke();
  }
  // Glossy Reflective War-Room Floor with Multi-Color Hologram Reflections
  const flG = ctx.createLinearGradient(0, H*0.72, 0, H);
  flG.addColorStop(0, '#040914'); flG.addColorStop(1, '#0A1324');
  ctx.fillStyle = flG; ctx.fillRect(0, H*0.72, W, H*0.28);
  glowHex(W*0.22, H*0.91, W*0.28, '#06B6D4', 0.35);
  glowHex(W*0.50, H*0.92, W*0.26, '#F43F5E', 0.30);
  glowHex(W*0.78, H*0.91, W*0.28, '#10B981', 0.32);

  // Recessed Mechanical Floor Emitter Ring + Upward Volumetric Light Rays
  const emY = H*0.79;
  for(let b=0; b<9; b++){
    const bx = W*(0.32 + b*0.045);
    const col = b<4 ? 'rgba(34,211,238,0.16)' : (b<6 ? 'rgba(244,63,94,0.18)' : 'rgba(168,85,247,0.16)');
    const rg = ctx.createLinearGradient(bx, emY, W*0.5 + (b-4)*90, H*0.26);
    rg.addColorStop(0, col); rg.addColorStop(1, 'transparent');
    ctx.fillStyle = rg;
    ctx.beginPath();
    ctx.moveTo(bx-14, emY); ctx.lineTo(bx+14, emY);
    ctx.lineTo(W*0.5 + (b-4)*140 + 45, H*0.22); ctx.lineTo(W*0.5 + (b-4)*140 - 45, H*0.22);
    ctx.closePath(); ctx.fill();
  }
  ctx.fillStyle='#0F172A'; ctx.strokeStyle='#38BDF8'; ctx.lineWidth=3.5;
  ctx.beginPath(); ctx.ellipse(W*0.5, emY, W*0.22, 34, 0, 0, Math.PI*2); ctx.fill(); ctx.stroke();
  ctx.strokeStyle='#E0F2FE'; ctx.lineWidth=2;
  ctx.beginPath(); ctx.ellipse(W*0.5, emY-4, W*0.14, 20, 0, 0, Math.PI*2); ctx.stroke();

  drawTitleHeader(W, H, H*0.075, S.kicker, S.hw, S.ha, '#38BDF8', 'holo');

  // Floating Curved Side HUD Panels
  const drawHud = (x,y,w,h,sk,col,title) => {
    ctx.save(); ctx.translate(x,y); ctx.transform(1, sk, 0, 1, 0, 0);
    rr(0,0,w,h,10,'rgba(8,22,42,0.58)', col+'99', 1.8);
    ctx.fillStyle=col; ctx.font='700 14px Consolas'; ctx.textAlign='left'; ctx.fillText(title, 12, 24);
    ctx.strokeStyle=col+'88'; ctx.lineWidth=1.5;
    ctx.beginPath(); ctx.arc(w*0.52, h*0.58, Math.min(w,h)*0.24, 0, Math.PI*2); ctx.stroke();
    ctx.beginPath(); ctx.moveTo(w*0.52, h*0.58); ctx.lineTo(w*0.52 + Math.cos(P*6)*26, h*0.58 + Math.sin(P*6)*26); ctx.stroke();
    for(let b=0;b<4;b++){ ctx.fillStyle=col+'55'; ctx.fillRect(14, h-18-b*10, (w*0.24)*(0.4+0.6*((b+P)%1)), 4); }
    ctx.restore();
  };
  drawHud(W*0.70, H*0.21, W*0.24, H*0.12, 0.12, '#38BDF8', 'TELEMETRY');
  drawHud(W*0.05, H*0.36, W*0.20, H*0.14, -0.10, '#94A3B8', 'DAG LOG');
  drawHud(W*0.06, H*0.57, W*0.22, H*0.11, -0.06, '#38BDF8', 'DATA STREAM');

  // MASSIVE ROTATING CRIMSON HOLOGRAPHIC TARGET RING
  const hx = W*0.50, hy = H*0.44, hr = W*0.27;
  glowHex(hx, hy, hr*1.8, '#F43F5E', 0.45);
  ctx.strokeStyle='#EF4444'; ctx.lineWidth=14;
  ctx.beginPath(); ctx.arc(hx, hy, hr, 0, Math.PI*2); ctx.stroke();
  ctx.strokeStyle='#FCA5A5'; ctx.lineWidth=2.5;
  ctx.beginPath(); ctx.arc(hx, hy, hr*0.92, 0, Math.PI*2); ctx.stroke();
  // Rotating Tick Marks on Reticle
  ctx.save(); ctx.translate(hx,hy); ctx.rotate(P*0.9);
  for(let t=0;t<24;t++){
    const a = t*(Math.PI/12);
    ctx.strokeStyle = t%6===0 ? '#FFF' : '#FCA5A588'; ctx.lineWidth = t%6===0 ? 3 : 1.5;
    ctx.beginPath(); ctx.moveTo(Math.cos(a)*hr*0.84, Math.sin(a)*hr*0.84);
    ctx.lineTo(Math.cos(a)*hr*0.91, Math.sin(a)*hr*0.91); ctx.stroke();
  }
  ctx.restore();

  // Central Breach Text cleanly inside upper-left quadrant of ring (never touching diagonal mesh)
  ctx.fillStyle='#FCA5A5'; ctx.font='900 22px Segoe UI'; ctx.textAlign='center';
  ctx.fillText('P1 SLA BREACH', hx-82, hy-122, 200);
  ctx.fillStyle='#FFFFFF'; ctx.font='900 42px Consolas';
  ctx.fillText('06:' + String(Math.round(14+28*P)).padStart(2,'0'), hx-82, hy-76);

  // Diagonal 3D Wireframe Cylinder Pipe Mesh snapping & sparking in center!
  const pLen = hr*1.12;
  for(let seg=-9; seg<=9; seg++){
    const u = seg/9;
    const px = hx + u*pLen*0.72, py = hy - u*pLen*0.72;
    const isBreak = Math.abs(u) < 0.25;
    ctx.strokeStyle = isBreak ? '#EF4444' : '#67E8F9';
    ctx.lineWidth = isBreak ? 2.4 : 1.8;
    ctx.beginPath(); ctx.ellipse(px, py, 26, 44, -Math.PI*0.25, 0, Math.PI*2); ctx.stroke();
  }
  // Longitudinal wireframe lines
  [-30, -10, 10, 30].forEach(off=>{
    ctx.strokeStyle='rgba(103,232,249,0.65)'; ctx.lineWidth=1.5;
    ctx.beginPath();
    ctx.moveTo(hx-pLen*0.72+off, hy+pLen*0.72+off); ctx.lineTo(hx-36+off, hy+36+off);
    ctx.moveTo(hx+36+off, hy-36+off); ctx.lineTo(hx+pLen*0.72+off, hy-pLen*0.72+off);
    ctx.stroke();
  });

  // Bright Center Explosion Burst + Sparks ("FILE FAIL")
  glowHex(hx+14, hy+12, 130, '#FFFFFF', 0.65);
  drawSparkStar(hx+14, hy+12, 54 + 12*Math.sin(P*12), '#FFE4E6', P*2);
  for(let s=0;s<16;s++){
    const a = s*0.39 + P*8, d = 28 + ((P*90 + s*14)%85);
    ctx.strokeStyle='#FCA5A5'; ctx.lineWidth=2;
    ctx.beginPath(); ctx.moveTo(hx+14+Math.cos(a)*d*0.6, hy+12+Math.sin(a)*d*0.6);
    ctx.lineTo(hx+14+Math.cos(a)*d, hy+12+Math.sin(a)*d); ctx.stroke();
  }
  ctx.fillStyle='#FFFFFF'; ctx.font='900 24px Consolas'; ctx.textAlign='left';
  ctx.fillText(S.fault || 'FILE FAIL', hx+92, hy+24);

  // Violet Rewind Laser Shooting to 3D Glowing Emerald "v418 CLEAN" Disc
  const vx = W*0.78, vy = H*0.61;
  glowHex((hx+vx)*0.5, (hy+vy)*0.5, 130, '#A855F7', 0.55);
  ctx.strokeStyle='#C084FC'; ctx.lineWidth=18;
  ctx.beginPath(); ctx.moveTo(hx+18, hy+18); ctx.lineTo(vx-30, vy-22); ctx.stroke();
  ctx.strokeStyle='#FFFFFF'; ctx.lineWidth=4; ctx.stroke();
  // Curved purple projection bowl
  ctx.strokeStyle='rgba(192,132,252,0.75)'; ctx.lineWidth=3;
  ctx.beginPath(); ctx.ellipse(vx, vy+18, 135, 58, -0.1, 0, Math.PI); ctx.stroke();
  // 3D Green Extruded Cylinder Coin
  glowHex(vx, vy, 120, '#10B981', 0.65);
  ctx.fillStyle='#059669'; ctx.beginPath(); ctx.ellipse(vx, vy+18, 62, 54, 0, 0, Math.PI*2); ctx.fill();
  ctx.fillStyle='#34D399'; ctx.beginPath(); ctx.ellipse(vx, vy, 62, 54, 0, 0, Math.PI*2); ctx.fill();
  ctx.strokeStyle='#A7F3D0'; ctx.lineWidth=3; ctx.stroke();
  ctx.fillStyle='#FFFFFF'; ctx.font='900 24px Segoe UI'; ctx.textAlign='center';
  ctx.fillText(S.right ? S.right.slice(0,10) : 'v418', vx, vy-4);
  ctx.fillText('CLEAN', vx, vy+22);
}

// =========================================================================
// 4. V36 — KURZGESAGT x 2026 3D CEL-SHADED VECTOR MOTION POP
// =========================================================================
function drawCelPipe(pts, thick, cDark, cMid, cLight){
  ctx.save();
  ctx.lineCap='round'; ctx.lineJoin='round';
  const trace = () => {
    ctx.beginPath(); ctx.moveTo(pts[0][0], pts[0][1]);
    if(pts.length === 2){ ctx.lineTo(pts[1][0], pts[1][1]); }
    else if(pts.length === 3){ ctx.quadraticCurveTo(pts[1][0], pts[1][1], pts[2][0], pts[2][1]); }
    else { for(let i=1;i<pts.length;i++) ctx.lineTo(pts[i][0], pts[i][1]); }
  };
  trace(); ctx.strokeStyle=cDark; ctx.lineWidth=thick; ctx.stroke();
  trace(); ctx.strokeStyle=cMid; ctx.lineWidth=thick*0.72; ctx.stroke();
  trace(); ctx.strokeStyle=cLight; ctx.lineWidth=thick*0.24; ctx.stroke();
  ctx.restore();
}

function renderV36VectorPop(W, H, P){
  // Cosmic Kurzgesagt Midnight Indigo Gradient + Twinkling Stars
  const bg = ctx.createLinearGradient(0,0,0,H);
  bg.addColorStop(0,'#1A1B4B'); bg.addColorStop(0.55,'#111338'); bg.addColorStop(1,'#090B24');
  ctx.fillStyle = bg; ctx.fillRect(0,0,W,H);

  [[0.12,0.22,12],[0.38,0.26,9],[0.76,0.28,11],[0.88,0.44,10],[0.20,0.68,14],[0.84,0.72,11]].forEach(([sx,sy,ss],idx)=>{
    const pulse = 0.65 + 0.35*Math.sin(P*8 + idx);
    drawSparkStar(W*sx, H*sy, ss*pulse, '#60A5FA88', 0);
  });

  drawTitleHeader(W, H, H*0.095, S.kicker, S.hw, S.ha, '#34D399', 'kurz');

  // UPPER CORAL-RED BROKEN 3D CEL-SHADED PIPE
  drawCelPipe([[-20, H*0.42], [W*0.36, H*0.35]], 48, '#BE123C', '#FB7185', '#FFE4E6');
  drawCelPipe([[W*0.52, H*0.32], [W*1.04, H*0.22]], 48, '#BE123C', '#FB7185', '#FFE4E6');
  // Jagged Pipe Fracture Rings
  ctx.fillStyle='#881337';
  ctx.beginPath(); ctx.ellipse(W*0.36, H*0.35, 16, 26, -0.2, 0, Math.PI*2); ctx.fill();
  ctx.beginPath(); ctx.ellipse(W*0.52, H*0.32, 16, 26, -0.2, 0, Math.PI*2); ctx.fill();

  // Tilted Cream Tag: "MISSING FILE"
  const pipeFault = (S.fault && !String(S.fault).includes('%') && !String(S.fault).includes('OK')) ? String(S.fault).slice(0,14) : 'MISSING FILE';
  ctx.save(); ctx.translate(W*0.26, H*0.28); ctx.rotate(-0.22);
  rr(-118,-28,236,56,14,'#FFF1F2','#FECDD3',2);
  rr(-104,-16,32,32,7,'#F43F5E');
  ctx.fillStyle='#881337'; ctx.font='900 22px Segoe UI'; ctx.textAlign='left';
  ctx.fillText(pipeFault, -60, 8, 170);
  ctx.restore();

  // CUTE 3D CEL-SHADED VECTOR ENGINEER MASCOT (Headphones, Happy Face, Natural Curved Arms)
  const mx = W*0.64, my = H*0.425;
  // Hoodie Torso
  const tg = ctx.createRadialGradient(mx-15, my+30, 10, mx, my+60, 80);
  tg.addColorStop(0,'#FDE047'); tg.addColorStop(0.55,'#F59E0B'); tg.addColorStop(1,'#B45309');
  rr(mx-56, my+24, 112, 118, 42, tg);
  // Headphones Band + Ear Cups (Mint Cyan)
  ctx.strokeStyle='#2DD4BF'; ctx.lineWidth=14;
  ctx.beginPath(); ctx.arc(mx, my-26, 62, Math.PI*0.95, Math.PI*2.05); ctx.stroke();
  // Head Sphere
  const hg = ctx.createRadialGradient(mx-14, my-40, 8, mx, my-24, 54);
  hg.addColorStop(0,'#FFE8D6'); hg.addColorStop(0.7,'#F4B69C'); hg.addColorStop(1,'#C47D63');
  ctx.fillStyle=hg; ctx.beginPath(); ctx.arc(mx, my-24, 50, 0, Math.PI*2); ctx.fill();
  // Dark Navy Hair Swoosh
  ctx.fillStyle='#1E1B4B';
  ctx.beginPath(); ctx.arc(mx-4, my-42, 48, Math.PI*0.95, Math.PI*2.02); ctx.fill();
  // Smiling Eyes & Happy Mouth
  ctx.strokeStyle='#1E1B4B'; ctx.lineWidth=4.5; ctx.lineCap='round';
  ctx.beginPath(); ctx.arc(mx-18, my-20, 7, Math.PI, 0); ctx.stroke();
  ctx.beginPath(); ctx.arc(mx+16, my-20, 7, Math.PI, 0); ctx.stroke();
  ctx.fillStyle='#1E1B4B'; ctx.beginPath(); ctx.arc(mx-1, my-4, 13, 0, Math.PI); ctx.fill();
  // Glowing Mint Ear Cups
  glowHex(mx-52, my-22, 32, '#2DD4BF', 0.4);
  ctx.fillStyle='#14B8A6'; ctx.beginPath(); ctx.arc(mx-52, my-22, 19, 0, Math.PI*2); ctx.fill();
  ctx.fillStyle='#5EEAD4'; ctx.beginPath(); ctx.arc(mx+52, my-22, 19, 0, Math.PI*2); ctx.fill();

  // 3D Isometric Control Switch Box
  const bx = W*0.47, by = H*0.51;
  drawIsoBlock(bx, by, 260, 175, 86, '#334155', '#0F172A', '#1E293B', '#475569', 2);
  // Glowing Toggle Switches (Animated switch flip!)
  const swFlip = Math.sin(P*Math.PI);
  glowHex(bx-32, by-8, 38, '#34D399', 0.65);
  rr(bx-58, by-24-swFlip*8, 44, 32, 8, '#34D399', '#A7F3D0', 2);
  glowHex(bx+36, by+12, 38, '#F43F5E', 0.55);
  rr(bx+14, by-4+swFlip*8, 44, 32, 8, '#FB7185', '#FFE4E6', 2);
  // Natural Curved Engineer Arms reaching onto Switches
  ctx.strokeStyle='#F59E0B'; ctx.lineWidth=26; ctx.lineCap='round';
  ctx.beginPath(); ctx.moveTo(mx-42, my+46); ctx.quadraticCurveTo(mx-95, my+54, bx-42, by-16); ctx.stroke();
  ctx.beginPath(); ctx.moveTo(mx+32, my+56); ctx.quadraticCurveTo(mx+10, my+96, bx+38, by+4); ctx.stroke();
  ctx.fillStyle='#FFD6BA';
  ctx.beginPath(); ctx.arc(bx-42, by-16, 15, 0, Math.PI*2); ctx.arc(bx+38, by+4, 15, 0, Math.PI*2); ctx.fill();

  // LOWER CURVED 3D CEL-SHADED MINT RECOVERY BYPASS PIPE + FLOWING LIQUID PULSE
  glowHex(W*0.54, H*0.64, W*0.42, '#34D399', 0.35);
  drawCelPipe([[bx-85, by+40], [W*0.18, H*0.65], [W*0.48, H*0.69]], 52, '#059669', '#34D399', '#CCFBF1');
  drawCelPipe([[W*0.48, H*0.69], [W*0.68, H*0.60], [W*1.04, H*0.48]], 52, '#0284C7', '#2DD4BF', '#E0F2FE');
  // Animated fluid energy dots inside mint pipe
  for(let f=0; f<4; f++){
    const ft = (P*1.4 + f*0.25) % 1;
    const fx = lerp(W*0.22, W*0.98, ft);
    const fy = ft < 0.4 ? lerp(H*0.63, H*0.69, ft/0.4) : lerp(H*0.69, H*0.49, (ft-0.4)/0.6);
    glowHex(fx, fy, 32, '#A7F3D0', 0.75);
    ctx.fillStyle='#FFFFFF'; ctx.beginPath(); ctx.arc(fx, fy, 9, 0, Math.PI*2); ctx.fill();
  }

  // Tilted White Pill: CHECKPOINT 60%->100%
  const pct = Math.round(lerp(S.p_from, S.p_to, easeOut(P*1.2)));
  ctx.save(); ctx.translate(W*0.72, H*0.65); ctx.rotate(-0.34);
  rr(-145,-26,290,52,14,'#F8FAFC','#BAE6FD',2);
  ctx.fillStyle='#0F172A'; ctx.font='900 22px Segoe UI'; ctx.textAlign='center';
  ctx.fillText('CHECKPOINT ' + S.p_from + '%→' + pct + '%', 0, 8);
  ctx.restore();

  // BOTTOM RADIANT GOLD-TO-MINT STADIUM PILL: "05:54 SLA SAVED ✓"
  glowHex(W*0.50, H*0.82, W*0.36, '#34D399', 0.45);
  const pillG = ctx.createLinearGradient(W*0.18, 0, W*0.82, 0);
  pillG.addColorStop(0,'#F59E0B'); pillG.addColorStop(0.36,'#FBBF24'); pillG.addColorStop(0.39,'#34D399'); pillG.addColorStop(1,'#6EE7B7');
  rr(W*0.17, H*0.785, W*0.66, 78, 39, pillG, '#FEF3C7', 3);
  ctx.fillStyle='#090B24'; ctx.font='900 32px Segoe UI'; ctx.textAlign='center';
  ctx.fillText('05:54   SLA SAVED ✓', W*0.50, H*0.785+50);
}

// =========================================================================
// 5. V37 — 3D TILT-SHIFT MINIATURE DIORAMA FACTORY
// =========================================================================
function renderV37DioramaFactory(W, H, P){
  // Warm Walnut Wooden Desk Backdrop + Cozy Amber Table Lamp Glow
  const desk = ctx.createLinearGradient(0,0,W,H);
  desk.addColorStop(0,'#3B2111'); desk.addColorStop(0.5,'#23140B'); desk.addColorStop(1,'#140B06');
  ctx.fillStyle = desk; ctx.fillRect(0,0,W,H);
  // Subtle wood grain lines
  ctx.strokeStyle='rgba(255,190,120,0.06)'; ctx.lineWidth=3;
  for(let g=0;g<18;g++){
    ctx.beginPath(); ctx.moveTo(0, g*115); ctx.lineTo(W, g*115 - 180); ctx.stroke();
  }
  glowHex(W*0.82, H*0.12, W*0.55, '#F59E0B', 0.25);

  drawTitleHeader(W, H, H*0.075, S.kicker, S.hw, S.ha, '#FBBF24', 'diorama');

  // Isometric Slate Miniature Diorama Tray
  const dX = W*0.50, dY = H*0.52;
  drawIsoBlock(dX, dY, W*0.86, H*0.66, 38, '#1B1F28', '#0D1017', '#131720', '#475569', 2);

  // Back-Right Ribbed Industrial Pipe
  drawCelPipe([[W*0.36, H*0.29], [W*0.65, H*0.39], [W*0.88, H*0.50]], 42, '#332C26', '#6B5B4D', '#A89685');

  // 3D Metallic ORACLE Vault Building seated cleanly on Diorama Tray
  const vx = W*0.30, vy = H*0.33;
  drawIsoBlock(vx, vy, 210, 165, 130, '#78716C', '#44403C', '#57534E', '#A8A29E', 2);
  // Neon ORACLE Roof Sign
  glowHex(vx, vy-68, 130, '#BAE6FD', 0.45);
  rr(vx-78, vy-84, 156, 44, 10, '#0F172A', '#BAE6FD', 3.5);
  ctx.fillStyle='#FFFFFF'; ctx.font='900 24px Segoe UI'; ctx.textAlign='center';
  ctx.fillText('ORACLE VAULT', vx, vy-54, 140);
  // Circular Vault Door spilling cyan light
  glowHex(vx+28, vy+60, 95, '#22D3EE', 0.65);
  rr(vx-18, vy+14, 92, 82, 12, '#334155', '#94A3B8', 3);
  ctx.strokeStyle='#CBD5E1'; ctx.lineWidth=4;
  ctx.beginPath(); ctx.arc(vx+28, vy+52, 22, 0, Math.PI*2); ctx.stroke();

  // MAIN CONVEYOR TRACK (Vault -> Boom Barrier) + RETURN GREEN EXPRESS U-TURN TRACK
  const cx1=W*0.31, cy1=H*0.43, cx2=W*0.58, cy2=H*0.56;
  ctx.strokeStyle='#1E293B'; ctx.lineWidth=54; ctx.lineCap='round';
  ctx.beginPath(); ctx.moveTo(cx1,cy1); ctx.lineTo(cx2,cy2); ctx.stroke();
  // Conveyor slats
  ctx.strokeStyle='#64748B'; ctx.lineWidth=4; ctx.setLineDash([8,14]);
  ctx.beginPath(); ctx.moveTo(cx1,cy1); ctx.lineTo(cx2,cy2); ctx.stroke(); ctx.setLineDash([]);

  // Green Express U-Turn Track (Right side curving around front into bottom-left tunnel)
  glowHex(W*0.52, H*0.66, W*0.38, '#10B981', 0.35);
  ctx.strokeStyle='#064E3B'; ctx.lineWidth=58;
  ctx.beginPath(); ctx.moveTo(W*0.66, H*0.55); ctx.quadraticCurveTo(W*0.86, H*0.66, W*0.52, H*0.72); ctx.lineTo(W*0.24, H*0.58); ctx.stroke();
  ctx.strokeStyle='#34D399'; ctx.lineWidth=6;
  ctx.beginPath(); ctx.moveTo(W*0.66, H*0.55); ctx.quadraticCurveTo(W*0.86, H*0.66, W*0.52, H*0.72); ctx.lineTo(W*0.24, H*0.58); ctx.stroke();
  // Domed Green Express Tunnel Mouth
  drawIsoBlock(W*0.21, H*0.55, 86, 68, 56, '#57534E', '#292524', '#44403C', '#A8A29E', 1.6);

  // Blue Cubes rolling along Main Conveyor stopping at Barrier
  for(let k=0;k<3;k++){
    const u = clamp(0.18 + k*0.26 + Math.sin(P*Math.PI)*0.08, 0.12, 0.85);
    drawGlowingCube(lerp(cx1,cx2,u), lerp(cy1,cy2,u)-18, 44, '#22D3EE');
  }

  // Flashing Rotating Amber Warning Beacons
  const bPulse = 0.5 + 0.5*Math.sin(P*Math.PI*6);
  [[W*0.44, H*0.36], [W*0.18, H*0.43], [W*0.22, H*0.53]].forEach(([bx,by])=>{
    glowHex(bx, by, 55 + 22*bPulse, '#F59E0B', 0.65);
    ctx.fillStyle='#334155'; ctx.beginPath(); ctx.ellipse(bx, by+8, 16, 8, 0,0,Math.PI*2); ctx.fill();
    ctx.fillStyle='#FDE047'; ctx.beginPath(); ctx.arc(bx, by, 10, 0, Math.PI*2); ctx.fill();
  });

  // Neon Red "FILE MISSING!" Gantry + Physical Red-White Boom Barrier
  const dFault = (S.fault && !String(S.fault).includes('%') && !String(S.fault).includes('OK')) ? String(S.fault).slice(0,14) : 'FILE MISSING!';
  const gx = W*0.48, gy = H*0.44;
  glowHex(gx, gy-42, 130, '#EF4444', 0.60);
  ctx.strokeStyle='#94A3B8'; ctx.lineWidth=6;
  ctx.beginPath(); ctx.moveTo(gx-85, gy+22); ctx.lineTo(gx-85, gy-58); ctx.moveTo(gx+85, gy-22); ctx.lineTo(gx+85, gy-98); ctx.stroke();
  ctx.save(); ctx.translate(gx, gy-62); ctx.rotate(-0.26);
  rr(-92,-24,184,44,10,'rgba(127,29,29,0.92)','#FCA5A5',3);
  ctx.fillStyle='#FFFFFF'; ctx.font='900 20px Segoe UI'; ctx.textAlign='center';
  ctx.fillText(dFault, 0, 7, 164);
  ctx.restore();
  // Striped Boom Barrier Arm
  ctx.strokeStyle='#EF4444'; ctx.lineWidth=14;
  ctx.beginPath(); ctx.moveTo(gx-92, gy+25); ctx.lineTo(gx+76, gy-15); ctx.stroke();
  ctx.strokeStyle='#FFFFFF'; ctx.setLineDash([16,16]);
  ctx.beginPath(); ctx.moveTo(gx-92, gy+25); ctx.lineTo(gx+76, gy-15); ctx.stroke(); ctx.setLineDash([]);

  // 3D YELLOW MINIATURE EXCAVATOR CRANE Lifting "CHECKPOINT" Cube onto Green Express Track
  const crX = W*0.79, crY = H*0.48;
  // Caterpillar tracks + Yellow Cab
  rr(crX-52, crY+24, 104, 28, 12, '#1E293B', '#475569', 2);
  drawIsoBlock(crX, crY-12, 92, 72, 46, '#FACC15', '#CA8A04', '#EAB308', '#FEF08A', 1.6);
  rr(crX-26, crY-26, 40, 26, 6, '#334155');
  // Crane Articulated Arm swinging slightly with P
  const swing = Math.sin(P * Math.PI) * 34;
  const clawX = W*0.64 - swing*0.4, clawY = H*0.51;
  ctx.strokeStyle='#EAB308'; ctx.lineWidth=14; ctx.lineCap='round'; ctx.lineJoin='round';
  ctx.beginPath(); ctx.moveTo(crX-24, crY-10); ctx.lineTo(crX-82, crY-95); ctx.lineTo(clawX, clawY-48); ctx.stroke();
  ctx.strokeStyle='#475569'; ctx.lineWidth=4;
  ctx.beginPath(); ctx.moveTo(clawX, clawY-48); ctx.lineTo(clawX-16, clawY-22); ctx.moveTo(clawX, clawY-48); ctx.lineTo(clawX+16, clawY-22); ctx.stroke();
  drawGlowingCube(clawX, clawY-14, 52, '#22D3EE', 'CKPT');

  // Green Neon Finish Arch ("SLA SAVED 05:54")
  const sx = W*0.70, sy = H*0.61;
  glowHex(sx, sy-42, 140, '#10B981', 0.65);
  ctx.strokeStyle='#6EE7B7'; ctx.lineWidth=7;
  ctx.beginPath(); ctx.moveTo(sx-74, sy+34); ctx.lineTo(sx-74, sy-56); ctx.lineTo(sx+74, sy-84); ctx.lineTo(sx+74, sy+6); ctx.stroke();
  ctx.save(); ctx.translate(sx, sy-70); ctx.rotate(-0.18);
  rr(-78,-26,156,48,10,'rgba(6,78,59,0.90)','#6EE7B7',2.5);
  ctx.fillStyle='#FFFFFF'; ctx.font='900 18px Segoe UI'; ctx.textAlign='center';
  ctx.fillText('SLA SAVED 05:54', 0, 6);
  ctx.restore();

  // Tilt-Shift Miniature Soft Vignette Top & Bottom
  const vigT = ctx.createLinearGradient(0,0,0,H*0.18);
  vigT.addColorStop(0,'rgba(12,7,4,0.85)'); vigT.addColorStop(1,'transparent');
  ctx.fillStyle=vigT; ctx.fillRect(0,0,W,H*0.18);
}

// =========================================================================
// 6. V38 — APPLE CHIP HARDWARE X-RAY CUTAWAY + GOLDEN CIRCUIT BLUEPRINT
// =========================================================================
function renderV38XrayCutaway(W, H, P){
  // Deep Blueprint Silicon Background + Faint Technical Grid
  const bg = ctx.createRadialGradient(W*0.5, H*0.48, 30, W*0.5, H*0.48, H*0.62);
  bg.addColorStop(0,'#0A1935'); bg.addColorStop(0.6,'#060F24'); bg.addColorStop(1,'#030814');
  ctx.fillStyle = bg; ctx.fillRect(0,0,W,H);

  ctx.strokeStyle='rgba(56,189,248,0.06)'; ctx.lineWidth=1.2;
  for(let gx=0; gx<W; gx+=60){ ctx.beginPath(); ctx.moveTo(gx,0); ctx.lineTo(gx,H); ctx.stroke(); }
  for(let gy=0; gy<H; gy+=60){ ctx.beginPath(); ctx.moveTo(0,gy); ctx.lineTo(W,gy); ctx.stroke(); }

  // Dense Radiating 45-Degree Gold & Ice-Cyan Motherboard Circuit Traces
  const cx = W*0.50, cy = H*0.50;
  for(let i=0; i<16; i++){
    const isGold = (i % 2 === 0);
    const col = isGold ? '#FBBF24' : '#38BDF8';
    const side = (i < 8) ? -1 : 1;
    const lane = (i % 8) - 3.5;
    const x0 = cx + side*40, y0 = cy + lane*34;
    const x1 = cx + side*(190 + Math.abs(lane)*24), y1 = y0 + lane*36;
    const x2 = side < 0 ? -10 : W+10, y2 = y1 + (lane>=0 ? 110 : -110);
    ctx.strokeStyle = col + '55'; ctx.lineWidth = 2.6;
    ctx.beginPath(); ctx.moveTo(x0,y0); ctx.lineTo(x1,y1); ctx.lineTo(x2,y2); ctx.stroke();

    // Animated Electric Pulse Packet traveling along trace
    const u = (P*1.5 + i*0.13) % 1;
    const px = u < 0.5 ? lerp(x0,x1,u*2) : lerp(x1,x2,(u-0.5)*2);
    const py = u < 0.5 ? lerp(y0,y1,u*2) : lerp(y1,y2,(u-0.5)*2);
    glowHex(px, py, 16, col, 0.85);
    ctx.fillStyle='#FFFFFF'; ctx.beginPath(); ctx.arc(px, py, 3.2, 0, Math.PI*2); ctx.fill();
  }

  drawTitleHeader(W, H, H*0.095, S.kicker, S.hw || 'SNAPSHOT', S.ha || 'ROLLBACK X-RAY', '#FBBF24', 'xray');

  // CENTRAL TRANSLUCENT 3D X-RAY SILICON CUBE + TWO INTERNAL LAYERED PCB WAFERS
  const CW = W*0.56, CD = W*0.56, CH = W*0.30;
  const topY = cy - CH*0.52;

  // Back hidden wireframe edges of glass cube
  ctx.strokeStyle='rgba(125,211,252,0.22)'; ctx.lineWidth=2;
  ctx.beginPath();
  ctx.moveTo(cx, topY - CD*0.28); ctx.lineTo(cx, topY - CD*0.28 + CH);
  ctx.moveTo(cx, topY - CD*0.28 + CH); ctx.lineTo(cx - CW*0.5, topY + CH);
  ctx.moveTo(cx, topY - CD*0.28 + CH); ctx.lineTo(cx + CW*0.5, topY + CH);
  ctx.stroke();

  // LOWER EMERALD & GOLD PCB WAFER ("v418 SNAPSHOT")
  glowHex(cx, topY + CH*0.65, CW*0.82, '#10B981', 0.42);
  drawIsoBlock(cx, topY + CH*0.56, CW*0.84, CD*0.84, 52, 'rgba(16,185,129,0.26)', 'rgba(6,95,70,0.68)', 'rgba(5,150,105,0.75)', '#6EE7B7', 2);
  // Inner miniature PCB grid lines on emerald wafer
  ctx.strokeStyle='rgba(167,243,208,0.42)'; ctx.lineWidth=1.5;
  for(let r=-2;r<=2;r++){ ctx.beginPath(); ctx.moveTo(cx-CW*0.22, topY+CH*0.56+r*14); ctx.lineTo(cx+r*22, topY+CH*0.62+r*10); ctx.stroke(); }
  // Golden glowing bridge across green wafer
  glowHex(cx-24, topY + CH*0.60, 120, '#FBBF24', 0.50);
  ctx.strokeStyle='#FDE047'; ctx.lineWidth=4;
  ctx.beginPath(); ctx.moveTo(cx-CW*0.30, topY+CH*0.56); ctx.lineTo(cx, topY+CH*0.68); ctx.lineTo(cx+CW*0.24, topY+CH*0.54); ctx.stroke();
  ctx.save(); ctx.translate(cx + CW*0.21, topY + CH*0.70); ctx.rotate(-0.46);
  ctx.fillStyle='rgba(4,40,30,0.85)'; ctx.fillRect(-92,-19,184,26);
  ctx.fillStyle='#ECFDF5'; ctx.font='900 21px Segoe UI'; ctx.textAlign='center';
  ctx.fillText(S.right ? S.right.slice(0,14) : 'v418 SNAPSHOT', 0, 0, 174);
  ctx.restore();

  // UPPER CRIMSON PCB WAFER ("BAD RUN_ID") + White-Hot Fault Fracture
  const lift = 10 * Math.sin(P * Math.PI);
  glowHex(cx, topY + CH*0.22 - lift, CW*0.75, '#F43F5E', 0.45);
  drawIsoBlock(cx, topY + CH*0.22 - lift, CW*0.84, CD*0.84, 48, 'rgba(244,63,94,0.24)', 'rgba(136,19,55,0.68)', 'rgba(190,18,60,0.75)', '#FDA4AF', 2);
  // Fractured Sparking Fault Crack across upper wafer
  ctx.strokeStyle='#FFFFFF'; ctx.lineWidth=4.5;
  ctx.beginPath(); ctx.moveTo(cx-CW*0.18, topY+CH*0.18-lift); ctx.lineTo(cx-12, topY+CH*0.26-lift); ctx.lineTo(cx+18, topY+CH*0.19-lift); ctx.lineTo(cx+CW*0.22, topY+CH*0.29-lift); ctx.stroke();
  ctx.save(); ctx.translate(cx + CW*0.21, topY + CH*0.36 - lift); ctx.rotate(-0.46);
  ctx.fillStyle='rgba(65,10,25,0.88)'; ctx.fillRect(-92,-19,184,26);
  ctx.fillStyle='#FFE4E6'; ctx.font='900 21px Segoe UI'; ctx.textAlign='center';
  ctx.fillText(S.left ? S.left.slice(0,14) : 'BAD RUN_ID', 0, 0, 174);
  ctx.restore();

  // Sweeping X-Ray Laser Plane vertically scanning the Silicon Die!
  const scanY = lerp(topY - 20, topY + CH + 40, (P*1.2)%1);
  glowHex(cx, scanY, CW*0.6, '#7DD3FC', 0.35);
  ctx.strokeStyle='rgba(186,230,253,0.85)'; ctx.lineWidth=3;
  ctx.beginPath(); ctx.moveTo(cx-CW*0.52, scanY); ctx.lineTo(cx+CW*0.52, scanY); ctx.stroke();

  // OUTER TRANSLUCENT ICE-BLUE GLASS X-RAY CUBE SHELL
  drawIsoBlock(cx, topY, CW, CD, CH, 'rgba(186,230,253,0.08)', 'rgba(56,189,248,0.05)', 'rgba(14,165,233,0.07)', '#7DD3FC', 3.4);

  // SATELLITE SILICON CHIPLETS + VECTOR CALLOUT PILLS ("BOD HOLD", "ZERO DUPES")
  drawIsoBlock(W*0.19, H*0.66, 56, 46, 16, '#67E8F9', '#0284C7', '#0369A1', '#FFF', 1.4);
  drawIsoBlock(W*0.86, H*0.47, 52, 42, 15, '#67E8F9', '#0284C7', '#0369A1', '#FFF', 1.4);

  rr(W*0.09, H*0.74, W*0.24, 52, 16, 'rgba(20,16,8,0.92)', '#FBBF24', 2);
  ctx.fillStyle='#FEF3C7'; ctx.font='900 22px Segoe UI'; ctx.textAlign='center';
  ctx.fillText('BOD HOLD', W*0.21, H*0.74+34);
  ctx.strokeStyle='#FBBF24'; ctx.lineWidth=2;
  ctx.beginPath(); ctx.moveTo(W*0.20, H*0.74); ctx.lineTo(W*0.19, H*0.685); ctx.stroke();

  rr(W*0.52, H*0.74, W*0.27, 52, 16, 'rgba(6,18,32,0.92)', '#38BDF8', 2);
  ctx.fillStyle='#E0F2FE'; ctx.font='900 22px Segoe UI';
  ctx.fillText('ZERO DUPES', W*0.655, H*0.74+34);
  ctx.strokeStyle='#38BDF8'; ctx.lineWidth=2;
  ctx.beginPath(); ctx.moveTo(W*0.68, H*0.74); ctx.lineTo(W*0.74, H*0.68); ctx.stroke();
}

// Master Deterministic Frame Hook
window.__setStudioProgress = function(wp, lp){
  const cw = cv.clientWidth || __W__, ch = cv.clientHeight || __H__;
  if(cv.width !== cw || cv.height !== ch){ cv.width = cw; cv.height = ch; }
  const W = cv.width, H = cv.height;
  const P = clamp(Number(lp)||0, 0, 1);
  const Wp = clamp(Number(wp)||0, 0, 1);
  ctx.clearRect(0,0,W,H);

  // Uniformly fit 1080x1920 virtual artboard onto any ratio (9:16, 16:9, 1:1) cleanly!
  const vW = 1080, vH = 1920;
  const sc = Math.min(W/vW, H/vH);
  const ox = (W - vW*sc)*0.5, oy = (H - vH*sc)*0.5;
  ctx.fillStyle='#050811'; ctx.fillRect(0,0,W,H);
  ctx.save();
  ctx.translate(ox, oy);
  ctx.scale(sc, sc);

  if(S.style === 'v34_spatial_glass') renderV34SpatialGlass(vW, vH, P);
  else if(S.style === 'v35_hologram_warroom') renderV35HologramWarroom(vW, vH, P);
  else if(S.style === 'v36_vector_motion_pop') renderV36VectorPop(vW, vH, P);
  else if(S.style === 'v37_miniature_diorama') renderV37DioramaFactory(vW, vH, P);
  else if(S.style === 'v38_xray_circuit') renderV38XrayCutaway(vW, vH, P);
  else renderV33Spline(vW, vH, P);

  ctx.restore();

  if(kar && S.nar){
    const words = S.nar.split(/\\s+/);
    const hi = Math.min(words.length-1, Math.floor(Wp * words.length));
    const start = Math.floor(hi / 7) * 7;
    kar.innerHTML = words.slice(start, start+7).map((w, k) =>
      (start+k === hi ? `<span style="color:${S.acc};text-decoration:underline">${w}</span>` : w)
    ).join(' ');
  }
};
window.__setStudioProgress(0.45, 0.45);
})();
</script></body></html>"""


def build_cinema_2026_html(
    scene: Dict[str, Any],
    w: int,
    h: int,
    tone: str = "auto_2026_director",
) -> str:
    """Builds full-bleed HTML/Canvas2D scene for any of Studio V33-V38."""
    vd = dict(scene.get("visual_data") or {})
    style_key = str(vd.get("style_key") or scene.get("visual_type") or "v33_spline_3d_world")
    acc_key = str(vd.get("accent_color") or "cyan").lower()
    acc = _ACCENT_HEX.get(acc_key, "#38BDF8")
    wm = _esc(vd.get("watermark") or DEFAULT_WATERMARK)
    idx = int(vd.get("_scene_idx", 0))
    tot = max(1, int(vd.get("_total_scenes", 6)))
    hide_subs = bool(vd.get("_hide_internal_subs", False))
    sc_ratio = min(w, h) / 1080.0

    segs = "".join(
        f'<div class="seg {"done" if i < idx else ("act" if i == idx else "")}"></div>'
        for i in range(tot)
    )
    kara_block = "" if hide_subs else '<div class="kara-wrap"><div class="kara" id="kara"></div></div>'

    state_json = json.dumps({
        "style": style_key,
        "kind": str(vd.get("stage_kind") or "pipeline_trap"),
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
