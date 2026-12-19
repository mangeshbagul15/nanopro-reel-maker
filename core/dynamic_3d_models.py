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
VECTOR_SEARCH_PIPELINE_MODEL = "3d_vector_search_pipeline"
DISTRIBUTED_CONSENSUS_MODEL = "3d_distributed_consensus"
DATABASE_TRANSACTION_MODEL = "3d_database_transaction"
OBSERVABILITY_TRACE_MODEL = "3d_observability_trace"
COST_OPTIMIZATION_MODEL = "3d_cost_optimization"
PROMPT_TO_PRODUCT_HERO_MODEL = "prompt_to_product_hero"
INTEGRATION_ECOSYSTEM_HERO_MODEL = "integration_ecosystem_hero"
LIVE_PRODUCT_DASHBOARD_HERO_MODEL = "live_product_dashboard_hero"
TRUST_COMPLIANCE_PROOF_HERO_MODEL = "trust_compliance_proof_hero"
SOFT_3D_PRODUCT_STAGE_HERO_MODEL = "soft_3d_product_stage_hero"
QUERY_PLAN_WATERFALL_MODEL = "query_plan_waterfall"
CDC_LOG_STREAM_MODEL = "cdc_log_stream"
DATA_LINEAGE_GRAPH_MODEL = "data_lineage_graph"
RETRY_BACKOFF_TIMELINE_MODEL = "retry_backoff_timeline"
RAG_VECTOR_SPACE_MODEL = "rag_vector_space"
AGENT_TOOL_TRACE_MODEL = "agent_tool_trace"
PARTITION_SKEW_VISUALIZER_MODEL = "partition_skew_visualizer"
SCHEMA_EVOLUTION_DIFF_MODEL = "schema_evolution_diff"
LAYERED_3D_STACK_MODEL = "layered_3d_stack"
AUDIT_SHIELD_CARD_MODEL = "audit_shield_card"
ORBITING_METRIC_RING_MODEL = "orbiting_metric_ring"
SPLIT_DIFF_TERMINAL_MODEL = "split_diff_terminal"
VIDEO_SCRUBBER_ZOOM_MODEL = "video_scrubber_zoom"
COMMAND_PALETTE_OVERLAY_MODEL = "command_palette_overlay"
STATE_MACHINE_TRANSITION_MODEL = "state_machine_transition"
QUEUE_WORKER_FLOW_MODEL = "queue_worker_flow"
FANOUT_FANIN_DAG_MODEL = "fanout_fanin_dag"
AGENT_PLAN_EXECUTION_MODEL = "agent_plan_execution"
RAG_GROUNDING_CHAIN_MODEL = "rag_grounding_chain"
DATA_CONTRACT_VALIDATION_MODEL = "data_contract_validation"
DEPENDENCY_IMPACT_BLAST_RADIUS_MODEL = "dependency_impact_blast_radius"
DEPLOYMENT_PROGRESSIVE_DELIVERY_MODEL = "deployment_progressive_delivery"
REALTIME_BACKPRESSURE_RIVER_MODEL = "realtime_backpressure_river"
INCIDENT_TIMELINE_RECONSTRUCTION_MODEL = "incident_timeline_reconstruction"
PRIVACY_REDACTION_PIPELINE_MODEL = "privacy_redaction_pipeline"
MODEL_EVALUATION_RUBRIC_MODEL = "model_evaluation_rubric"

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
    VECTOR_SEARCH_PIPELINE_MODEL: (167, 139, 250),
    DISTRIBUTED_CONSENSUS_MODEL: (250, 204, 21),
    DATABASE_TRANSACTION_MODEL: (96, 165, 250),
    OBSERVABILITY_TRACE_MODEL: (52, 211, 153),
    COST_OPTIMIZATION_MODEL: (251, 146, 60),
    PROMPT_TO_PRODUCT_HERO_MODEL: (192, 132, 252),
    INTEGRATION_ECOSYSTEM_HERO_MODEL: (45, 212, 191),
    LIVE_PRODUCT_DASHBOARD_HERO_MODEL: (56, 189, 248),
    TRUST_COMPLIANCE_PROOF_HERO_MODEL: (96, 165, 250),
    SOFT_3D_PRODUCT_STAGE_HERO_MODEL: (251, 191, 36),
    QUERY_PLAN_WATERFALL_MODEL: (244, 114, 182),
    CDC_LOG_STREAM_MODEL: (45, 212, 191),
    DATA_LINEAGE_GRAPH_MODEL: (96, 165, 250),
    RETRY_BACKOFF_TIMELINE_MODEL: (251, 146, 60),
    RAG_VECTOR_SPACE_MODEL: (167, 139, 250),
    AGENT_TOOL_TRACE_MODEL: (192, 132, 252),
    PARTITION_SKEW_VISUALIZER_MODEL: (248, 113, 113),
    SCHEMA_EVOLUTION_DIFF_MODEL: (74, 222, 128),
    LAYERED_3D_STACK_MODEL: (56, 189, 248),
    AUDIT_SHIELD_CARD_MODEL: (74, 222, 128),
    ORBITING_METRIC_RING_MODEL: (251, 191, 36),
    SPLIT_DIFF_TERMINAL_MODEL: (192, 132, 252),
    VIDEO_SCRUBBER_ZOOM_MODEL: (34, 211, 238),
    COMMAND_PALETTE_OVERLAY_MODEL: (167, 139, 250),
    STATE_MACHINE_TRANSITION_MODEL: (129, 140, 248),
    QUEUE_WORKER_FLOW_MODEL: (45, 212, 191),
    FANOUT_FANIN_DAG_MODEL: (56, 189, 248),
    AGENT_PLAN_EXECUTION_MODEL: (192, 132, 252),
    RAG_GROUNDING_CHAIN_MODEL: (167, 139, 250),
    DATA_CONTRACT_VALIDATION_MODEL: (74, 222, 128),
    DEPENDENCY_IMPACT_BLAST_RADIUS_MODEL: (248, 113, 113),
    DEPLOYMENT_PROGRESSIVE_DELIVERY_MODEL: (74, 222, 128),
    REALTIME_BACKPRESSURE_RIVER_MODEL: (45, 212, 191),
    INCIDENT_TIMELINE_RECONSTRUCTION_MODEL: (248, 113, 113),
    PRIVACY_REDACTION_PIPELINE_MODEL: (167, 139, 250),
    MODEL_EVALUATION_RUBRIC_MODEL: (251, 191, 36),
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
    raw = scene.get("nodes") or flow.get("nodes") or scene.get("items") or scene.get("steps") or scene.get("stages") or scene.get("tiers") or scene.get("events") or scene.get("spans") or scene.get("resources") or scene.get("transactions") or scene.get("retrieval_steps") or scene.get("replicas") or scene.get("components") or scene.get("services") or scene.get("labels") or scene.get("blocks") or []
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



def render_3d_vector_search_pipeline(scene, frame, fps, size):
    img, d, w, h, accent, t = _canvas(scene, frame, fps, size, VECTOR_SEARCH_PIPELINE_MODEL)
    ns = _nodes(scene)[:7]
    n = len(ns)
    points = []
    for i, node in enumerate(ns):
        x = w * (.13 + .74 * i / max(1, n - 1))
        y = h * (.42 + .045 * math.sin(i * 1.4))
        points.append((x, y))
    for i, (a, b, label) in enumerate(_edges(scene, ns, sequential=True)):
        _line(d, points[a], points[b], accent, t, i, label, max(2, int(w * .0025)))
    bw = w * min(.19, .80 / n)
    for i, (node, (x, y)) in enumerate(zip(ns, points)):
        meta = node.get("similarity") or node.get("score") or node.get("status") or node.get("kind", "")
        _iso_card(d, x, y, bw, h * .085, node["label"], meta, accent, i == int(t * 1.5) % n)
    # A small vector-space projection makes retrieval distinct from a plain flow.
    vx, vy = w * .5, h * .65
    d.ellipse((vx-w*.21, vy-h*.075, vx+w*.21, vy+h*.075), outline=tuple(int(c*.38) for c in accent), width=max(1,int(w*.002)))
    raw_vector = scene.get("embedding") or scene.get("vector") or []
    values = raw_vector if isinstance(raw_vector, (list, tuple)) else []
    for i in range(17):
        value = values[i] if i < len(values) else math.sin(i * 1.7 + .3)
        try: strength = max(.15, min(1.0, abs(float(value))))
        except (TypeError, ValueError): strength = .45
        x = w * (.32 + i * .022)
        yy = vy + h * .035 * math.sin(i * 2.1 + t * .7)
        r = max(2, int(w * (.004 + .005 * strength)))
        d.ellipse((x-r,yy-r,x+r,yy+r),fill=accent if i == int(t*3)%17 else tuple(int(c*.62) for c in accent))
    d.text((w*.5,h*.75), _text(scene.get("query") or scene.get("retrieval_metric") or scene.get("top_k"), "Nearest matches · ranked by relevance"), anchor="mm", font=_font(max(9,int(h*.013)),True), fill=accent)
    return _finish(img, d, scene, accent, w, h)


