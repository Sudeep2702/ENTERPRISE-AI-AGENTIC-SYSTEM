"use client";

import type { ReactNode } from "react";

export const URGENCY_CONFIG = {
  Critical: {
    badge: "bg-red-500/20 text-red-400 border border-red-500/30",
    border: "border-l-red-500",
    text: "Critical",
    dot: "bg-red-400",
  },
  High: {
    badge: "bg-amber-500/20 text-amber-400 border border-amber-500/30",
    border: "border-l-amber-500",
    text: "High",
    dot: "bg-amber-400",
  },
  Guarded: {
    badge: "bg-blue-500/20 text-blue-400 border border-blue-500/30",
    border: "border-l-blue-500",
    text: "Guarded",
    dot: "bg-blue-400",
  },
  Low: {
    badge: "bg-green-500/20 text-green-400 border border-green-500/30",
    border: "border-l-green-500",
    text: "Low",
    dot: "bg-green-400",
  },
} as const;

const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"] as const;

function pad(value: number): string {
  return value.toString().padStart(2, "0");
}

function resolveUrgencyTier(tier: string) {
  if (tier in URGENCY_CONFIG) {
    return URGENCY_CONFIG[tier as keyof typeof URGENCY_CONFIG];
  }

  if (tier === "Elevated" || tier === "Medium" || tier === "Approved") {
    return URGENCY_CONFIG.High;
  }

  if (tier === "Overstock") {
    return URGENCY_CONFIG.Low;
  }

  return URGENCY_CONFIG.Low;
}

export function formatCost(value: number): string {
  if (!Number.isFinite(value)) {
    return "$0";
  }

  const decimals = Math.abs(value) < 1000 ? 2 : 0;
  return new Intl.NumberFormat("en-US", {
    style: "currency",
    currency: "USD",
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals,
  }).format(value);
}

export function formatCostShort(value: number): string {
  if (!Number.isFinite(value)) {
    return "$0";
  }

  const absoluteValue = Math.abs(value);
  if (absoluteValue >= 1_000_000) {
    return `$${(value / 1_000_000).toFixed(1)}M`;
  }

  if (absoluteValue >= 1_000) {
    return `$${Math.round(value / 1_000)}K`;
  }

  return `$${Math.round(value)}`;
}

export function formatDate(iso: string): string {
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) {
    return "Unavailable";
  }

  return `${MONTHS[date.getMonth()]} ${date.getDate()}, ${date.getFullYear()}`;
}

export function formatRelativeTime(iso: string): string {
  const target = new Date(iso);
  if (Number.isNaN(target.getTime())) {
    return "Unavailable";
  }

  const diffMs = Date.now() - target.getTime();
  const diffSeconds = Math.max(0, Math.floor(diffMs / 1000));

  if (diffSeconds < 10) {
    return "just now";
  }
  if (diffSeconds < 60) {
    return `${diffSeconds} seconds ago`;
  }

  const diffMinutes = Math.floor(diffSeconds / 60);
  if (diffMinutes < 60) {
    return `${diffMinutes} minute${diffMinutes === 1 ? "" : "s"} ago`;
  }

  const diffHours = Math.floor(diffMinutes / 60);
  if (diffHours < 24) {
    return `${diffHours} hour${diffHours === 1 ? "" : "s"} ago`;
  }

  const diffDays = Math.floor(diffHours / 24);
  return `${diffDays} day${diffDays === 1 ? "" : "s"} ago`;
}

export function formatDatetime(iso: string): string {
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) {
    return "Unavailable";
  }

  return `${MONTHS[date.getMonth()]} ${date.getDate()}, ${pad(date.getHours())}:${pad(date.getMinutes())}`;
}

export function UrgencyBadge({ tier }: { tier: string }) {
  const config = resolveUrgencyTier(tier);

  return (
    <span className={`inline-flex rounded-full px-2 py-0.5 text-xs font-medium ${config.badge}`}>
      {tier || config.text}
    </span>
  );
}

type PageHeaderProps = {
  title: string;
  subtitle: string;
  lastUpdated: string | null;
  actions?: ReactNode;
};

export function PageHeader({ title, subtitle, lastUpdated, actions }: PageHeaderProps) {
  return (
    <header className="mb-6 border-b border-white/10 pb-4">
      <div className="flex flex-col gap-3 md:flex-row md:items-start md:justify-between">
        <div>
          <h1 className="text-xl font-medium text-white">{title}</h1>
          <p className="mt-1 text-sm text-gray-400">{subtitle}</p>
        </div>
        <div className="flex flex-wrap items-center gap-3 md:justify-end">
          <p className="text-xs text-gray-600">
            Last updated {lastUpdated ? formatDatetime(lastUpdated) : "Unavailable"}
          </p>
          {actions}
        </div>
      </div>
    </header>
  );
}

