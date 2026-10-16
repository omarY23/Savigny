import type { Translate } from "../i18n";

/**
 * Deadline timestamps are wall-clock times as printed in the tender. The API
 * stores them naive and serialises them with a UTC marker, so they must be
 * formatted in UTC: converting them to the browser's zone would shift
 * "12:00 Uhr" to "14:00" for a user in Germany.
 */
const WALL_CLOCK = { timeZone: "UTC" } as const;

const DAY_MS = 86_400_000;

function toDate(value: string | Date): Date {
  return value instanceof Date ? value : new Date(value);
}

/** 24.09.2026 / 24/09/2026 */
export function formatDate(value: string | Date, locale: string): string {
  return toDate(value).toLocaleDateString(locale, {
    ...WALL_CLOCK,
    day: "2-digit",
    month: "2-digit",
    year: "numeric",
  });
}

/** 12:00 Uhr (de) / 12:00 (en) */
export function formatTime(value: string | Date, locale: string): string {
  const time = toDate(value).toLocaleTimeString(locale, {
    ...WALL_CLOCK,
    hour: "2-digit",
    minute: "2-digit",
    hourCycle: "h23",
  });
  return locale.startsWith("de") ? `${time} Uhr` : time;
}

/** Day and short month for date tiles: { day: "24", month: "Sep." } */
export function dateParts(value: string | Date, locale: string) {
  const date = toDate(value);
  return {
    day: date.toLocaleDateString(locale, { ...WALL_CLOCK, day: "2-digit" }),
    month: date.toLocaleDateString(locale, { ...WALL_CLOCK, month: "short" }),
    year: date.toLocaleDateString(locale, { ...WALL_CLOCK, year: "numeric" }),
  };
}

/** Upload timestamps are real instants: show them in the user's zone. */
export function formatInstant(value: string, locale: string): string {
  return new Date(value).toLocaleDateString(locale, {
    day: "2-digit",
    month: "2-digit",
    year: "numeric",
  });
}

/**
 * Whole calendar days from today (local) until a wall-clock date.
 * Negative when the date has passed.
 */
export function daysUntil(value: string | Date, now: Date = new Date()): number {
  const date = toDate(value);
  const target = Date.UTC(date.getUTCFullYear(), date.getUTCMonth(), date.getUTCDate());
  const today = Date.UTC(now.getFullYear(), now.getMonth(), now.getDate());
  return Math.round((target - today) / DAY_MS);
}

export function relativeDays(days: number, t: Translate): string {
  if (days === 0) return t("relative.today");
  if (days === 1) return t("relative.tomorrow");
  if (days > 1) return t("relative.inDays", { n: days });
  return days === -1
    ? t("relative.overdueOne")
    : t("relative.overdueMany", { n: Math.abs(days) });
}

export type Urgency = "past" | "urgent" | "soon" | "later";

export function urgency(days: number): Urgency {
  if (days < 0) return "past";
  if (days <= 7) return "urgent";
  if (days <= 30) return "soon";
  return "later";
}

export function formatNumber(value: number, locale: string): string {
  return value.toLocaleString(locale);
}

/** 0–100, safe for empty denominators. */
export function percent(part: number, total: number): number {
  if (total <= 0) return 0;
  return Math.round((part / total) * 100);
}

/** Two-letter initials for avatars. */
export function initials(name: string): string {
  const parts = name.trim().split(/\s+/).filter(Boolean);
  if (parts.length === 0) return "–";
  if (parts.length === 1) return parts[0].slice(0, 2).toUpperCase();
  return (parts[0][0] + parts[parts.length - 1][0]).toUpperCase();
}

/** Deadline kinds arrive as SUBMISSION (seed) or submission (extraction). */
export function normalizeKind(kind: string): string {
  return kind.trim().toLowerCase();
}

export function humanize(value: string): string {
  const text = value.replace(/[_-]+/g, " ").trim().toLowerCase();
  return text.charAt(0).toUpperCase() + text.slice(1);
}
