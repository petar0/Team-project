# CineMatch frontend

Web app for finding movies and TV series. It uses the API in [`../movie-recommender-backend`](../movie-recommender-backend).

React 19 · TypeScript · Vite · Tailwind CSS 4 · Axios · React Router 7 · Lucide

## Quick start

You need Node.js 22.13 or newer and the backend running (see its README).

```powershell
npm install
npm run dev
```

Open <http://localhost:5173>. The backend's CORS settings allow this address and `http://localhost:3000`. For any other address, add it to `CORS_ORIGINS` in the backend's `.env`.

| Command | Purpose |
|---|---|
| `npm run dev` | Development server |
| `npm run build` | Type check and production build in `dist/` |
| `npm run lint` | ESLint |
| `npm run preview` | Serve the build locally, on port 4173, which needs adding to `CORS_ORIGINS` |

### Settings

| Variable | Default | Purpose |
|---|---|---|
| `VITE_API_URL` | `http://localhost:8000` | Address of the backend |

Copy `.env.example` to `.env.local` to change it, then restart the server. The value is fixed at build time and is public.

### Hosting

The app is a single page with client-side routes, so the web server must answer unknown paths with `index.html`.

## Pages

| Path | Access | Content |
|---|---|---|
| `/` | Everyone | Popular titles and genres; personal picks when signed in |
| `/discover` | Everyone | Search, filters, sorting, pages. The state is in the URL |
| `/titles/:id` | Everyone | Details, cast and crew, similar titles. Rating and saving need an account |
| `/login`, `/register` | Guests | |
| `/onboarding` | Members | Choice of genres after registration; can be skipped |
| `/watchlist`, `/favorites` | Members | |
| `/profile` | Members | Account details, favorite genres, ratings |

Guests who try to rate or save get a sign-in dialog. Guests who open a member page go to `/login`. Both return to where they were afterwards.

## Structure

| Folder | Content |
|---|---|
| `src/types` | Types of the API, one file per backend schema file |
| `src/services` | The only code that talks to the API: Axios client, errors, one function per endpoint |
| `src/context` | Shared state: session, library, toasts, sign-in dialog |
| `src/hooks` | Access to the contexts, `useAsync` for loading, `useDraft` for typed input |
| `src/components` | `ui` (basic parts), `forms`, `titles`, `layout` |
| `src/pages` | One component per route |
| `src/utils` | Pure functions: formatting, validation, URL filters, poster art |
| `src/router.tsx` | Routes. Pages other than Home load on demand |

`useAsync(loader)` handles loading, errors, retry and cancelling. The loader must keep its identity between renders: a function outside the component, or `useCallback`.

## API integration

| Service | Endpoints |
|---|---|
| `authService` | `POST /auth/register`, `POST /auth/login` |
| `userService` | `GET`, `PUT /users/me` and `/users/me/preferences` |
| `titleService` | `GET /titles`, `/titles/search`, `/titles/{id}`, `/genres` |
| `libraryService` | `GET`, `POST`, `DELETE` for `/watchlist` and `/favorites`; `GET`, `POST`, `PUT`, `DELETE` for `/ratings` |
| `recommendationService` | `GET /recommendations`, `/recommendations/popular`, `/recommendations/similar/{id}` |

- **Login** sends form data with the email as `username`. Registration returns no token, so the app signs in right after it.
- **Session.** The token is in `localStorage` and is sent as a Bearer header. A 401 for the current token ends the session, shows a notice and keeps the guest pages usable. Signing in or out is followed by other open tabs. The API has no logout or refresh endpoint: signing out deletes the token, and a session ends after `ACCESS_TOKEN_EXPIRE_MINUTES`.
- **Errors** become an `ApiError` with the readable `detail`, the status and the 422 field messages.
- **Several genres** are sent as `?genre=Drama&genre=Crime`. The API returns titles with any of them.
- **Saved state.** Title responses do not say whether you saved or rated a title. `LibraryProvider` reads the three lists once after sign-in, 100 entries per request, and keeps the ids.
- **Recommendations** come from the API in its order and with its `reason`. The app calculates nothing. If the personal list fails or is empty, popular titles take its place and a note says so.

### Posters

The app shows `poster_url` when there is one. If it is `null` or the image does not load, `PosterArt` draws a poster from the title's name and id. Neither the sample nor the real dataset has posters, so all of them are drawn.

### Data credits

The footer in `AppLayout` has a sentence that IMDb requires word for word. Keep it as long as the app shows IMDb data.

## Known limits

- `localStorage` can be read by any script on the page. Moving the token to an `HttpOnly` cookie needs a change in the backend.
- Changing or resetting a password and deleting an account are not in the app, because the API has no endpoints for them.
- Managing the catalogue (administrators) is not part of this app; use Swagger or Postman.
- There are no automated tests in this folder, because the project has no test library.

## Font

Archivo, under the SIL Open Font License (`src/assets/fonts/OFL.txt`). It is served with the app; no request goes to a font service.
