# Ascent HQ immersive sage redesign

## New route
- `/home` is a dedicated Ascent HQ landing page.
- `/` and `/ascent-music` continue to serve the existing Ascent Music experience.
- Existing app routes such as `/movie-box` and `/ascent-drop` remain unchanged.

## Visual direction
- Deep forest-green outer canvas with a large ivory hero panel.
- Custom generated 3D miniature landscape artwork in sage, mint, ivory and translucent glass.
- Editorial serif/sans typography pairing, pill navigation and buttons.
- Separate ecosystem product cards, principles section and closing CTA.
- Recoloured orb/ring 3D-style product art, soft shadows, borders and hover transitions.
- Uses the 10-shade palette as a coordinated system rather than applying every shade equally.

## Implementation
- React implementation: `frontend/src/components/HQHome.jsx`.
- React route selection: `frontend/src/App.jsx`.
- Styling: `frontend/src/styles.css`.
- Standalone server-served fallback page: `hq_home.html`, served directly at `/home` by `store_server.py` so the new route works without depending on a fresh frontend build.
- Added `/home` to `sitemap.xml`.
- Added an Ascent HQ link to the Ascent Music source navigation.

## Verification status
- Python server file syntax checked.
- A full Vite production build could not be run in this environment because npm dependency installation timed out and the offline npm cache did not contain all locked packages.
- The standalone `/home` page is included so the route does not depend on that build.
- The PNG concept preview is a static visual mockup, not a live browser screenshot.
