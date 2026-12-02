// The sections of the app. The sidebar and the router both read from this
// list, so adding a section means adding one entry here and one page file.

export interface Section {
  path: string
  label: string
  icon: 'dashboard' | 'watchlist' | 'compare' | 'movements' | 'unusual' | 'research' | 'profile'
  blurb: string
}

export const SECTIONS: Section[] = [
  {
    path: '/',
    label: 'Dashboard',
    icon: 'dashboard',
    blurb: 'Market overview and the main price table',
  },
  {
    path: '/watchlist',
    label: 'Watchlist',
    icon: 'watchlist',
    blurb: 'Items you follow and how far they moved since you added them',
  },
  {
    path: '/compare',
    label: 'Compare',
    icon: 'compare',
    blurb: 'Variants of the same skin, side by side',
  },
  {
    path: '/movements',
    label: 'Price Movements',
    icon: 'movements',
    blurb: 'Biggest gains and drops over 1, 7 or 30 days',
  },
  {
    path: '/unusual',
    label: 'Unusual Moves',
    icon: 'unusual',
    blurb: 'Days far outside an item\'s normal range, lined up against game updates',
  },
  {
    path: '/research',
    label: 'Research',
    icon: 'research',
    blurb: 'Do game updates move skin prices? Our results and evaluation',
  },
  {
    path: '/profile',
    label: 'Profile',
    icon: 'profile',
    blurb: 'Your account and saved watchlist',
  },
]

// Facts about the pipeline that are true today. Shown in the sidebar.
export const PIPELINE = {
  source: 'Steam Market',
  refresh: 'Latest observations',
  game: 'CS2',
}