def render_3d_distributed_consensus(scene, frame, fps, size):
    img, d, w, h, accent, t = _canvas(scene, frame, fps, size, DISTRIBUTED_CONSENSUS_MODEL)
    ns = _nodes(scene)[:8]
    n = len(ns)
    cx, cy = w*.5, h*.50
    rx, ry = w*.34, h*.205
    d.ellipse((cx-rx*.72,cy-ry*.64,cx+rx*.72,cy+ry*.64),outline=tuple(int(c*.24) for c in accent),width=max(2,int(w*.003)))
    leader = str(scene.get("leader_id") or scene.get("leader") or "")
    quorum = scene.get("quorum") or scene.get("required_votes") or ""
    d.rounded_rectangle((w*.34,h*.435,w*.66,h*.565),radius=max(6,int(h*.02)),fill=tuple(int(c*.22) for c in accent),outline=accent,width=max(2,int(w*.003)))
    d.text((cx,cy-h*.018),_text(scene.get("term") or scene.get("epoch") or "Consensus"),anchor="mm",font=_font(max(9,int(h*.014)),True),fill=(241,245,249))
    d.text((cx,cy+h*.018),_text(quorum,"Quorum"),anchor="mm",font=_font(max(8,int(h*.011)),False),fill=accent)
    points=[]
    for i,node in enumerate(ns):
        angle=-math.pi/2+2*math.pi*i/n
        x,y=cx+rx*math.cos(angle),cy+ry*math.sin(angle)
        points.append((x,y))
    edges=_edges(scene,ns)
    if not edges:
        edges=[(i,(i+1)%n,"") for i in range(n)]
    for i,(a,b,label) in enumerate(edges):
        _line(d,points[a],points[b],accent,t,i,label,max(2,int(w*.002)))
    for i,(node,(x,y)) in enumerate(zip(ns,points)):
        node_id=str(node.get("id") or "")
        node_leader=node_id==leader or node["label"]==leader or str(node.get("role") or "").lower()=="leader"
        color=(250,204,21) if node_leader else accent
        meta=node.get("vote") or node.get("term") or node.get("state") or node.get("status","")
        _iso_card(d,x,y,w*.185,h*.073,node["label"],meta,color,node_leader or i==int(t*1.4)%n)
    return _finish(img,d,scene,accent,w,h)


def render_3d_database_transaction(scene, frame, fps, size):
    img, d, w, h, accent, t = _canvas(scene, frame, fps, size, DATABASE_TRANSACTION_MODEL)
    ns=_nodes(scene)[:7]
    n=len(ns)
    y=h*.43
    points=[(w*(.11+.78*i/max(1,n-1)),y) for i in range(n)]
    edges=_edges(scene,ns,sequential=True)
    for i,(a,b,label) in enumerate(edges):
        _line(d,points[a],points[b],accent,t,i,label,max(2,int(w*.0025)))
    bw=w*min(.18,.80/n)
    for i,(node,(x,cy)) in enumerate(zip(ns,points)):
        status=str(node.get("status") or node.get("action") or "").lower()
        color=(74,222,128) if any(k in status for k in ("commit","success","complete")) else ((248,113,113) if any(k in status for k in ("rollback","abort","deadlock")) else accent)
        meta=node.get("lock") or node.get("table") or node.get("isolation") or node.get("status","")
        _iso_card(d,x,cy,bw,h*.095,node["label"],meta,color,i==int(t*1.5)%n)
    locks=scene.get("locks") or scene.get("locked_rows") or []
    if isinstance(locks,str): locks=[locks]
    locks=[_text(x) for x in locks[:5]] if isinstance(locks,list) else []
    panel_y=h*.62
    d.rounded_rectangle((w*.12,panel_y,w*.88,panel_y+h*.115),radius=max(6,int(h*.015)),fill=(11,22,38),outline=tuple(int(c*.42) for c in accent),width=1)
    d.text((w*.15,panel_y+h*.024),_text(scene.get("isolation_level") or scene.get("transaction_id") or "Transaction state"),font=_font(max(9,int(h*.013)),True),fill=accent)
    lock_text=" · ".join(locks) if locks else _text(scene.get("write_set") or scene.get("resource") or "Read set · write set")
    d.text((w*.15,panel_y+h*.072),lock_text[:66],font=_font(max(8,int(h*.011))),fill=(203,213,225))
    return _finish(img,d,scene,accent,w,h)


def render_3d_observability_trace(scene, frame, fps, size):
    img, d, w, h, accent, t = _canvas(scene, frame, fps, size, OBSERVABILITY_TRACE_MODEL)
    spans=_nodes(scene)[:9]
    starts=[]; durations=[]
    for i,node in enumerate(spans):
        try: start=max(0.0,float(node.get("start_ms",node.get("start",i*.14))))
        except (TypeError,ValueError): start=i*.14
        try: duration=max(.03,float(node.get("duration_ms",node.get("duration",.42))))
        except (TypeError,ValueError): duration=.42
        starts.append(start);durations.append(duration)
    origin=min(starts) if starts else 0.0
    total=max(.1,max((s-origin+d for s,d in zip(starts,durations)),default=1.0))
    x0,x1=w*.27,w*.89
    d.line((x0,h*.275,x1,h*.275),fill=tuple(int(c*.4) for c in accent),width=max(1,int(w*.002)))
    for tick in range(6):
        x=x0+(x1-x0)*tick/5
        d.line((x,h*.27,x,h*.755),fill=(22,39,58),width=1)
        d.text((x,h*.252),f"{total*tick/5:.1f}",anchor="mm",font=_font(max(8,int(h*.009))),fill=(100,116,139))
    for i,(span,start,duration) in enumerate(zip(spans,starts,durations)):
        y=h*(.32+i*.048)
        label=span["label"]
        d.text((w*.10,y),label[:20],anchor="lm",font=_font(max(8,int(h*.011)),True),fill=(226,232,240))
        bx=x0+(x1-x0)*max(0,min(1,(start-origin)/total))
        bw=max(w*.035,(x1-x0)*min(.96,duration/total))
        by=y-h*.014;bh=h*.028
        active=i==int(t*1.4)%len(spans)
        shade=.40 if active else .23
        fill=tuple(int(c*shade) for c in accent)
        d.rounded_rectangle((bx,by,bx+bw,by+bh),radius=max(3,int(bh*.3)),fill=fill,outline=accent,width=max(1,int(w*.002)))
        d.polygon([(bx+bw,by),(bx+bw+w*.009,by-h*.008),(bx+bw+w*.009,by+bh-h*.008),(bx+bw,by+bh)],fill=tuple(int(c*.58) for c in accent))
        duration_label=_text(span.get("duration_ms") or span.get("duration") or "","")
        if duration_label:
            d.text((min(x1-w*.025,bx+bw+w*.012),y),duration_label[:10],anchor="lm",font=_font(max(8,int(h*.009))),fill=accent)
    return _finish(img,d,scene,accent,w,h)


