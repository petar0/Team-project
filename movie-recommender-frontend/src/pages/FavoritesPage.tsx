import { SavedTitles } from '../components/titles/SavedTitles'

export function FavoritesPage() {
  return (
    <SavedTitles
      list="favorites"
      heading="Favorites"
      emptyTitle="No favorites yet"
      emptyText="Open a title you love and add it to your favorites. Your recommendations take them into account."
    />
  )
}
