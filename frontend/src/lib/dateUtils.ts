/**
 * Universal Date & Timestamp Utilities for HRYAAR PoSH Enterprise System.
 * 
 * Guarantees 100% synchronized time display (IST UTC+05:30 in India or user's local timezone)
 * across all audit trails, security sessions, webinars, and live event streams.
 * Automatically detects and normalizes naive UTC ISO strings (without 'Z') to prevent
 * the standard 5.5-hour JavaScript Date parsing discrepancy.
 */

export function parseUtcDate(value: string | number | Date | null | undefined): Date | null {
  if (!value) return null;
  if (value instanceof Date) {
    return isNaN(value.getTime()) ? null : value;
  }
  if (typeof value === 'number') {
    const d = new Date(value);
    return isNaN(d.getTime()) ? null : d;
  }

  let str = String(value).trim();
  if (!str) return null;

  // If it's an ISO datetime string without explicit timezone offset (+HH:mm or Z),
  // append 'Z' so JavaScript Date parser treats it as UTC instead of local client time.
  // Example: "2026-11-29T10:05:32" -> "2026-11-29T10:05:32Z"
  if (/^\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}:\d{2}/.test(str)) {
    if (!str.endsWith('Z') && !/[+-]\d{2}:?\d{2}$/.test(str)) {
      str = str.replace(' ', 'T') + 'Z';
    }
  }

  const parsed = new Date(str);
  return isNaN(parsed.getTime()) ? null : parsed;
}

export function formatDateTime(
  value: string | number | Date | null | undefined,
  options?: Intl.DateTimeFormatOptions
): string {
  const date = parseUtcDate(value);
  if (!date) return '—';

  const defaultOptions: Intl.DateTimeFormatOptions = {
    day: '2-digit',
    month: 'short',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
    hour12: true,
    ...options,
  };

  return date.toLocaleString('en-IN', defaultOptions);
}

export function formatDateTimeShort(
  value: string | number | Date | null | undefined
): string {
  const date = parseUtcDate(value);
  if (!date) return '—';

  return date.toLocaleString('en-IN', {
    day: '2-digit',
    month: 'short',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
    hour12: true,
  });
}

export function formatDate(
  value: string | number | Date | null | undefined,
  options?: Intl.DateTimeFormatOptions
): string {
  const date = parseUtcDate(value);
  if (!date) return '—';

  const defaultOptions: Intl.DateTimeFormatOptions = {
    day: '2-digit',
    month: 'short',
    year: 'numeric',
    ...options,
  };

  return date.toLocaleDateString('en-IN', defaultOptions);
}

export function formatTime(
  value: string | number | Date | null | undefined,
  options?: Intl.DateTimeFormatOptions
): string {
  const date = parseUtcDate(value);
  if (!date) return '—';

  const defaultOptions: Intl.DateTimeFormatOptions = {
    hour: '2-digit',
    minute: '2-digit',
    hour12: true,
    ...options,
  };

  return date.toLocaleTimeString('en-IN', defaultOptions);
}

export function formatTimeAgo(value: string | number | Date | null | undefined): string {
  const date = parseUtcDate(value);
  if (!date) return '—';

  const now = Date.now();
  const diffMs = now - date.getTime();
  const diffSec = Math.floor(diffMs / 1000);

  if (diffSec < 5) return 'Just now';
  if (diffSec < 60) return `${diffSec}s ago`;
  const diffMin = Math.floor(diffSec / 60);
  if (diffMin < 60) return `${diffMin}m ago`;
  const diffHours = Math.floor(diffMin / 60);
  if (diffHours < 24) return `${diffHours}h ago`;
  const diffDays = Math.floor(diffHours / 24);
  if (diffDays === 1) return 'Yesterday';
  if (diffDays < 30) return `${diffDays}d ago`;
  const diffMonths = Math.floor(diffDays / 30);
  if (diffMonths < 12) return `${diffMonths}mo ago`;
  return `${Math.floor(diffMonths / 12)}y ago`;
}
