// Generic, declarative diagram renderer for Classes 6-12 (ARCHITECTURE.md
// D96): a problem carries `given.diagram_spec` and this one component draws
// it, instead of one hand-written React renderer per topic (the Class 5
// pattern, D77 — fine for 14 topics, not for ~110 chapters).
//
// Same leakage contract as every renderer (D75/D77): it reads only `given`,
// which is public by design and already redacted by the backend. The
// frontend never evaluates maths — a function graph arrives as
// pre-computed points (generated at authoring time), never a formula.

import type { DiagramProps } from "./types";

type Pt = [number, number];

interface NumberLineSpec {
  type: "number_line";
  min: number;
  max: number;
  step?: number;
  points?: { value: number; label?: string }[];
}
interface PlaneSpec {
  type: "coordinate_plane";
  xmin: number;
  xmax: number;
  ymin: number;
  ymax: number;
  points?: { x: number; y: number; label?: string }[];
  segments?: { from: Pt; to: Pt }[];
  curves?: { points: Pt[]; label?: string }[];
}
interface PolygonSpec {
  type: "polygon";
  vertices: { x: number; y: number; label?: string }[];
  side_labels?: (string | null)[];
}
interface CircleSpec {
  type: "circle";
  center_label?: string;
  radius_label?: string;
}
interface BarChartSpec {
  type: "bar_chart";
  bars: { label: string; value: number }[];
  y_label?: string;
}
// A proof figure (ARCHITECTURE.md D102): labelled points, the segments
// between them (by label), and circles (by centre and a point on them).
interface FigureSpec {
  type: "figure";
  points: { label: string; x: number; y: number }[];
  segments?: [string, string][];
  circles?: { center: string; through: string }[];
}
export type DiagramSpec =
  | NumberLineSpec
  | PlaneSpec
  | PolygonSpec
  | CircleSpec
  | BarChartSpec
  | FigureSpec;

const W = 320;
const H = 220;
const PAD = 28;

function isSpec(value: unknown): value is DiagramSpec {
  return typeof value === "object" && value !== null && typeof (value as { type?: unknown }).type === "string";
}

function scale(v: number, lo: number, hi: number, outLo: number, outHi: number): number {
  if (hi === lo) return (outLo + outHi) / 2;
  return outLo + ((v - lo) / (hi - lo)) * (outHi - outLo);
}

function NumberLine({ spec }: { spec: NumberLineSpec }) {
  const y = H / 2;
  const x = (v: number) => scale(v, spec.min, spec.max, PAD, W - PAD);
  const step = spec.step && spec.step > 0 ? spec.step : 1;
  const ticks: number[] = [];
  for (let v = spec.min; v <= spec.max + 1e-9 && ticks.length < 60; v += step) ticks.push(v);
  return (
    <svg className="diagram-svg" viewBox={`0 0 ${W} ${H}`} role="img" aria-label="Number line">
      <line x1={PAD} y1={y} x2={W - PAD} y2={y} stroke="currentColor" />
      {ticks.map((v) => (
        <g key={v}>
          <line x1={x(v)} y1={y - 5} x2={x(v)} y2={y + 5} stroke="currentColor" />
          <text x={x(v)} y={y + 20} textAnchor="middle" fontSize="11">
            {Number(v.toFixed(4))}
          </text>
        </g>
      ))}
      {spec.points?.map((p, i) => (
        <g key={i}>
          <circle cx={x(p.value)} cy={y} r={5} className="diagram-point" />
          {p.label && (
            <text x={x(p.value)} y={y - 12} textAnchor="middle" fontSize="12">
              {p.label}
            </text>
          )}
        </g>
      ))}
    </svg>
  );
}

