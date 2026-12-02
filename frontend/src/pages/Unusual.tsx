import type { Game } from '../types/market'
import { UnusualMoves } from '../components/UnusualMoves'

// Its own page so plain price movement (Price Movements) and flagged
// anomalies (here) are not mixed together.
export function Unusual({ game = 'cs2' }: { game?: Game }) {
  return <UnusualMoves game={game} />
}
