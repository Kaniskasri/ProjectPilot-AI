import { useMemo, useRef, useState } from "react";
import type { PointerEvent } from "react";
import type { ReportHistoryEntry } from "../types";

interface HealthTrendChartProps {
  data: ReportHistoryEntry[];
}

const WIDTH = 640;
const HEIGHT = 220;
const PADDING = { top: 16, right: 16, bottom: 28, left: 34 };
const Y_TICKS = [0, 25, 50, 75, 100];

function formatDate(iso: string): string {
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return iso;
  return date.toLocaleDateString(undefined, { month: "short", day: "numeric" });
}

export function HealthTrendChart({ data }: HealthTrendChartProps) {
  const svgRef = useRef<SVGSVGElement>(null);
  const [hoverIndex, setHoverIndex] = useState<number | null>(null);

  const plotWidth = WIDTH - PADDING.left - PADDING.right;
  const plotHeight = HEIGHT - PADDING.top - PADDING.bottom;

  const points = useMemo(() => {
    if (data.length === 0) return [];
    return data.map((entry, index) => {
      const x =
        data.length === 1
          ? PADDING.left + plotWidth / 2
          : PADDING.left + (index / (data.length - 1)) * plotWidth;
      const y = PADDING.top + plotHeight * (1 - entry.project_health / 100);
      return { x, y, entry };
    });
  }, [data, plotWidth, plotHeight]);

  if (data.length === 0) {
    return <p className="empty-state">No reports yet -- run an analysis to start the trend.</p>;
  }

  const linePath = points.map((p, i) => `${i === 0 ? "M" : "L"}${p.x.toFixed(1)},${p.y.toFixed(1)}`).join(" ");
  const areaPath = `${linePath} L${points[points.length - 1].x.toFixed(1)},${PADDING.top + plotHeight} L${points[0].x.toFixed(1)},${PADDING.top + plotHeight} Z`;

  const handleMove = (event: PointerEvent<SVGSVGElement>) => {
    const svg = svgRef.current;
    if (!svg || points.length === 0) return;
    const rect = svg.getBoundingClientRect();
    const pointerX = ((event.clientX - rect.left) / rect.width) * WIDTH;

    let nearest = 0;
    let nearestDistance = Infinity;
    points.forEach((p, i) => {
      const distance = Math.abs(p.x - pointerX);
      if (distance < nearestDistance) {
        nearestDistance = distance;
        nearest = i;
      }
    });
    setHoverIndex(nearest);
  };

  const hovered = hoverIndex !== null ? points[hoverIndex] : null;
  // Show at most ~6 x-axis labels so dense histories don't collide.
  const labelStride = Math.max(1, Math.ceil(points.length / 6));

  return (
    <div style={{ position: "relative" }}>
      <svg
        ref={svgRef}
        viewBox={`0 0 ${WIDTH} ${HEIGHT}`}
        style={{ width: "100%", height: "auto", display: "block" }}
        onPointerMove={handleMove}
        onPointerLeave={() => setHoverIndex(null)}
        role="img"
        aria-label="Project health score trend over time"
      >
        {Y_TICKS.map((tick) => {
          const y = PADDING.top + plotHeight * (1 - tick / 100);
          return (
            <g key={tick}>
              <line
                x1={PADDING.left}
                x2={WIDTH - PADDING.right}
                y1={y}
                y2={y}
                stroke="var(--gridline)"
                strokeWidth={1}
              />
              <text x={PADDING.left - 8} y={y + 4} textAnchor="end" fontSize={11} fill="var(--text-muted)">
                {tick}
              </text>
            </g>
          );
        })}

        {points.map((p, i) =>
          i % labelStride === 0 || i === points.length - 1 ? (
            <text
              key={p.entry.report_id}
              x={p.x}
              y={HEIGHT - PADDING.bottom + 18}
              textAnchor="middle"
              fontSize={11}
              fill="var(--text-muted)"
            >
              {formatDate(p.entry.date)}
            </text>
          ) : null,
        )}

        <path d={areaPath} fill="var(--series-1)" opacity={0.1} stroke="none" />
        <path d={linePath} fill="none" stroke="var(--series-1)" strokeWidth={2} strokeLinejoin="round" strokeLinecap="round" />

        {points.map((p, i) =>
          i === points.length - 1 || i === hoverIndex ? (
            <circle
              key={`dot-${p.entry.report_id}`}
              cx={p.x}
              cy={p.y}
              r={4}
              fill="var(--series-1)"
              stroke="var(--surface-1)"
              strokeWidth={2}
            />
          ) : null,
        )}

        <text
          x={points[points.length - 1].x}
          y={points[points.length - 1].y - 12}
          textAnchor="end"
          fontSize={12}
          fontWeight={600}
          fill="var(--text-primary)"
        >
          {points[points.length - 1].entry.project_health}
        </text>

        {hovered && (
          <line
            x1={hovered.x}
            x2={hovered.x}
            y1={PADDING.top}
            y2={PADDING.top + plotHeight}
            stroke="var(--baseline)"
            strokeWidth={1}
          />
        )}
      </svg>

      {hovered && (
        <div
          role="tooltip"
          style={{
            position: "absolute",
            left: `${(hovered.x / WIDTH) * 100}%`,
            top: 0,
            transform:
              hovered.x > WIDTH * 0.7 ? "translate(-100%, -6px)" : "translate(12px, -6px)",
            background: "var(--surface-1)",
            border: "1px solid var(--border-hairline)",
            borderRadius: 6,
            padding: "6px 10px",
            fontSize: 12,
            pointerEvents: "none",
            whiteSpace: "nowrap",
            boxShadow: "0 2px 8px rgba(0,0,0,0.12)",
          }}
        >
          <strong style={{ color: "var(--text-primary)" }}>{hovered.entry.project_health}%</strong>{" "}
          <span style={{ color: "var(--text-secondary)" }}>{formatDate(hovered.entry.date)}</span>
        </div>
      )}
    </div>
  );
}
