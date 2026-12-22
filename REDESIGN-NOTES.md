# Ascent HQ redesign (Vite + React) — notes

## What changed
- NEW `frontend/`  Vite + React source (the whole new UI). Logic ported 1:1 from the old `store.html`:
  download-with-progress, `/version.json` merge, routing (`/`, `/ascent-music`, `/movie-box`, legacy `#movie-box`), SEO updates.
- NEW `dist/`      Pre-built output of `frontend/` (committed on purpose, so Render needs no Node build).
- CHANGED `store_server.py` (small edits): serves `dist/index.html` when it exists, mounts `dist/_app` at `/_app`,
  adds SEO + a route for `/ascent-drop`. The per-page SEO injection (`/ascent-music`, `/movie-box`, `/ascent-drop`) works on the new page.
- UNCHANGED: every API route, `/download/*`, auth, Cloudinary/Drive/Supabase code, `render.yaml`, `Procfile`,
  `requirements.txt`, `assets/`, `version.json`, `ascent_drop.py`, env var names, `store.html` (kept as automatic fallback).

## Ascent Drop
- `/ascent-drop` is now a page of the new site (same design as Movie Box). The card also shows in "Other apps" on every page,
  even if `/version.json` is slow/fails (defaults live at the end of `frontend/src/lib/data.js`; live values from `version.json` still override).
- Untouched and still served by `ascent_drop.py`: receiver pages `/ascent-drop/<slug>`, expired page, and all `/api/drop/*` endpoints.
- If `dist/` is missing, `/ascent-drop` falls back to the old server-rendered showcase page.

## Icons and videos (phone fix)
- `assets/*-160.png` are NEW light copies (160px) of the app icons; the 2048px `ascent-drop-icon.png` (2.8 MB) was too heavy for phone browsers.
  Originals are untouched and used as fallback. If an icon still fails, a letter badge is shown instead of a broken image.
- Background videos now play only while on screen and start with `preload="metadata"`.

## Deploy on Render (nothing to change in Render)
Build Command (as today):  `pip install -r requirements.txt`
Start Command (as today):  `uvicorn store_server:app --host 0.0.0.0 --port $PORT`

Optional (only if you want Render to rebuild the UI itself; needs Node on the service):
Build Command: `pip install -r requirements.txt && cd frontend && npm ci && npm run build`

## Rebuild locally after editing `frontend/`
    cd frontend && npm install && npm run build      # writes ../dist
    npm test                                         # 13 regression tests
    # dev with hot reload (backend on :8000):  uvicorn store_server:app --port 8000   +   npm run dev

## Rollback
Delete the `dist/` folder (or revert the commit): the server falls back to the old `store.html` by itself.

## Git flow (nothing is deployed until you merge to the branch Render watches)
    git checkout main && git pull
    git checkout -b backup/original-before-redesign && git push -u origin backup/original-before-redesign
    git checkout main && git checkout -b redesign/ui-ux-premium
    # copy the files from the zip over the repo, then:
    git add -A && git commit -m "Redesign: Vite + React UI" && git push -u origin redesign/ui-ux-premium
Review, and only then merge to `main`. (Render service has `autoDeployTrigger: commit`; check which branch it tracks.)

## Design knobs
`frontend/src/styles.css` top: `--img-filter` (images are black-and-white, colour on hover; set it to `none` for full colour),
colours/radius tokens in `:root`. The phone keeps the intentional `width=980` desktop viewport.
