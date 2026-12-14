"""Strict New NanoPro renderer: one continuous 9:16 topic canvas only."""
from __future__ import annotations

import math
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, List, Optional

from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageOps

from core.config import FORMAT_SPECS, OUTPUT_DIR


def _font(size: int, bold: bool = False):
    names = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf",
    ]
    for name in names:
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default()


def _cicd_canvas(scene: Dict[str, Any], progress: float, scene_idx: int, total_scenes: int, width: int, height: int) -> Image.Image:
    """Content-only CI/CD composition: five explicit visual layers, no presenter."""
    vd = scene.get("visual_data") if isinstance(scene.get("visual_data"), dict) else {}
    p = float(progress); phase = (p + scene_idx * .13) % 1.0
    bg = Image.new("RGB", (width, height), (10, 14, 23)); d = ImageDraw.Draw(bg)
    cyan, violet, mint, amber, white = (53, 225, 238), (155, 105, 255), (60, 220, 165), (245, 183, 76), (236, 244, 255)
    # Layer 1: grid and ambient glows.
    for x in range(0, width, max(48, width//12)): d.line((x, 0, x, height), fill=(18, 31, 49), width=1)
    for y in range(0, height, max(48, height//20)): d.line((0, y, width, y), fill=(18, 31, 49), width=1)
    glow = Image.new("RGBA", (width, height), (0,0,0,0)); gd = ImageDraw.Draw(glow)
    gd.ellipse((int(width*.02), int(height*.16), int(width*.72), int(height*.66)), fill=(*cyan, 42)); gd.ellipse((int(width*.35), int(height*.18), int(width*1.1), int(height*.72)), fill=(*violet, 38))
    glow = glow.filter(ImageFilter.GaussianBlur(int(width*.09))); bg.paste(glow,(0,0),glow); d = ImageDraw.Draw(bg)
    pad = int(width*.085); d.rounded_rectangle((pad, int(height*.045), width-pad, int(height*.95)), radius=30, outline=(48, 73, 105), width=2)
    d.text((pad+24, int(height*.075)), str(vd.get("kicker") or "DATA ENGINEERING · CI/CD"), font=_font(max(16,int(width*.016)), True), fill=cyan)
    d.text((pad+24, int(height*.115)), _fit(str(vd.get("title") or "CI/CD PIPELINE"), 28), font=_font(max(30,int(width*.032)), True), fill=white)
    d.text((pad+24, int(height*.165)), _fit(str(vd.get("subtitle") or "Content-only deployment flow"), 48), font=_font(max(16,int(width*.018))), fill=(155,177,206))
    # Layer 2: nodes and glowing pipes.
    labels = [str(vd.get(k) or "") for k in ("left_label", "mid_label", "right_label")]
    labels = labels if all(labels) else ["GIT COMMIT", "AUTOMATED TESTS", "PRODUCTION WAREHOUSE"]
    xs = [int(width*.22), int(width*.50), int(width*.78)]; ny = int(height*.37)
    def pipe(x1,x2,col,offset):
        d.line((x1+int(width*.07),ny,x2-int(width*.07),ny), fill=(*col,100), width=max(13,int(width*.018)))
        d.line((x1+int(width*.07),ny,x2-int(width*.07),ny), fill=(*col,220), width=max(4,int(width*.005)))
        for j in range(3):
            t=(phase*1.25+offset+j*.28)%1; xx=int(x1+int(width*.07)+(x2-x1-int(width*.14))*t); d.ellipse((xx-9,ny-9,xx+9,ny+9), fill=col)
    pipe(xs[0],xs[1],cyan,0); pipe(xs[1],xs[2],violet,.18)
    for i,(x,label,col) in enumerate(zip(xs,labels,(cyan,mint,violet))):
        dy=int(8*math.sin(2*math.pi*(phase+i*.22))); box=(x-int(width*.105),ny-int(height*.065)+dy,x+int(width*.105),ny+int(height*.065)+dy)
        if i in (0,2):
            d.ellipse((box[0],box[1],box[2],box[3]), fill=(16,27,44), outline=col, width=4)
        else: d.rounded_rectangle(box, radius=18, fill=(16,27,44), outline=col, width=4)
        d.text((x,ny+dy), _fit(label,19), anchor="mm", font=_font(max(15,int(width*.015)),True), fill=white)
    # Layer 3: scanner, trails, sparks and independent packets.
    scan_x = int(width*(.17 + .66*((phase*1.15)%1))); d.line((scan_x,int(height*.23),scan_x,int(height*.57)), fill=(*cyan,145), width=3)
    for i in range(6):
        t=(phase*.9+i*.17)%1; x=int(width*(.14+.72*t)); y=int(height*(.57+.04*math.sin(phase*8+i))); d.ellipse((x-8,y-8,x+8,y+8), fill=cyan if i%2==0 else violet)
    for i in range(4):
        x=int(width*(.24+i*.18)); y=int(height*(.62+.025*math.sin(phase*10+i))); d.line((x-24,y+16,x+18,y-16), fill=(*violet,150), width=3)
    # Layer 4: glass code/callout card, safely above captions.
    cx1,cx2=int(width*.12),int(width*.88); cy1,cy2=int(height*.60),int(height*.78)
    d.rounded_rectangle((cx1+8,cy1+10,cx2+8,cy2+10), radius=20, fill=(3,7,15)); d.rounded_rectangle((cx1,cy1,cx2,cy2), radius=20, fill=(15,24,39), outline=(67,108,145), width=2)
    d.text((cx1+22,cy1+20), "CI/CD YAML · pipeline.yml", font=_font(max(15,int(width*.016)),True), fill=(187,204,229))
    d.text((cx1+22,cy1+58), str(vd.get("code_line") or "git push  ->  test  ->  deploy"), font=_font(max(18,int(width*.019)),True), fill=white)
    status = str(vd.get("mid_label") or "PASSED"); d.rounded_rectangle((cx1+22,cy1+98,cx1+int(width*.34),cy1+138), radius=12, fill=(18,111,82), outline=mint, width=2); d.text((cx1+int(width*.18),cy1+118), _fit(status,18), anchor="mm", font=_font(max(15,int(width*.015)),True), fill=white)
    d.rounded_rectangle((cx2-int(width*.34),cy1+98,cx2-22,cy1+138), radius=12, fill=(105,72,24), outline=amber, width=2); d.text((cx2-int(width*.23),cy1+118), _fit(str(vd.get("right_label") or "SCHEMA CHECK"),18), anchor="mm", font=_font(max(14,int(width*.014)),True), fill=white)
    # Layer 5: caption-safe bar and progress scrubber.
    cap = _fit(str(vd.get("layer_5_caption_focus") or vd.get("title") or "CI/CD"), 34)
    d.rounded_rectangle((pad+12,int(height*.81),width-pad-12,int(height*.87)), radius=14, fill=(3,8,16), outline=(49,91,124), width=2); d.text((width//2,int(height*.84)), cap, anchor="mm", font=_font(max(17,int(width*.018)),True), fill=white)
    sx1,sx2=int(width*.15),int(width*.85); sy=int(height*.90); d.line((sx1,sy,sx2,sy), fill=(60,78,105), width=6); d.line((sx1,sy,int(sx1+(sx2-sx1)*((scene_idx-1+p)/total_scenes)),sy), fill=cyan, width=6); d.ellipse((int(sx1+(sx2-sx1)*((scene_idx-1+p)/total_scenes))-9,sy-9,int(sx1+(sx2-sx1)*((scene_idx-1+p)/total_scenes))+9,sy+9), fill=white)
    d.text((pad+20,int(height*.925)), f"SCENE {scene_idx}/{total_scenes} · NO PRESENTER", font=_font(max(13,int(width*.013)),True), fill=(121,150,181))
    return bg


def _fit(text: str, limit: int = 24) -> str:
    value = " ".join(str(text or "").split())
    return value if len(value) <= limit else value[: max(1, limit - 1)] + "…"


def _hex_rgb(value: Any, fallback: tuple[int, int, int] = (56, 189, 248)) -> tuple[int, int, int]:
    text = str(value or "").strip().lstrip("#")
    if len(text) == 3:
        text = "".join(ch * 2 for ch in text)
    if len(text) != 6:
        return fallback
    try:
        return (int(text[0:2], 16), int(text[2:4], 16), int(text[4:6], 16))
    except ValueError:
        return fallback


def _shade(color: tuple[int, int, int], factor: float) -> tuple[int, int, int]:
    return tuple(max(0, min(255, int(channel * factor))) for channel in color)


def _topic_canvas(scene: Dict[str, Any], progress: float, scene_idx: int, total_scenes: int, width: int, height: int) -> Image.Image:
    """Browser-free, topic-driven 9:16 canvas.

    Every value that shapes this composition — palette, kicker, archetype and the
    node labels — comes from the topic itself. Two different topics therefore can
    never render the same reel, even when no WebGL/Chromium is available.
    """
    vd = scene.get("visual_data") if isinstance(scene.get("visual_data"), dict) else {}
    raw_palette = vd.get("palette") if isinstance(vd.get("palette"), list) else []
    palette = list(raw_palette) + ["#070A12", "#111827", "#38BDF8", "#A855F7", "#22D3EE"]
    bg0 = _hex_rgb(palette[0], (7, 10, 18))
    bg1 = _hex_rgb(palette[1], (17, 24, 39))
    a1 = _hex_rgb(palette[2], (56, 189, 248))
    a2 = _hex_rgb(palette[3], (168, 85, 247))
    a3 = _hex_rgb(palette[4], (34, 211, 238))
    accents = (a1, a2, a3, a1)
    kicker = str(vd.get("kicker") or "TOPIC · LIVE FLOW")
    domain_label = str(vd.get("domain_label") or "")
    title = str(vd.get("title") or vd.get("topic") or "Topic")
    subtitle = str(vd.get("subtitle") or "")
    archetype = str(vd.get("archetype") or "pipeline")
    node_labels = [str((b.get("label") if isinstance(b, dict) else b) or "").strip() for b in (vd.get("blocks") or [])]
    node_labels = [x for x in node_labels if x][:4] or ["Input", "Process", "Verify", "Output"]
    p = float(progress)
    phase = (p + scene_idx * 0.11) % 1.0
    white = (240, 247, 255)
    muted = (150, 172, 200)

    img = Image.new("RGB", (width, height), bg0)
    d = ImageDraw.Draw(img)
    for y in range(height):
        t = y / max(1, height - 1)
        d.line((0, y, width, y), fill=tuple(int(bg0[i] + (bg1[i] - bg0[i]) * t) for i in range(3)))
    glow = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gd.ellipse((-int(width * .28), -int(height * .08), int(width * .82), int(height * .44)), fill=(*a1, 66))
    gd.ellipse((int(width * .34), int(height * .52), int(width * 1.32), int(height * 1.06)), fill=(*a2, 56))
    glow = glow.filter(ImageFilter.GaussianBlur(int(width * .11)))
    img.paste(glow, (0, 0), glow)
    d = ImageDraw.Draw(img)
    for gx in range(0, width, max(40, width // 12)):
        d.line((gx, 0, gx, height), fill=_shade(a1, 0.10), width=1)
    for gy in range(0, height, max(40, height // 22)):
        d.line((0, gy, width, gy), fill=_shade(a1, 0.07), width=1)

    pad = int(width * 0.07)
    d.rounded_rectangle((pad, int(height * .035), width - pad, int(height * .965)), radius=34, outline=_shade(a1, 0.55), width=3)
    inner = pad + int(width * .02)
    bx0, bx1 = inner, width - inner
    by0, by1 = int(height * .29), int(height * .70)
    cx = (bx0 + bx1) // 2
    inset = int(width * 0.10)
    ix0, ix1 = bx0 + inset, bx1 - inset

    def node_box(x: int, y: int, w: int, h: int, color: tuple[int, int, int], label: str, focused: bool = False) -> None:
        box = (x - w // 2, y - h // 2, x + w // 2, y + h // 2)
        fill = _shade(color, 0.42) if focused else _shade(bg1, 1.15)
        d.rounded_rectangle(box, radius=16, fill=fill, outline=color, width=4 if focused else 2)
        d.text((x, y), _fit(label, 16), anchor="mm", font=_font(max(15, int(width * .015)), True), fill=white)

    def travel(x1: int, y1: int, x2: int, y2: int, color: tuple[int, int, int], offset: float = 0.0) -> None:
        d.line((x1, y1, x2, y2), fill=_shade(color, 0.5), width=max(6, int(width * .009)))
        d.line((x1, y1, x2, y2), fill=color, width=max(2, int(width * .003)))
        for j in range(3):
            t = (phase * 1.2 + offset + j * 0.3) % 1.0
            x = int(x1 + (x2 - x1) * t)
            y = int(y1 + (y2 - y1) * t)
            r = max(6, int(width * .008))
            d.ellipse((x - r, y - r, x + r, y + r), fill=(255, 255, 255))

    count = min(4, len(node_labels))
    if archetype == "timeline":
        xs = [int(ix0 + (ix1 - ix0) * (i / max(1, count - 1))) for i in range(count)] if count > 1 else [cx]
        ay = (by0 + by1) // 2
        d.line((bx0, ay, bx1, ay), fill=_shade(a1, .6), width=max(4, int(width * .005)))
        for i, x in enumerate(xs):
            up = i % 2 == 0
            ly = ay - int(height * .075) if up else ay + int(height * .075)
            stem_end = ly + int(height * .022) if up else ly - int(height * .022)
            d.line((x, ay, x, stem_end), fill=_shade(a2, .7), width=3)
            node_box(x, ly, int(width * .18), int(height * .058), accents[i % 4], node_labels[i], i == (scene_idx - 1) % count)
            d.ellipse((x - 7, ay - 7, x + 7, ay + 7), fill=white)
        phx = int(bx0 + (bx1 - bx0) * phase)
        d.line((phx, ay - int(height * .10), phx, ay + int(height * .10)), fill=a3, width=3)
        d.ellipse((phx - 9, ay - 9, phx + 9, ay + 9), fill=a3)
    elif archetype == "radar":
        rcx, rcy = cx, (by0 + by1) // 2
        maxr = int(min(bx1 - bx0, by1 - by0) * 0.44)
        for k in (1, 2, 3):
            r = int(maxr * k / 3)
            d.ellipse((rcx - r, rcy - r, rcx + r, rcy + r), outline=_shade(a1, .5), width=2)
        angle = 2 * math.pi * phase
        d.line((rcx, rcy, rcx + int(maxr * math.cos(angle)), rcy + int(maxr * math.sin(angle))), fill=a1, width=3)
        for i in range(count):
            ba = -math.pi / 2 + 2 * math.pi * i / max(1, count)
            r = int(maxr * (0.55 + 0.3 * i / max(1, count)))
            x = rcx + int(r * math.cos(ba))
            y = rcy + int(r * math.sin(ba))
            pulse = max(7, int(width * .008 * (0.7 + 0.5 * (0.5 + 0.5 * math.sin(2 * math.pi * (phase + i * .2))))))
            d.ellipse((x - pulse, y - pulse, x + pulse, y + pulse), fill=accents[i % 4])
            d.text((rcx, rcy + maxr + 26 + i * int(height * .026)), _fit(node_labels[i], 22), anchor="mm", font=_font(max(13, int(width * .013)), True), fill=white)
    elif archetype == "hub":
        hcx, hcy = cx, (by0 + by1) // 2
        rad = int(min(bx1 - bx0, by1 - by0) * 0.30)
        for i in range(count):
            ang = -math.pi / 2 + 2 * math.pi * i / max(1, count) + phase * 0.4
            x = hcx + int(rad * math.cos(ang))
            y = hcy + int(rad * math.sin(ang))
            travel(hcx, hcy, x, y, accents[i % 4], i * 0.13)
        for i in range(count):
            ang = -math.pi / 2 + 2 * math.pi * i / max(1, count) + phase * 0.4
            x = hcx + int(rad * math.cos(ang))
            y = hcy + int(rad * math.sin(ang))
            node_box(x, y, int(width * .19), int(height * .058), accents[i % 4], node_labels[i])
        hw, hh = int(width * .28), int(height * .092)
        d.rounded_rectangle((hcx - hw // 2, hcy - hh // 2, hcx + hw // 2, hcy + hh // 2), radius=18, fill=_shade(a1, .34), outline=a1, width=4)
        d.text((hcx, hcy), _fit(domain_label or title, 15), anchor="mm", font=_font(max(15, int(width * .015)), True), fill=white)
    elif archetype == "layers":
        lw = int((bx1 - bx0) * 0.86)
        lh = int(height * .072)
        gap = int(height * .026)
        total = count * lh + (count - 1) * gap
        y0 = (by0 + by1) // 2 - total // 2 + lh // 2
        for i in range(count):
            y = y0 + i * (lh + gap)
            focused = i == (scene_idx - 1) % count
            color = accents[i % 4]
            d.rounded_rectangle((cx - lw // 2, y - lh // 2, cx + lw // 2, y + lh // 2), radius=14, fill=_shade(color, .34) if focused else _shade(bg1, 1.2), outline=color, width=4 if focused else 2)
            d.text((cx, y), _fit(node_labels[i], 24), anchor="mm", font=_font(max(15, int(width * .015)), True), fill=white)
    elif archetype == "compare":
        split = max(1, (count + 1) // 2)
        left_labels = node_labels[:split]
        right_labels = node_labels[split:] or [node_labels[-1]]
        lw = int((bx1 - bx0) * 0.42)
        lx, rx = bx0 + lw // 2, bx1 - lw // 2
        for x, group, color in ((lx, left_labels, a1), (rx, right_labels, a2)):
            d.rounded_rectangle((x - lw // 2, by0, x + lw // 2, by1), radius=18, fill=_shade(bg1, 1.15), outline=_shade(color, .7), width=3)
            for i, label in enumerate(group):
                yy = by0 + int((by1 - by0) * (i + 1) / (len(group) + 1))
                d.rounded_rectangle((x - lw // 2 + 16, yy - int(height * .03), x + lw // 2 - 16, yy + int(height * .03)), radius=10, fill=_shade(color, .32), outline=color, width=2)
                d.text((x, yy), _fit(label, 18), anchor="mm", font=_font(max(14, int(width * .014)), True), fill=white)
        d.text((cx, (by0 + by1) // 2), "VS", anchor="mm", font=_font(max(18, int(width * .02)), True), fill=a3)
    else:  # pipeline (default)
        xs = [int(ix0 + (ix1 - ix0) * (i / max(1, count - 1))) for i in range(count)] if count > 1 else [cx]
        ny = (by0 + by1) // 2
        for i in range(count - 1):
            travel(xs[i] + int(width * .055), ny, xs[i + 1] - int(width * .055), ny, accents[i % 4], i * 0.16)
        for i, x in enumerate(xs):
            node_box(x, ny, int(width * .18), int(height * .075), accents[i % 4], node_labels[i], i == (scene_idx - 1) % count)

    # header
    d.text((inner, int(height * .058)), _fit(kicker, 42), font=_font(max(15, int(width * .0155)), True), fill=a1)
    if domain_label:
        chip = _fit(domain_label.upper(), 24)
        chip_font = _font(max(12, int(width * .0125)), True)
        chip_w = d.textlength(chip, font=chip_font)
        chip_x1 = width - inner
        chip_x0 = int(chip_x1 - chip_w - 26)
        d.rounded_rectangle((chip_x0, int(height * .052), chip_x1, int(height * .086)), radius=14, fill=_shade(a2, .3), outline=a2, width=2)
        d.text(((chip_x0 + chip_x1) // 2, int(height * .069)), chip, anchor="mm", font=chip_font, fill=white)
    d.text((inner, int(height * .102)), _fit(title, 26), font=_font(max(27, int(width * .03)), True), fill=white)
    if subtitle:
        d.text((inner, int(height * .142)), _fit(subtitle, 46), font=_font(max(15, int(width * .016))), fill=muted)
    topic_text = str(vd.get("topic") or "")
    if topic_text and topic_text.lower() != title.lower():
        d.text((inner, int(height * .174)), _fit(f"TOPIC · {topic_text}", 58), font=_font(max(12, int(width * .0125)), True), fill=_shade(a1, .9))

    # caption-safe bar + progress scrubber
    d.rounded_rectangle((inner + 10, int(height * .80), width - inner - 10, int(height * .855)), radius=14, fill=_shade(bg0, 1.05), outline=_shade(a1, .6), width=2)
    d.text((cx, int(height * .8275)), _fit(title, 34), anchor="mm", font=_font(max(16, int(width * .017)), True), fill=white)
    sy = int(height * .90)
    d.line((bx0, sy, bx1, sy), fill=_shade(a1, .35), width=6)
    fill_x = int(bx0 + (bx1 - bx0) * ((scene_idx - 1 + p) / max(1, total_scenes)))
    d.line((bx0, sy, fill_x, sy), fill=a1, width=6)
    d.ellipse((fill_x - 9, sy - 9, fill_x + 9, sy + 9), fill=(255, 255, 255))
    tag = archetype.upper() + (" · " + domain_label.upper() if domain_label else "")
    d.text((inner, int(height * .925)), f"SCENE {scene_idx}/{total_scenes} · {tag}", font=_font(max(12, int(width * .0125)), True), fill=(121, 150, 181))
    return img


def _render_topic_frames(
    scene: Dict[str, Any],
    scene_idx: int,
    total_scenes: int,
    fps: int,
    res_scale: float,
    frame_ext: str,
) -> List[Path]:
    """Render one topic-driven 9:16 scene to a fresh frame directory."""
    spec = FORMAT_SPECS.get("9:16", FORMAT_SPECS["9:16"])
    scale = max(1.0, float(res_scale or 1.0))
    width = int(round(spec["width"] * scale))
    height = int(round(spec["height"] * scale))
    duration = max(0.05, float(scene.get("audio_duration_sec") or scene.get("duration") or 1.0))
    count = max(2, round(duration * max(1, int(fps))))
    out_dir = OUTPUT_DIR / f"scene_{scene_idx:02d}_frames"
    out_dir.mkdir(parents=True, exist_ok=True)
    for old in out_dir.glob("frame_*.*"):
        old.unlink(missing_ok=True)
    ext = "png" if str(frame_ext).lower() == "png" else "jpg"
    frames: List[Path] = []
    for frame_no in range(count):
        img = _topic_canvas(scene, frame_no / max(1, count - 1), scene_idx, total_scenes, width, height)
        target = out_dir / f"frame_{frame_no:05d}.{ext}"
        if ext == "jpg":
            img.save(target, quality=92)
        else:
            img.save(target)
        frames.append(target)
    return frames


@lru_cache(maxsize=16)
def _reference_image(path: str) -> Image.Image | None:
    """Load a reference once per render and keep its pixels unchanged."""
    try:
        with Image.open(path) as source:
            return source.convert("RGB").copy()
    except (OSError, ValueError):
        return None


def _reference_canvas(reference: Image.Image, width: int, height: int, progress: float, focus: Dict[str, Any]) -> Image.Image:
    """Preserve the complete reference image over a softly blurred vertical fill."""
    source = reference.copy()
    source.thumbnail((width - 32, int(height * 0.66)), Image.Resampling.LANCZOS)
    backdrop = ImageOps.fit(reference, (width, height), method=Image.Resampling.BICUBIC, centering=(float(focus.get("x", .5)), float(focus.get("y", .5))))
    backdrop = backdrop.filter(ImageFilter.GaussianBlur(radius=max(8, int(width * .018))))
    canvas = backdrop.copy()
    shade = Image.new("RGBA", (width, height), (4, 12, 25, 108))
    canvas = Image.alpha_composite(canvas.convert("RGBA"), shade).convert("RGB")
    x = (width - source.width) // 2
    y = int(height * (0.16 + 0.05 * (0.5 - 0.5 * math.cos(math.pi * progress))))
    canvas.paste(source, (x, y))
    return canvas


def _banking_vector_canvas(scene: Dict[str, Any], progress: float, scene_idx: int, total_scenes: int, width: int, height: int) -> Image.Image:
    """Draw the banking ETL scene from independent animated primitives.

    The supplied reference is used only as a style constraint; no reference pixels
    are pasted into this canvas. Pipes, databases, cards, nodes, checks, bars and
    stage lights are separate shapes with their own animation phase.
    """
    data = scene.get("visual_data") if isinstance(scene.get("visual_data"), dict) else {}
    profile = str(data.get("motion_profile") or "etl_extract")
    labels = [str((b.get("label") if isinstance(b, dict) else b) or "") for b in (data.get("blocks") or [])]
    labels = [x for x in labels if x][:4] or ["Source", "Stage", "Transform", "Target"]
    p = float(progress)
    phase = (p + scene_idx * 0.083) % 1.0
    cyan = (40, 190, 220)
    violet = (132, 92, 226)
    mint = (42, 184, 144)
    amber = (234, 157, 48)
    ink = (28, 53, 79)
    bg = Image.new("RGB", (width, height), (239, 246, 250))
    d = ImageDraw.Draw(bg)
    for y in range(height):
        t = y / max(1, height - 1)
        d.line((0, y, width, y), fill=(239 - int(16 * t), 247 - int(12 * t), 251 - int(7 * t)))

    def shadow_box(box, radius=24):
        shadow = Image.new("RGBA", (width, height), (0, 0, 0, 0))
        sd = ImageDraw.Draw(shadow)
        x1, y1, x2, y2 = box
        sd.rounded_rectangle((x1 + 10, y1 + 14, x2 + 10, y2 + 14), radius=radius, fill=(63, 94, 120, 35))
        shadow = shadow.filter(ImageFilter.GaussianBlur(14))
        bg.paste(shadow, (0, 0), shadow)

    def glow(x, y, r, color):
        gl = Image.new("RGBA", (width, height), (0, 0, 0, 0))
        gd = ImageDraw.Draw(gl)
        gd.ellipse((x - r * 4, y - r * 4, x + r * 4, y + r * 4), fill=(*color, 75))
        gl = gl.filter(ImageFilter.GaussianBlur(max(6, r * 2)))
        bg.paste(gl, (0, 0), gl)
        ImageDraw.Draw(bg).ellipse((x-r, y-r, x+r, y+r), fill=color)

    def database(cx, cy, w, h, color, label, lift):
        cx += int(8 * math.sin(2 * math.pi * (phase + lift)))
        cy += int(7 * math.sin(2 * math.pi * (phase * .7 + lift)))
        x1, x2 = cx - w // 2, cx + w // 2
        y1, y2 = cy - h // 2, cy + h // 2
        shadow_box((x1, y1, x2, y2), 18)
        d.rounded_rectangle((x1, y1 + 18, x2, y2 - 18), radius=14, fill=(255, 255, 255), outline=(*color, 205), width=4)
        d.ellipse((x1, y1, x2, y1 + 36), fill=(255, 255, 255), outline=(*color, 220), width=4)
        d.arc((x1, y2 - 36, x2, y2), 0, 180, fill=(*color, 200), width=3)
        d.text((cx, cy + 3), _fit(label, 15), anchor="mm", font=_font(max(14, int(width*.015)), bold=True), fill=ink)

    def card(cx, cy, w, h, color, label, lift):
        dy = int(10 * math.sin(2 * math.pi * (phase + lift)))
        cx += int(7 * math.cos(2 * math.pi * (phase * .8 + lift)))
        box = (cx-w//2, cy-h//2+dy, cx+w//2, cy+h//2+dy)
        shadow_box(box, 18)
        d.rounded_rectangle(box, radius=18, fill=(255,255,255), outline=(*color, 220), width=4)
        d.rounded_rectangle((box[0]+12, box[1]+12, box[2]-12, box[1]+30), radius=7, fill=(*color, 55))
        d.text((cx, cy+dy), _fit(label, 16), anchor="mm", font=_font(max(14, int(width*.014)), bold=True), fill=ink)
        d.line((box[0]+18, box[3]-22, box[2]-18, box[3]-22), fill=(*color, 150), width=3)

    def pipe(points, color, dash_phase):
        d.line(points, fill=(*color, 105), width=max(8, int(width*.012)), joint="curve")
        d.line(points, fill=(*color, 210), width=max(3, int(width*.004)), joint="curve")
        # independent packets travel along each segment
        for j in range(3):
            t = (phase * (1.15 + .08*j) + dash_phase + j*.29) % 1.0
            seg = min(len(points)-2, int(t*(len(points)-1)))
            local = t*(len(points)-1)-seg
            x = int(points[seg][0] + (points[seg+1][0]-points[seg][0])*local)
            y = int(points[seg][1] + (points[seg+1][1]-points[seg][1])*local)
            glow(x, y, max(7, int(width*.009)), color)

    d.rounded_rectangle((int(width*.07), int(height*.055), int(width*.93), int(height*.945)), radius=30, outline=(116, 166, 190), width=3)
    d.text((int(width*.11), int(height*.085)), "REFERENCE-STYLE BANKING ETL · LIVE COMPONENTS", font=_font(max(16,int(width*.017)), bold=True), fill=(39, 143, 164))
    d.text((int(width*.11), int(height*.125)), _fit(str(data.get("title") or "Banking data flow"), 34), font=_font(max(25,int(width*.031)), bold=True), fill=ink)
    d.text((int(width*.11), int(height*.17)), _fit(str(data.get("subtitle") or "Independent components · animated records · controlled flow"), 52), font=_font(max(16,int(width*.019)),), fill=(83, 119, 148))

    y = int(height*.38)
    xs = [int(width*v) for v in (.19, .40, .61, .81)]
    colors = [cyan, violet, mint, amber]
    for i in range(3):
        pipe([(xs[i]+int(width*.06), y), (xs[i]+int(width*.09), y), (xs[i+1]-int(width*.09), y), (xs[i+1]-int(width*.06), y)], colors[i], i*.17)
    for i, x in enumerate(xs):
        if i % 2 == 0:
            database(x, y, int(width*.14), int(height*.12), colors[i], labels[i], i*.21)
        else:
            card(x, y, int(width*.16), int(height*.11), colors[i], labels[i], i*.17)
        glow(x, y, max(6, int(width*.008)), colors[i])

    # Actual records/cards move on a separate lower route, not with the camera.
    route_y = int(height*.57)
    d.line((int(width*.15), route_y, int(width*.85), route_y), fill=(96, 151, 176, 115), width=max(5,int(width*.006)))
    for i in range(5):
        t = (phase*1.2 + i*.2) % 1.0
        rx = int(width*(.16 + .68*t))
        ry = route_y + int(16*math.sin(2*math.pi*(phase+i*.13)))
        packet_color = cyan if i % 2 == 0 else violet
        d.rounded_rectangle((rx-32, ry-20, rx+32, ry+20), radius=8, fill=(255,255,255), outline=(*packet_color, 220), width=3)
        d.line((rx-18,ry-5,rx+18,ry-5), fill=(*mint,210), width=3)
        d.line((rx-12,ry+6,rx+12,ry+6), fill=(*amber,190), width=3)

    # Per-scene mechanics are actual shapes with independent timing.
    if profile in {"etl_validate","bank_reconcile","batch_rows","batch_amounts","key_check","key_notnull","key_unique"}:
        cx, cy = int(width*.72), int(height*.68)
        r = int(width*(.035 + .012*(.5+.5*math.sin(2*math.pi*phase))))
        d.ellipse((cx-r,cy-r,cx+r,cy+r), outline=(*mint,230), width=6)
        d.line((cx-r//2,cy,cx-4,cy+r//2), fill=(*mint,245), width=6)
        d.line((cx-4,cy+r//2,cx+r//2,cy-r//2), fill=(*mint,245), width=6)
    elif profile in {"batch_retry","etl_watermark","etl_cdc"}:
        cx, cy = int(width*.27), int(height*.69)
        rr = int(width*.043)
        d.arc((cx-rr,cy-rr,cx+rr,cy+rr), 25, 335, fill=(*amber,235), width=7)
        d.polygon([(cx+rr-8,cy-rr+12),(cx+rr+14,cy-rr+5),(cx+rr+4,cy-rr+27)], fill=(*amber,235))
    else:
        for i in range(5):
            bar_h = int(height*(.035 + .04*(.5+.5*math.sin(2*math.pi*(phase+i*.18)))))
            bx = int(width*(.32+i*.07)); by = int(height*.70)
            d.rounded_rectangle((bx,by-bar_h,bx+24,by), radius=6, fill=(*amber,205), outline=(*ink,100), width=2)

    # Stage lights and scene progress animate independently from every other part.
    for i, color in enumerate((cyan, mint, violet)):
        lx = int(width*(.35+i*.15)); ly = int(height*.80)
        active = (phase*1.4 + i*.28) % 1.0 < .45
        d.rounded_rectangle((lx-32,ly-18,lx+32,ly+18), radius=10, fill=(*color,180 if active else 50), outline=(*color,220), width=3)
        if active: glow(lx,ly,7,color)
    d.text((int(width*.11), int(height*.895)), f"Scene {scene_idx}/{total_scenes} · vector components animate independently · {profile}", font=_font(max(14,int(width*.015))), fill=(65, 114, 141))
    return bg


def _banking_3d_canvas(scene: Dict[str, Any], progress: float, scene_idx: int, total_scenes: int, width: int, height: int) -> Image.Image:
    """Procedural 3D-style ETL stage: independent objects, depth layers and pipes."""
    data = scene.get("visual_data") if isinstance(scene.get("visual_data"), dict) else {}
    profile = str(data.get("motion_profile") or "etl_extract")
    labels = [str((b.get("label") if isinstance(b, dict) else b) or "") for b in (data.get("blocks") or [])]
    labels = [x for x in labels if x][:4] or ["Source", "Stage", "Transform", "Target"]
    p = float(progress)
    phase = (p + scene_idx * .091) % 1.0
    cyan, violet, mint, amber = (35, 195, 231), (128, 82, 226), (55, 194, 157), (239, 158, 48)
    navy, ink, white = (19, 39, 70), (37, 61, 91), (249, 253, 255)
    bg = Image.new("RGB", (width, height), (239, 247, 252))
    d = ImageDraw.Draw(bg)
    for yy in range(height):
        t = yy / max(1, height-1)
        d.line((0, yy, width, yy), fill=(244-int(22*t), 249-int(18*t), 253-int(9*t)))

    def glow(x, y, r, color):
        layer = Image.new("RGBA", (width, height), (0,0,0,0)); ld = ImageDraw.Draw(layer)
        ld.ellipse((x-r*5, y-r*5, x+r*5, y+r*5), fill=(*color, 72))
        layer = layer.filter(ImageFilter.GaussianBlur(max(8, r*2)))
        bg.paste(layer, (0,0), layer); ImageDraw.Draw(bg).ellipse((x-r,y-r,x+r,y+r), fill=color)

    def platform(x, y, w, h, accent, lift=0):
        dy = int(7 * math.sin(2*math.pi*(phase+lift)))
        x1, x2 = int(x-w/2), int(x+w/2); y1, y2 = int(y-h/2+dy), int(y+h/2+dy)
        # cast shadow and three dimensional base
        d.rounded_rectangle((x1+12,y1+18,x2+15,y2+24), radius=18, fill=(63,93,126))
        d.polygon([(x1,y2),(x2,y2),(x2+10,y2+18),(x1+10,y2+18)], fill=tuple(max(0,c-35) for c in accent))
        d.polygon([(x2,y1+18),(x2+10,y1+35),(x2+10,y2+18),(x2,y2)], fill=tuple(max(0,c-55) for c in accent))
        d.rounded_rectangle((x1,y1,x2,y2), radius=18, fill=white, outline=accent, width=4)
        d.line((x1+12,y1+12,x2-12,y1+12), fill=(*accent,130), width=3)
        return y1, y2

    def pipe(points, color, speed=1.0):
        # translucent tube, dark rim and specular highlight
        d.line(points, fill=(*color,65), width=max(22,int(width*.022)), joint="curve")
        d.line(points, fill=(*color,180), width=max(12,int(width*.012)), joint="curve")
        d.line([(x,y-3) for x,y in points], fill=(225,255,255), width=max(2,int(width*.003)), joint="curve")
        for j in range(3):
            t=(phase*speed + j*.31) % 1.0; seg=min(len(points)-2,int(t*(len(points)-1))); local=t*(len(points)-1)-seg
            x=int(points[seg][0]+(points[seg+1][0]-points[seg][0])*local); y=int(points[seg][1]+(points[seg+1][1]-points[seg][1])*local)
            glow(x,y,max(8,int(width*.009)),color)

    def db(x, y, s, color, label, lift):
        y += int(8*math.sin(2*math.pi*(phase+lift))); w=int(width*.12*s); h=int(height*.095*s)
        platform(x,y+int(h*.22),w*1.15,h*.30,color,lift)
        x1,x2=int(x-w/2),int(x+w/2); y1,y2=int(y-h/2),int(y+h/2)
        d.rounded_rectangle((x1,y1+16,x2,y2-16),radius=12,fill=(217,238,250),outline=color,width=4)
        d.ellipse((x1,y1,x2,y1+32),fill=(235,250,255),outline=color,width=4)
        d.ellipse((x1+8,y1+25,x2-8,y1+48),fill=(*color,70),outline=(*color,160),width=2)
        d.text((x,y+4),_fit(label,13),anchor="mm",font=_font(max(13,int(width*.013)),bold=True),fill=ink)

    def module(x,y,s,color,label,lift):
        y += int(9*math.sin(2*math.pi*(phase*.8+lift))); w=int(width*.11*s); h=int(height*.09*s)
        platform(x,y+int(h*.25),w*1.2,h*.30,color,lift)
        x1,x2=int(x-w/2),int(x+w/2); y1,y2=int(y-h/2),int(y+h/2)
        d.rounded_rectangle((x1,y1,x2,y2),radius=14,fill=white,outline=color,width=4)
        d.rounded_rectangle((x1+12,y1+12,x2-12,y1+38),radius=7,fill=(*color,200))
        for k in range(3): d.line((x1+18,y1+55+k*18,x2-18,y1+55+k*18),fill=(*color,145),width=4)
        d.text((x,y2-19),_fit(label,12),anchor="mm",font=_font(max(12,int(width*.012)),bold=True),fill=ink)

    # studio frame and soft floor grid
    d.rounded_rectangle((int(width*.055),int(height*.045),int(width*.945),int(height*.95)),radius=34,outline=(126,178,199),width=3)
    for gx in range(int(width*.08),int(width*.94),int(width*.11)):
        d.line((gx,int(height*.73),int(width*.5+(gx-width*.5)*.6),int(height*.91)),fill=(194,220,232),width=2)
    d.text((int(width*.095),int(height*.075)),"BANKING ETL · 3D COMPONENT PIPELINE",font=_font(max(16,int(width*.017)),bold=True),fill=(33,142,165))
    d.text((int(width*.095),int(height*.115)),_fit(str(data.get("title") or "Banking data flow"),32),font=_font(max(24,int(width*.03)),bold=True),fill=ink)
    d.text((int(width*.095),int(height*.16)),_fit(str(data.get("subtitle") or "Independent objects · live records · controlled flow"),52),font=_font(max(15,int(width*.018))),fill=(80,116,145))

    # back layer: source, staging and reporting platforms
    db(int(width*.20),int(height*.31),.95,cyan,labels[0],.11)
    db(int(width*.80),int(height*.29),.88,violet,labels[3],.32)
    module(int(width*.35),int(height*.30),.72,violet,labels[1],.23)
    module(int(width*.66),int(height*.30),.72,mint,labels[2],.41)

    # central processor is a substantial independent object
    cx, cy = int(width*.51), int(height*.43 + 10*math.sin(2*math.pi*(phase*.55)))
    pw, ph = int(width*.25), int(height*.18)
    d.rounded_rectangle((cx-pw//2+16,cy-ph//2+20,cx+pw//2+20,cy+ph//2+26),radius=28,fill=(64,84,120))
    d.polygon([(cx+pw//2,cy-ph//2+22),(cx+pw//2+20,cy-ph//2+42),(cx+pw//2+20,cy+ph//2+26),(cx+pw//2,cy+ph//2)],fill=(31,52,90))
    d.rounded_rectangle((cx-pw//2,cy-ph//2,cx+pw//2,cy+ph//2),radius=28,fill=(24,48,85),outline=(88,128,183),width=5)
    d.rounded_rectangle((cx-pw//2+22,cy-ph//2+22,cx+pw//2-22,cy+ph//2-24),radius=14,fill=(10,28,54),outline=(77,192,221),width=3)
    # processor screen icons animate on independent phases
    d.ellipse((cx-38,cy-30,cx-18,cy-10),outline=cyan,width=4); d.line((cx-28,cy-10,cx-28,cy+12),fill=cyan,width=4)
    d.line((cx-52,cy+35,cx-15,cy+35),fill=mint,width=5); d.line((cx-52,cy+49,cx-5,cy+49),fill=violet,width=5)
    d.ellipse((cx+15,cy-18,cx+55,cy+22),outline=mint,width=4); d.line((cx+21,cy+3,cx+32,cy+14),fill=mint,width=4); d.line((cx+32,cy+14,cx+50,cy-8),fill=mint,width=4)
    for k in range(5):
        indicator_color = cyan if k % 2 == 0 else mint
        d.rounded_rectangle((cx-55+k*27,cy+ph//2-17,cx-42+k*27,cy+ph//2-7),radius=3,fill=(*indicator_color,220))
    glow(cx,cy,max(8,int(width*.012)),cyan)

    # curved transparent routes connect actual modules to the processor
    pipe([(int(width*.26),int(height*.34)),(int(width*.34),int(height*.37)),(cx-int(width*.13),cy-int(height*.02))],cyan,1.05)
    pipe([(int(width*.39),int(height*.35)),(int(width*.45),int(height*.39)),(cx-int(width*.12),cy+int(height*.02))],violet,1.2)
    pipe([(cx+int(width*.13),cy-int(height*.01)),(int(width*.62),int(height*.37)),(int(width*.73),int(height*.32))],mint,.9)
    pipe([(cx+int(width*.12),cy+int(height*.03)),(int(width*.65),int(height*.43)),(int(width*.77),int(height*.36))],violet,1.15)

    # foreground conveyor with independently moving record blocks
    fy=int(height*.68); d.line((int(width*.12),fy,int(width*.88),fy+int(height*.04)),fill=(82,123,166),width=max(12,int(width*.012)))
    d.line((int(width*.12),fy-16,int(width*.88),fy+int(height*.04)-16),fill=(236,250,255),width=max(5,int(width*.005)))
    for i in range(5):
        t=(phase*1.1+i*.21)%1.0; rx=int(width*(.14+.72*t)); ry=fy+int((rx-width*.12)*.055)
        col=(amber,violet,cyan,mint,amber)[i]
        d.rounded_rectangle((rx-45,ry-24,rx+45,ry+24),radius=12,fill=(*col,220),outline=white,width=3)
        d.rounded_rectangle((rx-25,ry-16,rx+25,ry+2),radius=5,fill=(255,255,255),outline=(*col,200),width=2)
        d.line((rx-24,ry+11,rx+28,ry+11),fill=navy,width=4)
        glow(rx,ry,7,col)

    # scene mechanic in a separate lower-right station
    sx, sy=int(width*.72),int(height*.77)
    if profile in {"etl_validate","bank_reconcile","batch_rows","batch_amounts","key_check","key_notnull","key_unique"}:
        d.rounded_rectangle((sx-86,sy-48,sx+86,sy+48),radius=16,fill=(234,251,247),outline=mint,width=4)
        d.ellipse((sx-24,sy-22,sx+24,sy+26),outline=mint,width=6); d.line((sx-12,sy+1,sx-2,sy+13),fill=mint,width=6); d.line((sx-2,sy+13,sx+17,sy-13),fill=mint,width=6)
    elif profile in {"etl_cdc","etl_watermark","batch_retry"}:
        d.rounded_rectangle((sx-86,sy-48,sx+86,sy+48),radius=16,fill=(255,248,231),outline=amber,width=4)
        d.arc((sx-30,sy-29,sx+30,sy+31),25,335,fill=amber,width=7)
    else:
        for k in range(5):
            bh=int(height*(.025+.035*(.5+.5*math.sin(2*math.pi*(phase+k*.2))))); bx=sx-70+k*30
            d.rounded_rectangle((bx,sy-bh,bx+18,sy),radius=5,fill=amber,outline=white,width=2)
    d.text((int(width*.095),int(height*.895)),f"Scene {scene_idx}/{total_scenes} · depth layers + independent objects · {profile}",font=_font(max(14,int(width*.015))),fill=(65,114,141))
    return bg


def _draw_motion_overlays(img: Image.Image, profile: str, progress: float, scene_idx: int, width: int, height: int) -> Image.Image:
    """Add visible component-level motion without altering the approved reference art."""
    layer = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)
    cyan = (53, 225, 238, 220)
    violet = (167, 106, 255, 210)
    mint = (76, 231, 177, 210)
    amber = (255, 183, 76, 225)
    white = (236, 250, 255, 230)
    phase = (progress + scene_idx * 0.137) % 1.0

    def glow_dot(x: int, y: int, radius: int, color):
        glow = Image.new("RGBA", (width, height), (0, 0, 0, 0))
        gd = ImageDraw.Draw(glow)
        gd.ellipse((x - radius * 3, y - radius * 3, x + radius * 3, y + radius * 3), fill=(*color[:3], 90))
        glow = glow.filter(ImageFilter.GaussianBlur(max(4, radius * 2)))
        layer.alpha_composite(glow)
        draw.ellipse((x - radius, y - radius, x + radius, y + radius), fill=color)

    def pulse_path(points, color, width_px=5):
        draw.line(points, fill=(*color[:3], 125), width=max(2, width_px), joint="curve")
        idx = int(phase * (len(points) - 1))
        x, y = points[min(len(points) - 1, idx)]
        glow_dot(int(x), int(y), max(5, width_px + 2), color)

    left = int(width * 0.12)
    right = int(width * 0.88)
    mid = int(width * 0.50)
    top = int(height * 0.28)
    bottom = int(height * 0.66)
    profile = str(profile or "etl_signal")

    # Every scene has a moving data pulse and a camera-focus ring.
    pulse_path([(left, bottom), (int(width * .30), int(height * .57)), (mid, int(height * .49)), (right, top)], cyan, 5)
    pulse_path([(left, top), (int(width * .36), int(height * .35)), (mid, int(height * .49)), (right, bottom)], violet, 4)
    ring_r = int(width * (0.035 + 0.018 * (0.5 + 0.5 * math.sin(math.pi * 2 * phase))))
    draw.ellipse((mid - ring_r, int(height * .49) - ring_r, mid + ring_r, int(height * .49) + ring_r), outline=(*mint[:3], 190), width=4)

    if profile.startswith("bank_") or profile.startswith("sql_") or profile.startswith("key_") or profile.startswith("etl_") or profile.startswith("batch_"):
        # Component nodes, validation gates and floating record cards.
        for idx, (x_frac, y_frac, color) in enumerate(((.22, .40, cyan), (.50, .49, mint), (.78, .40, violet))):
            x, y = int(width * x_frac), int(height * y_frac)
            pulse = 1.0 + 0.12 * math.sin(math.pi * 2 * (phase + idx * .21))
            r = max(9, int(width * .012 * pulse))
            glow_dot(x, y, r, color)
            draw.rounded_rectangle((x - r * 2, y - r * 2, x + r * 2, y + r * 2), radius=r, outline=(*color[:3], 145), width=3)

        # Small records visibly travel along a lower conveyor route.
        for idx in range(4):
            t = (phase + idx * .24) % 1.0
            x = int(width * (.13 + .74 * t))
            y = int(height * (.74 + .025 * math.sin(t * math.pi * 2)))
            draw.rounded_rectangle((x - 20, y - 13, x + 20, y + 13), radius=7, fill=(*white[:3], 155), outline=(*cyan[:3], 210), width=3)
            draw.line((x - 10, y, x + 10, y), fill=(*violet[:3], 210), width=3)

    if profile in {"bank_acid", "key_primary", "key_foreign", "key_unique", "key_notnull", "key_numeric", "key_check", "validation", "release_gate", "batch_rows", "batch_amounts"}:
        x, y = int(width * .67), int(height * .57)
        draw.ellipse((x - 30, y - 30, x + 30, y + 30), outline=(*mint[:3], 230), width=6)
        draw.line((x - 15, y + 2, x - 2, y + 15), fill=(*mint[:3], 240), width=6)
        draw.line((x - 2, y + 15, x + 19, y - 16), fill=(*mint[:3], 240), width=6)

    if profile in {"bank_oltp", "bank_aggregate", "bank_warehouse", "sql_group", "sql_filter", "etl_watermark", "batch_process"}:
        # Moving vertical bars communicate aggregation / throughput.
        for idx in range(5):
            x = int(width * (.34 + idx * .065))
            bar_h = int(height * (.035 + .025 * (0.5 + 0.5 * math.sin(math.pi * 2 * (phase + idx * .17)))))
            y = int(height * .63)
            draw.rounded_rectangle((x, y - bar_h, x + 20, y), radius=5, fill=(*amber[:3], 190), outline=(*white[:3], 120), width=2)

    if profile in {"bank_reconcile", "etl_validate", "batch_logs", "batch_retry", "batch_eod", "sql_validate"}:
        x, y = int(width * .28), int(height * .66)
        draw.arc((x - 42, y - 42, x + 42, y + 42), start=35, end=325, fill=(*amber[:3], 225), width=5)
        draw.polygon([(x + 37, y - 16), (x + 48, y - 27), (x + 51, y - 7)], fill=(*amber[:3], 230))

    if profile in {"batch_sod", "batch_bod", "batch_eod", "timeline", "documentation"}:
        # Sequenced station lights make stage transitions obvious in the video.
        for idx, color in enumerate((cyan, mint, violet)):
            x = int(width * (.28 + idx * .22))
            y = int(height * .22)
            active = (phase + idx / 3.0) % 1.0 < .38
            draw.rounded_rectangle((x - 28, y - 18, x + 28, y + 18), radius=10, fill=(*color[:3], 170 if active else 70), outline=(*color[:3], 220), width=3)
            if active:
                glow_dot(x, y, 6, color)

    return Image.alpha_composite(img.convert("RGBA"), layer).convert("RGB")


def _render_banking_three_frames(
    scene: Dict[str, Any],
    scene_idx: int,
    total_scenes: int,
    format_ratio: str,
    fps: int,
    res_scale: float,
    frame_ext: str,
    scene_words: Optional[List[Dict[str, Any]]],
) -> Optional[List[Path]]:
    """Render banking scenes as actual animated Three.js/WebGL frames.

    This is intentionally scoped to the New NanoPro banking route. The existing
    generic renderer remains the fallback so a missing browser/WebGL dependency
    cannot break the app.
    """
    vd = scene.get("visual_data") if isinstance(scene.get("visual_data"), dict) else {}
    if str(vd.get("style_key") or "") == "cicd_dark_layers":
        spec = FORMAT_SPECS.get(format_ratio, FORMAT_SPECS["9:16"])
        width = int(round(spec["width"] * max(1.0, float(res_scale or 1.0))))
        height = int(round(spec["height"] * max(1.0, float(res_scale or 1.0))))
        duration = max(0.05, float(scene.get("audio_duration_sec") or scene.get("duration") or 7.0)); count = max(2, round(duration * max(1, int(fps))))
        out_dir = OUTPUT_DIR / f"scene_{scene_idx:02d}_frames"; out_dir.mkdir(parents=True, exist_ok=True)
        for old in out_dir.glob("frame_*.*"): old.unlink(missing_ok=True)
        ext = "png" if str(frame_ext).lower() == "png" else "jpg"; frames=[]
        for n in range(count):
            img = _cicd_canvas(scene, n/max(1,count-1), scene_idx, total_scenes, width, height); target=out_dir/f"frame_{n:05d}.{ext}"; img.save(target, quality=92) if ext=="jpg" else img.save(target); frames.append(target)
        return frames
    # New NanoPro is the universal Data Engineer route. Keep the real
    # component-level Three.js world even when reference images are disabled;
    # the legacy flat topic-card renderer must not be used for this flow.
    try:
        from core.cinema_2026_three import build_three_cinema_html
        from core.web_generative_engine import render_web_generative_frames

        spec = FORMAT_SPECS.get(format_ratio, FORMAT_SPECS["9:16"])
        scale = max(1.0, float(res_scale or 1.0))
        width = int(round(spec["width"] * scale))
        height = int(round(spec["height"] * scale))

        # Map the banking explainer vocabulary onto the proven cinematic 3D
        # pipeline world: source/transform/validation/reporting labels are
        # projected onto independently animated meshes and HUD callouts.
        state = dict(scene)
        state_vd = dict(vd)
        profile = str(vd.get("motion_profile") or "")
        family_style = {
            "views_indexes": ("decision_matrix", "INDEX / VIEW", "SQL PLAN", "REPORT MASK"),
            "joins_aggregations": ("parallel_victory", "CUSTOMER", "JOIN GRAPH", "DAILY TOTALS"),
            "types_keys_nulls": ("checkpoint_lab", "KEYS / TYPES", "NULL GATE", "CLEAN ROWS"),
            "etl_errors_reconcile": ("snapshot_rollback", "BAD ROWS", "RETRY LOOP", "RECONCILE"),
            "requirements_mapping_rca": ("breach_clock", "REQUIREMENT", "FIELD MAP", "RCA TRACE"),
        }
        profile_key = next((key for key in family_style if profile.startswith(key.split("_")[0])), None)
        # Use explicit topic-family metadata when available; the prefix fallback
        # keeps this compatible with the stable scene dictionaries.
        topic_family = str(vd.get("topic_family") or "")
        if "views_indexes" in topic_family or profile.startswith(("view_", "index_", "stored_", "trigger_")):
            profile_key = "views_indexes"
        elif "joins_aggregations" in topic_family or profile.startswith("join_"):
            profile_key = "joins_aggregations"
        elif "types_keys_nulls" in topic_family or profile.startswith(("type_", "null_")):
            profile_key = "types_keys_nulls"
        elif "etl_errors_reconcile" in topic_family or profile.startswith(("error_", "recon_")):
            profile_key = "etl_errors_reconcile"
        elif "requirements_mapping_rca" in topic_family or profile.startswith("rca_"):
            profile_key = "requirements_mapping_rca"
        stage_kind, left_label, mid_label, right_label = family_style.get(
            profile_key, ("pipeline_trap", "OLTP / SOURCE", "ETL PROCESSOR", "WAREHOUSE / REPORTS")
        )
        asset_map = {
            "view_select": "view", "view_mask": "mask", "index_scan": "index", "index_btree": "index",
            "index_composite": "index", "stored_proc": "code", "trigger_caution": "trap", "view_ship": "save",
            "join_grain": "schema", "join_inner": "join", "join_left": "join", "join_where": "filter",
            "join_group": "aggregate", "join_having": "aggregate", "join_reconcile": "reconcile", "join_ship": "save",
            "type_pk": "database", "type_fk": "schema", "type_unique": "key", "type_money": "code",
            "null_sum": "warning", "null_count": "warning", "null_notin": "trap", "null_ship": "protip",
            "error_quarantine": "staging", "error_stage": "staging", "error_idempotent": "retry", "error_retry": "retry",
            "recon_rows": "reconcile", "recon_amounts": "reconcile", "error_audit": "logs", "error_ship": "save",
            "rca_requirement": "question", "rca_mapping": "mapping", "rca_rules": "code", "rca_trace": "lookup",
            "rca_compare": "aggregate", "rca_cause": "trap", "rca_fix": "protip", "rca_ship": "save",
            "etl_extract": "extract", "etl_stage": "staging", "etl_watermark": "badge", "etl_cdc": "cdc",
            "etl_transform": "gears", "etl_validate": "reconcile", "etl_load": "load", "etl_ship": "save",
            "batch_sod": "badge", "batch_bod": "staging", "batch_process": "extract", "batch_rows": "reconcile",
            "batch_amounts": "reconcile", "batch_logs": "logs", "batch_retry": "retry", "batch_eod": "save",
            "bank_oltp": "database", "bank_staging": "staging", "bank_aggregate": "aggregate",
            "bank_warehouse": "warehouse", "bank_reporting": "comparison", "bank_reconcile": "reconcile", "bank_ship": "save",
            "sql_select": "code", "sql_filter": "filter", "sql_join": "join", "sql_group": "aggregate",
            "sql_null": "warning", "sql_distinct": "schema", "sql_validate": "reconcile", "sql_ship": "save",
            "view_select": "materialized_view", "view_mask": "pii_mask", "stored_proc": "stored_procedure",
            "trigger_caution": "trigger", "view_ship": "share", "join_inner": "hash_join", "join_left": "merge_join",
            "join_where": "nested_loop", "join_group": "hash_join", "join_having": "merge_join",
            "type_pk": "constraint", "type_fk": "fk_chain", "type_unique": "validator", "type_money": "transaction",
            "null_sum": "schema_drift", "null_count": "dedup", "null_notin": "trap", "null_ship": "protip",
            "error_quarantine": "dlq", "error_stage": "scheduler", "error_idempotent": "dedup", "error_retry": "replay",
            "error_audit": "audit", "error_ship": "reconcile_report", "rca_requirement": "interview",
            "rca_mapping": "lineage", "rca_rules": "audit", "rca_trace": "lineage", "rca_compare": "reconcile_report",
            "rca_cause": "trap", "rca_fix": "protip", "rca_ship": "share",
            "bank_oltp": "transaction", "bank_acid": "constraint", "bank_staging": "scheduler",
            "bank_aggregate": "query_cache", "bank_warehouse": "data_warehouse", "bank_reporting": "lineage",
            "bank_reconcile": "reconcile_report", "bank_ship": "share", "etl_cdc": "kafka_stream",
            "etl_watermark": "sequence", "etl_validate": "validator", "etl_load": "data_warehouse",
            "batch_sod": "scheduler", "batch_bod": "sla_stopwatch", "batch_rows": "validator",
            "batch_amounts": "reconcile_report", "batch_retry": "replay", "batch_eod": "share",
        }
        # The banking reference composition is the stable visual anchor. Topic
        # variation is carried by labels, accents and the scene-specific
        # packets/gates, while the cylinders, raised platforms, glass routes and
        # central processor remain visible in every reel.
        if profile_key:
            stage_kind = "pipeline_trap"
        universal_canvas = vd.get("layout") == "continuous_topic_canvas"
        generic_blocks = [str((b.get("label") if isinstance(b, dict) else b) or "") for b in (vd.get("blocks") or [])]
        generic_blocks = [x for x in generic_blocks if x]
        generic_title = str(vd.get("title") or "DATA FLOW")
        topic_text = " ".join(str(vd.get("topic") or "").split())
        topic_kicker = f"TOPIC · {topic_text[:42]}" if topic_text and scene_idx == 1 else None
        state_vd.update({
            "style_key": "banking_reference_world",
            "stage_kind": stage_kind,
            "accent_color": ["cyan", "purple", "mint", "amber"][max(0, scene_idx - 1) % 4],
            "kicker": topic_kicker or ("UNIVERSAL DATA ENGINEER · LIVE FLOW" if universal_canvas else "BANKING DATA ENGINEERING · LIVE ETL"),
            "headline_white": generic_title[:22] if universal_canvas else "DATA",
            "headline_accent": "FLOW" if universal_canvas else "FLOW",
            "left_label": (generic_blocks[0][:22] if universal_canvas and len(generic_blocks) > 0 else left_label),
            "mid_label": (generic_blocks[1][:22] if universal_canvas and len(generic_blocks) > 1 else mid_label),
            "right_label": (generic_blocks[2][:22] if universal_canvas and len(generic_blocks) > 2 else right_label),
            "fault_label": str(vd.get("motion_profile") or "VALIDATION GATE").replace("_", " ").upper(),
            "asset_kind": asset_map.get(profile, "pipeline"),
            "asset_label": asset_map.get(profile, "pipeline").upper(),
            "badge": f"SCENE {scene_idx}/{total_scenes}",
            "watermark": "NANOPRO · BANKING",
            "_scene_idx": scene_idx - 1,
            "_total_scenes": total_scenes,
        })
        state["visual_data"] = state_vd
        state_vd["html"] = build_three_cinema_html(state, width, height)
        return render_web_generative_frames(
            state,
            scene_idx=scene_idx,
            total_scenes=total_scenes,
            format_ratio=format_ratio,
            fps=fps,
            res_scale=res_scale,
            frame_ext=frame_ext,
            scene_words=scene_words,
            tone="auto_2026_director",
        )
    except Exception:
        return None


def render_new_scene_frames(
    scene: Dict[str, Any],
    scene_idx: int,
    total_scenes: int,
    format_ratio: str = "9:16",
    fps: int = 30,
    res_scale: float = 1.0,
    frame_ext: str = "jpg",
    scene_words: Optional[List[Dict[str, Any]]] = None,
) -> List[Path]:
    if format_ratio != "9:16":
        raise ValueError("New NanoPro renderer only supports its continuous 9:16 canvas")
    data = scene.get("visual_data") if isinstance(scene.get("visual_data"), dict) else {}
    if str(data.get("layout") or "") == "continuous_topic_canvas":
        return _render_topic_frames(scene, scene_idx, total_scenes, fps, res_scale, frame_ext)
    three_frames = _render_banking_three_frames(
        scene, scene_idx, total_scenes, format_ratio, fps, res_scale, frame_ext, scene_words
    )
    if three_frames:
        return three_frames
    spec = FORMAT_SPECS["9:16"]
    width = int(round(spec["width"] * max(1.0, float(res_scale or 1.0))))
    height = int(round(spec["height"] * max(1.0, float(res_scale or 1.0))))
    duration = max(0.05, float(scene.get("audio_duration_sec") or scene.get("duration") or 1.0))
    count = max(2, round(duration * max(1, int(fps))))
    out_dir = OUTPUT_DIR / f"scene_{scene_idx:02d}_frames"
    out_dir.mkdir(parents=True, exist_ok=True)
    for old in out_dir.glob("frame_*.*"):
        old.unlink(missing_ok=True)
    ext = "png" if str(frame_ext).lower() == "png" else "jpg"
    data = scene.get("visual_data") if isinstance(scene.get("visual_data"), dict) else {}
    blocks = data.get("blocks") if isinstance(data.get("blocks"), list) else []
    labels = [str((b.get("label") if isinstance(b, dict) else b) or "").strip() for b in blocks]
    labels = [x for x in labels if x][:4] or [_fit(data.get("title") or "Topic", 24), "Flow", "Verify"]
    focus = scene.get("focus_coordinates") if isinstance(scene.get("focus_coordinates"), dict) else {"x": 0.5, "y": 0.5}
    fx = min(0.82, max(0.18, float(focus.get("x", 0.5))))
    fy = min(0.82, max(0.18, float(focus.get("y", 0.5))))
    zoom_a = float(scene.get("zoom_start", 1.0))
    zoom_b = float(scene.get("zoom_end", 1.06))
    title_font = _font(max(24, int(width * 0.032)), bold=True)
    body_font = _font(max(18, int(width * 0.022)))
    small_font = _font(max(14, int(width * 0.016)))
    frames: List[Path] = []
    for frame_no in range(count):
        p = frame_no / max(1, count - 1)
        zoom = zoom_a + (zoom_b - zoom_a) * (0.5 - 0.5 * math.cos(math.pi * p))
        reference_path = str(data.get("reference_asset") or "")
        reference = _reference_image(reference_path) if reference_path else None
        is_banking_vector = str(data.get("topic_family") or "") == "banking_data_engineering"
        if is_banking_vector:
            img = _banking_3d_canvas(scene, p, scene_idx, total_scenes, width, height)
        elif reference is not None:
            img = _reference_canvas(reference, width, height, p, focus)
        else:
            img = Image.new("RGB", (width, height), (6, 15, 29))
            # Cohesive canvas gradient for the generic mode.
            for y in range(height):
                mix = y / max(1, height - 1)
                ImageDraw.Draw(img).line((0, y, width, y), fill=(7, int(17 + 14 * mix), int(34 + 23 * mix)))
        draw = ImageDraw.Draw(img)
        if is_banking_vector:
            target = out_dir / f"frame_{frame_no:05d}.{ext}"
            if ext == "jpg":
                img.save(target, quality=92)
            else:
                img.save(target)
            frames.append(target)
            continue
        rail = int(width * 0.08)
        draw.rounded_rectangle((rail, int(height * .06), width - rail, int(height * .94)), radius=28, outline=(37, 72, 111), width=3)
        mode_label = "REFERENCE-LOCKED ETL EXPLAINER" if reference is not None else "NEW NANOPRO · AUTO TOPIC-MATCHED"
        draw.text((rail + 26, int(height * .085)), mode_label, font=small_font, fill=(125, 218, 225))
        draw.text((rail + 26, int(height * .125)), _fit(str(data.get("title") or "Topic flow"), 34), font=title_font, fill=(228, 241, 255))
        draw.text((rail + 26, int(height * .17)), _fit(str(data.get("subtitle") or "Continuous canvas"), 48), font=body_font, fill=(147, 178, 214))
        # Legacy reference scenes keep the approved visual as the anchor while motion overlays
        # animate data pulses, nodes, records, checks, bars and stage transitions. Banking scenes
        # use the vector canvas above so the approved image is never the moving subject.
        if reference is not None and not is_banking_vector:
            img = _draw_motion_overlays(img, str(data.get("motion_profile") or "etl_signal"), p, scene_idx, width, height)
            draw = ImageDraw.Draw(img)
            draw.rounded_rectangle((rail + 18, int(height * .72), width - rail - 18, int(height * .84)), radius=18, fill=(3, 12, 24), outline=(52, 127, 158), width=2)
            draw.text((rail + 42, int(height * .745)), _fit(str(data.get("title") or "ETL change"), 42), font=body_font, fill=(240, 250, 255))
            draw.text((rail + 42, int(height * .795)), _fit(str(data.get("subtitle") or "Controlled impact assessment"), 58), font=small_font, fill=(164, 218, 235))

        # Surrounding blocks stay visible but dimmed in the generic mode.
        if reference is not None and not is_banking_vector:
            draw.text((rail + 26, int(height * .895)), f"Scene {scene_idx}/{total_scenes} · reference locked · camera zoom synced", font=small_font, fill=(104, 190, 210))
            target = out_dir / f"frame_{frame_no:05d}.{ext}"
            if ext == "jpg":
                img.save(target, quality=92)
            else:
                img.save(target)
            frames.append(target)
            continue

        center_x, center_y = width * fx, height * (0.30 + 0.42 * fy)
        gap = width * 0.045
        block_w, block_h = width * 0.68, height * 0.105
        start_y = center_y - (len(labels) - 1) * (block_h + gap) / 2
        for idx, label in enumerate(labels):
            y = start_y + idx * (block_h + gap)
            is_focus = idx == (scene_idx - 1) % len(labels)
            alpha = 255 if is_focus else 70
            fill = (20, 126, 190) if is_focus else (18, 42, 66)
            outline = (95, 224, 255) if is_focus else (40, 76, 110)
            # Pillow RGB has no alpha compositing need here; dimmed colors express focus.
            draw.rounded_rectangle((center_x - block_w / 2, y - block_h / 2, center_x + block_w / 2, y + block_h / 2), radius=18, fill=fill, outline=outline, width=4 if is_focus else 2)
            draw.text((center_x, y - 12), _fit(label, 30), anchor="mm", font=body_font, fill=(238, 249, 255) if is_focus else (106, 132, 159))
            if idx < len(labels) - 1:
                draw.line((center_x, y + block_h / 2 + 5, center_x, y + block_h / 2 + gap - 5), fill=(66, 112, 155) if is_focus else (28, 53, 78), width=3)
        draw.text((rail + 26, int(height * .86)), f"Step {scene_idx}/{total_scenes}  ·  {zoom:.2f}×  ·  audio {duration:.2f}s", font=small_font, fill=(152, 193, 228))
        draw.text((rail + 26, int(height * .895)), "One focused block · surroundings softly dimmed · zoom synced to narration", font=small_font, fill=(104, 143, 180))
        target = out_dir / f"frame_{frame_no:05d}.{ext}"
        if ext == "jpg":
            img.save(target, quality=92)
        else:
            img.save(target)
        frames.append(target)
    return frames
