# MEMORY.md — helpdesk-demo

Memory between sessions. Keep it under ~50 lines; summarize or remove what no longer helps.

## Estado actual

- Tasks 1–13: `AGENTS.md`/`MEMORY.md`, UI audit, assignees, UTC + migration `c4f1a9b2d7e3`, HTTP smoke, Playwright (disposable DB, ports 5001/5174), admin users API + `/users` UI, unassignment, `bcrypt` removal, Vitest, Docker Compose verification with Windows Docker Desktop.
- Tasks 14–16 done: dark mode + deep-wine accent, three-state theme selector, AA contrast, `.btn-ready` in `/users`, centered dialogs with `m-auto`.
- Tasks 17–18 done: all 9 dev-only npm advisories cleared inside existing ranges; GitHub Actions CI runs pytest and frontend unit tests, lint and build on push/PR to `main` (E2E excluded: it needs the seeded DB).
- Tasks 19–21 done: migrations are the only schema source in development and production (`DevelopmentConfig` has no `CREATE_TABLES`); CI runs `flask db upgrade` + `flask db check` against SQLite and PostgreSQL. Tests keep the in-memory `create_all()`.
- Task 22 done: CI actions use `checkout@v7`, `setup-python@v7` and `setup-node@v7` (`node24`), so the Node 20 warnings are gone.
- Task 23 done: 15-minute access token kept in memory, 7-day refresh in an `HttpOnly` `SameSite=Strict` cookie scoped to `/api/auth`; CSRF double-submit via `X-CSRF-TOKEN`, single-flight silent refresh on 401, cookie-based bootstrap on reload and cookie-clearing logout.
- Tasks 24–25 done: Flask-Limiter 4.1.1 limits login (10/min), register (5/min) and refresh (60/min) per IP (`429` + `Retry-After`); JWTs allow `JWT_DECODE_LEEWAY=10` for host clock steps. `refresh_tokens` stores `jti`/`expires_at`/`revoked_at`: refresh rotates, a replayed revoked token revokes all sessions, logout revokes only its own; tokens from before the table need one re-login.
- Theme lives in `index.css` (semantic tokens overridden under `html.dark`, `@custom-variant dark`); `Navbar.tsx` cycles system → light → dark, stores `localStorage.theme` and follows `matchMedia` only while `system` is selected. `index.html` has the pre-paint script and updates `theme-color`.
- Palette: light accent `#7a1f2b`, dark accent `#b0475f`; auth aside uses `#7a1f2b` in both themes; `success` stays teal so state badges remain distinct from the accent.
- Solid `muted`/`faint` tokens replaced low-opacity `ink` text; Field hints, table headers, placeholders and secondary copy now meet 4.5:1.
- Verification after task 25: 73 pytest, 18 Vitest, 42 Playwright (desktop + mobile), lint and build pass.

## Aprendizajes y errores a evitar

- Attached files can be empty: verify with `read`/`wc -c` before relying on them. `create_all()` does not update an existing schema; use migrations or `flask db stamp head` first.
- A worktree has no `node_modules`; never commit the local symlink used to share them.
- `utc_now()` is a callable helper, not a value evaluated at import.
- Ports 5000 and 5173 belong to the user's servers; use 5001/5174 and stop only your own processes (Vite can leave a child alive after the shell is killed).
- A folded YAML `command: >` keeps embedded newlines; keep Compose shell commands on one line.
- Docker Desktop on Windows can be driven from WSL with an isolated Compose project and `down -v` afterwards; this distro currently has WSL integration disabled, so `docker` is unavailable here.
- The theme button precedes Sign in/Register in DOM order; the focus-order E2E must expect that order.
- Tailwind v4 preflight resets `margin` on `<dialog>`; without `m-auto` a modal opened via `showModal()` sticks to the top-left instead of centering.
- `text-ink/45`, `/55` and `/60` fail 4.5:1 on light surfaces; use `text-muted`/`text-faint` tokens. White text at reduced opacity on dark `#b0475f` fails AA; the deeper aside wine keeps it legible.
- Image generation failed with `Invalid credential`; do not claim a visual match without inspecting pixels.
- Flask-Limiter's `Limiter` is a process-wide singleton that rebuilds storage on each `init_app`; the 429 body handler still receives `X-RateLimit-*` and `Retry-After` from its `after_request` hook.
- A host clock jump invalidates E2E JWTs: this WSL host steps back ~2.5 s every ~30 s; the 10 s `JWT_DECODE_LEEWAY` absorbs it, but rerun after a larger jump instead of debugging the app. The reload test was also hit by an older flake (full page reload right after opening a ticket); the accessibility spec now navigates back through the UI.
- Flask-JWT-Extended's CSRF cookie path must be `/` so the SPA can read it; only the `HttpOnly` refresh cookie is scoped to `/api/auth`. Playwright specs must log in through the API for a token now that it is not in `localStorage`.

## Decisiones (y por qué)

- Spanish headings stay in `AGENTS.md` (template); app code, UI and comments stay English.
- Filters, pagination and dialogs live in URL search params for deep links and back/forward support.
- IBM Plex fonts load from Google Fonts with `preconnect`; no font npm dependency.
- Vitest restricts collection to `src/**/*.test.{ts,tsx}` so it does not pick up Playwright specs.
- Password hashing uses `werkzeug.security`; no explicit `bcrypt` requirement.
- Theme tokens override CSS variables rather than using many `dark:` utility variants; one source of truth for each theme.
- Theme state is persisted explicitly so the system preference is only the default; `theme-color` follows it to avoid browser-chrome mismatch.
- The refresh token lives in an `HttpOnly` cookie so XSS cannot read it; the access token stays in memory and a reload costs one `/auth/refresh` call. CORS uses exact origins because credentials forbid `*`. Rotation has strict reuse detection with no grace window, so two tabs refreshing at the same instant can log the user out; accepted for this app.

## Próximos pasos

1. The user approved the theme design; no further visual changes are pending.
2. Backlog: an optional database check in `/health`.
3. Visual fidelity from the generated target remains unverified: no target image was produced and the inspecting model cannot view pixels.
