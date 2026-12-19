"""Topic-agnostic 3D visual models for NanoPro Reel Maker.

Renderers consume scene data, never topic-specific copy. They share a permissive
schema: title/subtitle, nodes/items/steps/stages, edges/connections, and optional
labels, metrics, status, version, narration. Contract: scene, frame, fps, size.
"""
from __future__ import annotations

import math
from typing import Any, Dict, List, Mapping, Sequence, Tuple

from PIL import Image, ImageDraw, ImageFont

MICROSERVICES_MESH_MODEL = "3d_microservices_mesh"
KUBERNETES_CLUSTER_MODEL = "3d_kubernetes_cluster"
API_REQUEST_JOURNEY_MODEL = "3d_api_request_journey"
DEPLOYMENT_ROLLING_MODEL = "3d_deployment_rolling"
FAILURE_CASCADE_MODEL = "3d_failure_cascade"
AI_AGENT_WORKFLOW_MODEL = "3d_ai_agent_workflow"
EVENT_STREAM_MODEL = "3d_event_stream"
AUTHENTICATION_FLOW_MODEL = "3d_authentication_flow"
CACHE_HIERARCHY_MODEL = "3d_cache_hierarchy"
BACKUP_RECOVERY_MODEL = "3d_backup_recovery"
ML_TRAINING_PIPELINE_MODEL = "3d_ml_training_pipeline"

PALETTES = {
    MICROSERVICES_MESH_MODEL: (56, 189, 248),
    KUBERNETES_CLUSTER_MODEL: (99, 102, 241),
    API_REQUEST_JOURNEY_MODEL: (34, 211, 238),
    DEPLOYMENT_ROLLING_MODEL: (74, 222, 128),
    FAILURE_CASCADE_MODEL: (248, 113, 113),
    AI_AGENT_WORKFLOW_MODEL: (192, 132, 252),
    EVENT_STREAM_MODEL: (45, 212, 191),
    AUTHENTICATION_FLOW_MODEL: (96, 165, 250),
    CACHE_HIERARCHY_MODEL: (251, 191, 36),
    BACKUP_RECOVERY_MODEL: (74, 222, 128),
    ML_TRAINING_PIPELINE_MODEL: (244, 114, 182),
}


def _font(size: int, bold: bool = False):
    for name in (("DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"), "LiberationSans-Regular.ttf"):
        try:
            return ImageFont.truetype(name, max(9, size))
        except OSError:
            pass
    return ImageFont.load_default()


def _text(value: Any, default: str = "") -> str:
    if isinstance(value, Mapping):
        value = value.get("label") or value.get("name") or value.get("title") or value.get("text") or value.get("id")
    out = " ".join(str(value if value is not None else default).split())
    return out[:46]


def _nodes(scene: Mapping[str, Any]) -> List[Dict[str, Any]]:
    flow = scene.get("data_flow") if isinstance(scene.get("data_flow"), Mapping) else {}
    raw = scene.get("nodes") or flow.get("nodes") or scene.get("items") or scene.get("steps") or scene.get("stages") or scene.get("tiers") or scene.get("events") or scene.get("components") or scene.get("services") or scene.get("labels") or scene.get("blocks") or []
    if isinstance(raw, str):
        raw = [x.strip() for x in raw.split(",") if x.strip()]
    result = []
    for i, obj in enumerate(raw if isinstance(raw, Sequence) else []):
        if i >= 9:
            break
        d = dict(obj) if isinstance(obj, Mapping) else {"label": obj}
        d.setdefault("id", str(i))
        d["label"] = _text(d, f"Step {i + 1}") or f"Step {i + 1}"
        result.append(d)
    if not result:
        result = [{"id": str(i), "label": x} for i, x in enumerate(("Input", "Process", "Output"))]
    return result