def render_3d_cost_optimization(scene, frame, fps, size):
    img, d, w, h, accent, t = _canvas(scene, frame, fps, size, COST_OPTIMIZATION_MODEL)
    resources=_nodes(scene)[:8]
    values=[]
    for i,node in enumerate(resources):
        raw=node.get("cost") or node.get("spend") or node.get("amount") or node.get("monthly_cost") or node.get("value")
        try: value=max(0.0,float(raw))
        except (TypeError,ValueError): value=0.0
        values.append(value)
    vmax=max(values,default=0.0)
    baseline=h*.755
    d.line((w*.10,baseline,w*.90,baseline),fill=tuple(int(c*.48) for c in accent),width=max(2,int(w*.003)))
    slot=w*.78/max(1,len(resources));bar_w=min(w*.105,slot*.58)
    for i,(node,value) in enumerate(zip(resources,values)):
        cx=w*.11+slot*(i+.5)
        ratio=(value/vmax) if vmax>0 else (1.0-.52*i/max(1,len(resources)-1))
        bar_h=h*(.12+.34*ratio)
        left,right=cx-bar_w/2,cx+bar_w/2
        top=baseline-bar_h
        depth=max(5,int(bar_w*.20))
        active=i==int(t*1.1)%len(resources)
        face=tuple(int(c*(.38 if active else .23)) for c in accent)
        side=tuple(int(c*(.56 if active else .34)) for c in accent)
        d.polygon([(left,top),(left+depth,top-depth),(right+depth,top-depth),(right,top)],fill=tuple(min(255,int(c*.72+18)) for c in accent),outline=accent)
        d.polygon([(right,top),(right+depth,top-depth),(right+depth,baseline-depth),(right,baseline)],fill=side,outline=accent)
        d.rectangle((left,top,right,baseline),fill=face,outline=accent,width=max(1,int(w*.002)))
        label=node["label"][:14]
        d.text((cx,baseline+h*.035),label,anchor="mm",font=_font(max(8,int(h*.010)),True),fill=(226,232,240))
        amount=node.get("cost_label") or node.get("formatted_cost")
        if amount is None and value>0:
            amount=f"{value:g}"
        if amount:
            d.text((cx,top-h*.018),_text(amount)[:12],anchor="mm",font=_font(max(8,int(h*.010)),True),fill=accent)
    total=scene.get("total_cost") or scene.get("monthly_spend") or scene.get("budget")
    savings=scene.get("projected_savings") or scene.get("savings")
    summary=" · ".join(x for x in (f"Spend {total}" if total is not None else "",f"Savings {savings}" if savings is not None else "") if x)
    d.text((w*.5,h*.82),_text(summary or scene.get("optimization_target") or "Spend · utilization · savings"),anchor="mm",font=_font(max(9,int(h*.013)),True),fill=accent)
    return _finish(img,d,scene,accent,w,h)


# Product hero layouts are deliberately distinct from the infrastructure cards above.
def render_prompt_to_product_hero(scene, frame, fps, size):
    img, d, w, h, accent, t = _canvas(scene, frame, fps, size, PROMPT_TO_PRODUCT_HERO_MODEL)
    ns = _nodes(scene)[:5]
    prompt = _text(scene.get("prompt") or scene.get("input") or scene.get("code") or (ns[0]["label"] if ns else "Prompt"), "Prompt")
    output = _text(scene.get("output") or scene.get("result") or (ns[-1]["label"] if ns else "Live output"), "Live output")
    d.rounded_rectangle((w*.10, h*.27, w*.90, h*.46), radius=max(8, int(h*.02)), fill=(17, 27, 48), outline=accent, width=max(2, int(w*.003)))
    d.text((w*.14, h*.31), "PROMPT", font=_font(max(9, int(h*.013)), True), fill=accent)
    d.text((w*.14, h*.375), prompt[:62], font=_font(max(12, int(h*.019)), True), fill=(241,245,249))
    d.line((w*.50, h*.49, w*.50, h*.59), fill=tuple(int(c*.55) for c in accent), width=max(2, int(w*.003)))
    pulse = (t*.55) % 1.0
    py = h*.49 + h*.10*pulse
    d.ellipse((w*.50-w*.012, py-w*.012, w*.50+w*.012, py+w*.012), fill=accent)
    d.rounded_rectangle((w*.10, h*.60, w*.90, h*.78), radius=max(8, int(h*.02)), fill=(10, 32, 39), outline=(74,222,128), width=max(2, int(w*.003)))
    d.text((w*.14, h*.64), "LIVE OUTPUT", font=_font(max(9, int(h*.013)), True), fill=(74,222,128))
    d.text((w*.14, h*.70), output[:62], font=_font(max(12, int(h*.019)), True), fill=(241,245,249))
    if ns:
        d.text((w*.10, h*.82), " · ".join(n["label"] for n in ns[:3])[:70], font=_font(max(8, int(h*.011))), fill=(148,163,184))
    return _finish(img, d, scene, accent, w, h)

def render_integration_ecosystem_hero(scene, frame, fps, size):
    img, d, w, h, accent, t = _canvas(scene, frame, fps, size, INTEGRATION_ECOSYSTEM_HERO_MODEL)
    ns = _nodes(scene)[:8]; n = len(ns); cx, cy = w*.5, h*.52
    hub = _text(scene.get("hub") or scene.get("platform") or scene.get("title"), "Platform")
    d.ellipse((cx-w*.105, cy-h*.07, cx+w*.105, cy+h*.07), fill=tuple(int(c*.30) for c in accent), outline=accent, width=max(2, int(w*.003)))
    d.text((cx, cy), hub, anchor="mm", font=_font(max(9, int(h*.014)), True), fill=(241,245,249))
    pts=[]
    for i, node in enumerate(ns):
        ang = -math.pi/2 + 2*math.pi*i/n; x, y = cx+w*.32*math.cos(ang), cy+h*.22*math.sin(ang); pts.append((x,y))
        d.line((cx,cy,x,y), fill=tuple(int(c*.45) for c in accent), width=max(2,int(w*.002)))
        q=(t*.38+i*.19)%1.0; px,py=cx+(x-cx)*q,cy+(y-cy)*q
        d.ellipse((px-w*.009,py-w*.009,px+w*.009,py+w*.009), fill=accent)
    for i,(node,(x,y)) in enumerate(zip(ns,pts)):
        _iso_card(d,x,y,w*.20,h*.075,node["label"],node.get("protocol") or node.get("status") or node.get("role", ""),accent,i==int(t*1.5)%n)
    d.text((w*.10,h*.80), _text(scene.get("integration_status") or scene.get("takeaway"), "Connected integrations · live data flow"), font=_font(max(9,int(h*.013)),True), fill=accent)
    return _finish(img,d,scene,accent,w,h)

def render_live_product_dashboard_hero(scene, frame, fps, size):
    img, d, w, h, accent, t = _canvas(scene, frame, fps, size, LIVE_PRODUCT_DASHBOARD_HERO_MODEL)
    metrics = scene.get("metrics") if isinstance(scene.get("metrics"), list) else []
    if not metrics:
        metrics = [{"label": n["label"], "value": n.get("value") or n.get("metric") or n.get("status", "—")} for n in _nodes(scene)[:4]]
    metrics = metrics[:6]
    cols = 2; rows = math.ceil(len(metrics)/cols)
    for i, metric in enumerate(metrics):
        r,c=divmod(i,cols); x0=w*(.10+c*.42); y0=h*(.28+r*.18); x1=x0+w*.34; y1=y0+h*.13
        active=i==int(t*1.3)%len(metrics); col=accent if active else tuple(int(v*.65) for v in accent)
        d.rounded_rectangle((x0,y0,x1,y1),radius=max(7,int(h*.018)),fill=(13,27,45),outline=col,width=max(1,int(w*.002)))
        d.text((x0+w*.025,y0+h*.035),_text(metric.get("label"),"Metric"),font=_font(max(8,int(h*.011)),True),fill=(148,163,184))
        d.text((x0+w*.025,y0+h*.086),_text(metric.get("value") or metric.get("display") or metric.get("status"),"—")[:18],font=_font(max(13,int(h*.021)),True),fill=col)
        d.line((x0+w*.19,y0+h*.096,x1-w*.025,y0+h*.096),fill=tuple(int(v*.35) for v in col),width=max(2,int(w*.003)))
        d.line((x0+w*.19,y0+h*.096,x0+w*.19+(x1-x0-w*.215)*((t*.2+i*.13)%1),y0+h*.096),fill=col,width=max(2,int(w*.003)))
    d.text((w*.10,h*.81),_text(scene.get("dashboard_status") or scene.get("status") or scene.get("takeaway"),"Live product telemetry"),font=_font(max(9,int(h*.013)),True),fill=accent)
    return _finish(img,d,scene,accent,w,h)

def render_trust_compliance_proof_hero(scene, frame, fps, size):
    img, d, w, h, accent, t = _canvas(scene, frame, fps, size, TRUST_COMPLIANCE_PROOF_HERO_MODEL)
    ns=_nodes(scene)[:6]; checks=scene.get("checks") or scene.get("controls") or ns
    d.rounded_rectangle((w*.10,h*.27,w*.90,h*.78),radius=max(10,int(h*.025)),fill=(11,24,42),outline=accent,width=max(2,int(w*.003)))
    d.text((w*.15,h*.32),_text(scene.get("framework") or scene.get("compliance") or scene.get("title"),"Trust & compliance"),font=_font(max(12,int(h*.018)),True),fill=(241,245,249))
    for i,item in enumerate(checks[:5]):
        label=_text(item.get("label") if isinstance(item,Mapping) else item,"Control")
        status=_text(item.get("status") or item.get("result") or item.get("role") if isinstance(item,Mapping) else "VERIFIED","VERIFIED")
        y=h*(.40+i*.075); good=not any(k in status.lower() for k in ("fail","deny","risk","open")); col=(74,222,128) if good else (248,113,113)
        d.ellipse((w*.15,y-w*.012,w*.15+w*.024,y+w*.012),fill=col)
        d.text((w*.20,y),label,anchor="lm",font=_font(max(9,int(h*.013)),True),fill=(226,232,240))
        d.text((w*.84,y),status[:16],anchor="rm",font=_font(max(8,int(h*.011)),True),fill=col)
    return _finish(img,d,scene,accent,w,h)

