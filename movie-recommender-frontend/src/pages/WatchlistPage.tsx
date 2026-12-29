import { SavedTitles } from '../components/titles/SavedTitles'

export function WatchlistPage() {
  return (
    <SavedTitles
      list="watchlist"
      heading="Watchlist"
      emptyTitle="Your watchlist is empty"
      emptyText="Use the bookmark on any title to save it here for later."
    />
  )
}
