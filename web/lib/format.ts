const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

export function formatDate(iso: string | null | undefined, long = false): string {
  if (!iso) return "No fixed date";
  const [y, m, d] = iso.split("-").map(Number);
  if (!y || !m || !d) return iso;
  return long ? `${d} ${["January","February","March","April","May","June","July","August","September","October","November","December"][m - 1]} ${y}` : `${d} ${MONTHS[m - 1]} ${y}`;
}

export function todayIso(): string {
  const now = new Date();
  return new Date(now.getTime() - now.getTimezoneOffset() * 60000).toISOString().slice(0, 10);
}

export function daysBetween(fromIso: string, toIso: string): number {
  return Math.round((Date.parse(toIso) - Date.parse(fromIso)) / 86400000);
}

export function countdownLabel(days: number | null): string {
  if (days === null) return "Date not fixed";
  if (days <= 0) return "In force";
  if (days < 60) return `In ${days} days`;
  const months = Math.round(days / 30.4);
  return months < 24 ? `In ${months} months` : `In ${(days / 365).toFixed(1)} years`;
}

export function ms(value: number): string {
  return value < 1 ? `${value.toFixed(2)} ms` : value < 100 ? `${value.toFixed(1)} ms` : `${Math.round(value)} ms`;
}

export function bytes(value: number): string {
  return value > 1e6 ? `${(value / 1e6).toFixed(1)} MB` : `${Math.round(value / 1e3)} kB`;
}