function Plane({ spec }: { spec: PlaneSpec }) {
  const x = (v: number) => scale(v, spec.xmin, spec.xmax, PAD, W - PAD);
  const y = (v: number) => scale(v, spec.ymin, spec.ymax, H - PAD, PAD);
  const showYAxis = spec.xmin <= 0 && spec.xmax >= 0;
  const showXAxis = spec.ymin <= 0 && spec.ymax >= 0;
  return (
    <svg className="diagram-svg" viewBox={`0 0 ${W} ${H}`} role="img" aria-label="Coordinate plane">
      {showXAxis && <line x1={PAD} y1={y(0)} x2={W - PAD} y2={y(0)} stroke="currentColor" />}
      {showYAxis && <line x1={x(0)} y1={PAD} x2={x(0)} y2={H - PAD} stroke="currentColor" />}
      {spec.curves?.map((curve, i) => (
        <polyline
          key={`c${i}`}
          fill="none"
          stroke="currentColor"
          className="diagram-curve"
          points={curve.points.map(([px, py]) => `${x(px)},${y(py)}`).join(" ")}
        />
      ))}
      {spec.segments?.map((s, i) => (
        <line key={`s${i}`} x1={x(s.from[0])} y1={y(s.from[1])} x2={x(s.to[0])} y2={y(s.to[1])} stroke="currentColor" />
      ))}
      {spec.points?.map((p, i) => (
        <g key={`p${i}`}>
          <circle cx={x(p.x)} cy={y(p.y)} r={4} className="diagram-point" />
          {p.label && (
            <text x={x(p.x) + 6} y={y(p.y) - 6} fontSize="12">
              {p.label}
            </text>
          )}
        </g>
      ))}
    </svg>
  );
}

function Polygon({ spec }: { spec: PolygonSpec }) {
  const xs = spec.vertices.map((v) => v.x);
  const ys = spec.vertices.map((v) => v.y);
  const [xmin, xmax, ymin, ymax] = [Math.min(...xs), Math.max(...xs), Math.min(...ys), Math.max(...ys)];
  const span = Math.max(xmax - xmin, ymax - ymin) || 1;
  const x = (v: number) => scale(v, xmin, xmin + span, PAD, H - PAD) + (W - H) / 2;
  const y = (v: number) => scale(v, ymin, ymin + span, H - PAD, PAD);
  const n = spec.vertices.length;
  return (
    <svg className="diagram-svg" viewBox={`0 0 ${W} ${H}`} role="img" aria-label="Shape">
      <polygon
        points={spec.vertices.map((v) => `${x(v.x)},${y(v.y)}`).join(" ")}
        fill="none"
        stroke="currentColor"
      />
      {spec.vertices.map((v, i) => (
        <text key={`v${i}`} x={x(v.x)} y={y(v.y) - 6} fontSize="12" textAnchor="middle">
          {v.label ?? ""}
        </text>
      ))}
      {spec.side_labels?.map((label, i) => {
        const a = spec.vertices[i];
        const b = spec.vertices[(i + 1) % n];
        if (!label || !a || !b) return null;
        return (
          <text key={`s${i}`} x={(x(a.x) + x(b.x)) / 2} y={(y(a.y) + y(b.y)) / 2 + 14} fontSize="11" textAnchor="middle">
            {label}
          </text>
        );
      })}
    </svg>
  );
}

function Circle({ spec }: { spec: CircleSpec }) {
  const r = 70;
  return (
    <svg className="diagram-svg" viewBox={`0 0 ${W} ${H}`} role="img" aria-label="Circle">
      <circle cx={W / 2} cy={H / 2} r={r} fill="none" stroke="currentColor" />
      <circle cx={W / 2} cy={H / 2} r={3} className="diagram-point" />
      {spec.center_label && (
        <text x={W / 2 - 10} y={H / 2 + 16} fontSize="12">
          {spec.center_label}
        </text>
      )}
      {spec.radius_label && (
        <>
          <line x1={W / 2} y1={H / 2} x2={W / 2 + r} y2={H / 2} stroke="currentColor" strokeDasharray="4 3" />
          <text x={W / 2 + r / 2} y={H / 2 - 6} fontSize="12" textAnchor="middle">
            {spec.radius_label}
          </text>
        </>
      )}
    </svg>
  );
}

