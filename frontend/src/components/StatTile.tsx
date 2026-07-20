import type { ReactNode } from "react";

interface StatTileProps {
  label: string;
  value: string;
  icon?: ReactNode;
  statusLabel?: string;
  statusColor?: string;
  delta?: number | null;
}

function TrendArrow({ delta }: { delta: number }) {
  if (delta === 0) {
    return (
      <span className="trend-delta flat">
        <svg viewBox="0 0 12 12" fill="none" stroke="currentColor" strokeWidth={1.6} strokeLinecap="round">
          <path d="M2 6h8" />
        </svg>
        0
      </span>
    );
  }
  const up = delta > 0;
  return (
    <span className={`trend-delta ${up ? "up" : "down"}`}>
      <svg viewBox="0 0 12 12" fill="none" stroke="currentColor" strokeWidth={1.6} strokeLinecap="round" strokeLinejoin="round">
        {up ? <path d="M6 9.5V2.5M6 2.5 2.5 6M6 2.5 9.5 6" /> : <path d="M6 2.5v7M6 9.5 2.5 6M6 9.5 9.5 6" />}
      </svg>
      {Math.abs(delta)}
    </span>
  );
}

export function StatTile({ label, value, icon, statusLabel, statusColor, delta }: StatTileProps) {
  return (
    <div className="stat-tile">
      <div className="label-row">
        {icon}
        <span className="label">{label}</span>
      </div>
      <div className="value-row">
        <span className="hero-value">{value}</span>
        {typeof delta === "number" && <TrendArrow delta={delta} />}
        {statusLabel && (
          <span className="status-pill" style={{ backgroundColor: statusColor }}>
            <span className="dot" aria-hidden="true" />
            {statusLabel}
          </span>
        )}
      </div>
    </div>
  );
}

export function StatTileSkeleton() {
  return (
    <div className="stat-tile skeleton-stat">
      <div className="skeleton label" />
      <div className="skeleton value" />
    </div>
  );
}

export function healthStatus(health: number): { label: string; color: string } {
  if (health >= 80) return { label: "Healthy", color: "var(--status-good)" };
  if (health >= 50) return { label: "Needs attention", color: "var(--status-warning)" };
  return { label: "At risk", color: "var(--status-critical)" };
}