type EmptyStateProps = {
  icon: "check" | "warning" | "search" | "inbox";
  title: string;
  subtitle: string;
};

function EmptyStateIcon({ icon }: { icon: EmptyStateProps["icon"] }) {
  if (icon === "check") {
    return (
      <svg
        viewBox="0 0 24 24"
        className="h-6 w-6 shrink-0 text-gray-600"
        style={{ width: 24, height: 24, minWidth: 24, minHeight: 24 }}
        fill="none"
        stroke="currentColor"
        strokeWidth="1.75"
      >
        <path d="M20 6 9 17l-5-5" strokeLinecap="round" strokeLinejoin="round" />
      </svg>
    );
  }

  if (icon === "warning") {
    return (
      <svg
        viewBox="0 0 24 24"
        className="h-6 w-6 shrink-0 text-gray-600"
        style={{ width: 24, height: 24, minWidth: 24, minHeight: 24 }}
        fill="none"
        stroke="currentColor"
        strokeWidth="1.75"
      >
        <path d="m12 3 9 16H3L12 3Z" strokeLinecap="round" strokeLinejoin="round" />
        <path d="M12 9v4" strokeLinecap="round" />
        <circle cx="12" cy="16.5" r="0.75" fill="currentColor" stroke="none" />
      </svg>
    );
  }

  if (icon === "search") {
    return (
      <svg
        viewBox="0 0 24 24"
        className="h-6 w-6 shrink-0 text-gray-600"
        style={{ width: 24, height: 24, minWidth: 24, minHeight: 24 }}
        fill="none"
        stroke="currentColor"
        strokeWidth="1.75"
      >
        <circle cx="11" cy="11" r="6.5" />
        <path d="m16 16 4.5 4.5" strokeLinecap="round" />
      </svg>
    );
  }

  return (
    <svg
      viewBox="0 0 24 24"
      className="h-6 w-6 shrink-0 text-gray-600"
      style={{ width: 24, height: 24, minWidth: 24, minHeight: 24 }}
      fill="none"
      stroke="currentColor"
      strokeWidth="1.75"
    >
      <path d="M4 6.5A2.5 2.5 0 0 1 6.5 4h11A2.5 2.5 0 0 1 20 6.5v11A2.5 2.5 0 0 1 17.5 20h-11A2.5 2.5 0 0 1 4 17.5v-11Z" />
      <path d="M7.5 8.5h9M7.5 12h9M7.5 15.5H13" strokeLinecap="round" />
    </svg>
  );
}

export function EmptyState({ icon, title, subtitle }: EmptyStateProps) {
  return (
    <div className="flex flex-col items-center justify-center py-10 text-center">
      <div className="flex h-10 w-10 items-center justify-center">
        <EmptyStateIcon icon={icon} />
      </div>
      <p className="mt-3 text-sm font-medium text-gray-400">{title}</p>
      <p className="mt-1 text-xs text-gray-600">{subtitle}</p>
    </div>
  );
}

export function LoadingSkeleton({ rows = 5 }: { rows?: number }) {
  return (
    <div>
      {Array.from({ length: rows }).map((_, index) => {
        const widthClass = index === 0 ? "w-full" : index % 2 === 0 ? "w-[90%]" : "w-[80%]";
        return <div key={index} className={`mb-2 h-10 rounded bg-white/5 animate-pulse ${widthClass}`} />;
      })}
    </div>
  );
}

type StatCardProps = {
  label: string;
  value: ReactNode;
  sub?: string;
  accent: "red" | "amber" | "blue" | "green" | "white";
};

const STAT_ACCENT_MAP: Record<StatCardProps["accent"], string> = {
  red: "text-red-400",
  amber: "text-amber-400",
  blue: "text-blue-400",
  green: "text-green-400",
  white: "text-white",
};

export function StatCard({ label, value, sub, accent }: StatCardProps) {
  return (
    <div className="rounded-lg bg-gray-800 p-4">
      <p className="mb-1 text-xs uppercase tracking-wide text-gray-500">{label}</p>
      <div className={`text-2xl font-medium ${STAT_ACCENT_MAP[accent]}`}>{value}</div>
      {sub ? <p className="mt-0.5 text-xs text-gray-500">{sub}</p> : null}
    </div>
  );
}
