import type { Game } from '../types/market'
// Steam price history, written by loader/steam_history.py into public/data/csgo2/history/.

/** [date "2014-08-14", median sale price in cents, number sold that day] */
export type DailyPoint = [string, number, number]

export interface HistoryIndexEntry {
  item_name: string
  game: string
  file: string
  days: number
  first: string
  last: string
  // Added by convert_history.py for the Price Movements page.
  // Missing in an index.json made before that, so they are optional.
  price?: number // last day's price, in cents
  prev?: Record<string, number | null> // price 1, 7 and 30 days before the last day
  sold_7d?: number // units sold over the last 7 days
}

export interface ItemHistory {
  item_name: string
  game: string
  source: string
  points: DailyPoint[]
}

/** A game update to mark on the chart. Written by loader/build_events.py from timeline/update_events.csv. */
export interface UpdateEvent {
  date: string // "2026-10-01"
  label: string
  type?: string // major, case, operation, balance or minor
}

const BASE = './data'

async function getJson<T>(url: string, signal?: AbortSignal): Promise<T | null> {
  try {
    const res = await fetch(url, { signal, cache: 'no-cache' })
    if (!res.ok) return null
    return (await res.json()) as T
  } catch {
    // Missing file or not JSON (the dev server answers missing files with the page itself).
    return null
  }
}

export async function loadHistoryIndex(signal?: AbortSignal, game: Game = 'cs2'): Promise<HistoryIndexEntry[]> {
  const data = await getJson<{ items?: HistoryIndexEntry[] }>(`${BASE}${game === 'dota2' ? '/dota2' : '/csgo2'}/history/index.json`, signal)
  return Array.isArray(data?.items) ? data.items.filter((item) => item.game === game) : []
}

export async function loadItemHistory(file: string, signal?: AbortSignal, game: Game = 'cs2'): Promise<ItemHistory | null> {
  const data = await getJson<ItemHistory>(`${BASE}${game === 'dota2' ? '/dota2' : '/csgo2'}/history/${encodeURIComponent(file)}`, signal)
  return data && data.game === game && Array.isArray(data.points) ? data : null
}

export async function loadEvents(signal?: AbortSignal, game: Game = 'cs2'): Promise<UpdateEvent[]> {
  const data = await getJson<UpdateEvent[]>(`${BASE}${game === 'dota2' ? '/dota2' : '/csgo2'}/events.json`, signal)
  return Array.isArray(data) ? data.filter((e) => e && e.date && e.label) : []
}

/** Link to an item's page. Names contain | and spaces, so they are encoded. */
export function itemPath(name: string, game: Game = 'cs2'): string {
  return `${game === 'dota2' ? '/dota2' : ''}/item/${encodeURIComponent(name)}`
}

/** One unusual day, written by loader/flag_anomalies.py. */
export interface AnomalyFlag {
  item_name: string
  file: string
  date: string
  before: number // cents, previous trading day
  price: number // cents, the flagged day
  change_pct: number
  z: number // how many "normal daily moves" away this day was
  sold: number
  update: { date: string; label: string; type: string; days_after: number } | null
}

export interface AnomalyReport {
  generated: string
  settings: { window_days: number; threshold: number; min_sold: number; after_update_days: number }
  summary: {
    items: number
    days_scored: number
    flags: number
    flags_near_update: number
    share_flags_near_update: number
    share_days_near_update: number
    ratio: number | null
  }
  flags: AnomalyFlag[]
}

export async function loadAnomalies(signal?: AbortSignal, game: Game = 'cs2'): Promise<AnomalyReport | null> {
  const data = await getJson<AnomalyReport>(`${BASE}${game === 'dota2' ? '/dota2' : '/csgo2'}/anomalies.json`, signal)
  return data && Array.isArray(data.flags) && data.summary ? data : null
}

/** One side of an after-update vs normal-day comparison (update_study.py). */
export interface StudyGroup {
  days: number
  median_pct: number | null
  mean_pct: number | null
}

export interface StudyComparison {
  after: StudyGroup
  normal: StudyGroup
  ratio?: number | null
  p_value?: number
  prob_after_bigger?: number
}

export interface StudyReport {
  generated: string
  settings: { after_update_days: number; min_sold: number; from: string; baseline_days: number }
  items: number
  updates: number
  overall: StudyComparison
  by_type: (StudyComparison & { type: string; events: number })[]
  events: { date: string; label: string; type: string; item_days: number; median_pct: number; baseline_pct: number; lift: number | null }[]
}

export async function loadStudy(signal?: AbortSignal, game: Game = 'cs2'): Promise<StudyReport | null> {
  const data = await getJson<StudyReport>(`${BASE}${game === 'dota2' ? '/dota2' : '/csgo2'}/study.json`, signal)
  return data && data.overall && Array.isArray(data.by_type) ? data : null
}

/** Evaluation numbers from loader/evaluate.py, one file for both games. */
export interface EvaluationReport {
  generated: string
  games: Record<string, {
    freshness: { snapshot_age_hours: number | null; items: number; items_fresh_2d: number; share_fresh_2d: number | null }
    gaps: { coverage: number | null; missing_days: number; longest_gap_days: number; observations: number }
    accuracy?: { labeled: number; precision: number | null; recall: number | null }
  }>
  cost: { monthly_usd: number; usd_per_million_obs: number | null; hourly_usd: number }
}

export async function loadEvaluation(signal?: AbortSignal): Promise<EvaluationReport | null> {
  const data = await getJson<EvaluationReport>(`${BASE}/evaluation.json`, signal)
  return data && data.games ? data : null
}
