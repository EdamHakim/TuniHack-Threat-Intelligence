// Small text helpers shared by the list and the panel.

export function fill(template: string, vars: Record<string, string | number>): string {
  return template.replace(/\{(\w+)\}/g, (m, k: string) => (k in vars ? String(vars[k]) : m))
}

export function num(v: number): string {
  return Number.isInteger(v) ? String(v) : v.toFixed(2)
}

export function day(iso: string, lang: string): string {
  // dates are calendar days; format in UTC so no timezone shifts them by one
  return new Intl.DateTimeFormat(lang, { day: 'numeric', month: 'short', year: 'numeric', timeZone: 'UTC' }).format(new Date(iso))
}

// real scores are EPSS-sized (often < 0.01): two significant digits keep close rows apart
export function score(v: number): string {
  return v >= 0.1 ? v.toFixed(2) : v > 0 ? v.toPrecision(2) : '0'
}

export function addDays(iso: string, n: number): string {
  return new Date(Date.parse(iso) + n * 86_400_000).toISOString().slice(0, 10)
}

export function daysBetween(a: string, b: string): number {
  return Math.round((Date.parse(b) - Date.parse(a)) / 86_400_000)
}
