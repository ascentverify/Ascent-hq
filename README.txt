ASCENT MUSIC STORE - updated repo (new website + your latest backend)

This is your full repo (Ascent-music-main) with the new website added.
What changed compared to your current repo:
  store.html        NEW website (home = Ascent Music, "/movie-box" = Movie Box page, "/ascent-music" = Ascent Music page; always opens in desktop layout on phones)
  assets/           NEW folder: all images and videos of the website
  store_server.py   your latest file + 2 small additions only: serves /assets and falls back to index.html if store.html is missing
  version.json      same data; only the two changelog lines that mentioned latency were reworded
  index.html        removed (it was an old copy of the previous page; the server uses store.html)
Everything else is exactly as before: Procfile, render.yaml, requirements.txt, server.py, logos, manifest.json, robots.txt, sitemap.xml, google verification file.

Render settings stay the same (render.yaml): service name ascent-music, start command
  uvicorn store_server:app --host 0.0.0.0 --port $PORT
Environment variables (Render dashboard -> Environment):
  SUPABASE_URL, SUPABASE_ANON_KEY, SUPABASE_SERVICE_ROLE_KEY,
  CLOUDINARY_CLOUD_NAME, CLOUDINARY_API_KEY, CLOUDINARY_API_SECRET