def render_soft_3d_product_stage_hero(scene, frame, fps, size):
    img,d,w,h,accent,t=_canvas(scene,frame,fps,size,SOFT_3D_PRODUCT_STAGE_HERO_MODEL)
    ns=_nodes(scene)[:6]; n=len(ns); cx,cy=w*.5,h*.57
    d.ellipse((w*.14,h*.70,w*.86,h*.84),fill=(20,28,45),outline=tuple(int(c*.55) for c in accent),width=max(2,int(w*.003)))
    for i,node in enumerate(ns):
        ang=-math.pi/2+2*math.pi*i/n; x=cx+w*.28*math.cos(ang); y=cy+h*.20*math.sin(ang)
        bob=h*.012*math.sin(t*1.8+i); _iso_card(d,x,y+bob,w*.22,h*.09,node["label"],node.get("status") or node.get("metric") or node.get("role", ""),accent,i==int(t*1.4)%n)
    d.ellipse((cx-w*.09,cy-h*.06,cx+w*.09,cy+h*.06),fill=tuple(int(c*.34) for c in accent),outline=accent,width=max(2,int(w*.003)))
    d.text((cx,cy),_text(scene.get("product") or scene.get("title"),"Product"),anchor="mm",font=_font(max(10,int(h*.015)),True),fill=(241,245,249))
    return _finish(img,d,scene,accent,w,h)


def render_query_plan_waterfall(scene, frame, fps, size):
    img,d,w,h,a,t=_canvas(scene,frame,fps,size,QUERY_PLAN_WATERFALL_MODEL)
    ns=_nodes(scene)[:8]; values=[]
    for i,n in enumerate(ns):
        raw=n.get("duration_ms") or n.get("duration") or n.get("time_ms") or n.get("cost") or (i+1)*12
        try: values.append(max(1.0,float(raw)))
        except (TypeError,ValueError): values.append(float(i+1)*12)
    vmax=max(values,default=1); x0,x1=w*.28,w*.88
    d.text((w*.10,h*.24),_text(scene.get("query") or scene.get("statement"),"SQL execution profile"),font=_font(max(9,int(h*.013)),True),fill=a)
    for i,(n,val) in enumerate(zip(ns,values)):
        y=h*(.31+i*.052); width=(x1-x0)*val/vmax; active=i==int(t*1.5)%len(ns)
        d.text((w*.10,y),n["label"][:22],anchor="lm",font=_font(max(8,int(h*.011)),True),fill=(226,232,240))
        d.rounded_rectangle((x0,y-h*.014,x1,y+h*.014),radius=5,fill=(18,31,48),outline=tuple(int(c*.35) for c in a))
        d.rounded_rectangle((x0,y-h*.014,x0+width,y+h*.014),radius=5,fill=a if active else tuple(int(c*.60) for c in a))
        d.text((min(x1+w*.02,x0+width+w*.012),y),_text(n.get("duration_ms") or n.get("time_ms") or f"{val:g}ms"),anchor="lm",font=_font(max(8,int(h*.010))),fill=a)
    return _finish(img,d,scene,a,w,h)

def render_cdc_log_stream(scene, frame, fps, size):
    img,d,w,h,a,t=_canvas(scene,frame,fps,size,CDC_LOG_STREAM_MODEL)
    ns=_nodes(scene)[:8]; stages=[_text(scene.get("source") or scene.get("source_db"),"Source DB"),"WAL / Redo",_text(scene.get("broker") or "Kafka / DMS"),_text(scene.get("sink") or "Sink")]
    y=h*.50; xs=[w*(.12+i*.25) for i in range(4)]
    for i,x in enumerate(xs):
        _iso_card(d,x,y,w*.19,h*.09,stages[i],"CDC",a,i==int(t*1.5)%4)
        if i<3:
            d.line((x+w*.095,y,xs[i+1]-w*.095,y),fill=tuple(int(c*.45) for c in a),width=max(2,int(w*.003)))
            q=(t*.42+i*.2)%1; px=x+w*.095+(xs[i+1]-x-w*.19)*q; d.ellipse((px-w*.01,y-w*.01,px+w*.01,y+w*.01),fill=a)
    events=scene.get("events") if isinstance(scene.get("events"),list) else ns
    for i,e in enumerate(events[:5]):
        label=_text(e.get("operation") or e.get("event") or e.get("label") if isinstance(e,Mapping) else e,"UPDATE")
        d.text((w*.12+i*w*.15,h*.70),label,anchor="mm",font=_font(max(8,int(h*.011)),True),fill=a)
    return _finish(img,d,scene,a,w,h)

def render_data_lineage_graph(scene, frame, fps, size):
    img,d,w,h,a,t=_canvas(scene,frame,fps,size,DATA_LINEAGE_GRAPH_MODEL)
    ns=_nodes(scene)[:8]; n=len(ns); pts=[]
    for i,node in enumerate(ns):
        x=w*(.14+.72*i/max(1,n-1)); y=h*(.47+.08*math.sin(i*1.7)); pts.append((x,y))
    edges=_edges(scene,ns,sequential=True)
    for i,j,label in edges:
        _line(d,pts[i],pts[j],a,t,i,label,max(2,int(w*.0025)))
    focus=str(scene.get("impact_node") or scene.get("highlight") or "")
    for i,(node,(x,y)) in enumerate(zip(ns,pts)):
        impacted=focus and (focus==str(node.get("id")) or focus.lower()==node["label"].lower())
        color=(248,113,113) if impacted else a
        _iso_card(d,x,y,w*.19,h*.085,node["label"],node.get("column") or node.get("status") or node.get("kind",""),color,impacted or i==int(t*1.5)%n)
    d.text((w*.10,h*.76),_text(scene.get("impact_summary") or scene.get("takeaway"),"Column-level impact analysis"),font=_font(max(9,int(h*.013)),True),fill=a)
    return _finish(img,d,scene,a,w,h)

def render_retry_backoff_timeline(scene, frame, fps, size):
    img,d,w,h,a,t=_canvas(scene,frame,fps,size,RETRY_BACKOFF_TIMELINE_MODEL)
    ns=_nodes(scene)[:8]; n=len(ns); x0,x1=w*.12,w*.88; y=h*.52
    d.line((x0,y,x1,y),fill=tuple(int(c*.40) for c in a),width=max(2,int(w*.003)))
    for i,node in enumerate(ns):
        x=x0+(x1-x0)*i/max(1,n-1); status=str(node.get("status") or node.get("state") or "retry")
        col=(248,113,113) if any(k in status.lower() for k in ("dead","open","fail")) else ((74,222,128) if any(k in status.lower() for k in ("success","closed","done")) else a)
        d.ellipse((x-w*.025,y-h*.025,x+w*.025,y+h*.025),fill=tuple(int(c*.25) for c in col),outline=col,width=max(2,int(w*.003)))
        d.text((x,y),str(i+1),anchor="mm",font=_font(max(9,int(h*.013)),True),fill=(241,245,249))
        d.text((x,y-h*.065 if i%2==0 else y+h*.07),node["label"][:18],anchor="mm",font=_font(max(8,int(h*.010)),True),fill=col)
        delay=node.get("delay_ms") or node.get("backoff") or node.get("wait") or ""
        if delay: d.text((x,y+h*.12),_text(delay),anchor="mm",font=_font(max(8,int(h*.010))),fill=(148,163,184))
    d.text((w*.10,h*.76),_text(scene.get("circuit_breaker") or scene.get("dead_letter_queue") or scene.get("takeaway"),"Exponential backoff · circuit state"),font=_font(max(9,int(h*.013)),True),fill=a)
    return _finish(img,d,scene,a,w,h)