def _edges(scene: Mapping[str, Any], nodes: List[Dict[str, Any]], sequential: bool = False) -> List[Tuple[int, int, str]]:
    flow = scene.get("data_flow") if isinstance(scene.get("data_flow"), Mapping) else {}
    raw = scene.get("edges") or flow.get("edges") or scene.get("connections") or scene.get("links") or []
    ids = {str(n.get("id", i)): i for i, n in enumerate(nodes)}
    ids.update({str(n["label"]): i for i, n in enumerate(nodes)})
    out = []
    for edge in raw if isinstance(raw, list) else []:
        if isinstance(edge, Mapping):
            a, b, label = edge.get("from", edge.get("source")), edge.get("to", edge.get("target")), _text(edge.get("label") or edge.get("action"))
        elif isinstance(edge, (list, tuple)) and len(edge) >= 2:
            a, b, label = edge[0], edge[1], _text(edge[2]) if len(edge) > 2 else ""
        else:
            continue
        ia, ib = ids.get(str(a)), ids.get(str(b))
        if ia is not None and ib is not None and ia != ib:
            out.append((ia, ib, label))
    if not out and sequential:
        out = [(i, i + 1, "") for i in range(len(nodes) - 1)]
    return out


def _canvas(scene: Mapping[str, Any], frame: int, fps: float, size: Tuple[int, int], model: str):
    w, h = max(240, int(size[0])), max(320, int(size[1]))
    accent = PALETTES[model]
    raw = scene.get("accent") or scene.get("accent_color")
    if isinstance(raw, str) and raw.startswith("#") and len(raw) == 7:
        try: accent = tuple(int(raw[i:i+2], 16) for i in (1, 3, 5))
        except ValueError: pass
    elif isinstance(raw, (list, tuple)) and len(raw) >= 3:
        try: accent = tuple(max(0, min(255, int(x))) for x in raw[:3])
        except (ValueError, TypeError): pass
    img = Image.new("RGB", (w, h), (7, 12, 24)); d = ImageDraw.Draw(img)
    for r in range(14, 0, -1):
        alpha = (15-r) / 14
        col = tuple(int(7 + c * alpha * .13) for c in accent)
        d.ellipse((w*.5-r*w*.075, h*.44-r*h*.04, w*.5+r*w*.075, h*.44+r*h*.04), fill=col)
    title = _text(scene.get("title") or scene.get("topic"), model.replace("3d_", "").replace("_", " ").title())
    d.text((w*.08, h*.075), title, font=_font(max(13, int(h*.027)), True), fill=(241,245,249))
    subtitle = _text(scene.get("subtitle") or scene.get("description"), "")
    if subtitle:
        d.text((w*.08, h*.115), subtitle[:65], font=_font(max(9, int(h*.014))), fill=(148,163,184))
    d.line((w*.08,h*.155,w*.92,h*.155), fill=tuple(int(c*.45) for c in accent), width=max(1,int(w*.002)))
    return img, d, w, h, accent, max(0, int(frame))/max(1.0, float(fps))


def _node(d, x, y, label, accent, w, h, active=True, meta=""):
    ww, hh = w*.215, h*.073
    shade = .31 if active else .15
    fill = tuple(int(c*shade) for c in accent)
    d.polygon([(x-ww/2+w*.012,y-hh/2),(x+ww/2+w*.012,y-hh/2-h*.013),(x+ww/2+w*.012,y+hh/2-h*.013),(x-ww/2+w*.012,y+hh/2)], fill=tuple(int(c*.55) for c in fill), outline=accent)
    d.rounded_rectangle((x-ww/2,y-hh/2,x+ww/2,y+hh/2), radius=max(5,int(h*.012)), fill=fill, outline=accent, width=max(1,int(w*.002)))
    fs=max(9,int(h*.016)); label=_text(label, "Node")
    while fs>9 and d.textlength(label,font=_font(fs,True))>ww*.86: fs-=1
    d.text((x,y-(hh*.08 if meta else 0)),label,anchor="mm",font=_font(fs,True),fill=(241,245,249))
    if meta:
        d.text((x,y+hh*.26),_text(meta)[:26],anchor="mm",font=_font(max(8,int(h*.011))),fill=(148,163,184))
    return (x,y)


