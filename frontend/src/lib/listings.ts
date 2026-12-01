import type { Game, PriceObservation } from '../types/market'
import { parseName } from './variants'

export const sortOptions = {
  highest: 'Highest price',
  lowest: 'Lowest price',
  listings: 'Most listings',
  recent: 'Recently updated',
  name: 'Item name',
}
export type ListingSort = keyof typeof sortOptions

function categoryOf(row: PriceObservation, game: Game) {
  const { skin, variant } = parseName(row.item_name, game)
  if (game === 'dota2') return variant
  if (skin.includes(' | ')) return skin.split(' | ', 1)[0].trim()
  if (/\bcapsule\b/i.test(skin)) return 'Capsules'
  if (/\bcase$/i.test(skin)) return 'Cases'
  if (/\bsouvenir package$/i.test(skin)) return 'Souvenir packages'
  return 'Other items'
}

export function catalogIndex(rows: PriceObservation[], game: Game) {
  const latest = new Map<string, PriceObservation>()
  for (const row of rows) {
    const previous = latest.get(row.item_name)
    if (!previous || Date.parse(row.timestamp) > Date.parse(previous.timestamp)) latest.set(row.item_name, row)
  }
  return Array.from(latest.values(), row => ({ row, category: categoryOf(row, game) }))
}

export function filterListings(catalog: ReturnType<typeof catalogIndex>, query: string, category: string, sort: ListingSort) {
  const needle = query.trim().toLowerCase()
  const rows = catalog.filter(entry => (!category || entry.category === category)
    && entry.row.item_name.toLowerCase().includes(needle)).map(entry => entry.row)
  return rows.sort((a, b) => {
    let order = 0
    switch (sort) {
      case 'highest': order = b.lowest_price_minor - a.lowest_price_minor; break
      case 'lowest': order = a.lowest_price_minor - b.lowest_price_minor; break
      case 'listings': order = (b.listing_count ?? -1) - (a.listing_count ?? -1); break
      case 'recent': order = Date.parse(b.timestamp) - Date.parse(a.timestamp); break
    }
    return order || a.item_name.localeCompare(b.item_name)
  })
}