def render_rag_vector_space(scene, frame, fps, size):
    img,d,w,h,a,t=_canvas(scene,frame,fps,size,RAG_VECTOR_SPACE_MODEL)
    ns=_nodes(scene)[:7]; steps=[_text(scene.get("query"),"Query"),"Chunks","Embeddings","Top-k","Rerank","Context"]
    steps=[n["label"] for n in ns] if ns else steps
    x0,x1=w*.12,w*.88; y=h*.34
    for i,label in enumerate(steps[:7]):
        x=x0+(x1-x0)*i/max(1,len(steps)-1); _iso_card(d,x,y,w*.17,h*.08,label,"RAG",a,i==int(t*1.6)%len(steps))
        if i<len(steps)-1: _line(d,(x+w*.085,y),(x1-(x1-x0)*(i+1)/max(1,len(steps)-1)-w*.085,y),a,t,i,"",max(2,int(w*.002)))
    vx,vy=w*.5,h*.65; d.ellipse((vx-w*.28,vy-h*.10,vx+w*.28,vy+h*.10),outline=tuple(int(c*.38) for c in a),width=2)
    for i in range(20):
        px=w*(.24+.028*i); py=vy+h*.065*math.sin(i*1.8+t*.8); r=max(2,int(w*(.004+.003*(i%4))))
        d.ellipse((px-r,py-r,px+r,py+r),fill=a if i==int(t*3)%20 else tuple(int(c*.58) for c in a))
    return _finish(img,d,scene,a,w,h)

def render_agent_tool_trace(scene, frame, fps, size):
    img,d,w,h,a,t=_canvas(scene,frame,fps,size,AGENT_TOOL_TRACE_MODEL)
    ns=_nodes(scene)[:8]; n=len(ns); x=w*.5
    for i,node in enumerate(ns):
        y=h*(.27+.065*i); side=-1 if i%2==0 else 1; cx=x+side*w*.20
        d.line((x,y,cx,y),fill=tuple(int(c*.42) for c in a),width=max(2,int(w*.002)))
        q=(t*.45+i*.17)%1; px=x+(cx-x)*q; d.ellipse((px-w*.008,y-w*.008,px+w*.008,y+w*.008),fill=a)
        _iso_card(d,cx,y,w*.28,h*.065,node["label"],node.get("tool") or node.get("role") or node.get("status",""),a,i==int(t*1.5)%n)
        d.ellipse((x-w*.035,y-h*.022,x+w*.035,y+h*.022),fill=tuple(int(c*.25) for c in a),outline=a)
        d.text((x,y),str(i+1),anchor="mm",font=_font(max(8,int(h*.011)),True),fill=(241,245,249))
    return _finish(img,d,scene,a,w,h)

def render_partition_skew_visualizer(scene, frame, fps, size):
    img,d,w,h,a,t=_canvas(scene,frame,fps,size,PARTITION_SKEW_VISUALIZER_MODEL)
    raw=scene.get("before") or scene.get("partitions") or _nodes(scene)[:6]
    after=scene.get("after") or scene.get("salted_partitions") or []
    def vals(items):
        out=[]
        for i,x in enumerate(items if isinstance(items,list) else []):
            value=x.get("rows") or x.get("count") or x.get("value") if isinstance(x,Mapping) else x
            try: out.append(float(value))
            except (TypeError,ValueError): out.append(float(i+1))
        return out or [9,2,2,1]
    before,post=vals(raw),vals(after); maxv=max(before+post); groups=((before,"Before skew",(248,113,113)),(post,"After salting",(74,222,128)))
    for r,(vals_,label,col) in enumerate(groups):
        y=h*(.37+r*.25); d.text((w*.10,y-h*.09),label,font=_font(max(9,int(h*.013)),True),fill=col); slot=w*.75/max(1,len(vals_))
        for i,v in enumerate(vals_):
            bh=h*.15*v/maxv; x=w*.12+slot*i+slot*.16; d.rectangle((x,y-bh,x+slot*.55,y),fill=tuple(int(c*.42) for c in col),outline=col,width=2); d.text((x+slot*.275,y+h*.03),str(i+1),anchor="mm",font=_font(max(8,int(h*.010))),fill=(203,213,225))
    return _finish(img,d,scene,a,w,h)

def render_schema_evolution_diff(scene, frame, fps, size):
    img,d,w,h,a,t=_canvas(scene,frame,fps,size,SCHEMA_EVOLUTION_DIFF_MODEL)
    left=scene.get("before_schema") or scene.get("before") or _nodes(scene)[:5]; right=scene.get("after_schema") or scene.get("after") or []
    if not right: right=[{"label":n["label"],"status":"unchanged"} for n in left if isinstance(n,Mapping)]
    d.line((w*.5,h*.25,w*.5,h*.78),fill=tuple(int(c*.42) for c in a),width=2); d.text((w*.18,h*.25),"BEFORE",anchor="mm",font=_font(max(10,int(h*.014)),True),fill=a); d.text((w*.82,h*.25),"AFTER",anchor="mm",font=_font(max(10,int(h*.014)),True),fill=a)
    for side,items in ((0,left),(1,right)):
        for i,item in enumerate(items[:7] if isinstance(items,list) else []):
            if isinstance(item, Mapping):
                label = _text(item.get("label") or item.get("name"), "column")
                status = _text(item.get("status") or item.get("change"), "unchanged")
            else:
                label, status = _text(item, "column"), "unchanged"
            low = status.lower()
            col = (248,113,113) if any(k in low for k in ("drop", "break", "remove")) else ((74,222,128) if any(k in low for k in ("add", "new", "safe")) else a)
            x = w*(.15 if side == 0 else .55); y = h*(.34+i*.058)
            d.rounded_rectangle((x,y,x+w*.30,y+h*.038), radius=4, fill=tuple(int(c*.22) for c in col), outline=col)
            d.text((x+w*.015,y+h*.019), label[:20], anchor="lm", font=_font(max(8,int(h*.010)),True), fill=(241,245,249))
            d.text((x+w*.285,y+h*.019), status[:10], anchor="rm", font=_font(max(7,int(h*.009))), fill=col)
    return _finish(img,d,scene,a,w,h)


def render_layered_3d_stack(scene, frame, fps, size):
    img,d,w,h,a,t=_canvas(scene,frame,fps,size,LAYERED_3D_STACK_MODEL)
    ns=_nodes(scene)[:7]; n=len(ns)
    for i,node in enumerate(ns):
        y=h*(.28+i*.085); x=w*(.50 + .035*math.sin(i+t*.8)); active=i==int(t*1.5)%n
        d.polygon([(w*.17,y+h*.035),(w*.83,y+h*.035),(w*.89,y),(w*.23,y)],fill=tuple(int(c*.28) for c in a),outline=a)
        _iso_card(d,x,y,w*.62,h*.075,node["label"],node.get("status") or node.get("metric") or node.get("role",""),a,active)
    d.text((w*.10,h*.80),_text(scene.get("flow_summary") or scene.get("takeaway"),"Layered flow · input to outcome"),font=_font(max(9,int(h*.013)),True),fill=a)
    return _finish(img,d,scene,a,w,h)