def _line(d, a, b, accent, t, i=0, label="", w=2):
    x1,y1=a; x2,y2=b
    d.line((x1,y1,x2,y2), fill=tuple(int(c*.48) for c in accent), width=w)
    q=(t*.48+i*.17)%1
    px,py=x1+(x2-x1)*q,y1+(y2-y1)*q
    rr=max(3,int(w*2.1)); d.ellipse((px-rr,py-rr,px+rr,py+rr),fill=accent)
    if label:
        d.text(((x1+x2)/2,(y1+y2)/2-hh_offset(w)),_text(label)[:18],anchor="mm",font=_font(max(8,w*5)),fill=(148,163,184))


def hh_offset(width):
    return width * 4


def _finish(img, d, scene, accent, w, h):
    footer = _text(scene.get("metric") or scene.get("status") or scene.get("takeaway"), "NANOPRO · DYNAMIC SCENE")
    d.rounded_rectangle((w*.08,h*.86,w*.92,h*.915), radius=max(5,int(h*.012)), fill=(14,24,40), outline=tuple(int(c*.45) for c in accent), width=1)
    d.text((w*.5,h*.887),footer[:54],anchor="mm",font=_font(max(9,int(h*.014)),True),fill=accent)
    return img


def render_3d_microservices_mesh(scene, frame, fps, size):
    img,d,w,h,a,t=_canvas(scene,frame,fps,size,MICROSERVICES_MESH_MODEL); ns=_nodes(scene); n=len(ns); cx,cy=w*.5,h*.51; rx,ry=w*.35,h*.245
    pts=[]
    for i,node in enumerate(ns):
        ang=-math.pi/2+2*math.pi*i/n; pts.append((cx+rx*math.cos(ang),cy+ry*math.sin(ang)))
    edges=_edges(scene,ns)
    if not edges: edges=[(0,i,"") for i in range(1,n)]
    for i,j,label in edges: _line(d,pts[i],pts[j],a,t,i,label,max(2,int(w*.002)))
    for i,(p,node) in enumerate(zip(pts,ns)):_node(d,*p,node["label"],a,w,h,i==int(t*2)%n,node.get("status") or node.get("metric",""))
    return _finish(img,d,scene,a,w,h)


def render_3d_kubernetes_cluster(scene, frame, fps, size):
    img,d,w,h,a,t=_canvas(scene,frame,fps,size,KUBERNETES_CLUSTER_MODEL); ns=_nodes(scene); groups=scene.get("groups") or scene.get("nodesets") or []
    cols=min(3,max(1,math.ceil(len(ns)/3))); rows=math.ceil(len(ns)/cols); points=[]
    for i,node in enumerate(ns):
        r,c=divmod(i,cols); x=w*(.5+(c-(cols-1)/2)*.29); y=h*(.39+r*.14); points.append(_node(d,x,y,node["label"],a,w,h,i<=int(t*2)%len(ns),node.get("replicas") or node.get("status") or "POD"))
    # Cluster boundary and vertical connector stems imply node/pod hierarchy.
    x0,x1=w*.12,w*.88; y0,y1=h*.30,min(h*.77,h*(.39+rows*.14))
    d.rounded_rectangle((x0,y0,x1,y1),radius=int(w*.035),outline=tuple(int(c*.45) for c in a),width=max(1,int(w*.002)))
    d.text((x0+w*.025,y0+h*.015),_text(scene.get("cluster") or scene.get("namespace"),"CLUSTER / NAMESPACE"),font=_font(max(9,int(h*.013)),True),fill=a)
    for i,p in enumerate(points):
        if i>=cols: d.line((p[0],y0+h*.02,p[0],p[1]-h*.04),fill=tuple(int(c*.40) for c in a),width=2)
    return _finish(img,d,scene,a,w,h)


