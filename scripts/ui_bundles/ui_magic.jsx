import * as React from "react";

// MagicUI-style presentational primitives (React + Tailwind + framer-motion).
// Each motion component accepts an optional `progress` (0..1); when supplied it
// paints purely from that value so Playwright capture stays deterministic, and
// otherwise falls back to a CSS keyframe animation for live previews.

function useP(progress) {
  return typeof progress === "number" && isFinite(progress)
    ? Math.max(0, Math.min(1, progress))
    : null;
}

export function Meteors({ number = 12, progress, className = "" }) {
  const p = useP(progress);
  const seeds = React.useMemo(
    () => Array.from({ length: number }, (_, i) => ({
      left: (i * 37) % 100,
      top: -((i * 53) % 40),
      delay: ((i * 97) % 5000) / 1000,
      dur: 3 + ((i * 31) % 40) / 10,
    })),
    [number]
  );
  return (
    <div className={"pointer-events-none absolute inset-0 overflow-hidden " + className}>
      {seeds.map((s, i) => {
        const off = p === null ? null : (p * 500 + i * 40) % 500;
        return (
          <span
            key={i}
            className="np-meteor absolute h-0.5 w-0.5 rotate-[215deg] rounded-full bg-sky-400 shadow-[0_0_0_1px_rgba(56,189,248,0.1)]"
            style={{
              left: s.left + "%",
              top: s.top + "%",
              animationDelay: p === null ? s.delay + "s" : "0s",
              animationDuration: p === null ? s.dur + "s" : "0s",
              transform: p === null ? undefined : `rotate(215deg) translateX(${-off}px)`,
              opacity: p === null ? undefined : String(1 - (off / 500)),
            }}
          >
            <span className="absolute top-1/2 -z-10 h-px w-[50px] -translate-y-1/2 bg-gradient-to-r from-sky-400 to-transparent" />
          </span>
        );
      })}
    </div>
  );
}

export function ShimmerButton({ children, progress, className = "", ...rest }) {
  const p = useP(progress);
  return (
    <button
      className={
        "np-shimmer relative inline-flex items-center justify-center overflow-hidden rounded-lg border border-sky-400/40 " +
        "bg-slate-900 px-6 py-2.5 text-sm font-semibold text-sky-100 shadow-lg transition " + className
      }
      style={p === null ? undefined : { backgroundPosition: `${-200 * p}px 0` }}
      {...rest}
    >
      {children}
    </button>
  );
}

export function AnimatedGradientText({ children, progress, className = "", ...rest }) {
  const p = useP(progress);
  return (
    <span
      className={"np-gradient-text bg-gradient-to-r from-sky-400 via-fuchsia-400 to-indigo-400 " + className}
      style={p === null ? undefined : { backgroundPosition: `${p * 100}% 50%` }}
      {...rest}
    >
      {children}
    </span>
  );
}

export function AnimatedShinyText({ children, progress, className = "", ...rest }) {
  const p = useP(progress);
  return (
    <span
      className={"np-shiny-text " + className}
      style={p === null ? undefined : { backgroundPosition: `${200 - p * 400}% center` }}
      {...rest}
    >
      {children}
    </span>
  );
}

export function NumberTicker({ value = 0, progress, decimals = 0, className = "" }) {
  const p = useP(progress);
  const target = Number(value) || 0;
  const shown = p === null ? target : target * p;
  return (
    <span className={"tabular-nums " + className}>
      {shown.toFixed(decimals)}
    </span>
  );
}

export function Marquee({ children, progress, reverse = false, className = "" }) {
  const p = useP(progress);
  const shift = p === null ? null : (reverse ? p : -p) * 100;
  return (
    <div className={"group flex overflow-hidden " + className}>
      <div
        className={"flex shrink-0 items-center gap-4 " + (p === null ? "np-marquee" : "")}
        style={shift === null ? undefined : { transform: `translateX(${shift}%)` }}
      >
        {children}
        {children}
      </div>
    </div>
  );
}

export function BorderBeam({ progress, size = 120, className = "" }) {
  const p = useP(progress);
  return (
    <span
      aria-hidden="true"
      className={"pointer-events-none absolute inset-0 rounded-[inherit] " + className}
      style={{
        background:
          "conic-gradient(from " + (p === null ? 0 : p * 360) + "deg at 50% 50%, transparent 0deg, #38bdf8 " +
          size / 3 + "deg, transparent " + size + "deg)",
        WebkitMask: "linear-gradient(#000,#000) content-box, linear-gradient(#000,#000)",
        WebkitMaskComposite: "xor",
        maskComposite: "exclude",
        padding: "1.5px",
      }}
    />
  );
}
