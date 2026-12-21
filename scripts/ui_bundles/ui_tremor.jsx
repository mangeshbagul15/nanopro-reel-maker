import * as React from "react";

// Tremor-style presentational primitives (React + Tailwind). Every component
// is a pure function of its props, so the author's __npTremor(p) hook controls
// all motion deterministically by passing progress-derived values.

export function Card({ children, className = "", ...rest }) {
  return (
    <div
      className={
        "rounded-xl border border-slate-700/70 bg-slate-900/70 p-4 shadow-lg ring-1 ring-white/5 " +
        className
      }
      {...rest}
    >
      {children}
    </div>
  );
}

export function Title({ children, className = "", ...rest }) {
  return (
    <h3 className={"text-base font-semibold text-slate-100 " + className} {...rest}>
      {children}
    </h3>
  );
}

export function Text({ children, className = "", ...rest }) {
  return (
    <p className={"text-sm leading-relaxed text-slate-400 " + className} {...rest}>
      {children}
    </p>
  );
}

export function Metric({ children, className = "", ...rest }) {
  return (
    <div className={"text-3xl font-bold tracking-tight text-slate-50 " + className} {...rest}>
      {children}
    </div>
  );
}

const BADGE_TONES = {
  blue: "bg-blue-500/15 text-blue-300 ring-blue-500/30",
  emerald: "bg-emerald-500/15 text-emerald-300 ring-emerald-500/30",
  amber: "bg-amber-500/15 text-amber-300 ring-amber-500/30",
  rose: "bg-rose-500/15 text-rose-300 ring-rose-500/30",
  slate: "bg-slate-500/15 text-slate-300 ring-slate-500/30",
};

export function Badge({ children, tone = "blue", className = "", ...rest }) {
  return (
    <span
      className={
        "inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-medium ring-1 ring-inset " +
        (BADGE_TONES[tone] || BADGE_TONES.blue) + " " + className
      }
      {...rest}
    >
      {children}
    </span>
  );
}

export function ProgressBar({ value = 0, label, className = "" }) {
  const pct = Math.max(0, Math.min(100, Number(value) || 0));
  return (
    <div className={"w-full " + className}>
      {label ? (
        <div className="mb-1 flex items-center justify-between text-xs text-slate-400">
          <span>{label}</span>
          <span>{Math.round(pct)}%</span>
        </div>
      ) : null}
      <div className="h-2 w-full overflow-hidden rounded-full bg-slate-700/60">
        <div
          className="h-full rounded-full bg-gradient-to-r from-sky-400 to-indigo-500"
          style={{ width: pct + "%" }}
        />
      </div>
    </div>
  );
}

export function BarList({ data = [], max, className = "" }) {
  const top = max || Math.max(1, ...data.map((d) => Number(d.value) || 0));
  return (
    <div className={"space-y-2 " + className}>
      {data.map((d, i) => {
        const v = Number(d.value) || 0;
        return (
          <div key={d.name || i} className="flex items-center gap-3">
            <div className="w-28 shrink-0 truncate text-xs text-slate-300">{d.name}</div>
            <div className="relative h-6 flex-1 overflow-hidden rounded bg-slate-800/70">
              <div
                className="absolute inset-y-0 left-0 rounded bg-gradient-to-r from-indigo-500 to-sky-400"
                style={{ width: (100 * v) / top + "%" }}
              />
              <span className="absolute inset-y-0 right-2 flex items-center text-[11px] font-medium text-slate-100">
                {d.display || v}
              </span>
            </div>
          </div>
        );
      })}
    </div>
  );
}

// Inline-SVG area chart (no chart library needed): series = [{name,value}].
export function AreaChart({ data = [], height = 160, color = "#38bdf8", className = "" }) {
  const w = 320, h = height, pad = 8;
  const vals = data.map((d) => Number(d.value) || 0);
  const max = Math.max(1, ...vals);
  const step = vals.length > 1 ? (w - pad * 2) / (vals.length - 1) : 0;
  const pts = vals.map((v, i) => [pad + i * step, h - pad - ((h - pad * 2) * v) / max]);
  const line = pts.map((p, i) => (i ? "L" : "M") + p[0].toFixed(1) + " " + p[1].toFixed(1)).join(" ");
  const area = line + " L" + (pad + (vals.length - 1) * step) + " " + (h - pad) + " L" + pad + " " + (h - pad) + " Z";
  return (
    <svg viewBox={`0 0 ${w} ${h}`} className={"w-full " + className} preserveAspectRatio="none">
      <path d={area} fill={color} fillOpacity="0.18" />
      <path d={line} fill="none" stroke={color} strokeWidth="2" strokeLinejoin="round" strokeLinecap="round" />
      {pts.map((p, i) => (
        <circle key={i} cx={p[0]} cy={p[1]} r="2.5" fill={color} />
      ))}
    </svg>
  );
}

export function DonutChart({ data = [], size = 160, className = "" }) {
  const total = Math.max(1, data.reduce((s, d) => s + (Number(d.value) || 0), 0));
  const r = size / 2 - 12, cx = size / 2, cy = size / 2, circ = 2 * Math.PI * r;
  let acc = 0;
  const palette = ["#38bdf8", "#818cf8", "#34d399", "#fbbf24", "#f472b6", "#f87171"];
  return (
    <svg viewBox={`0 0 ${size} ${size}`} className={className}>
      <g transform={`rotate(-90 ${cx} ${cy})`}>
        <circle cx={cx} cy={cy} r={r} fill="none" stroke="#1e293b" strokeWidth="16" />
        {data.map((d, i) => {
          const frac = (Number(d.value) || 0) / total;
          const dash = frac * circ;
          const el = (
            <circle
              key={i}
              cx={cx} cy={cy} r={r} fill="none"
              stroke={d.color || palette[i % palette.length]}
              strokeWidth="16"
              strokeDasharray={`${dash} ${circ - dash}`}
              strokeDashoffset={-acc}
              strokeLinecap="butt"
            />
          );
          acc += dash;
          return el;
        })}
      </g>
    </svg>
  );
}

export function Tracker({ data = [], className = "" }) {
  const tone = (v) => (v >= 0.66 ? "bg-emerald-400" : v >= 0.33 ? "bg-amber-400" : "bg-rose-400");
  return (
    <div className={"flex flex-wrap gap-1 " + className}>
      {data.map((d, i) => (
        <div
          key={i}
          title={String(d.tooltip || d.value)}
          className={"h-8 w-3 rounded-sm " + tone(Number(d.value) || 0)}
        />
      ))}
    </div>
  );
}