def render_3d_api_request_journey(scene, frame, fps, size):
    img,d,w,h,a,t=_canvas(scene,frame,fps,size,API_REQUEST_JOURNEY_MODEL); ns=_nodes(scene); edges=_edges(scene,ns,sequential=True); n=len(ns); pts=[]
    for i,node in enumerate(ns):
        x=w*(.18+.64*i/max(1,n-1)); y=h*(.42 + (.045 if i%2 else -.025)); pts.append(_node(d,x,y,node["label"],a,w,h,i<=int(t*2)%n,node.get("latency") or node.get("status") or ""))
    for i,j,label in edges:_line(d,pts[i],pts[j],a,t,i,label or (scene.get("method") if i==0 else ""),max(2,int(w*.0025)))
    d.text((w*.09,h*.66),_text(scene.get("method") or scene.get("request") or "REQUEST"),font=_font(max(10,int(h*.018)),True),fill=a)
    d.text((w*.91,h*.66),_text(scene.get("response") or scene.get("result") or "RESPONSE"),anchor="ra",font=_font(max(10,int(h*.018)),True),fill=(74,222,128))
    return _finish(img,d,scene,a,w,h)


def render_3d_deployment_rolling(scene, frame, fps, size):
    img,d,w,h,a,t=_canvas(scene,frame,fps,size,DEPLOYMENT_ROLLING_MODEL); ns=_nodes(scene); n=len(ns); x0,x1=w*.15,w*.85; y=h*.49
    d.line((x0,y,x1,y),fill=tuple(int(c*.40) for c in a),width=max(2,int(w*.004)))
    progress=(t*.24)%1.0; d.line((x0,y,x0+(x1-x0)*progress,y),fill=a,width=max(3,int(w*.007)))
    for i,node in enumerate(ns):
        x=x0+(x1-x0)*i/max(1,n-1); active=i<=int(progress*max(1,n-1)); _node(d,x,y,node["label"],(74,222,128) if active else a,w,h,active,node.get("version") or node.get("status") or f"{int((i+1)/n*100)}%")
        d.text((x,y+h*.065),_text(node.get("replicas") or node.get("metric") or ""),anchor="mm",font=_font(max(8,int(h*.011))),fill=(148,163,184))
    d.text((x0,y+h*.15),_text(scene.get("from_version") or scene.get("old_version"),"CURRENT"),font=_font(max(9,int(h*.013))),fill=(148,163,184))
    d.text((x1,y+h*.15),_text(scene.get("to_version") or scene.get("new_version"),"TARGET"),anchor="ra",font=_font(max(9,int(h*.013))),fill=a)
    return _finish(img,d,scene,a,w,h)


def render_3d_failure_cascade(scene, frame, fps, size):
    img,d,w,h,a,t=_canvas(scene,frame,fps,size,FAILURE_CASCADE_MODEL); ns=_nodes(scene); edges=_edges(scene,ns,sequential=True); n=len(ns); pts=[]
    cols=min(3,n); rows=math.ceil(n/cols)
    for i,node in enumerate(ns):
        r,c=divmod(i,cols); x=w*(.23+c*.27); y=h*(.37+r*.17); pts.append((x,y))
    for i,j,label in edges:_line(d,pts[i],pts[j],a,t,i,label,max(2,int(w*.0025)))
    root=int(scene.get("failure_index",0) or 0); severity=set(scene.get("affected_nodes",[]) if isinstance(scene.get("affected_nodes"),list) else [])
    for i,(p,node) in enumerate(zip(pts,ns)):
        impacted=i==root or str(node["id"]) in severity or i in severity or (i>root and t>.6)
        color=(248,113,113) if impacted else (74,222,128)
        _node(d,*p,node["label"],color,w,h,impacted,node.get("status") or node.get("impact") or "")
    d.text((w*.10,h*.73),_text(scene.get("recovery") or scene.get("mitigation") or scene.get("takeaway"),"Detect → contain → recover"),font=_font(max(9,int(h*.014))),fill=(226,232,240))
    return _finish(img,d,scene,a,w,h)


