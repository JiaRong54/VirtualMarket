import { useEffect, useState } from 'react'
import { useSearchParams } from 'react-router'
import { formatCount, formatDay } from '../lib/format'
import { loadEvaluation, loadStudy, type EvaluationReport, type StudyReport } from '../lib/history'
import type { Game } from '../types/market'

// The answer to our research question, written by loader/update_study.py,
// plus the evaluation numbers from loader/evaluate.py.

const TYPE_LABELS: Record<string, string> = {
  case: 'Case release',
  major: 'Major update',
  operation: 'Operation',
  balance: 'Balance patch',
  minor: 'Minor patch',
}

const pct = (x: number | null | undefined) => (x == null ? 'n/a' : `${x.toFixed(1)}%`)
const share = (x: number | null | undefined) => (x == null ? 'n/a' : `${Math.round(x * 100)}%`)

function verdict(p: number | undefined) {
  if (p == null) return { text: 'Not enough data', tone: 'muted' }
  if (p < 0.05) return { text: 'Bigger after updates', tone: 'up' }
  return { text: 'No clear difference', tone: 'muted' }
}

export function Research() {
  const [params] = useSearchParams()
  const game: Game = params.get('game') === 'dota2' ? 'dota2' : 'cs2'
  const [study, setStudy] = useState<{ game: Game; report: StudyReport | null } | null>(null)
  const [evaluation, setEvaluation] = useState<EvaluationReport | null | undefined>(undefined)

  useEffect(() => {
    const controller = new AbortController()
    loadStudy(controller.signal, game).then((r) => {
      if (!controller.signal.aborted) setStudy({ game, report: r })
    })
    return () => controller.abort()
  }, [game])

  useEffect(() => {
    const controller = new AbortController()
    loadEvaluation(controller.signal).then((r) => {
      if (!controller.signal.aborted) setEvaluation(r)
    })
    return () => controller.abort()
  }, [])

  const report = study?.game === game ? study.report : undefined
  const o = report?.overall
  const v = verdict(o?.p_value)
  const maxBar = Math.max(1, ...(report?.by_type ?? []).map((t) => t.after.median_pct ?? 0), o?.normal.median_pct ?? 0)
  const evalGame = evaluation?.games[game]

  return (
    <div className="research">
      <section className="card">
        <div className="card-head">
          <h2>Do game updates move skin prices?</h2>
          <span className="pill">{report === undefined ? 'loading' : report ? `${report.updates} updates` : 'no data yet'}</span>
        </div>

        {report && o ? (
          <>
            <div className="tiles research-tiles">
              <div className="tile">
                <span className="tile-label">Typical daily move after an update</span>
                <span className="tile-value">{pct(o.after.median_pct)}</span>
                <span className="tile-note">0 to {report.settings.after_update_days} days after, {formatCount(o.after.days)} item-days</span>
              </div>
              <div className="tile">
                <span className="tile-label">Typical daily move on a normal day</span>
                <span className="tile-value">{pct(o.normal.median_pct)}</span>
                <span className="tile-note">{formatCount(o.normal.days)} item-days</span>
              </div>
              <div className="tile">
                <span className="tile-label">After updates vs normal</span>
                <span className="tile-value">{o.ratio == null ? 'n/a' : `${o.ratio.toFixed(2)}x`}</span>
                <span className="tile-note">1.00x would mean no difference</span>
              </div>
              <div className="tile">
                <span className="tile-label">Result</span>
                <span className={`tile-value result-${v.tone}`}>{v.text}</span>
                <span className="tile-note">
                  p = {o.p_value ?? 'n/a'} (Mann-Whitney U); bigger {share(o.prob_after_bigger)} of the time
                </span>
              </div>
            </div>
            <p className="research-summary">
              Across {formatCount(report.items)} items since {formatDay(report.settings.from)}, a typical day right after a game
              update moved {pct(o.after.median_pct)}, compared with {pct(o.normal.median_pct)} on a normal day. If you pick one
              day from each group at random, the after-update day moved more {share(o.prob_after_bigger)} of the time.
            </p>
          </>
        ) : report === null ? (
          <div className="empty-state">
            <strong>No study results yet</strong>
            <span>Run loader/update_study.py after the history files and the update timeline are built.</span>
          </div>
        ) : null}
      </section>

      {report && report.by_type.length > 0 && (
        <section className="card">
          <div className="card-head">
            <h2>By update type</h2>
            <span className="muted">typical daily move in the days after each kind of update</span>
          </div>
          <div className="type-bars">
            {report.by_type.map((t) => (
              <div className="type-row" key={t.type}>
                <span className="type-name">
                  {TYPE_LABELS[t.type] ?? t.type}
                  <small>{t.events} {t.events === 1 ? 'update' : 'updates'}</small>
                </span>
                <span className="type-track">
                  <span className="type-bar" style={{ width: `${((t.after.median_pct ?? 0) / maxBar) * 100}%` }} />
                  <span className="type-normal" style={{ left: `${((o?.normal.median_pct ?? 0) / maxBar) * 100}%` }} />
                </span>
                <span className="type-value">
                  {pct(t.after.median_pct)}
                  <small>{t.ratio == null ? '' : `${t.ratio.toFixed(2)}x`}{t.p_value != null && t.p_value < 0.05 ? ' *' : ''}</small>
                </span>
              </div>
            ))}
            <p className="movers-note">
              Grey marker: a normal day ({pct(o?.normal.median_pct)}). * means the difference passes p &lt; 0.05.
            </p>
          </div>
        </section>
      )}

      {report && report.events.length > 0 && (
        <section className="card">
          <div className="card-head">
            <h2>Updates that moved the market most</h2>
            <span className="muted">compared with the {report.settings.baseline_days} days before each update</span>
          </div>
          <div className="table-wrap">
            <table className="market">
              <thead>
                <tr>
                  <th>Update</th>
                  <th>Day</th>
                  <th>Type</th>
                  <th className="num">Move after</th>
                  <th className="num">Month before</th>
                  <th className="num">Lift</th>
                </tr>
              </thead>
              <tbody>
                {report.events.slice(0, 10).map((e) => (
                  <tr key={`${e.date}-${e.label}`}>
                    <td className="item">{e.label}</td>
                    <td className="muted">{formatDay(e.date)}</td>
                    <td className="muted">{TYPE_LABELS[e.type] ?? e.type}</td>
                    <td className="num">{pct(e.median_pct)}</td>
                    <td className="num muted">{pct(e.baseline_pct)}</td>
                    <td className={`num change ${(e.lift ?? 0) > 1 ? 'up' : 'down'}`}>
                      {e.lift == null ? 'n/a' : `${e.lift.toFixed(2)}x`}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}

      <section className="card">
        <div className="card-head">
          <h2>How well the system works</h2>
          <span className="muted">{evaluation ? `measured ${formatDay(evaluation.generated.slice(0, 10))}` : ''}</span>
        </div>
        {evaluation && evalGame ? (
          <div className="tiles research-tiles">
            <div className="tile">
              <span className="tile-label">Freshness</span>
              <span className="tile-value">
                {evalGame.freshness.snapshot_age_hours == null ? 'n/a' : `${evalGame.freshness.snapshot_age_hours} h`}
              </span>
              <span className="tile-note">
                age of the newest prices; {share(evalGame.freshness.share_fresh_2d)} of items updated in 2 days
              </span>
            </div>
            <div className="tile">
              <span className="tile-label">Coverage</span>
              <span className="tile-value">{share(evalGame.gaps.coverage)}</span>
              <span className="tile-note">
                of days have a price; longest gap {evalGame.gaps.longest_gap_days} days
              </span>
            </div>
            <div className="tile">
              <span className="tile-label">Flag accuracy</span>
              <span className="tile-value">
                {evalGame.accuracy ? `${share(evalGame.accuracy.precision)} / ${share(evalGame.accuracy.recall)}` : 'not labeled yet'}
              </span>
              <span className="tile-note">
                {evalGame.accuracy ? `precision / recall on ${evalGame.accuracy.labeled} hand-labeled days` : 'run label_sample.py, then evaluate.py --labels'}
              </span>
            </div>
            <div className="tile">
              <span className="tile-label">Cost</span>
              <span className="tile-value">${evaluation.cost.monthly_usd.toFixed(2)}/mo</span>
              <span className="tile-note">
                {evaluation.cost.usd_per_million_obs == null ? '' : `$${evaluation.cost.usd_per_million_obs.toFixed(2)} per million price points`}
              </span>
            </div>
          </div>
        ) : evaluation === null || (evaluation && !evalGame) ? (
          <div className="empty-state">
            <strong>No evaluation yet</strong>
            <span>Run loader/evaluate.py on the server.</span>
          </div>
        ) : null}
      </section>
    </div>
  )
}