def render_audit_shield_card(scene, frame, fps, size):
    img,d,w,h,a,t=_canvas(scene,frame,fps,size,AUDIT_SHIELD_CARD_MODEL)
    cx,cy=w*.5,h*.48; r=min(w,h)*.16
    shield=[(cx,cy-r),(cx+r*.82,cy-r*.45),(cx+r*.70,cy+r*.48),(cx,cy+r),(cx-r*.70,cy+r*.48),(cx-r*.82,cy-r*.45)]
    d.polygon(shield,fill=tuple(int(c*.28) for c in a),outline=a)
    d.line((cx-r*.35,cy,cx-r*.06,cy+r*.25,cx+r*.42,cy-r*.28),fill=(187,247,208),width=max(3,int(w*.008)),joint="curve")
    controls=scene.get("controls") or scene.get("checks") or _nodes(scene)[:6]
    for i,item in enumerate(controls[:6] if isinstance(controls,list) else []):
        label=_text(item.get("label") or item.get("name") if isinstance(item,Mapping) else item,"Control")
        status=_text(item.get("status") or item.get("result") if isinstance(item,Mapping) else "VERIFIED","VERIFIED")
        x=w*(.16 if i%2==0 else .58); y=h*(.27+(i//2)*.22); good=not any(k in status.lower() for k in ("fail","deny","risk")); col=(74,222,128) if good else (248,113,113)
        d.rounded_rectangle((x,y,x+w*.27,y+h*.07),radius=7,fill=(13,28,43),outline=col,width=2); d.text((x+w*.02,y+h*.022),label[:18],font=_font(max(8,int(h*.010)),True),fill=(226,232,240)); d.text((x+w*.02,y+h*.050),status[:16],font=_font(max(8,int(h*.009))),fill=col)
    return _finish(img,d,scene,a,w,h)

def render_orbiting_metric_ring(scene, frame, fps, size):
    img,d,w,h,a,t=_canvas(scene,frame,fps,size,ORBITING_METRIC_RING_MODEL)
    metrics=scene.get("metrics") if isinstance(scene.get("metrics"),list) else _nodes(scene)[:6]; metrics=metrics[:6] if metrics else [{"label":"Metric","value":"—"}]
    cx,cy=w*.5,h*.52; rx,ry=w*.29,h*.22
    for ring in (1.0,.72,.45): d.ellipse((cx-rx*ring,cy-ry*ring,cx+rx*ring,cy+ry*ring),outline=tuple(int(c*.35) for c in a),width=max(1,int(w*.002)))
    d.text((cx,cy),_text(scene.get("headline") or scene.get("title"),"Performance"),anchor="mm",font=_font(max(10,int(h*.015)),True),fill=(241,245,249))
    for i,m in enumerate(metrics):
        ang=-math.pi/2+2*math.pi*i/len(metrics)+t*.35; x=cx+rx*.86*math.cos(ang); y=cy+ry*.86*math.sin(ang)
        _iso_card(d,x,y,w*.20,h*.065,_text(m.get("label") if isinstance(m,Mapping) else m,"Metric"),_text(m.get("value") or m.get("display") if isinstance(m,Mapping) else "—","—"),a,i==int(t*1.4)%len(metrics))
    return _finish(img,d,scene,a,w,h)

def render_split_diff_terminal(scene, frame, fps, size):
    img,d,w,h,a,t=_canvas(scene,frame,fps,size,SPLIT_DIFF_TERMINAL_MODEL)
    left=scene.get("before") or scene.get("left") or scene.get("old_code") or scene.get("old_query") or _nodes(scene)[:4]
    right=scene.get("after") or scene.get("right") or scene.get("new_code") or scene.get("new_query") or []
    if not right: right=[{"label":n["label"],"status":"updated"} for n in left if isinstance(n,Mapping)]
    for side,items in ((0,left),(1,right)):
        x0=w*(.09 if side==0 else .53); col=(248,113,113) if side==0 else (74,222,128); d.rounded_rectangle((x0,h*.25,x0+w*.38,h*.77),radius=8,fill=(10,19,32),outline=col,width=2); d.text((x0+w*.03,h*.29),"BEFORE" if side==0 else "AFTER",font=_font(max(9,int(h*.013)),True),fill=col)
        for i,item in enumerate(items[:8] if isinstance(items,list) else []):
            label=_text(item.get("label") or item.get("text") if isinstance(item,Mapping) else item,"line"); d.text((x0+w*.03,h*(.36+i*.048)),f"{i+1:02d}  {label[:29]}",font=_font(max(8,int(h*.010))),fill=(226,232,240))
    d.line((w*.49,h*.30,w*.49,h*.73),fill=tuple(int(c*.45) for c in a),width=2)
    return _finish(img,d,scene,a,w,h)

def render_video_scrubber_zoom(scene, frame, fps, size):
    img,d,w,h,a,t=_canvas(scene,frame,fps,size,VIDEO_SCRUBBER_ZOOM_MODEL)
    ns=_nodes(scene)[:8]; n=len(ns); x0,x1=w*.12,w*.88; y=h*.52
    d.line((x0,y,x1,y),fill=tuple(int(c*.42) for c in a),width=max(3,int(w*.004)))
    pos=(t*.55)%1; px=x0+(x1-x0)*pos; d.ellipse((px-w*.018,y-w*.018,px+w*.018,y+w*.018),fill=a)
    active=min(n-1,int(pos*n))
    for i,node in enumerate(ns):
        x=x0+(x1-x0)*i/max(1,n-1); d.ellipse((x-w*.009,y-w*.009,x+w*.009,y+w*.009),fill=a if i==active else tuple(int(c*.55) for c in a)); d.text((x,y+h*.075),node["label"][:15],anchor="mm",font=_font(max(8,int(h*.009))),fill=(203,213,225))
    d.rounded_rectangle((w*.20,h*.28,w*.80,h*.42),radius=8,fill=(12,27,43),outline=a,width=2); focused=ns[active]; d.text((w*.24,h*.32),"ZOOMED FRAME",font=_font(max(9,int(h*.012)),True),fill=a); d.text((w*.24,h*.375),_text(focused.get("detail") or focused.get("status") or focused["label"],"Frame detail"),font=_font(max(11,int(h*.017)),True),fill=(241,245,249))
    return _finish(img,d,scene,a,w,h)

def _deep_label(item, fallback):
    return _text(item.get("label") or item.get("name") or item.get("title") if isinstance(item, Mapping) else item, fallback)


def render_state_machine_transition(scene, frame, fps, size):
    img, d, w, h, a, t = _canvas(scene, frame, fps, size, STATE_MACHINE_TRANSITION_MODEL)
    states = _nodes(scene)[:7]; n = len(states); y = h * .49; x0, x1 = w * .13, w * .87
    progress = (t * .42) % 1; active = min(n - 1, int(progress * n))
    for i in range(n - 1):
        x_a = x0 + (x1-x0)*i/max(1,n-1); x_b = x0 + (x1-x0)*(i+1)/max(1,n-1)
        _line(d, (x_a+w*.08,y), (x_b-w*.08,y), a, t, i, _text(_edges(scene, states, True)[i][2]) if i < len(_edges(scene, states, True)) else "transition", max(2,int(w*.0025)))
    for i, node in enumerate(states):
        x = x0 + (x1-x0)*i/max(1,n-1); col = (74,222,128) if i < active else a
        d.ellipse((x-w*.055,y-h*.055,x+w*.055,y+h*.055), fill=tuple(int(c*.22) for c in col), outline=col, width=max(2,int(w*.004)))
        d.ellipse((x-w*.015,y-h*.015,x+w*.015,y+h*.015), fill=col)
        d.text((x,y+h*.085), node["label"][:16], anchor="mm", font=_font(max(8,int(h*.011)),True), fill=(241,245,249))
        d.text((x,y-h*.085), _text(node.get("status") or node.get("event") or f"S{i}"), anchor="mm", font=_font(max(8,int(h*.010))), fill=col)
    d.text((w*.5,h*.70), _text(scene.get("transition") or scene.get("event") or "transition", "transition"), anchor="mm", font=_font(max(10,int(h*.016)),True), fill=a)
    return _finish(img,d,scene,a,w,h)


def render_queue_worker_flow(scene, frame, fps, size):
    img, d, w, h, a, t = _canvas(scene, frame, fps, size, QUEUE_WORKER_FLOW_MODEL)
    workers = (scene.get("workers") or scene.get("consumers") or _nodes(scene)[1:5])[:4]
    queue = _text(scene.get("queue") or scene.get("topic") or "work queue", "work queue")
    qx, qy = w*.18, h*.50
    d.rounded_rectangle((w*.08,h*.39,w*.31,h*.61), radius=10, fill=(12,31,43), outline=a, width=2)
    d.text((qx,qy-h*.07), queue[:20], anchor="mm", font=_font(max(9,int(h*.014)),True), fill=(241,245,249))
    backlog = scene.get("backlog") or scene.get("queue_depth") or len(workers)*3
    d.text((qx,qy+h*.045), f"BACKLOG {str(backlog)[:12]}", anchor="mm", font=_font(max(8,int(h*.010))), fill=a)
    for i, worker in enumerate(workers):
        y = h*(.29+i*.14); x = w*.72
        _node(d,x,y,_deep_label(worker,f"Worker {i+1}"),a,w,h,i==int(t*1.8)%max(1,len(workers)),worker.get("status") or worker.get("rate") or "READY" if isinstance(worker,Mapping) else "READY")
        _line(d,(w*.31,qy),(x-w*.12,y),a,t,i,_text(worker.get("partition") or worker.get("lane") if isinstance(worker,Mapping) else "job"),max(2,int(w*.002)))
    return _finish(img,d,scene,a,w,h)


def render_fanout_fanin_dag(scene, frame, fps, size):
    img, d, w, h, a, t = _canvas(scene, frame, fps, size, FANOUT_FANIN_DAG_MODEL)
    ns = _nodes(scene)[:8]; root = ns[0]; sink = ns[-1]; branches = ns[1:-1] or ns
    rp=(w*.18,h*.49); sp=(w*.82,h*.49); points=[]
    for i,node in enumerate(branches): points.append((w*.50,h*(.27+i*.105)))
    for i,pnt in enumerate(points): _line(d,rp,pnt,a,t,i,"fanout",max(2,int(w*.002)))
    for i,pnt in enumerate(points): _line(d,pnt,sp,a,t,i+len(points),"fanin",max(2,int(w*.002)))
    _node(d,*rp,root["label"],a,w,h,True,root.get("status") or "SOURCE")
    for i,(pnt,node) in enumerate(zip(points,branches)): _node(d,*pnt,node["label"],a,w,h,i==int(t*2)%max(1,len(branches)),node.get("status") or node.get("metric") or "BRANCH")
    _node(d,*sp,sink["label"],(74,222,128),w,h,True,sink.get("status") or "JOINED")
    return _finish(img,d,scene,a,w,h)


def render_agent_plan_execution(scene, frame, fps, size):
    img, d, w, h, a, t = _canvas(scene, frame, fps, size, AGENT_PLAN_EXECUTION_MODEL)
    steps = (scene.get("plan") or scene.get("steps") or _nodes(scene))[:6]; n=len(steps); active=int(t*1.5)%max(1,n)
    d.rounded_rectangle((w*.10,h*.24,w*.90,h*.76),radius=12,fill=(10,18,34),outline=tuple(int(c*.55) for c in a),width=2)
    for i,step in enumerate(steps):
        y=h*(.32+i*.07); done=i<active; col=(74,222,128) if done else a
        d.ellipse((w*.16,y-h*.014,w*.16+h*.028,y+h*.014),fill=col)
        d.text((w*.21,y),f"{i+1:02d}",anchor="lm",font=_font(max(8,int(h*.011)),True),fill=col)
        d.text((w*.27,y),_deep_label(step,f"Plan step {i+1}")[:34],anchor="lm",font=_font(max(9,int(h*.012)),True),fill=(241,245,249))
        meta = step.get("tool") or step.get("result") or step.get("status") or "execute" if isinstance(step,Mapping) else "execute"
        d.text((w*.82,y),_text(meta)[:13],anchor="rm",font=_font(max(8,int(h*.010))),fill=col)
    d.text((w*.16,h*.69),_text(scene.get("agent") or scene.get("role") or "AGENT PLAN"),font=_font(max(9,int(h*.013)),True),fill=a)
    return _finish(img,d,scene,a,w,h)


def render_rag_grounding_chain(scene, frame, fps, size):
    img, d, w, h, a, t = _canvas(scene, frame, fps, size, RAG_GROUNDING_CHAIN_MODEL)
    ns = _nodes(scene)[:7]; n=len(ns); pts=[]
    for i,node in enumerate(ns):
        x=w*(.14+.72*i/max(1,n-1)); y=h*(.47+.06*math.sin(i*.9)); pts.append((x,y))
    for i in range(n-1): _line(d,pts[i],pts[i+1],a,t,i,_text(_edges(scene,ns,True)[i][2]) if i<len(_edges(scene,ns,True)) else "ground",max(2,int(w*.002)))
    for i,(pt,node) in enumerate(zip(pts,ns)):
        col=(74,222,128) if i<=int((t*.55%1)*n) else a
        _node(d,*pt,node["label"],col,w,h,i==int(t*1.4)%n,node.get("score") or node.get("status") or "")
    return _finish(img,d,scene,a,w,h)


def render_data_contract_validation(scene, frame, fps, size):
    img,d,w,h,a,t=_canvas(scene,frame,fps,size,DATA_CONTRACT_VALIDATION_MODEL)
    ns=_nodes(scene)[:5]; n=len(ns); x0,x1=w*.16,w*.84; y=h*.50
    for i in range(n-1): _line(d,(x0+(x1-x0)*i/max(1,n-1)+w*.09,y),(x0+(x1-x0)*(i+1)/max(1,n-1)-w*.09,y),a,t,i,"schema",max(2,int(w*.002)))
    for i,node in enumerate(ns):
        x=x0+(x1-x0)*i/max(1,n-1); status=_text(node.get("status") or node.get("result") or ("VALID" if i else "PUBLISH"))
        bad=any(k in status.lower() for k in ("fail","reject","break","invalid")); col=(248,113,113) if bad else ((74,222,128) if i<=int(t*1.3)%n else a)
        _node(d,x,y,node["label"],col,w,h,i==int(t*1.3)%n,status)
    fields=scene.get("fields") or scene.get("columns") or []
    if fields:
        d.text((w*.10,h*.70),"FIELDS  "+" · ".join(_deep_label(x,"field")[:13] for x in fields[:5]),font=_font(max(8,int(h*.011))),fill=(148,163,184))
    return _finish(img,d,scene,a,w,h)


def render_dependency_impact_blast_radius(scene, frame, fps, size):
    img,d,w,h,a,t=_canvas(scene,frame,fps,size,DEPENDENCY_IMPACT_BLAST_RADIUS_MODEL)
    ns=_nodes(scene)[:8]; n=len(ns); cx,cy=w*.50,h*.49
    for ring in (.13,.25,.37): d.ellipse((cx-w*ring,cy-h*ring*.58,cx+w*ring,cy+h*ring*.58),outline=tuple(int(c*.38) for c in a),width=2)
    for i,node in enumerate(ns):
        ang=-math.pi/2+2*math.pi*i/max(1,n); radius=.12+.24*((i+int(t*.8))%max(1,n))/max(1,n); p=(cx+w*radius*math.cos(ang),cy+h*radius*.58*math.sin(ang)); _line(d,(cx,cy),p,a,t,i,"impact",max(2,int(w*.002))); _node(d,*p,node["label"],(248,113,113) if i<=int(t*1.2)%n else a,w,h,i==int(t*1.2)%n,node.get("status") or node.get("severity") or "DEPENDENCY")
    d.ellipse((cx-w*.065,cy-h*.065,cx+w*.065,cy+h*.065),fill=tuple(int(c*.30) for c in a),outline=a,width=2); d.text((cx,cy),_text(scene.get("root") or scene.get("failure") or "ROOT"),anchor="mm",font=_font(max(9,int(h*.012)),True),fill=(241,245,249))
    return _finish(img,d,scene,a,w,h)


def render_deployment_progressive_delivery(scene, frame, fps, size):
    img,d,w,h,a,t=_canvas(scene,frame,fps,size,DEPLOYMENT_PROGRESSIVE_DELIVERY_MODEL)
    stages=(scene.get("stages") or scene.get("waves") or _nodes(scene))[:6]; n=len(stages); progress=(t*.22)%1
    d.text((w*.10,h*.25),"PROGRESSIVE DELIVERY",font=_font(max(10,int(h*.014)),True),fill=a)
    for i,stage in enumerate(stages):
        y=h*(.34+i*.075); threshold=(i+1)/max(1,n); active=progress>=threshold*.78; col=(74,222,128) if active else a
        d.rounded_rectangle((w*.15,y-h*.020,w*.85,y+h*.020),radius=5,fill=(13,28,43),outline=tuple(int(c*.40) for c in col))
        d.rounded_rectangle((w*.15,y-h*.020,w*(.15+.70*min(1,progress/threshold)),y+h*.020),radius=5,fill=tuple(int(c*.30) for c in col),outline=col)
        d.text((w*.18,y),_deep_label(stage,f"Wave {i+1}")[:25],anchor="lm",font=_font(max(8,int(h*.011)),True),fill=(241,245,249))
        d.text((w*.82,y),_text(stage.get("traffic") or stage.get("percent") or f"{int(threshold*100)}%") if isinstance(stage,Mapping) else f"{int(threshold*100)}%",anchor="rm",font=_font(max(8,int(h*.010))),fill=col)
    d.text((w*.15,h*.81),_text(scene.get("strategy") or scene.get("from_version") or "blue → green → stable"),font=_font(max(9,int(h*.013)),True),fill=(74,222,128))
    return _finish(img,d,scene,a,w,h)

def _camera_focus(d, target, t, accent, w, h, label):
    """Draw a lightweight animated camera target: push-in, hold, then pull-back."""
    x, y = target
    pulse = 1.0 + .10 * math.sin(t * 4.2)
    rr = max(9, int(min(w, h) * .035 * pulse))
    dim = tuple(int(c * .28) for c in accent)
    d.ellipse((x-rr*1.9,y-rr*1.9,x+rr*1.9,y+rr*1.9), outline=dim, width=2)
    d.ellipse((x-rr,y-rr,x+rr,y+rr), outline=accent, width=max(2,int(w*.003)))
    d.line((x-rr*1.35,y,x+rr*1.35,y), fill=accent, width=1)
    d.line((x,y-rr*1.35,x,y+rr*1.35), fill=accent, width=1)
    phase=(t*.32)%1.0
    motion="PUSH-IN" if phase < .34 else ("FOCUS HOLD" if phase < .68 else "PULL-BACK")
    d.rounded_rectangle((w*.64,h*.19,w*.91,h*.235), radius=5, fill=(9,20,36), outline=dim)
    d.text((w*.655,h*.212), f"CAM · {motion} · {label[:18]}", anchor="lm", font=_font(max(7,int(h*.009)),True), fill=accent)


def render_realtime_backpressure_river(scene, frame, fps, size):
    img,d,w,h,a,t=_canvas(scene,frame,fps,size,REALTIME_BACKPRESSURE_RIVER_MODEL)
    ns=_nodes(scene)[:5]; n=max(3,len(ns)); labels=[x["label"] for x in ns] or ["Producer","Buffer","Consumer"]
    y=h*.49; x0,x1=w*.14,w*.86
    d.rounded_rectangle((w*.10,y-h*.07,w*.90,y+h*.07),radius=int(h*.035),fill=(10,42,52),outline=a,width=2)
    for i in range(9):
        q=(t*.55+i*.12)%1; x=w*(.14+.72*q); d.rounded_rectangle((x,y-h*.018,x+w*.025,y+h*.018),radius=4,fill=a)
    pts=[]
    for i,label in enumerate(labels[:n]):
        x=x0+(x1-x0)*i/max(1,n-1); pts.append((x,h*.69)); _node(d,x,h*.69,label,a,w,h,i==int(t*1.7)%len(labels),ns[i].get("status") or ns[i].get("rate") or "LIVE")
    active=int((t*.6)%1*len(pts)); _camera_focus(d,pts[active],t,a,w,h,"packet flow")
    d.text((w*.10,h*.81),_text(scene.get("backlog") or scene.get("queue_depth") or scene.get("metric"),"BACKPRESSURE · queue depth adapting"),font=_font(max(9,int(h*.013)),True),fill=a)
    return _finish(img,d,scene,a,w,h)


def render_incident_timeline_reconstruction(scene, frame, fps, size):
    img,d,w,h,a,t=_canvas(scene,frame,fps,size,INCIDENT_TIMELINE_RECONSTRUCTION_MODEL)
    ns=_nodes(scene)[:7]; n=len(ns); y=h*.52; x0,x1=w*.12,w*.88
    d.line((x0,y,x1,y),fill=tuple(int(c*.42) for c in a),width=max(2,int(w*.004)))
    active=int((t*.48)%1*n)
    pts=[]
    for i,node in enumerate(ns):
        x=x0+(x1-x0)*i/max(1,n-1); yy=y+(h*.06 if i%2 else -h*.06); pts.append((x,yy))
        d.line((x,y,x,yy),fill=tuple(int(c*.40) for c in a),width=2)
        col=(248,113,113) if i<=active else a
        d.ellipse((x-w*.018,yy-h*.018,x+w*.018,yy+h*.018),fill=col)
        d.text((x,yy+(h*.06 if i%2 else -h*.06)),node["label"][:16],anchor="mm",font=_font(max(8,int(h*.010)),True),fill=(241,245,249))
        d.text((x,yy+(h*.085 if i%2 else -h*.085)),_text(node.get("status") or node.get("timestamp") or f"T+{i}"),anchor="mm",font=_font(max(7,int(h*.009))),fill=col)
    if pts: _camera_focus(d,pts[min(active,n-1)],t,a,w,h,"root cause")
    d.text((w*.10,h*.77),_text(scene.get("root_cause") or scene.get("failure") or scene.get("metric"),"alert → symptom → cause → recovery"),font=_font(max(9,int(h*.013)),True),fill=a)
    return _finish(img,d,scene,a,w,h)


def render_privacy_redaction_pipeline(scene, frame, fps, size):
    img,d,w,h,a,t=_canvas(scene,frame,fps,size,PRIVACY_REDACTION_PIPELINE_MODEL)
    ns=_nodes(scene)[:5]; n=max(3,len(ns)); x0,x1=w*.16,w*.84; y=h*.52; pts=[]
    for i,node in enumerate(ns[:n]):
        x=x0+(x1-x0)*i/max(1,n-1); pts.append((x,y));
        if i<n-1: _line(d,(x+w*.09,y),(x1 if n==2 else x0+(x1-x0)*(i+1)/max(1,n-1)-w*.09,y),a,t,i,"scan",max(2,int(w*.002)))
    scan=x0+(x1-x0)*((t*.42)%1); d.line((scan,y-h*.15,scan,y+h*.15),fill=a,width=max(2,int(w*.004)))
    for i,(pt,node) in enumerate(zip(pts,ns)):
        good=i>=max(1,n-2); col=(74,222,128) if good else a
        _node(d,*pt,node["label"],col,w,h,i==int((t*.42)%1*n),node.get("status") or node.get("field") or ("MASKED" if good else "DETECT"))
    _camera_focus(d,pts[min(n-1,int((t*.42)%1*n))],t,a,w,h,"redaction scan")
    d.text((w*.10,h*.77),_text(scene.get("policy") or scene.get("metric"),"raw fields → detect → mask → approved output"),font=_font(max(9,int(h*.013)),True),fill=a)
    return _finish(img,d,scene,a,w,h)


def render_model_evaluation_rubric(scene, frame, fps, size):
    img,d,w,h,a,t=_canvas(scene,frame,fps,size,MODEL_EVALUATION_RUBRIC_MODEL)
    ns=_nodes(scene)[:6]; n=max(4,len(ns)); x0,x1=w*.13,w*.87; y=h*.51; pts=[]
    for i,node in enumerate(ns[:n]):
        x=x0+(x1-x0)*i/max(1,n-1); pts.append((x,y));
        if i<n-1: _line(d,(x+w*.08,y),(x0+(x1-x0)*(i+1)/max(1,n-1)-w*.08,y),a,t,i,"evaluate",max(2,int(w*.002)))
        _node(d,x,y,node["label"],a,w,h,i==int(t*1.5)%n,node.get("score") or node.get("status") or ("PASS" if i==n-1 else ""))
    focus=pts[int((t*.38)%1*n)]; _camera_focus(d,focus,t,a,w,h,"rubric target")
    for i,label in enumerate(("faithfulness","grounding","style","safety")):
        x=w*(.16+i*.20); width=w*.14; value=.48+.12*math.sin(t*1.4+i)
        d.rounded_rectangle((x,h*.70,x+width,h*.725),radius=4,fill=(15,31,48),outline=tuple(int(c*.4) for c in a)); d.rounded_rectangle((x,h*.70,x+width*value,h*.725),radius=4,fill=a); d.text((x,h*.755),label,anchor="lm",font=_font(max(7,int(h*.009))),fill=(148,163,184))
    return _finish(img,d,scene,a,w,h)

def render_command_palette_overlay(scene, frame, fps, size):
    img,d,w,h,a,t=_canvas(scene,frame,fps,size,COMMAND_PALETTE_OVERLAY_MODEL)
    d.rounded_rectangle((w*.10,h*.25,w*.90,h*.75),radius=12,fill=(13,22,38),outline=a,width=max(2,int(w*.003)))
    query=_text(scene.get("command") or scene.get("query") or scene.get("prompt") or scene.get("title"),"Search commands")
    d.rounded_rectangle((w*.15,h*.30,w*.85,h*.38),radius=6,fill=(24,38,58),outline=tuple(int(c*.65) for c in a)); d.text((w*.18,h*.34),"⌘K  "+query[:48],anchor="lm",font=_font(max(10,int(h*.014)),True),fill=(241,245,249))
    actions=scene.get("actions") or scene.get("commands") or _nodes(scene)[:6]
    for i,item in enumerate(actions[:6] if isinstance(actions,list) else []):
        label=_text(item.get("label") or item.get("name") or item.get("command") if isinstance(item,Mapping) else item,"Action"); meta=_text(item.get("status") or item.get("shortcut") if isinstance(item,Mapping) else "Run","Run"); y=h*(.45+i*.045); active=i==int(t*1.6)%max(1,min(6,len(actions)))
        d.rounded_rectangle((w*.15,y-h*.016,w*.85,y+h*.016),radius=4,fill=tuple(int(c*.22) for c in a) if active else (18,29,46)); d.text((w*.18,y),label[:38],anchor="lm",font=_font(max(8,int(h*.011)),True),fill=(241,245,249)); d.text((w*.82,y),meta[:12],anchor="rm",font=_font(max(8,int(h*.010))),fill=a)
    return _finish(img,d,scene,a,w,h)
