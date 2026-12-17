from pathlib import Path

p = Path('/tmp/nanopro-reel-maker/scripts/generate_data_engineer_assets.py')
s = p.read_text()
a = s.index('def svg_asset(')
b = s.index('\ndef lottie(', a)
new_svg = r'''def svg_asset(slug: str, category: str, index: int) -> str:
    """Create dense, production-style 9:16 data-engineering visuals.

    The generator intentionally creates meaningful visual systems rather than
    empty placeholders: layered gradients, glow, grids, nodes, packets,
    charts, badges and category-specific composition.
    """
    accent = COLORS[index % len(COLORS)]
    accent2 = COLORS[(index + 2 + (index // 7)) % len(COLORS)]
    label = slug_label(slug)
    safe = esc(label[:34])
    seed = index * 17 + len(slug) * 13
    topic = slug.split('_')[0].upper()
    # Deterministic but visibly different layout parameters.
    shift = seed % 74
    glow = f"url(#glow{index % 4})"
    points = []
    for i in range(9):
        x = 84 + ((seed * 31 + i * 117) % 900)
        y = 300 + ((seed * 19 + i * 149) % 1240)
        points.append((x, y))
    particles = ''.join(f'<circle cx="{x}" cy="{y}" r="{2 + (i%3)}" fill="{accent}" opacity="{0.22 + (i%4)*0.08}"/>' for i,(x,y) in enumerate(points))
    grid = ''.join(f'<path d="M70 {260+i*120} H1010" stroke="#334155" stroke-width="1" opacity=".34"/>' for i in range(13))
    dots = ''.join(f'<circle cx="{70+i*78}" cy="{250+j*100}" r="2" fill="#64748B" opacity=".45"/>' for i in range(13) for j in range(16))

    if category == 'backgrounds':
        traces = []
        for i, (x, y) in enumerate(points[:7]):
            endx = 1040 if i % 2 else 40
            mid = 540 + ((seed + i*83) % 170) - 85
            traces.append(f'<path d="M{x} {y} H{mid} V{y+75} H{endx}" fill="none" stroke="{accent if i%2 else accent2}" stroke-width="3" opacity=".52"/><circle cx="{mid}" cy="{y+75}" r="7" fill="{accent}" opacity=".75"/>')
        foreground = f'<g>{grid}{dots}{"".join(traces)}{particles}<circle cx="540" cy="940" r="310" fill="none" stroke="{accent}" stroke-width="1" opacity=".18" stroke-dasharray="5 22"/><circle cx="540" cy="940" r="235" fill="none" stroke="{accent2}" stroke-width="2" opacity=".24"/></g>'
    elif category == 'diagrams':
        node_names = ['SOURCE', 'INGEST', 'TRANSFORM', 'QUALITY', 'WAREHOUSE']
        nodes = []
        for n, name in enumerate(node_names):
            x = 92 + (n % 3) * 315
            y = 570 + (n // 3) * 360
            col = accent if n in (0, 4) else accent2
            nodes.append(f'<g><rect x="{x}" y="{y}" width="250" height="174" rx="28" fill="#101A2D" stroke="{col}" stroke-width="4"/><rect x="{x+20}" y="{y+20}" width="54" height="8" rx="4" fill="{col}"/><text x="{x+22}" y="{y+74}" fill="#F8FAFC" font-size="25" font-family="Inter,Arial" font-weight="700">{name}</text><text x="{x+22}" y="{y+116}" fill="#94A3B8" font-size="17" font-family="JetBrains Mono,monospace">{topic} / {n+1:02d}</text><circle cx="{x+208}" cy="{y+128}" r="15" fill="{col}" opacity=".28"/><circle cx="{x+208}" cy="{y+128}" r="5" fill="{col}"/></g>')
        edges = '<path d="M342 657 H407 M657 657 H722 M217 744 V930 H407 M532 744 V930" fill="none" stroke="#64748B" stroke-width="6" stroke-dasharray="13 12" marker-end="url(#arrow)"/>'
        foreground = edges + ''.join(nodes) + f'<path d="M842 1017 H980" stroke="{accent}" stroke-width="8" marker-end="url(#arrow)"/><circle cx="895" cy="1017" r="10" fill="{accent}" filter="{glow}"/>'
    elif category == 'cards':
        bars = ''.join(f'<rect x="160" y="{1040+i*47}" width="{300 + ((seed+i*71)%420)}" height="18" rx="9" fill="{accent if i==2 else "#334155"}" opacity="{0.95 if i==2 else 0.72}"/>' for i in range(5))
        foreground = f'<g><rect x="80" y="430" width="920" height="980" rx="52" fill="#0D1728" stroke="#263B5A" stroke-width="3"/><rect x="80" y="430" width="920" height="13" rx="6" fill="{accent}"/><text x="145" y="555" fill="{accent}" font-size="20" font-family="JetBrains Mono,monospace">NANOPRO / {topic}</text><text x="145" y="690" fill="#F8FAFC" font-size="47" font-family="Inter,Arial" font-weight="800">{safe}</text><text x="145" y="760" fill="#94A3B8" font-size="22" font-family="Inter,Arial">Production pattern · visual explainer</text><rect x="145" y="850" width="250" height="112" rx="24" fill="{accent}" opacity=".13" stroke="{accent}"/><text x="170" y="900" fill="#CBD5E1" font-size="18" font-family="Inter,Arial">SIGNAL</text><text x="170" y="938" fill="#F8FAFC" font-size="28" font-family="JetBrains Mono,monospace">{(seed%87)+12}.{seed%10}%</text>{bars}<circle cx="865" cy="590" r="74" fill="{accent}" opacity=".10"/><path d="M820 610 l28 28 64-78" fill="none" stroke="{accent}" stroke-width="14" stroke-linecap="round" stroke-linejoin="round"/></g>'
    elif category == 'overlays':
        foreground = f'<g><rect x="104" y="430" width="872" height="1080" rx="44" fill="none" stroke="{accent}" stroke-width="4" stroke-dasharray="18 14" opacity=".85"/><path d="M104 530 V430 H204 M876 430 H976 V530 M104 1410 V1510 H204 M876 1510 H976 V1410" fill="none" stroke="{accent}" stroke-width="16" stroke-linecap="round"/><path d="M180 840 C350 710 430 1040 590 850 S820 720 900 980" fill="none" stroke="{accent2}" stroke-width="9" opacity=".80" marker-end="url(#arrow)"/><circle cx="330" cy="730" r="13" fill="{accent}" filter="{glow}"/><circle cx="720" cy="880" r="13" fill="{accent2}" filter="{glow}"/><rect x="180" y="1190" width="720" height="88" rx="44" fill="#0B1220" stroke="{accent}" stroke-width="3"/><circle cx="235" cy="1234" r="15" fill="{accent}"/><text x="275" y="1244" fill="#F8FAFC" font-size="28" font-family="Inter,Arial" font-weight="700">{safe}</text></g>'
    else:
        # Icons are compact visual systems, not a generic circle/cross.
        spokes = ''.join(f'<path d="M540 700 L{540 + (i%2*2-1)*(150 + (i%3)*28)} {700 + (i//2)*75}" stroke="{accent2}" stroke-width="5" opacity=".65"/><circle cx="{540 + (i%2*2-1)*(150 + (i%3)*28)}" cy="{700 + (i//2)*75}" r="18" fill="#101A2D" stroke="{accent2}" stroke-width="5"/>' for i in range(6))
        foreground = f'<g>{spokes}<circle cx="540" cy="700" r="88" fill="#101A2D" stroke="{accent}" stroke-width="9"/><circle cx="540" cy="700" r="54" fill="{accent}" opacity=".16"/><path d="M500 700 h80 M540 660 v80" stroke="{accent}" stroke-width="8" stroke-linecap="round"/><rect x="245" y="1160" width="590" height="88" rx="44" fill="#0D1728" stroke="{accent}" stroke-width="3"/><text x="540" y="1217" text-anchor="middle" fill="#F8FAFC" font-size="30" font-family="Inter,Arial" font-weight="700">{safe}</text><path d="M300 1320 H780" stroke="#334155" stroke-width="3"/><path d="M300 1320 H{390 + (seed%320)}" stroke="{accent}" stroke-width="8" stroke-linecap="round"/></g>'
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="1080" height="1920" viewBox="0 0 1080 1920">
<defs><marker id="arrow" markerWidth="14" markerHeight="14" refX="10" refY="5" orient="auto"><path d="M0,0 L0,10 L13,5 z" fill="{accent}"/></marker><linearGradient id="wash" x1="0" y1="0" x2="1" y2="1"><stop stop-color="#050914"/><stop offset="0.52" stop-color="#0B1425"/><stop offset="1" stop-color="#111B31"/></linearGradient><radialGradient id="halo"><stop stop-color="{accent}" stop-opacity=".20"/><stop offset="1" stop-color="{accent}" stop-opacity="0"/></radialGradient><filter id="glow0"><feGaussianBlur stdDeviation="8" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter><filter id="glow1"><feGaussianBlur stdDeviation="5" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter><filter id="glow2"><feGaussianBlur stdDeviation="11" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter><filter id="glow3"><feGaussianBlur stdDeviation="3" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter></defs>
<rect width="1080" height="1920" fill="url(#wash)"/><circle cx="540" cy="820" r="560" fill="url(#halo)" opacity=".55"/><text x="70" y="118" fill="{accent}" font-size="22" letter-spacing="3" font-family="JetBrains Mono,monospace">NANOPRO / DATA SYSTEMS</text><text x="70" y="164" fill="#CBD5E1" font-size="18" font-family="JetBrains Mono,monospace">{category.upper()} · {topic} · LIVE VISUAL</text>{foreground}<text x="70" y="1818" fill="#64748B" font-size="18" font-family="JetBrains Mono,monospace">ASSET {index+1:04d}  /  {category.upper()}  /  v2.5</text><circle cx="965" cy="1810" r="8" fill="{accent}" filter="{glow}"/></svg>"""
'''
s = s[:a] + new_svg + s[b:]
# Replace the intentionally generic Lottie function with distinct animated semantic primitives.
a = s.index('def lottie(')
b = s.index('\ndef main(', a)
new_lottie = r'''def lottie(slug: str, index: int) -> dict:
    accent = [0.13, 0.83, 0.93, 1] if index % 3 else [0.20, 0.83, 0.60, 1]
    accent2 = [0.66, 0.33, 0.96, 1]
    kind = slug.split('_')[0]
    def shape_layer(name, shapes, position=None, scale=None):
        return {"ddd":0,"ind":len(name)+index+1,"ty":4,"nm":name,"sr":1,"ip":0,"op":60,"st":0,"ks":{"o":{"a":0,"k":100},"r":{"a":1,"k":[{"t":0,"s":[0],"e":[360]},{"t":60,"s":[360]}]},"p":{"a":0,"k":position or [64,64,0]},"a":{"a":0,"k":[0,0,0]},"s":{"a":1,"k":[{"t":0,"s":scale or [70,70,100],"e":[110,110,100]},{"t":30,"s":[110,110,100],"e":scale or [70,70,100]},{"t":60,"s":scale or [70,70,100]}]}},"shapes":shapes}
    stroke = {"ty":"st","c":{"a":0,"k":accent},"o":{"a":0,"k":100},"w":{"a":0,"k":5},"lc":2,"lj":2,"nm":"neon_stroke"}
    ellipse = {"ty":"el","p":{"a":0,"k":[0,0]},"s":{"a":0,"k":[52,52]},"nm":"pulse_node"}
    line = {"ty":"rc","d":1,"p":{"a":0,"k":[0,0]},"s":{"a":0,"k":[78,10]},"r":{"a":0,"k":5},"nm":"data_packet"}
    layers = [shape_layer(f"{kind}_core", [ellipse, stroke])]
    for i in range(3):
        layers.append(shape_layer(f"packet_{i+1}", [line, {"ty":"st","c":{"a":0,"k":accent2},"o":{"a":0,"k":100},"w":{"a":0,"k":3},"lc":2,"lj":2}], position=[28+i*36, 64, 0], scale=[45,45,100]))
    return {"v":"5.7.4","fr":30,"ip":0,"op":60,"w":128,"h":128,"ddd":0,"nm":f"NanoPro {slug_label(slug)}","assets":[],"layers":layers,"meta":{"generator":"NanoPro Reel Maker v2.5","tags":["data_engineering",slug,"animated_packets","neon_ui"],"supports_seek_frame":True,"semantic_type":"packet_flow" if 'packet' in slug or 'stream' in slug else 'state_motion"}}
'''
s = s[:a] + new_lottie + s[b:]
p.write_text(s)
print('upgraded generator')
