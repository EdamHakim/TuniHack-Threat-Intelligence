// Mirrors src/tunihack_ti/api/schemas.py (DESIGN §5). Change both together.

export type Criticality = 'internet-facing' | 'internal' | 'dev-only'
export type Profile = { id: string; name: string; assets: { family: string; criticality: Criticality }[] }

export type ReasonCode = { code: string; value: number | string | null; source: string; seen_on: string | null }
export type ScoreBreakdown = { likelihood: number; relevance: number; momentum: number; score: number }
export type StoryItem = { id: string; kind: 'cve' | 'advisory' | 'poc' | 'kev'; source: string; first_seen: string; url: string }

export type StorySummary = {
  id: string
  title: string
  score: ScoreBreakdown
  reasons: ReasonCode[]
  matched_families: string[]
  contested: boolean
  emerging: boolean
}
export type StoryDetail = StorySummary & { members: StoryItem[] }

export type RankResponse = { profile: string; as_of: string; k: number; stories: StorySummary[]; global_watch: StorySummary[] }
export type RankedCve = { cve_id: string; score: ScoreBreakdown; reasons: ReasonCode[]; contested: boolean }
export type GlobalRankResponse = { as_of: string; k: number; cves: RankedCve[] }

export async function getJson<T>(path: string, signal?: AbortSignal): Promise<T> {
  const r = await fetch(`/api${path}`, { signal })
  if (!r.ok) throw new Error(`${r.status} ${path}`)
  return (await r.json()) as T
}

// the global ranking is CVE-level; give it the story shape so one list renders both
export function cveAsStory(c: RankedCve): StorySummary {
  return { id: c.cve_id, title: c.cve_id, score: c.score, reasons: c.reasons, matched_families: [], contested: c.contested, emerging: false }
}

export const isSynthetic = (id: string) => id.startsWith('SYN-')

export type ReplayEvent = { cve_id: string; kev_date: string; first_top20: string | null; lead_days: number | null }
export type ReplayResponse = { events: ReplayEvent[] }

// shortcut: synthetic stories hold exactly one CVE, so the ids map 1:1; the real F3 stories
// need the CVE taken from the story's members instead
export const cveOf = (id: string) => (id.startsWith('SYN-CVE-') ? id : id.replace(/^SYN-/, 'SYN-CVE-'))
export const storyOf = (cve: string) => cve.replace(/^SYN-CVE-/, 'SYN-')

export type TrendAlarm = { key: string; kind: 'family' | 'cwe'; since: string; statistic: number }
export type TrendsResponse = { as_of: string; alarms: TrendAlarm[] }

// the AI and LLM tooling families named in FEATURES.md F11; rows are filtered on the
// ai_stack reason instead, so this list only picks which trend alarms belong to the AI view
export const AI_FAMILIES = new Set(['Langflow', 'Ollama', 'vLLM', 'LangChain', 'ComfyUI', 'MLflow', 'Gradio'])
export const isAi = (s: StorySummary) => s.reasons.some((r) => r.code === 'ai_stack')

export type GraphNode = { id: string; kind: 'asset' | 'story' | 'item'; label: string; score: number | null }
export type GraphResponse = { nodes: GraphNode[]; edges: { source: string; target: string }[] }

export async function postJson<T>(path: string, body: unknown): Promise<T> {
  const r = await fetch(`/api${path}`, { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(body) })
  if (!r.ok) throw new Error(`${r.status} ${path}`)
  return (await r.json()) as T
}

// what-if edits are saved as throwaway profiles; the picker hides them
export const WHATIF = 'whatif-'
export type Asset = Profile['assets'][number]
