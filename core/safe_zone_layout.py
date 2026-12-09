"""
Canonical Platform Safe-Zone Geometry & Auto-Fit Guard (IG Reels / YT Shorts / LinkedIn)
========================================================================================
Prevents text clipping, card-on-card overlap, and platform UI occlusion (top status bar,
right-side Like/Comment/Share buttons, bottom caption/audio bar) across V39/V40/V41.
"""

from __future__ import annotations

from typing import Any, Dict


def get_platform_poster_geometry(
    w: int,
    h: int,
    platform_safe_zone: str = "instagram_reels",
    hide_subs: bool = False,
) -> Dict[str, Any]:
    """
    Returns calibrated CSS paddings (`pad_css`), karaoke slot height, and initial `--sz` scale
    tuned to real 2026 UI overlays for Instagram Reels, YouTube Shorts, and LinkedIn Clean.
    """
    p_zone = str(platform_safe_zone or "instagram_reels").lower().strip()
    is_wide = w > h
    is_sq = (w == h)

    if is_wide:
        return {
            "zone": p_zone,
            "pad_css": "34px 56px 56px 56px",
            "top_px": 34,
            "right_px": 56,
            "bottom_px": 56,
            "left_px": 56,
            "kara_h": 92 if not hide_subs else 0,
            "scale_init": 1.00,
        }
    if is_sq:
        return {
            "zone": p_zone,
            "pad_css": "40px 52px 88px 52px" if not hide_subs else "40px 52px 54px 52px",
            "top_px": 40,
            "right_px": 52,
            "bottom_px": 88 if not hide_subs else 54,
            "left_px": 52,
            "kara_h": 96 if not hide_subs else 0,
            "scale_init": 1.00,
        }

    # 9:16 Vertical (1080x1920 base coordinates; 2x at 4K = 2160x3840)
    # Start at native zoom=1.00 for razor-sharp pixel-aligned text; SAFE_FIT_JS scales down ONLY if content overflows.
    if p_zone == "youtube_shorts":
        # YT Shorts has taller bottom channel/title/subscribe bar & right action column (~124px)
        top_px = 128
        right_px = 124
        bottom_px = 340 if not hide_subs else 326
        left_px = 46
        kara_h = 104 if not hide_subs else 0
        scale_init = 1.00
    elif p_zone == "linkedin_clean":
        # LinkedIn clean player has minimal chrome — spacious balanced frame
        top_px = 82
        right_px = 58
        bottom_px = 130 if not hide_subs else 84
        left_px = 58
        kara_h = 114 if not hide_subs else 0
        scale_init = 1.00
    else:
        # Instagram Reels: top header ~132px, right Like/Comment/Share ~118px, bottom caption/audio ~308px
        top_px = 132
        right_px = 118
        bottom_px = 308 if not hide_subs else 292
        left_px = 46
        kara_h = 106 if not hide_subs else 0
        scale_init = 1.00

    return {
        "zone": p_zone,
        "pad_css": f"{top_px}px {right_px}px {bottom_px}px {left_px}px",
        "top_px": top_px,
        "right_px": right_px,
        "bottom_px": bottom_px,
        "left_px": left_px,
        "kara_h": kara_h,
        "scale_init": scale_init,
    }


SAFE_FIT_JS = """
(function(){
  window.__fitSafeZone = function(minZoom){
    try{
      var poster = document.querySelector('.poster');
      if(!poster) return;
      var root = document.documentElement;
      var mz = typeof minZoom === 'number' ? minZoom : 0.72;
      var targets = document.querySelectorAll('.header, .hdr, .pill-row, .pills, .cards-area, .cells, .chat, .kara, .karaoke-zone');
      var z = parseFloat(root.style.getPropertyValue('--sz') || getComputedStyle(root).getPropertyValue('--sz') || '1') || 1;
      var applyZ = function(val){
        root.style.setProperty('--sz', String(val));
        var zStr = Math.abs(val - 1) < 0.001 ? '' : String(val);
        for(var t=0; t<targets.length; t++){ targets[t].style.zoom = zStr; }
      };
      applyZ(z);
      for(var step = 0; step < 14; step++){
        var mainArea = document.querySelector('.cards-area, .cells, .chat');
        var posterOver = poster.scrollHeight > poster.clientHeight + 2;
        var areaOver = mainArea ? (mainArea.scrollHeight > mainArea.clientHeight + 3) : false;
        var horzOver = poster.scrollWidth > poster.clientWidth + 2;
        var tblOver = false;
        var tbls = document.querySelectorAll('table, .code-w, .code-wrap, .code-body, .bbl, .glass-tile, .card, .card-body, .cell, .tbl-wrap, .hero-stage, .svg-stage, .diff-wrap, .tbl-card');
        for(var ti = 0; ti < tbls.length; ti++){
          if(tbls[ti].scrollWidth > tbls[ti].clientWidth + 4 || tbls[ti].scrollHeight > tbls[ti].clientHeight + 3){
            tblOver = true;
            break;
          }
        }
        if(!posterOver && !areaOver && !horzOver && !tblOver) break;
        if(z <= mz) break;
        z = Math.max(mz, +(z - 0.04).toFixed(3));
        applyZ(z);
      }
      var ch = document.getElementById('chat');
      if(ch && ch.scrollHeight > ch.clientHeight + 6){
        ch.style.justifyContent = 'flex-start';
        ch.scrollTop = ch.scrollHeight - ch.clientHeight;
      }
    }catch(e){}
  };
  document.addEventListener('DOMContentLoaded', function(){
    if(window.__fitSafeZone) window.__fitSafeZone(0.72);
  });
})();
"""
