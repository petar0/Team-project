# JSON examples for the frontend

Real responses of the API, recorded with the sample data. Use them as mock data until the frontend is connected.

| File | Request |
|---|---|
| `auth_register.json` | `POST /auth/register` |
| `auth_login.json` | `POST /auth/login` (the token is a placeholder) |
| `titles.json` | `GET /titles` |
| `titles_search.json` | `GET /titles/search?q=lord` |
| `title_detail.json` | `GET /titles/{id}` |
| `genres.json` | `GET /genres` |
| `user_profile.json` | `GET` and `PUT /users/me` |
| `user_preferences.json` | `GET` and `PUT /users/me/preferences` |
| `ratings.json` | `GET /ratings` |
| `rating_created.json` | `POST /ratings`, `GET` and `PUT /ratings/{title_id}` |
| `watchlist.json` | `GET /watchlist` |
| `favorites.json` | `GET /favorites` |
| `recommendations.json` | `GET /recommendations` |
| `recommendations_popular.json` | `GET /recommendations/popular` |
| `recommendations_similar.json` | `GET /recommendations/similar/{id}` |
| `error_*.json` | One example for each error status |

`POST /watchlist` and `POST /favorites` return one element of the `items` list. `DELETE` returns status 204 without a body.

`poster_url` and `overview` can be `null`, so show a placeholder.