def render_3d_ai_agent_workflow(scene, frame, fps, size):
    img,d,w,h,a,t=_canvas(scene,frame,fps,size,AI_AGENT_WORKFLOW_MODEL); ns=_nodes(scene); edges=_edges(scene,ns,sequential=True); n=len(ns); cx,cy=w*.5,h*.51; rx,ry=w*.34,h*.22; pts=[]
    for i,node in enumerate(ns):
        ang=-math.pi/2+2*math.pi*i/n; pts.append((cx+rx*math.cos(ang),cy+ry*math.sin(ang)))
    for i,j,label in edges:_line(d,pts[i],pts[j],a,t,i,label,max(2,int(w*.002)))
    for i,(p,node) in enumerate(zip(pts,ns)):_node(d,*p,node["label"],a,w,h,i==int(t*2)%n,node.get("tool") or node.get("role") or node.get("output",""))
    d.ellipse((cx-w*.065,cy-h*.035,cx+w*.065,cy+h*.035),fill=tuple(int(c*.28) for c in a),outline=a,width=max(2,int(w*.003)))
    d.text((cx,cy),_text(scene.get("agent") or "AGENT"),anchor="mm",font=_font(max(9,int(h*.014)),True),fill=(241,245,249))
    return _finish(img,d,scene,a,w,h)


# New focused 3D layouts share a small extruded-card primitive but keep distinct
# composition and animation so the model choice changes the visual meaning.
def _iso_card(d, cx, cy, bw, bh, label, meta, accent, active=True):
    left, right = cx - bw / 2, cx + bw / 2
    top, bottom = cy - bh / 2, cy + bh / 2
    depth = max(4, int(bh * .16))
    front = tuple(int(c * (.30 if active else .16)) for c in accent)
    side = tuple(int(c * (.48 if active else .26)) for c in accent)
    top_color = tuple(min(255, int(c * (.68 if active else .40) + 22)) for c in accent)
    d.polygon([(left, top), (left + depth, top - depth), (right + depth, top - depth), (right, top)], fill=top_color, outline=accent)
    d.polygon([(right, top), (right + depth, top - depth), (right + depth, bottom - depth), (right, bottom)], fill=side, outline=accent)
    d.rounded_rectangle((left, top, right, bottom), radius=max(4, int(bh * .10)), fill=front, outline=accent, width=max(1, int(bw * .012)))
    text = _text(label, "Stage")
    fs = max(8, int(bh * .27))
    while fs > 8 and d.textlength(text, font=_font(fs, True)) > bw * .86:
        fs -= 1
    d.text((cx, cy - (bh * .11 if meta else 0)), text, anchor="mm", font=_font(fs, True), fill=(241, 245, 249))
    if meta:
        detail = _text(meta)[:22]
        d.text((cx, cy + bh * .24), detail, anchor="mm", font=_font(max(8, int(bh * .17)), False), fill=(203, 213, 225))
    return (cx, cy)


def render_3d_event_stream(scene, frame, fps, size):
    img, d, w, h, accent, t = _canvas(scene, frame, fps, size, EVENT_STREAM_MODEL)
    ns = _nodes(scene)
    lanes = min(3, len(ns))
    grouped = [ns[i::lanes] for i in range(lanes)]
    for row, events in enumerate(grouped):
        y = h * (.34 + row * .17)
        d.rounded_rectangle((w * .09, y - h * .055, w * .91, y + h * .055), radius=max(6, int(h * .018)), fill=(10, 22, 38), outline=tuple(int(c * .42) for c in accent), width=max(1, int(w * .002)))
        d.text((w * .12, y - h * .045), _text(events[0].get("partition") or events[0].get("lane"), f"Partition {row + 1}"), font=_font(max(8, int(h * .011)), True), fill=accent)
        d.line((w * .16, y + h * .018, w * .87, y + h * .018), fill=tuple(int(c * .35) for c in accent), width=max(1, int(w * .002)))
        cols = len(events)
        for col, node in enumerate(events):
            x = w * (.21 + .62 * col / max(1, cols - 1))
            active = (col == int(t * 1.6 + row) % cols)
            _iso_card(d, x, y, w * min(.23, .72 / cols), h * .054, node["label"], node.get("offset") or node.get("status") or node.get("event_type", ""), accent, active)
        packet_x = w * (.17 + .70 * ((t * .36 + row * .22) % 1.0))
        py = y + h * .018
        r = max(3, int(w * .008))
        d.polygon([(packet_x, py-r), (packet_x+r, py), (packet_x, py+r), (packet_x-r, py)], fill=accent)
    return _finish(img, d, scene, accent, w, h)