function Figure({ spec }: { spec: FigureSpec }) {
  const byLabel = new Map(spec.points.map((p) => [p.label, p]));
  const radii = (spec.circles ?? []).map((c) => {
    const centre = byLabel.get(c.center);
    const on = byLabel.get(c.through);
    return centre && on ? { centre, r: Math.hypot(on.x - centre.x, on.y - centre.y) } : null;
  });
  const xs = spec.points.map((p) => p.x);
  const ys = spec.points.map((p) => p.y);
  for (const c of radii) {
    if (!c) continue;
    xs.push(c.centre.x - c.r, c.centre.x + c.r);
    ys.push(c.centre.y - c.r, c.centre.y + c.r);
  }
  const [xmin, xmax, ymin, ymax] = [Math.min(...xs), Math.max(...xs), Math.min(...ys), Math.max(...ys)];
  const span = Math.max(xmax - xmin, ymax - ymin) || 1;
  const k = (H - 2 * PAD) / span;
  const x = (v: number) => PAD + (W - H) / 2 + (v - xmin) * k;
  const y = (v: number) => H - PAD - (v - ymin) * k;
  return (
    <svg className="diagram-svg" viewBox={`0 0 ${W} ${H}`} role="img" aria-label="Figure">
      {radii.map((c, i) =>
        c ? <circle key={`c${i}`} cx={x(c.centre.x)} cy={y(c.centre.y)} r={c.r * k} fill="none" stroke="currentColor" /> : null,
      )}
      {(spec.segments ?? []).map(([a, b], i) => {
        const p = byLabel.get(a);
        const q = byLabel.get(b);
        return p && q ? <line key={`s${i}`} x1={x(p.x)} y1={y(p.y)} x2={x(q.x)} y2={y(q.y)} stroke="currentColor" /> : null;
      })}
      {spec.points.map((p) => (
        <g key={p.label}>
          <circle cx={x(p.x)} cy={y(p.y)} r={2.5} className="diagram-point" />
          <text x={x(p.x) + 5} y={y(p.y) - 5} fontSize="12">
            {p.label}
          </text>
        </g>
      ))}
    </svg>
  );
}

function BarChart({ spec }: { spec: BarChartSpec }) {
  const max = Math.max(1, ...spec.bars.map((b) => b.value));
  const slot = (W - 2 * PAD) / Math.max(1, spec.bars.length);
  return (
    <svg className="diagram-svg" viewBox={`0 0 ${W} ${H}`} role="img" aria-label="Bar chart">
      <line x1={PAD} y1={H - PAD} x2={W - PAD} y2={H - PAD} stroke="currentColor" />
      {spec.bars.map((bar, i) => {
        const height = scale(bar.value, 0, max, 0, H - 2 * PAD);
        const bx = PAD + i * slot + slot * 0.15;
        return (
          <g key={i}>
            <rect x={bx} y={H - PAD - height} width={slot * 0.7} height={height} className="diagram-bar" />
            <text x={bx + slot * 0.35} y={H - PAD + 14} fontSize="11" textAnchor="middle">
              {bar.label}
            </text>
          </g>
        );
      })}
      {spec.y_label && (
        <text x={8} y={PAD - 8} fontSize="11">
          {spec.y_label}
        </text>
      )}
    </svg>
  );
}

export function SpecRenderer({ given }: DiagramProps): JSX.Element | null {
  const spec = given.diagram_spec;
  if (!isSpec(spec)) return null;
  switch (spec.type) {
    case "number_line":
      return <NumberLine spec={spec} />;
    case "coordinate_plane":
      return <Plane spec={spec} />;
    case "polygon":
      return spec.vertices.length >= 3 ? <Polygon spec={spec} /> : null;
    case "circle":
      return <Circle spec={spec} />;
    case "bar_chart":
      return spec.bars.length > 0 ? <BarChart spec={spec} /> : null;
    case "figure":
      return spec.points.length > 0 ? <Figure spec={spec} /> : null;
    default:
      return null;
  }
}
