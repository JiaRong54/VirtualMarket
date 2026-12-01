import type { Game } from '../types/market'
import { useEffect, useState } from 'react'
import { MarketTable } from '../components/MarketTable'
import { loadLatestSnapshot, type Snapshot } from '../lib/api'
import { formatAge, formatCount } from '../lib/format'

export function Dashboard({ game = 'cs2' }: { game?: Game }) {
  const [snapshot, setSnapshot] = useState<Snapshot | null>(null)

  // Pick up cloud-published observations without rebuilding or reloading the page.
  useEffect(() => {
    const controller = new AbortController()
    let pending = false
    let previousPayload = ''
    const refresh = async () => {
      if (pending || document.hidden) return
      pending = true
      const next = await loadLatestSnapshot(controller.signal, game)
      if (!controller.signal.aborted && next) {
        const payload = JSON.stringify(next)
        if (payload !== previousPayload) {
          previousPayload = payload
          setSnapshot(next)
        }
      }
      pending = false
    }
    void refresh()
    const onVisible = () => { if (!document.hidden) void refresh() }
    document.addEventListener('visibilitychange', onVisible)
    const timer = window.setInterval(() => void refresh(), 15_000)
    return () => {
      controller.abort()
      window.clearInterval(timer)
      document.removeEventListener('visibilitychange', onVisible)
    }
  }, [game])

  const tiles = [
    {
      label: 'Items tracked',
      value: snapshot ? formatCount(snapshot.item_count) : '--',
      note: 'from the latest snapshot',
    },
    {
      label: 'Latest observation',
      value: snapshot?.collected_at ? formatAge(snapshot.collected_at) : '--',
      note: 'Steam Market; each row has its own update time',
    },
    { label: 'Biggest move today', value: '--', note: 'once detection is live' },
  ]

  return (
    <>
      <div className="tiles tiles-3">
        {tiles.map((t) => (
          <div className="tile" key={t.label}>
            <span className="tile-label">{t.label}</span>
            <span className="tile-value">{t.value}</span>
            <span className="tile-note">{t.note}</span>
          </div>
        ))}
      </div>

      <MarketTable rows={snapshot?.rows ?? []} game={game} />
    </>
  )
}