def render_3d_authentication_flow(scene, frame, fps, size):
    img, d, w, h, accent, t = _canvas(scene, frame, fps, size, AUTHENTICATION_FLOW_MODEL)
    ns = _nodes(scene)[:6]
    n = len(ns)
    y = h * .50
    points = []
    bw = w * min(.19, .79 / n)
    for i, node in enumerate(ns):
        x = w * (.12 + .76 * i / max(1, n - 1))
        points.append((x, y))
    for i, (x, _) in enumerate(points[:-1]):
        nx = points[i+1][0]
        d.line((x + bw * .48, y, nx - bw * .48, y), fill=tuple(int(c * .44) for c in accent), width=max(2, int(w * .003)))
        q = (t * .42 + i * .19) % 1.0
        px = x + bw * .48 + (nx - x - bw * .96) * q
        r = max(3, int(w * .009))
        d.polygon([(px, y-r), (px+r, y), (px, y+r), (px-r, y)], fill=accent)
    for i, (node, (x, _)) in enumerate(zip(ns, points)):
        meta = node.get("role") or node.get("scope") or node.get("status") or node.get("token_type", "")
        _iso_card(d, x, y, bw, h * .10, node["label"], meta, accent, i == int(t * 1.8) % n)
    d.rounded_rectangle((w*.17, h*.69, w*.83, h*.755), radius=max(5, int(h*.014)), fill=(12, 25, 43), outline=tuple(int(c*.48) for c in accent), width=1)
    d.text((w*.5, h*.722), _text(scene.get("credential") or scene.get("token") or scene.get("policy") or scene.get("result"), "Identity · policy · access"), anchor="mm", font=_font(max(9, int(h*.014)), True), fill=accent)
    return _finish(img, d, scene, accent, w, h)


def render_3d_cache_hierarchy(scene, frame, fps, size):
    img, d, w, h, accent, t = _canvas(scene, frame, fps, size, CACHE_HIERARCHY_MODEL)
    ns = _nodes(scene)[:6]
    n = len(ns)
    x0 = w * .5
    for i, node in enumerate(ns):
        y = h * (.29 + .085 * i)
        shift = w * (.045 if i % 2 else -.045)
        cx = x0 + shift
        label = node["label"]
        meta = node.get("hit_rate") or node.get("hit_ratio") or node.get("status") or node.get("metric") or node.get("latency", "")
        if isinstance(meta, (int, float)) and "rate" in str(node).lower():
            meta = f"{float(meta):.0%} hit"
        _iso_card(d, cx, y, w*.62, h*.065, label, meta, accent, i == int(t * 1.5) % n)
        if i < n - 1:
            next_y = h * (.29 + .085 * (i+1))
            d.line((cx, y+h*.043, x0-w*.025, (y+next_y)/2), fill=tuple(int(c*.48) for c in accent), width=max(2, int(w*.002)))
            pulse = (t*.52 + i*.27) % 1.0
            py = y+h*.043 + (next_y-y-h*.043)*pulse
            r = max(3, int(w*.008))
            d.ellipse((x0-w*.025-r, py-r, x0-w*.025+r, py+r), fill=accent)
    d.text((w*.5, h*.80), _text(scene.get("request") or scene.get("cache_policy") or scene.get("metric"), "Lookup · hit or fetch"), anchor="mm", font=_font(max(9, int(h*.014)), True), fill=accent)
    return _finish(img, d, scene, accent, w, h)


