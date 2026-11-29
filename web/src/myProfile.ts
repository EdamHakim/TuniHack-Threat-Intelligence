import type { Asset, Criticality } from './api'

// the saved profile lives only in this browser; the server forgets it on restart, so the app re-posts it on load
export const MINE = 'mine-'
const KEY = 'rassad.my-profile'
const CRITS: readonly string[] = ['internet-facing', 'internal', 'dev-only'] satisfies Criticality[]

const isAsset = (a: unknown): a is Asset =>
  typeof a === 'object' && a !== null && typeof (a as Asset).family === 'string' && CRITS.includes((a as Asset).criticality)

export function loadMine(): Asset[] | null {
  try {
    // the stored value can be edited by hand, so keep only well-formed items
    const raw: unknown = JSON.parse(localStorage.getItem(KEY) ?? 'null')
    const assets = Array.isArray(raw) ? raw.filter(isAsset) : []
    return assets.length ? assets.map(({ family, criticality }) => ({ family, criticality })) : null
  } catch {
    return null
  }
}

export function saveMine(assets: Asset[]): void {
  try {
    localStorage.setItem(KEY, JSON.stringify(assets))
  } catch {
    // storage blocked: the profile lasts for this visit only
  }
}

export function clearMine(): void {
  try {
    localStorage.removeItem(KEY)
  } catch {
    // storage blocked: nothing was saved
  }
}