def render_3d_backup_recovery(scene, frame, fps, size):
    img, d, w, h, accent, t = _canvas(scene, frame, fps, size, BACKUP_RECOVERY_MODEL)
    ns = _nodes(scene)[:8]
    half = max(1, (len(ns) + 1) // 2)
    left_nodes = ns[:half]
    right_nodes = ns[half:]
    left_x, right_x = w*.28, w*.72
    d.rounded_rectangle((w*.09, h*.25, w*.47, h*.78), radius=max(8,int(w*.025)), fill=(12,22,37), outline=tuple(int(c*.38) for c in accent), width=2)
    d.rounded_rectangle((w*.53, h*.25, w*.91, h*.78), radius=max(8,int(w*.025)), fill=(12,22,37), outline=tuple(int(c*.38) for c in accent), width=2)
    d.text((left_x, h*.275), _text(scene.get("source_name") or "Primary"), anchor="mm", font=_font(max(9,int(h*.014)), True), fill=accent)
    d.text((right_x, h*.275), _text(scene.get("backup_target") or scene.get("recovery_site") or "Recovery copy"), anchor="mm", font=_font(max(9,int(h*.014)), True), fill=accent)
    rows = max(len(left_nodes), len(right_nodes), 1)
    for i in range(rows):
        y = h*(.38 + .32*i/max(1, rows-1))
        source = left_nodes[i] if i < len(left_nodes) else left_nodes[-1]
        target = right_nodes[i] if i < len(right_nodes) else None
        source_meta = source.get("snapshot") or source.get("status") or source.get("timestamp") or source.get("metric", "")
        target_label = target["label"] if target else _text(source.get("backup") or source.get("replica") or f"{source['label']} copy")
        target_meta = (target.get("restore_point") or target.get("status") or target.get("metric", "")) if target else (scene.get("restore_point") or "Snapshot")
        _iso_card(d, left_x, y, w*.29, h*.075, source["label"], source_meta, accent, i == int(t*1.5)%rows)
        _iso_card(d, right_x, y, w*.29, h*.075, target_label, target_meta, (74,222,128), (i <= int((t*.8+0.2)*rows)))
        d.line((left_x+w*.15, y, right_x-w*.15, y), fill=tuple(int(c*.42) for c in accent), width=max(2,int(w*.002)))
        q=(t*.32+i*.23)%1.0; px=left_x+w*.15+(right_x-left_x-w*.30)*q; r=max(3,int(w*.008))
        d.ellipse((px-r,y-r,px+r,y+r),fill=accent)
    d.text((w*.5,h*.79), _text(scene.get("recovery_objective") or scene.get("rpo") or scene.get("takeaway"), "Replicate · restore · verify"), anchor="mm", font=_font(max(9,int(h*.014)),True), fill=(187,247,208))
    return _finish(img, d, scene, accent, w, h)


def render_3d_ml_training_pipeline(scene, frame, fps, size):
    img, d, w, h, accent, t = _canvas(scene, frame, fps, size, ML_TRAINING_PIPELINE_MODEL)
    ns = _nodes(scene)[:6]
    points = []
    for i, node in enumerate(ns):
        row, col = divmod(i, 3)
        if row == 1:
            col = 2-col
        x = w*(.21 + .29*col)
        y = h*(.37 + .22*row)
        points.append((x,y))
    edges = _edges(scene, ns, sequential=True)
    for i,j,label in edges:
        if i < len(points) and j < len(points):
            _line(d, points[i], points[j], accent, t, i, label, max(2,int(w*.0025)))
    for i, (node, (x,y)) in enumerate(zip(ns, points)):
        meta = node.get("accuracy") or node.get("loss") or node.get("epoch") or node.get("metric") or node.get("status", "")
        _iso_card(d, x, y, w*.245, h*.085, node["label"], meta, accent, i == int(t*1.4)%len(ns))
    progress = scene.get("training_progress", scene.get("progress", (t*.16)%1.0))
    try:
        progress = max(0.0, min(1.0, float(progress)))
    except (TypeError, ValueError):
        progress = (t*.16)%1.0
    x0, x1, gy = w*.15, w*.85, h*.75
    d.rounded_rectangle((x0,gy,x1,gy+h*.025),radius=max(3,int(h*.008)),fill=(18,31,48),outline=tuple(int(c*.45) for c in accent),width=1)
    d.rounded_rectangle((x0,gy,x0+(x1-x0)*progress,gy+h*.025),radius=max(3,int(h*.008)),fill=accent)
    d.text((w*.5,gy+h*.055), _text(scene.get("epoch") or scene.get("validation_metric") or scene.get("metric") or "Training · evaluation"), anchor="mm", font=_font(max(9,int(h*.013)),True), fill=accent)
    return _finish(img, d, scene, accent, w, h)
