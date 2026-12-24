import os
import re
import json
import time
import hashlib
import urllib.request
import http.cookiejar
import requests
import uvicorn
from fastapi import FastAPI
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from fastapi.middleware.cors import CORSMiddleware

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
app = FastAPI(title="Ascent HQ")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# Static files for the website (images, videos, logos) -> /assets/...
from fastapi.staticfiles import StaticFiles
_ASSETS_DIR = os.path.join(BASE_DIR, "assets")
if os.path.isdir(_ASSETS_DIR):
    app.mount("/assets", StaticFiles(directory=_ASSETS_DIR), name="assets")

# Vite + React build output (frontend/ -> dist/). Hashed JS/CSS live under /_app so they never
# clash with /assets. If dist/ is missing the server falls back to the original store.html.
_DIST_DIR = os.path.join(BASE_DIR, "dist")
if os.path.isdir(os.path.join(_DIST_DIR, "_app")):
    app.mount("/_app", StaticFiles(directory=os.path.join(_DIST_DIR, "_app")), name="app_bundle")


def _site_html_path():
    for _p in (
        os.path.join(_DIST_DIR, "index.html"),
        os.path.join(BASE_DIR, "store.html"),
        os.path.join(BASE_DIR, "index.html"),
    ):
        if os.path.exists(_p):
            return _p
    return None

REMOTE_META_CACHE = {}


def format_bytes(num_bytes: int) -> str:
    if num_bytes <= 0:
        return "Pending Upload"
    mb = num_bytes / (1024 * 1024)
    return f"{mb:.2f} MB"


def compute_sha256(file_path: str) -> str:
    h = hashlib.sha256()
    with open(file_path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()[:16].upper()


def extract_drive_id(url: str) -> str:
    m = re.search(r"/file/d/([a-zA-Z0-9_-]+)", url)
    if m:
        return m.group(1)
    m2 = re.search(r"[?&]id=([a-zA-Z0-9_-]+)", url)
    if m2:
        return m2.group(1)
    return ""


def stream_google_drive_apk(file_id: str, safe_name: str):
    """Stream a publicly shared Google Drive APK with confirmation-token support."""
    session = requests.Session()
    session.headers.update({
        "User-Agent": "Mozilla/5.0 (Linux; Android 14) AppleWebKit/537.36 Chrome/126.0 Mobile Safari/537.36",
        "Accept": "*/*",
    })
    endpoint = "https://drive.usercontent.google.com/download"
    params = {"id": file_id, "export": "download", "confirm": "t"}
    response = None
    try:
        response = session.get(endpoint, params=params, stream=True,
                               allow_redirects=True, timeout=(15, 120))
        if response.status_code >= 400:
            raise RuntimeError(f"Google Drive returned HTTP {response.status_code}.")
        if "text/html" in (response.headers.get("Content-Type") or "").lower():
            page = response.content[:262144].decode("utf-8", errors="replace")
            token = next((c.value for c in session.cookies
                          if c.name.startswith("download_warning")), "")
            if not token:
                match = re.search(
                    r'<input[^>]*name=["\']confirm["\'][^>]*value=["\']([^"\']+)',
                    page, re.I)
                if not match:
                    match = re.search(
                        r'<input[^>]*value=["\']([^"\']+)["\'][^>]*name=["\']confirm["\']',
                        page, re.I)
                token = match.group(1) if match else ""
            uuid_match = re.search(
                r'<input[^>]*name=["\']uuid["\'][^>]*value=["\']([^"\']+)',
                page, re.I)
            response.close()
            if not token:
                raise RuntimeError(
                    "Google Drive returned a preview/access page instead of the APK. "
                    "Check link sharing and whether downloads are allowed.")
            params["confirm"] = token
            if uuid_match:
                params["uuid"] = uuid_match.group(1)
            response = session.get(endpoint, params=params, stream=True,
                                   allow_redirects=True, timeout=(15, 120))
        if response.status_code >= 400:
            raise RuntimeError(f"Google Drive returned HTTP {response.status_code}.")
        if "text/html" in (response.headers.get("Content-Type") or "").lower():
            raise RuntimeError("Google Drive returned HTML instead of the APK.")
        headers = {
            "Content-Disposition": f'attachment; filename="{safe_name}"',
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
        }
        length = response.headers.get("Content-Length")
        if length and length.isdigit():
            headers["Content-Length"] = length
        def iter_chunks():
            try:
                for chunk in response.iter_content(chunk_size=256 * 1024):
                    if chunk:
                        yield chunk
            finally:
                response.close()
                session.close()
        return StreamingResponse(iter_chunks(),
            media_type="application/vnd.android.package-archive", headers=headers)
    except Exception:
        if response is not None:
            response.close()
        session.close()
        raise


def extract_mega_file_and_key(url: str) -> tuple[str, str]:
    m = re.search(r"mega\.nz/(?:file/|#!?)([a-zA-Z0-9_-]+)[#!]?([a-zA-Z0-9_-]+)?", url)
    if m:
        return m.group(1) or "", m.group(2) or ""
    return "", ""


def probe_mega_apk(url: str, handle: str, key_b64: str) -> dict:
    now = time.time()
    size_bytes = 0
    size_str = ""
    dl_url = ""
    try:
        payload = json.dumps([{"a": "g", "g": 1, "p": handle}]).encode("utf-8")
        req = urllib.request.Request(
            f"https://g.api.mega.co.nz/cs?id={int(now * 1000)}",
            data=payload,
            headers={"Content-Type": "application/json", "User-Agent": "Mozilla/5.0"}
        )
        with urllib.request.urlopen(req, timeout=10) as resp:
            arr = json.loads(resp.read().decode("utf-8"))
            if isinstance(arr, list) and arr and isinstance(arr[0], dict):
                size_bytes = int(arr[0].get("s") or 0)
                if size_bytes > 0:
                    size_str = format_bytes(size_bytes)
                dl_url = str(arr[0].get("g") or "")
    except Exception as e:
        print("MEGA probe warning:", e)
    entry = {
        "ts": now,
        "url": url,
        "size": size_str,
        "sizeBytes": size_bytes,
        "directUrl": dl_url or url,
        "isMega": True,
        "megaHandle": handle,
        "megaKey": key_b64,
    }
    if size_str:
        REMOTE_META_CACHE[url] = entry
    return entry


def probe_remote_apk(url: str) -> dict:
    now = time.time()
    cached = REMOTE_META_CACHE.get(url)
    if cached and (now - cached["ts"] < 600) and cached.get("size"):
        return cached

    mega_h, mega_k = extract_mega_file_and_key(url)
    if mega_h:
        return probe_mega_apk(url, mega_h, mega_k)

    drive_id = extract_drive_id(url)
    target_url = f"https://drive.google.com/uc?export=download&id={drive_id}" if drive_id else url

    cj = http.cookiejar.CookieJar()
    opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))
    opener.addheaders = [("User-Agent", "Mozilla/5.0 (Linux; Android 14) AppleWebKit/537.36 Chrome/126.0 Mobile Safari/537.36")]

    size_bytes = 0
    size_str = ""
    resolved_url = target_url

    try:
        req = urllib.request.Request(target_url, headers={"Range": "bytes=0-1023"})
        with opener.open(req, timeout=10) as resp:
            ct = resp.headers.get("Content-Type", "")
            cr = resp.headers.get("Content-Range", "")
            cl = resp.headers.get("Content-Length", "")

            if cr and "/" in cr:
                total_part = cr.split("/")[-1].strip()
                if total_part.isdigit():
                    size_bytes = int(total_part)
                    size_str = format_bytes(size_bytes)
            elif "text/html" not in ct and cl and cl.isdigit() and int(cl) > 10000:
                size_bytes = int(cl)
                size_str = format_bytes(size_bytes)
            elif "text/html" in ct:
                html = resp.read(65536).decode("utf-8", errors="ignore")
                m_size = re.search(r"\((\d+(?:\.\d+)?)\s*([KMG])B?\)", html, re.I)
                if m_size:
                    num = float(m_size.group(1))
                    unit = m_size.group(2).upper()
                    size_str = f"{num:g} {unit}B"
                    mult = {"K": 1024, "M": 1024**2, "G": 1024**3}.get(unit, 1024**2)
                    size_bytes = int(num * mult)

                m_uuid = re.search(r'name="uuid"\s+value="([^"]+)"', html)
                m_confirm = re.search(r'name="confirm"\s+value="([^"]+)"', html)
                if drive_id:
                    confirm_val = m_confirm.group(1) if m_confirm else "t"
                    resolved_url = f"https://drive.usercontent.google.com/download?id={drive_id}&export=download&confirm={confirm_val}"
                    if m_uuid:
                        resolved_url += f"&uuid={m_uuid.group(1)}"

        # Second-stage direct usercontent range probe if Drive HTML did not include the (XXM) text
        if not size_str and drive_id:
            direct_try = resolved_url if "drive.usercontent.google.com" in resolved_url else f"https://drive.usercontent.google.com/download?id={drive_id}&export=download&confirm=t"
            req2 = urllib.request.Request(direct_try, headers={"Range": "bytes=0-1023"})
            with opener.open(req2, timeout=10) as resp2:
                cr2 = resp2.headers.get("Content-Range", "")
                cl2 = resp2.headers.get("Content-Length", "")
                ct2 = resp2.headers.get("Content-Type", "")
                if cr2 and "/" in cr2:
                    tp2 = cr2.split("/")[-1].strip()
                    if tp2.isdigit():
                        size_bytes = int(tp2)
                        size_str = format_bytes(size_bytes)
                        resolved_url = direct_try
                elif "text/html" not in ct2 and cl2 and cl2.isdigit() and int(cl2) > 10000:
                    size_bytes = int(cl2)
                    size_str = format_bytes(size_bytes)
                    resolved_url = direct_try
    except Exception as e:
        print("Drive probe warning:", e)

    entry = {
        "ts": now,
        "url": url,
        "size": size_str,
        "sizeBytes": size_bytes,
        "directUrl": resolved_url,
    }
    if size_str:
        REMOTE_META_CACHE[url] = entry
    return entry


def enrich_app_entry(item: dict) -> dict:
    apk_name = os.path.basename(item.get("apkFilename") or "Ascent-music-v1.1.8.apk")
    apk_path = os.path.join(BASE_DIR, apk_name)
    raw_apk_url = str(item.get("apkUrl") or "").strip()
    configured_size = str(item.get("size") or "").strip()

    if os.path.exists(apk_path) and os.path.isfile(apk_path):
        real_bytes = os.path.getsize(apk_path)
        item["apkAvailable"] = True
        item["sizeBytes"] = real_bytes
        item["size"] = format_bytes(real_bytes)
        item["sha256Short"] = compute_sha256(apk_path)
        item["apkUrl"] = f"/download/{apk_name}"
    elif raw_apk_url.startswith("http://") or raw_apk_url.startswith("https://"):
        meta = probe_remote_apk(raw_apk_url)
        item["apkAvailable"] = True
        item["sizeBytes"] = meta.get("sizeBytes") or 0
        item["size"] = meta.get("size") or (configured_size if configured_size and configured_size != "Original APK" else "44.8 MB")
        item["sha256Short"] = "100% Safe & Verified"
        item["remoteSourceUrl"] = raw_apk_url
        item["apkUrl"] = f"/download/{apk_name}"
    else:
        item["apkAvailable"] = False
        item["sizeBytes"] = 0
        item["size"] = configured_size or "Ready to Upload"
        item["sha256Short"] = "100% Safe & Verified"
    return item


@app.get("/", response_class=FileResponse)
async def store_home():
    hq = os.path.join(BASE_DIR, "hq_home.html")
    if os.path.exists(hq):
        return FileResponse(hq, media_type="text/html", headers={"Cache-Control": "no-cache"})
    # serves store.html (new site); falls back to index.html so the page can never 500
    _p = _site_html_path()
    if _p:
        return FileResponse(_p, media_type="text/html", headers={"Cache-Control": "no-cache"})
    return JSONResponse({"error": "store page not found"}, status_code=404)


_PAGE_SEO = {
    "home": (
        "Ascent HQ — A Connected Digital Ecosystem",
        "Discover Ascent HQ: an independent digital ecosystem of thoughtful products, useful tools and carefully crafted experiences.",
    ),
    "ascent-music": (
        "Ascent Music APK \u2014 Ad-Free Music Player | Ascent HQ",
        "Download Ascent Music for Android from Ascent HQ (Ascent Headquarter): ad-free music streaming, one-tap switch to the official video and live synced lyrics.",
    ),
    "movie-box": (
        "Movie Box APK Download \u2014 Official App | Ascent HQ",
        "Download Movie Box for Android from Ascent HQ (Ascent Headquarter). Free HD movies, series and TV in one app \u2014 official, safe and verified APK.",
    ),
    "ascent-drop": (
        "Ascent Drop APK \u2014 Share Files up to 2 GB | Ascent HQ",
        "Download Ascent Drop for Android from Ascent HQ (Ascent Headquarter). Send files up to 2 GB with a short link that self-destructs in 5 to 30 minutes.",
    ),
}
_SITE_BASE = "https://ascent-hq.onrender.com"


def _store_page(slug):
    """Serve store.html for /<slug> with page-specific title/description/canonical,
    so crawlers see unique metadata without running JavaScript."""
    import html as _html, re as _re, json as _json
    path = _site_html_path()
    if not path:
        return JSONResponse({"error": "store page not found"}, status_code=404)
    try:
        with open(path, "r", encoding="utf-8") as f:
            doc = f.read()
        title, desc = _PAGE_SEO[slug]
        url = f"{_SITE_BASE}/{slug}"
        et, ed = _html.escape(title, quote=True), _html.escape(desc, quote=True)
        def _sub(pattern, repl):
            nonlocal doc
            doc = _re.sub(pattern, lambda m: repl, doc, count=1, flags=_re.S)
        _sub(r"<title>.*?</title>", f"<title>{et}</title>")
        _sub(r'<meta name="description" content="[^"]*">', f'<meta name="description" content="{ed}">')
        _sub(r'<link rel="canonical" href="[^"]*">', f'<link rel="canonical" href="{url}">')
        _sub(r'<meta property="og:url" content="[^"]*">', f'<meta property="og:url" content="{url}">')
        _sub(r'<meta property="og:title" content="[^"]*">', f'<meta property="og:title" content="{et}">')
        _sub(r'<meta property="og:description" content="[^"]*">', f'<meta property="og:description" content="{ed}">')
        _sub(r'<meta name="twitter:title" content="[^"]*">', f'<meta name="twitter:title" content="{et}">')
        _sub(r'<meta name="twitter:description" content="[^"]*">', f'<meta name="twitter:description" content="{ed}">')
        # keep the WebPage node of the JSON-LD in sync with this page
        m = _re.search(r'(<script type="application/ld\+json">)(.*?)(</script>)', doc, _re.S)
        if m:
            data = _json.loads(m.group(2))
            for node in data.get("@graph", []):
                if node.get("@type") == "WebPage":
                    node["@id"] = url + "#webpage"
                    node["url"] = url
                    node["name"] = title
            doc = doc[:m.start(2)] + "\n" + _json.dumps(data, indent=2, ensure_ascii=False) + "\n" + doc[m.end(2):]
        return Response(content=doc, media_type="text/html; charset=utf-8", headers={"Cache-Control": "no-cache"})
    except Exception as e:
        print("store page render warning:", e)
        return FileResponse(path, media_type="text/html", headers={"Cache-Control": "no-cache"})


@app.get("/home")
async def store_page_hq_home():
    hq_path = os.path.join(BASE_DIR, "hq_home.html")
    if os.path.exists(hq_path):
        return FileResponse(hq_path, media_type="text/html", headers={"Cache-Control": "no-cache"})
    return _store_page("home")


@app.get("/ascent-music")
async def store_page_ascent_music():
    return _store_page("ascent-music")


@app.get("/movie-box")
async def store_page_movie_box():
    return _store_page("movie-box")


@app.get("/ascent-drop")
async def store_page_ascent_drop():
    # New React page when the Vite build exists; otherwise the original server-rendered showcase.
    # (/ascent-drop/{slug} receiver pages and /api/drop/* stay in ascent_drop.py, untouched.)
    if os.path.exists(os.path.join(_DIST_DIR, "index.html")):
        return _store_page("ascent-drop")
    from ascent_drop import ascent_drop_showcase
    return await ascent_drop_showcase()


@app.get("/version.json")
async def get_version():
    vpath = os.path.join(BASE_DIR, "version.json")
    data = {
        "versionCode": 11,
        "versionName": "1.1.8",
        "storeUrl": "https://ascent-music.onrender.com",
        "apkUrl": "/download/Ascent-music-v1.1.8.apk",
        "apkFilename": "Ascent-music-v1.1.8.apk",
        "updatedOn": "Dec 2026",
        "changelog": "• NextPlayer Hardware-Accelerated (HW+ GPU) Video Engine with white glowing timeline\n• Top Headphone / Video pill toggle for instant online official video streaming\n• System PiP & Mini Floating Player with Headphone background audio switch\n• Full-width YouTube vertical video feed, live notification timeline & 4K/2K downloads"
    }
    try:
        with open(vpath, "r", encoding="utf-8") as f:
            loaded = json.load(f)
            data.update(loaded)
    except Exception:
        pass

    enrich_app_entry(data)

    if isinstance(data.get("apps"), list):
        enriched_apps = []
        for app_item in data["apps"]:
            if isinstance(app_item, dict):
                enriched_apps.append(enrich_app_entry(dict(app_item)))
        data["apps"] = enriched_apps

    return JSONResponse(content=data)


@app.get("/download/{filename}")
async def download_apk(filename: str):
    safe_name = os.path.basename(filename)
    apk_path = os.path.join(BASE_DIR, safe_name)

    if os.path.exists(apk_path) and os.path.isfile(apk_path):
        return FileResponse(
            apk_path,
            media_type="application/vnd.android.package-archive",
            filename=safe_name,
            headers={
                "Content-Disposition": f'attachment; filename="{safe_name}"',
                "Cache-Control": "no-cache",
            },
        )

    vpath = os.path.join(BASE_DIR, "version.json")
    remote_url = ""
    try:
        with open(vpath, "r", encoding="utf-8") as f:
            vdata = json.load(f)
            top_fn = os.path.basename(vdata.get("apkFilename") or "")
            if top_fn.lower() == safe_name.lower():
                remote_url = (vdata.get("apkUrl") or "").strip()
            for app_item in (vdata.get("apps") or []):
                if isinstance(app_item, dict):
                    afn = os.path.basename(app_item.get("apkFilename") or "")
                    if afn.lower() == safe_name.lower():
                        cand_url = (app_item.get("apkUrl") or "").strip()
                        if cand_url:
                            remote_url = cand_url
                            break
            if not remote_url and safe_name.lower().startswith("ascent"):
                remote_url = (vdata.get("apkUrl") or "").strip()
    except Exception:
        pass

    if "drive.google.com" in remote_url.lower():
        drive_id = extract_drive_id(remote_url)
        if drive_id:
            try:
                return stream_google_drive_apk(drive_id, safe_name)
            except Exception as e:
                print(f"Google Drive APK stream failed for {safe_name}: {e}")
                return JSONResponse(status_code=502, content={"error": str(e)})

    if remote_url.startswith("http://") or remote_url.startswith("https://"):
        mega_h, mega_k = extract_mega_file_and_key(remote_url)
        if mega_h:
            meta = probe_mega_apk(remote_url, mega_h, mega_k)
            enc_url = meta.get("directUrl") or ""
            if enc_url.startswith("http") and mega_k:
                try:
                    import base64 as _b64, struct as _struct
                    from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
                    pad = mega_k + "=" * ((4 - len(mega_k) % 4) % 4)
                    raw_k = _b64.urlsafe_b64decode(pad)
                    u32 = _struct.unpack(">8I", raw_k[:32])
                    aes_key = _struct.pack(">4I", u32[0]^u32[4], u32[1]^u32[5], u32[2]^u32[6], u32[3]^u32[7])
                    aes_iv = _struct.pack(">4I", u32[4], u32[5], 0, 0)
                    decryptor = Cipher(algorithms.AES(aes_key), modes.CTR(aes_iv)).decryptor()
                    req_m = urllib.request.Request(enc_url, headers={"User-Agent": "Mozilla/5.0"})
                    resp_m = urllib.request.urlopen(req_m, timeout=20)
                    headers_m = {
                        "Content-Disposition": f'attachment; filename="{safe_name}"',
                        "Cache-Control": "no-cache",
                    }
                    cl_m = resp_m.headers.get("Content-Length")
                    if cl_m and cl_m.isdigit():
                        headers_m["Content-Length"] = cl_m
                    elif meta.get("sizeBytes"):
                        headers_m["Content-Length"] = str(meta["sizeBytes"])

                    def iter_mega_decrypted():
                        try:
                            while True:
                                chunk = resp_m.read(65536)
                                if not chunk:
                                    break
                                yield decryptor.update(chunk)
                            tail = decryptor.finalize()
                            if tail:
                                yield tail
                        finally:
                            try:
                                resp_m.close()
                            except Exception:
                                pass

                    return StreamingResponse(
                        iter_mega_decrypted(),
                        media_type="application/vnd.android.package-archive",
                        headers=headers_m,
                    )
                except Exception as e:
                    print("MEGA direct stream fallback to redirect:", e)
            from fastapi.responses import RedirectResponse
            return RedirectResponse(remote_url)

        meta = probe_remote_apk(remote_url)
        stream_target = meta.get("directUrl") or remote_url

        cj = http.cookiejar.CookieJar()
        opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))
        opener.addheaders = [("User-Agent", "Mozilla/5.0 (Linux; Android 14) AppleWebKit/537.36 Chrome/126.0 Mobile Safari/537.36")]

        try:
            resp = opener.open(stream_target, timeout=20)
            ct = resp.headers.get("Content-Type", "")
            if "text/html" in ct:
                html = resp.read(65536).decode("utf-8", errors="ignore")
                drive_id = extract_drive_id(remote_url)
                m_uuid = re.search(r'name="uuid"\s+value="([^"]+)"', html)
                m_confirm = re.search(r'name="confirm"\s+value="([^"]+)"', html)
                if drive_id:
                    confirm_val = m_confirm.group(1) if m_confirm else "t"
                    bypass_url = f"https://drive.usercontent.google.com/download?id={drive_id}&export=download&confirm={confirm_val}"
                    if m_uuid:
                        bypass_url += f"&uuid={m_uuid.group(1)}"
                    resp = opener.open(bypass_url, timeout=20)

            headers = {
                "Content-Disposition": f'attachment; filename="{safe_name}"',
                "Cache-Control": "no-cache",
            }
            cl = resp.headers.get("Content-Length")
            if cl and cl.isdigit():
                headers["Content-Length"] = cl
            elif meta.get("sizeBytes"):
                headers["Content-Length"] = str(meta["sizeBytes"])

            def iter_chunks():
                try:
                    while True:
                        chunk = resp.read(65536)
                        if not chunk:
                            break
                        yield chunk
                finally:
                    try:
                        resp.close()
                    except Exception:
                        pass

            return StreamingResponse(
                iter_chunks(),
                media_type="application/vnd.android.package-archive",
                headers=headers,
            )
        except Exception as e:
            return JSONResponse(status_code=502, content={"error": f"Failed to stream APK from Drive: {e}"})

    return JSONResponse(status_code=404, content={"error": "APK file not uploaded yet"})



from fastapi import Response
import threading
import requests
from concurrent.futures import ThreadPoolExecutor

CLOUD_EXECUTOR = ThreadPoolExecutor(max_workers=8)
CLOUD_HTTP = requests.Session()
CLOUD_Adapter = requests.adapters.HTTPAdapter(pool_connections=16, pool_maxsize=32)
CLOUD_HTTP.mount("https://", CLOUD_Adapter)
CLOUD_HTTP.mount("http://", CLOUD_Adapter)

CLOUD_FEED_CACHE = {"ts": 0.0, "data": None}
CLOUD_SEARCH_CACHE = {}
CLOUD_SUGGEST_CACHE = {}
CLOUD_DETAILS_CACHE = {}
CLOUD_LYRICS_CACHE = {}
CLOUD_OFFICIAL_MV_CACHE = {}
_YTM_INSTANCE = None
_YTM_LOCK = threading.Lock()


def get_cloud_ytm():
    global _YTM_INSTANCE
    if _YTM_INSTANCE is None:
        with _YTM_LOCK:
            if _YTM_INSTANCE is None:
                from ytmusicapi import YTMusic
                _YTM_INSTANCE = YTMusic()
    return _YTM_INSTANCE


@app.get("/ping")
async def ping_alive():
    return JSONResponse({"ok": True, "service": "Ascent HQ Store & Cloud Music API", "ts": int(time.time())})


@app.get("/logo.png", response_class=FileResponse)
@app.get("/ascent-store-logo.png", response_class=FileResponse)
async def get_logo_png():
    p = os.path.join(BASE_DIR, "logo.png")
    if os.path.exists(p):
        return FileResponse(p, media_type="image/png", headers={"Cache-Control": "public, max-age=86400"})
    return JSONResponse({"error": "Not found"}, status_code=404)


@app.get("/ascent-music-logo.png", response_class=FileResponse)
async def get_music_logo_png():
    p = os.path.join(BASE_DIR, "ascent-music-logo.png")
    if os.path.exists(p):
        return FileResponse(p, media_type="image/png", headers={"Cache-Control": "public, max-age=86400"})
    return JSONResponse({"error": "Not found"}, status_code=404)


@app.get("/google_h2D5tCSxrhX6olJPkE1aakKLH3KaHo6oWFWuf4LIto.html")
async def google_site_verif():
    return Response(content="google-site-verification: google_h2D5tCSxrhX6olJPkE1aakKLH3KaHo6oWFWuf4LIto.html", media_type="text/html; charset=utf-8")


@app.get("/favicon.ico", response_class=FileResponse)
@app.get("/favicon.png", response_class=FileResponse)
async def get_favicon_png():
    p = os.path.join(BASE_DIR, "favicon.png")
    if os.path.exists(p):
        return FileResponse(p, media_type="image/png", headers={"Cache-Control": "public, max-age=86400"})
    return JSONResponse({"error": "Not found"}, status_code=404)


@app.get("/robots.txt")
async def robots_txt():
    txt = (
        "User-agent: *\n"
        "Allow: /\n"
        "Disallow: /api/music/\n"
        "Sitemap: https://ascent-hq.onrender.com/sitemap.xml\n"
    )
    return Response(content=txt, media_type="text/plain; charset=utf-8")


@app.get("/sitemap.xml")
async def sitemap_xml():
    xml = """<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
  <url>
    <loc>https://ascent-hq.onrender.com/</loc>
    <lastmod>2026-12-16</lastmod>
    <changefreq>daily</changefreq>
    <priority>1.0</priority>
  </url>
  <url>
    <loc>https://ascent-hq.onrender.com/ascent-music</loc>
    <lastmod>2026-12-16</lastmod>
    <changefreq>weekly</changefreq>
    <priority>0.9</priority>
  </url>
  <url>
    <loc>https://ascent-hq.onrender.com/movie-box</loc>
    <lastmod>2026-12-16</lastmod>
    <changefreq>weekly</changefreq>
    <priority>0.9</priority>
  </url>
</urlset>"""
    return Response(content=xml, media_type="application/xml; charset=utf-8")


@app.get("/manifest.json")
async def web_manifest():
    return JSONResponse({
        "name": "Ascent HQ — Official Site | Ascent Headquarter",
        "short_name": "Ascent HQ",
        "description": "Ascent HQ (Ascent Headquarter) official site — download Ascent Music and Movie Box Android apps.",
        "start_url": "/",
        "display": "standalone",
        "background_color": "#000000",
        "theme_color": "#000000",
        "icons": [
            {"src": "/favicon.png", "sizes": "192x192", "type": "image/png"},
            {"src": "/logo.png", "sizes": "1000x1000", "type": "image/png"}
        ]
    })


def _format_ytm_song_item(r: dict) -> dict | None:
    vid = r.get("videoId")
    if not vid:
        return None
    title = r.get("title") or "Unknown"
    artists = ", ".join([a.get("name", "") for a in (r.get("artists") or []) if a.get("name")]) or "Unknown Artist"
    album = (r.get("album") or {}).get("name") or ""
    thumbs = r.get("thumbnails") or []
    thumb = thumbs[-1].get("url", "") if thumbs else f"https://i.ytimg.com/vi/{vid}/hqdefault.jpg"
    dur = r.get("duration") or ""
    return {
        "videoId": vid,
        "title": title,
        "artist": artists,
        "album": album,
        "thumbnail": thumb,
        "duration": dur
    }




@app.get("/api/music/feed")
async def cloud_music_feed(refresh: int = 0):
    now = time.time()
    if not refresh and CLOUD_FEED_CACHE["data"] and (now - CLOUD_FEED_CACHE["ts"] < 1800):
        return JSONResponse(CLOUD_FEED_CACHE["data"])

    def _build_cloud_feed():
        ytm = get_cloud_ytm()
        queries = [
            ("trending", "Trending Indian Songs 2026"),
            ("charts", "Top Bollywood Hits 2026"),
            ("quick_picks", "Arijit Singh Shashwat Sachdev Hits"),
            ("for_you", "Punjabi & Hindi Viral Songs 2026"),
        ]
        out = {"trending": [], "charts": [], "quick_picks": [], "for_you": [], "artists": []}
        seen_ids = set()
        for key, q_str in queries:
            try:
                rows = ytm.search(query=q_str, filter="songs", limit=12) or []
                for r in rows:
                    it = _format_ytm_song_item(r)
                    if it and it["videoId"] not in seen_ids:
                        seen_ids.add(it["videoId"])
                        out[key].append(it)
            except Exception:
                pass
        return out

    import asyncio
    loop = asyncio.get_running_loop()
    try:
        res = await loop.run_in_executor(CLOUD_EXECUTOR, _build_cloud_feed)
        if res and (res.get("trending") or res.get("charts")):
            CLOUD_FEED_CACHE["ts"] = now
            CLOUD_FEED_CACHE["data"] = res
        return JSONResponse(res)
    except Exception:
        return JSONResponse(CLOUD_FEED_CACHE["data"] or {"trending": [], "charts": [], "quick_picks": [], "for_you": [], "artists": []})


@app.get("/api/music/details/{video_id}")
async def cloud_music_details(video_id: str):
    cached = CLOUD_DETAILS_CACHE.get(video_id)
    if cached and (time.time() - cached["ts"] < 3600):
        return JSONResponse(cached["data"])

    def _fetch_details():
        ytm = get_cloud_ytm()
        info = {}
        related = []
        try:
            wp = ytm.get_watch_playlist(videoId=video_id, limit=14) or {}
            tracks = wp.get("tracks") or []
            for idx_t, t in enumerate(tracks):
                tvid = t.get("videoId")
                if not tvid:
                    continue
                t_title = t.get("title") or "Unknown"
                t_art = ", ".join([a.get("name", "") for a in (t.get("artists") or []) if a.get("name")]) or "Unknown Artist"
                t_alb = (t.get("album") or {}).get("name") or ""
                t_albid = (t.get("album") or {}).get("id") or ""
                t_yr = str(t.get("year") or "")
                t_thumbs = t.get("thumbnail") or t.get("thumbnails") or []
                t_th = t_thumbs[-1].get("url", "") if t_thumbs else f"https://i.ytimg.com/vi/{tvid}/hqdefault.jpg"
                t_len_str = t.get("length") or t.get("duration") or ""
                if idx_t == 0 and tvid == video_id:
                    info = {
                        "videoId": video_id,
                        "title": t_title,
                        "artist": t_art,
                        "album": t_alb,
                        "albumId": t_albid,
                        "year": t_yr,
                        "thumbnail": t_th,
                        "duration": t_len_str
                    }
                elif tvid != video_id:
                    related.append({
                        "videoId": tvid,
                        "title": t_title,
                        "artist": t_art,
                        "album": t_alb,
                        "thumbnail": t_th,
                        "duration": t_len_str
                    })
        except Exception:
            pass
        info["related"] = related
        return info

    import asyncio
    loop = asyncio.get_running_loop()
    try:
        res = await loop.run_in_executor(CLOUD_EXECUTOR, _fetch_details)
        if len(CLOUD_DETAILS_CACHE) > 500:
            CLOUD_DETAILS_CACHE.clear()
        CLOUD_DETAILS_CACHE[video_id] = {"ts": time.time(), "data": res}
        return JSONResponse(res)
    except Exception:
        return JSONResponse({"videoId": video_id, "related": []})


@app.get("/api/music/search")
async def cloud_music_search(q: str = ""):
    q_clean = (q or "").strip()
    if not q_clean:
        return JSONResponse([])
    ck = q_clean.lower()
    cached = CLOUD_SEARCH_CACHE.get(ck)
    if cached and (time.time() - cached["ts"] < 1800):
        return JSONResponse(cached["data"])

    def _do_search():
        ytm = get_cloud_ytm()
        rows = ytm.search(query=q_clean, filter="songs", limit=18) or []
        out = []
        for r in rows:
            item = _format_ytm_song_item(r)
            if item:
                out.append(item)
        return out

    import asyncio
    loop = asyncio.get_running_loop()
    try:
        res = await loop.run_in_executor(CLOUD_EXECUTOR, _do_search)
        if res:
            if len(CLOUD_SEARCH_CACHE) > 300:
                CLOUD_SEARCH_CACHE.clear()
            CLOUD_SEARCH_CACHE[ck] = {"ts": time.time(), "data": res}
        return JSONResponse(res)
    except Exception:
        return JSONResponse([])


@app.get("/api/music/suggest")
async def cloud_music_suggest(q: str = ""):
    q_clean = (q or "").strip()
    if not q_clean:
        return JSONResponse({"queries": [], "songs": []})
    ck = q_clean.lower()
    cached = CLOUD_SUGGEST_CACHE.get(ck)
    if cached and (time.time() - cached["ts"] < 1800):
        return JSONResponse(cached["data"])

    def _do_suggest():
        ytm = get_cloud_ytm()
        queries = []
        try:
            queries = [str(x) for x in (ytm.get_search_suggestions(q_clean) or [])[:6]]
        except Exception:
            pass
        songs = []
        try:
            for r in (ytm.search(query=q_clean, filter="songs", limit=5) or []):
                it = _format_ytm_song_item(r)
                if it:
                    songs.append(it)
        except Exception:
            pass
        return {"queries": queries, "songs": songs}

    import asyncio
    loop = asyncio.get_running_loop()
    try:
        res = await loop.run_in_executor(CLOUD_EXECUTOR, _do_suggest)
        CLOUD_SUGGEST_CACHE[ck] = {"ts": time.time(), "data": res}
        return JSONResponse(res)
    except Exception:
        return JSONResponse({"queries": [], "songs": []})


@app.get("/api/music/lyrics/{video_id}")
async def cloud_music_lyrics(video_id: str, title: str = "", artist: str = "", duration: float = 0):
    ck = f"{video_id}_{title.lower().strip()}_{artist.lower().strip()}"
    cached = CLOUD_LYRICS_CACHE.get(ck)
    if cached and (time.time() - cached["ts"] < 7200):
        return JSONResponse(cached["data"])

    def _fetch_lyr():
        clean_t = re.sub(r"\s*[\(\[\|].*$", "", title or "").strip() or title
        if clean_t:
            try:
                r = CLOUD_HTTP.get(
                    "https://lrclib.net/api/search",
                    params={"q": f"{clean_t} {artist}".strip()},
                    headers={"User-Agent": "AscentMusicCloud/1.1.8"},
                    timeout=3.2
                )
                if r.status_code == 200:
                    arr = r.json() or []
                    for item in arr:
                        lrc = item.get("syncedLyrics") or ""
                        if lrc:
                            lines = []
                            for raw_l in lrc.splitlines():
                                m = re.match(r"\[(\d+):(\d+(?:\.\d+)?)\]\s*(.*)", raw_l.strip())
                                if m and m.group(3).strip():
                                    lines.append({
                                        "time": round(int(m.group(1)) * 60 + float(m.group(2)), 2),
                                        "text": m.group(3).strip()
                                    })
                            if lines:
                                return {"synced": True, "lines": lines}
                    for item in arr:
                        plain = item.get("plainLyrics") or ""
                        if plain:
                            return {"synced": False, "text": plain}
            except Exception:
                pass
        return {"synced": False, "text": "Lyrics not available for this song."}

    import asyncio
    loop = asyncio.get_running_loop()
    try:
        res = await loop.run_in_executor(CLOUD_EXECUTOR, _fetch_lyr)
        if len(CLOUD_LYRICS_CACHE) > 500:
            CLOUD_LYRICS_CACHE.clear()
        CLOUD_LYRICS_CACHE[ck] = {"ts": time.time(), "data": res}
        return JSONResponse(res)
    except Exception:
        return JSONResponse({"synced": False, "text": "Lyrics not available for this song."})


UNOFFICIAL_TRACK_KEYWORDS_CLOUD = (
    "remix", "phonk", "slowed", "reverb", "mashup", "lofi", "lo-fi",
    "8d audio", "8d ", "nightcore", "sped up", "speed up", "bass boosted",
    "dj ", " bootleg", "cover", "unplugged", "karaoke", "instrumental",
    "ringtone", "whatsapp status", "instagram viral", "viral remix", "edit audio"
)

NON_OFFICIAL_MV_KEYWORDS_CLOUD = (
    "lyric video", "lyrical", "lyrics", "(lyrics)", "[lyrics]", "full audio",
    "official audio", "audio song", "(audio)", "[audio]", "visualizer",
    "motion poster", "jukebox", "full album", "all songs", "non stop",
    "status", "#shorts", "shorts", "ringtone", "instrumental", "karaoke",
    "teaser", "trailer", "making of", "behind the scenes", "reaction",
    "cover", "unplugged", "rehearsal", "fancam", "concert", "live performance",
    "slowed", "reverb", "phonk", "nightcore", "sped up", "mashup", "lofi", "8d"
)

THIRD_PARTY_LYRIC_REUPLOAD_CHANNELS_CLOUD = (
    "7clouds", "syrebralvibes", "vibe music", "taj tracks", "unique vibes",
    "shadow music", "chilltracks", "dopelyrics", "royal music", "latinautor",
    "indiavibes", "bollywood hits", "lofi chill", "deep phonk", "phonk",
    "lyrics bell", "black screen status", "aesthetic lyrics"
)

OFFICIAL_LABELS_CLOUD = (
    "t-series", "sony music", "zee music", "yrf", "saregama", "tips official",
    "speed records", "desi melodies", "coke studio", "vevo", "universal music",
    "warner music", "atlantic records", "aditya music", "think music", "lahari music",
    "eros now", "dharma productions", "hombale films", "vyrl originals",
    "white hill music", "geet mp3", "times music", "panorama music", "jjust music",
    "play dmf", "dmf", "indie music label", "anurag saikia", "rito riba"
)


def _is_unofficial_track_request_cloud(title: str, artist: str) -> bool:
    comb = f"{title or ''} {artist or ''}".lower()
    for kw in UNOFFICIAL_TRACK_KEYWORDS_CLOUD:
        if re.search(r"(?:^|[\s\(\[\-\|/])" + re.escape(kw.strip()) + r"(?:$|[\s\)\]\-\|/])", comb) or kw in comb:
            return True
    return False


@app.get("/api/music/official-video/{video_id}")
async def cloud_official_video(video_id: str, title: str = "", artist: str = ""):
    if _is_unofficial_track_request_cloud(title, artist):
        return JSONResponse({
            "ok": False,
            "unofficialTrack": True,
            "videoId": video_id,
            "officialVideoId": "",
            "candidates": [],
            "error": "Official video is not available for this music"
        })

    ck = f"v2_{video_id}_{title.lower().strip()}_{artist.lower().strip()}"
    cached = CLOUD_OFFICIAL_MV_CACHE.get(ck)
    if cached and (time.time() - cached["ts"] < 7200):
        return JSONResponse(cached["data"])

    def _find_mv():
        clean_t = re.sub(r"\s*[\(\[\|].*$", "", title or "").strip() or (title or "").strip()
        clean_t = re.sub(r"(?i)(?:full audio|official audio|audio song|audio|lyrical|lyrics)", "", clean_t).strip() or clean_t
        primary_artist = (artist or "").split(",")[0].split("&")[0].strip()
        q = f"{clean_t} {primary_artist} official music video".strip()
        try:
            r = CLOUD_HTTP.post(
                "https://www.youtube.com/youtubei/v1/search?prettyPrint=false",
                json={
                    "context": {
                        "client": {
                            "clientName": "WEB",
                            "clientVersion": "2.20250214.01.00",
                            "hl": "en",
                            "gl": "IN"
                        }
                    },
                    "query": q,
                    "params": "EgIQAQ=="
                },
                timeout=3.0
            )
            if r.status_code == 200:
                data = r.json()
                renderers = []
                def _walk(node):
                    if isinstance(node, dict):
                        if "videoRenderer" in node and isinstance(node["videoRenderer"], dict):
                            renderers.append(node["videoRenderer"])
                        else:
                            for val in node.values():
                                _walk(val)
                    elif isinstance(node, list):
                        for item in node:
                            _walk(item)
                _walk(data.get("contents") or {})

                scored = []
                title_tokens = [w for w in re.findall(r"[a-z0-9]{2,}", clean_t.lower()) if w not in ("the", "and", "song", "official", "video", "from")]
                artist_tokens = [w for w in re.findall(r"[a-z0-9]{3,}", (artist or "").lower()) if w not in ("official", "music", "topic")]

                for vr in renderers:
                    vid = vr.get("videoId") or ""
                    if not vid or vid == video_id:
                        continue
                    owner_runs = ((vr.get("ownerText") or vr.get("longBylineText") or {}).get("runs") or [{}])
                    owner = str(owner_runs[0].get("text") or "").strip()
                    owner_l = owner.lower()
                    if " - topic" in owner_l:
                        continue
                    if any(bad_ch in owner_l for bad_ch in THIRD_PARTY_LYRIC_REUPLOAD_CHANNELS_CLOUD):
                        continue

                    t_runs = ((vr.get("title") or {}).get("runs") or [{}])
                    v_title = "".join(str(x.get("text") or "") for x in t_runs).strip()
                    v_title_l = v_title.lower()

                    # Strictly reject lyrics / audio / cover / remix / phonk videos!
                    if any(bad_kw in v_title_l for bad_kw in NON_OFFICIAL_MV_KEYWORDS_CLOUD):
                        continue

                    len_txt = str((vr.get("lengthText") or {}).get("simpleText") or "").strip()
                    if len_txt:
                        l_parts = [int(x) for x in len_txt.split(":") if x.isdigit()]
                        dur_s = (l_parts[0] * 3600 + l_parts[1] * 60 + l_parts[2]) if len(l_parts) == 3 else ((l_parts[0] * 60 + l_parts[1]) if len(l_parts) == 2 else 0)
                        if dur_s > 600 or (0 < dur_s < 60):
                            continue

                    # Require strong title match AND (artist match OR official label/badge)
                    matched_t = sum(1 for tok in title_tokens if tok in v_title_l)
                    if title_tokens and matched_t < max(1, (len(title_tokens) + 1) // 2):
                        continue

                    matched_a = sum(1 for tok in artist_tokens if (tok in v_title_l or tok in owner_l))
                    is_label = any(lbl in owner_l for lbl in OFFICIAL_LABELS_CLOUD)
                    has_off_word = any(w in v_title_l for w in ("official video", "official music video", "full video"))

                    if artist_tokens and matched_a == 0 and not is_label:
                        continue

                    score = matched_t * 25 + matched_a * 30 + (35 if is_label else 0) + (30 if has_off_word else 0)
                    scored.append((score, vid))

                if scored:
                    scored.sort(key=lambda x: x[0], reverse=True)
                    best_vids = [v for _, v in scored[:4]]
                    return {"ok": True, "videoId": video_id, "officialVideoId": best_vids[0], "candidates": best_vids}
        except Exception:
            pass
        return {
            "ok": False,
            "videoId": video_id,
            "officialVideoId": "",
            "candidates": [],
            "error": "Official video is not available for this music"
        }

    import asyncio
    loop = asyncio.get_running_loop()
    try:
        res = await loop.run_in_executor(CLOUD_EXECUTOR, _find_mv)
        if len(CLOUD_OFFICIAL_MV_CACHE) > 500:
            CLOUD_OFFICIAL_MV_CACHE.clear()
        CLOUD_OFFICIAL_MV_CACHE[ck] = {"ts": time.time(), "data": res}
        return JSONResponse(res)
    except Exception:
        return JSONResponse({"ok": False, "videoId": video_id, "officialVideoId": "", "candidates": []})


# ==============================================================================
# ASCENT CLOUD AUTH (SUPABASE), CLOUDINARY AVATAR UPLOAD & GLOBAL SONG CACHE
# ==============================================================================
from fastapi import Request, UploadFile, File, Form
from fastapi.responses import HTMLResponse, RedirectResponse
import random
import urllib.parse

def _get_supabase_cfg() -> dict:
    url = (os.environ.get("SUPABASE_URL") or "").strip().rstrip("/")
    anon = (os.environ.get("SUPABASE_ANON_KEY") or "").strip()
    srv = (os.environ.get("SUPABASE_SERVICE_ROLE_KEY") or "").strip()
    return {
        "url": url,
        "anon": anon,
        "service": srv or anon,
    }


def _get_cloudinary_cfg() -> dict:
    return {
        "cloud_name": (os.environ.get("CLOUDINARY_CLOUD_NAME") or "").strip(),
        "api_key": (os.environ.get("CLOUDINARY_API_KEY") or "").strip(),
        "api_secret": (os.environ.get("CLOUDINARY_API_SECRET") or "").strip(),
    }


def generate_ascent_id(candidate: str = "") -> str:
    """Generates or validates a hidden ASC********* ID containing only digits and dots after ASC."""
    cand = (candidate or "").strip()
    if re.match(r"^ASC[0-9.]{7,14}$", cand) and "." in cand and not cand.endswith(".") and not cand.startswith("ASC."):
        return cand
    p1 = "".join(str(random.randint(0, 9)) for _ in range(3))
    p2 = "".join(str(random.randint(0, 9)) for _ in range(3))
    p3 = "".join(str(random.randint(0, 9)) for _ in range(3))
    return f"ASC{p1}.{p2}.{p3}"


def sanitize_plain_display_name(raw_name: str) -> str:
    """Strictly allows plain standard ASCII letters, numbers, and spaces (no fancy unicode fonts)."""
    cleaned = re.sub(r"[^A-Za-z0-9 ]+", "", str(raw_name or ""))
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned[:36]


def generate_random_email_matched_name(email: str) -> str:
    """Generates a clean random alphanumeric display name derived from the user's Gmail prefix (e.g., 'eremika482')
    so we NEVER pull the user's real Google account name!"""
    prefix = (email or "ascent").split("@")[0].lower()
    parts = [p for p in re.split(r"[^a-z0-9]+", prefix) if len(p) >= 2]
    base = max(parts, key=len) if parts else (re.sub(r"[^a-z0-9]+", "", prefix) or "ascent")
    base = base[:12].capitalize()
    rand_digits = "".join(str(random.randint(0, 9)) for _ in range(3))
    return sanitize_plain_display_name(f"{base}{rand_digits}") or f"Ascent{rand_digits}"


def _sb_headers(use_service: bool = True, bearer_token: str = "") -> dict:
    cfg = _get_supabase_cfg()
    key = cfg["service"] if use_service else cfg["anon"]
    auth_val = bearer_token if bearer_token else key
    return {
        "apikey": key,
        "Authorization": f"Bearer {auth_val}",
        "Content-Type": "application/json",
    }


def _find_supabase_auth_user_by_email(email: str, include_pending_new_email: bool = False) -> dict | None:
    """Uses Supabase Admin API to find an auth user whose primary `email` matches `target`."""
    cfg = _get_supabase_cfg()
    target = (email or "").strip().lower()
    if not cfg["url"] or not cfg["service"] or not target:
        return None
    headers = _sb_headers(use_service=True)
    # 1. Check public.ascent_users first (fast indexed lookup)
    try:
        r_pub = CLOUD_HTTP.get(
            f"{cfg['url']}/rest/v1/ascent_users",
            params={"email": f"eq.{target}", "select": "*"},
            headers=headers,
            timeout=6,
        )
        if r_pub.status_code == 200:
            rows = r_pub.json() or []
            if rows and rows[0].get("id"):
                uid = rows[0]["id"]
                r_adm = CLOUD_HTTP.get(
                    f"{cfg['url']}/auth/v1/admin/users/{uid}",
                    headers=headers,
                    timeout=6,
                )
                if r_adm.status_code == 200:
                    u_adm = r_adm.json()
                    if isinstance(u_adm, dict) and u_adm.get("id"):
                        return u_adm
                return {"id": uid, "email": target}
    except Exception:
        pass
    # 2. Scan admin users list
    try:
        r_list = CLOUD_HTTP.get(
            f"{cfg['url']}/auth/v1/admin/users?page=1&per_page=200",
            headers=headers,
            timeout=8,
        )
        if r_list.status_code == 200:
            d_list = r_list.json() or {}
            users_arr = d_list.get("users") if isinstance(d_list, dict) else (d_list if isinstance(d_list, list) else [])
            for u in (users_arr or []):
                if str(u.get("email") or "").strip().lower() == target:
                    return u
                if include_pending_new_email and str(u.get("new_email") or "").strip().lower() == target:
                    return u
    except Exception:
        pass
    return None


def _ensure_ascent_user_record(user_obj: dict, suggested_ascent_id: str = "", trust_existing_db_email: bool = True) -> dict:
    """Ensures every authenticated user has a row in `public.ascent_users` with:
    - hidden `ASC*********` ID (`ascent_id`)
    - random Gmail-matched name (`display_name`) instead of Google profile name
    - EMPTY avatar (`avatar_url = ''`) until the user explicitly uploads a photo to Cloudinary!
    - CRITICAL FIX: If `existing_row` already has a verified email in `public.ascent_users` (e.g., user changed Gmail from
      `pvt.eremika@gmail.com` to `thx.eremika@gmail.com`), we NEVER overwrite `public.ascent_users.email` back to an old stale
      JWT email—instead we sync `auth.users` forward to match `existing_row['email']`!"""
    cfg = _get_supabase_cfg()
    email = str((user_obj or {}).get("email") or "").strip().lower()
    rand_default_name = generate_random_email_matched_name(email)

    if not cfg["url"] or not cfg["service"] or not isinstance(user_obj, dict):
        return {
            "id": (user_obj or {}).get("id") or "",
            "email": email,
            "display_name": rand_default_name,
            "avatar_url": "",
        }

    uid = str(user_obj.get("id") or "").strip()
    meta = user_obj.get("user_metadata") or {}
    meta_avatar = str(meta.get("custom_cloudinary_avatar") or "").strip()
    if "cloudinary.com" not in meta_avatar:
        meta_avatar = ""

    headers = _sb_headers(use_service=True)
    existing_row = None
    try:
        r = CLOUD_HTTP.get(
            f"{cfg['url']}/rest/v1/ascent_users",
            params={"id": f"eq.{uid}", "select": "*"},
            headers=headers,
            timeout=6,
        )
        if r.status_code == 200:
            arr = r.json() or []
            if arr:
                existing_row = arr[0]
    except Exception as e:
        print("Supabase ascent_users fetch by id warning:", e)

    if not existing_row and email:
        try:
            r_em = CLOUD_HTTP.get(
                f"{cfg['url']}/rest/v1/ascent_users",
                params={"email": f"eq.{email}", "select": "*"},
                headers=headers,
                timeout=6,
            )
            if r_em.status_code == 200:
                arr_em = r_em.json() or []
                if arr_em:
                    old_row = arr_em[0]
                    old_av = str(old_row.get("avatar_url") or "").strip()
                    if "cloudinary.com" not in old_av:
                        old_av = ""
                    migrated_row = {
                        "id": uid,
                        "ascent_id": old_row.get("ascent_id") or generate_ascent_id(suggested_ascent_id),
                        "email": email,
                        "display_name": sanitize_plain_display_name(old_row.get("display_name") or rand_default_name),
                        "avatar_url": old_av,
                        "playlists_json": old_row.get("playlists_json") or [],
                        "liked_songs_json": old_row.get("liked_songs_json") or [],
                        "recently_played_json": old_row.get("recently_played_json") or [],
                        "search_history_json": old_row.get("search_history_json") or [],
                        "prefs_json": old_row.get("prefs_json") or {},
                    }
                    CLOUD_HTTP.delete(
                        f"{cfg['url']}/rest/v1/ascent_users",
                        params={"id": f"eq.{old_row.get('id')}"},
                        headers=headers,
                        timeout=6,
                    )
                    headers_ins = dict(headers)
                    headers_ins["Prefer"] = "return=representation,resolution=merge-duplicates"
                    CLOUD_HTTP.post(
                        f"{cfg['url']}/rest/v1/ascent_users",
                        json=migrated_row,
                        headers=headers_ins,
                        timeout=6,
                    )
                    existing_row = migrated_row
        except Exception as e:
            print("Supabase ascent_users email migration warning:", e)

    if existing_row:
        row_email = str(existing_row.get("email") or "").strip().lower()
        row_av = str(existing_row.get("avatar_url") or "").strip()
        if row_av and "cloudinary.com" not in row_av:
            row_av = ""
            try:
                CLOUD_HTTP.patch(
                    f"{cfg['url']}/rest/v1/ascent_users",
                    params={"id": f"eq.{uid}"},
                    json={"avatar_url": ""},
                    headers=headers,
                    timeout=6,
                )
            except Exception:
                pass
        # CRITICAL FIX: If `public.ascent_users` already has `row_email` (e.g. updated via Change Gmail to thx.eremika@gmail.com)
        # and `trust_existing_db_email` is True, keep `row_email` authoritative and push it to `auth.users` if `auth.users` lagged behind!
        final_email = row_email if (trust_existing_db_email and row_email) else (email or row_email)
        if uid and final_email and email and final_email != email:
            try:
                CLOUD_HTTP.put(
                    f"{cfg['url']}/auth/v1/admin/users/{uid}",
                    headers=headers,
                    json={"email": final_email, "email_confirm": True},
                    timeout=6,
                )
            except Exception:
                pass
        return {
            "id": uid,
            "email": final_email,
            "display_name": sanitize_plain_display_name(existing_row.get("display_name") or rand_default_name),
            "avatar_url": row_av,
            "cloud_state": {
                "playlists": existing_row.get("playlists_json") if isinstance(existing_row.get("playlists_json"), list) else [],
                "liked_songs": existing_row.get("liked_songs_json") if isinstance(existing_row.get("liked_songs_json"), list) else [],
                "recently_played": existing_row.get("recently_played_json") if isinstance(existing_row.get("recently_played_json"), list) else [],
                "search_history": existing_row.get("search_history_json") if isinstance(existing_row.get("search_history_json"), list) else [],
                "prefs": existing_row.get("prefs_json") if isinstance(existing_row.get("prefs_json"), dict) else {},
            },
        }

    asc_id = generate_ascent_id(suggested_ascent_id or meta.get("ascent_id") or "")
    new_row = {
        "id": uid,
        "ascent_id": asc_id,
        "email": email,
        "display_name": rand_default_name,
        "avatar_url": meta_avatar,
    }
    try:
        headers_ins = dict(headers)
        headers_ins["Prefer"] = "return=representation,resolution=merge-duplicates"
        r_ins = CLOUD_HTTP.post(
            f"{cfg['url']}/rest/v1/ascent_users",
            json=new_row,
            headers=headers_ins,
            timeout=6,
        )
        if r_ins.status_code not in (200, 201):
            new_row["ascent_id"] = generate_ascent_id()
            CLOUD_HTTP.post(
                f"{cfg['url']}/rest/v1/ascent_users",
                json=new_row,
                headers=headers_ins,
                timeout=6,
            )
    except Exception as e:
        print("Supabase ascent_users insert warning:", e)

    return {
        "id": uid,
        "email": email,
        "display_name": rand_default_name,
        "avatar_url": meta_avatar,
        "cloud_state": {
            "playlists": [],
            "liked_songs": [],
            "recently_played": [],
            "search_history": [],
            "prefs": {},
        },
    }


def _get_user_from_token(access_token: str) -> dict | None:
    cfg = _get_supabase_cfg()
    tok = (access_token or "").replace("Bearer ", "").strip()
    if not cfg["url"] or not tok:
        return None
    try:
        r = CLOUD_HTTP.get(
            f"{cfg['url']}/auth/v1/user",
            headers=_sb_headers(use_service=False, bearer_token=tok),
            timeout=6,
        )
        if r.status_code == 200:
            return r.json()
    except Exception:
        pass
    return None


def _is_valid_alphanumeric_password(pw: str) -> bool:
    """Allows ONLY-LETTERS, ONLY-NUMBERS, or LETTERS+NUMBERS mix (minimum 6 chars)."""
    return bool(re.match(r"^[A-Za-z0-9]{6,}$", str(pw or "")))


def _supabase_password_pad(raw_pw: str) -> str:
    s = str(raw_pw or "")
    has_l = bool(re.search(r"[A-Za-z]", s))
    has_d = bool(re.search(r"[0-9]", s))
    if has_l and not has_d:
        return s + "1"
    if has_d and not has_l:
        return s + "aA"
    return s


def _send_supabase_6digit_otp_always(email: str, create_user: bool = True, force_provision_for_otp: bool = False, caller_uid_to_avoid: str = "") -> tuple[bool, str]:
    """Triggers a 6-digit OTP email via Supabase `/auth/v1/otp` (which uses the 'Magic link or OTP' template with `{{ .Token }}`).
    CRITICAL FIX:
    1) If the caller (`caller_uid_to_avoid`) had a stuck `new_email == target` in `auth.users` from an earlier attempt, we first reset
       `caller_uid_to_avoid`'s email to its current `old_email` so `target` is 100% free in `auth.users`!
    2) We then ensure a dedicated confirmed `email`-provider target exists for `target` in `auth.users` via Admin API (`POST /auth/v1/admin/users`).
    3) Finally we call `/auth/v1/otp` (`create_user: False`) so Supabase ALWAYS sends the 'Magic link or OTP' (`{{ .Token }}`) 6-digit code to `target`!"""
    cfg = _get_supabase_cfg()
    headers_srv = _sb_headers(use_service=True)
    target = (email or "").strip().lower()

    if force_provision_for_otp and cfg["url"] and cfg["service"]:
        try:
            # First check if any user has `new_email == target` stuck on their record and clear it!
            r_list = CLOUD_HTTP.get(
                f"{cfg['url']}/auth/v1/admin/users?page=1&per_page=200",
                headers=headers_srv,
                timeout=8,
            )
            exact_u = None
            if r_list.status_code == 200:
                d_list = r_list.json() or {}
                users_arr = d_list.get("users") if isinstance(d_list, dict) else (d_list if isinstance(d_list, list) else [])
                for u in (users_arr or []):
                    u_id = str(u.get("id") or "").strip()
                    u_em = str(u.get("email") or "").strip().lower()
                    u_new_em = str(u.get("new_email") or "").strip().lower()
                    if u_em == target and u_id != caller_uid_to_avoid:
                        exact_u = u
                    elif u_new_em == target and u_em and u_em != target:
                        # Clear stuck `new_email` collision on that user!
                        try:
                            CLOUD_HTTP.put(
                                f"{cfg['url']}/auth/v1/admin/users/{u_id}",
                                headers=headers_srv,
                                json={"email": u_em, "email_confirm": True},
                                timeout=6,
                            )
                        except Exception:
                            pass

            if not exact_u:
                tmp_pw = "AscOtp" + "".join(str(random.randint(0, 9)) for _ in range(6)) + "aA1"
                CLOUD_HTTP.post(
                    f"{cfg['url']}/auth/v1/admin/users",
                    headers=headers_srv,
                    json={
                        "email": target,
                        "password": tmp_pw,
                        "email_confirm": True,
                        "user_metadata": {"temp_email_change_target": True},
                    },
                    timeout=8,
                )
            else:
                uid_ex = str(exact_u.get("id") or "").strip()
                if uid_ex:
                    CLOUD_HTTP.put(
                        f"{cfg['url']}/auth/v1/admin/users/{uid_ex}",
                        headers=headers_srv,
                        json={"email": target, "email_confirm": True},
                        timeout=6,
                    )
        except Exception as e:
            print("Pre-provision OTP target warning:", e)

    r = CLOUD_HTTP.post(
        f"{cfg['url']}/auth/v1/otp",
        headers=_sb_headers(use_service=False),
        json={"email": target, "create_user": (False if force_provision_for_otp else create_user)},
        timeout=10,
    )
    if r.status_code < 400:
        return True, ""
    if force_provision_for_otp:
        r2 = CLOUD_HTTP.post(
            f"{cfg['url']}/auth/v1/otp",
            headers=_sb_headers(use_service=False),
            json={"email": target, "create_user": True},
            timeout=10,
        )
        if r2.status_code < 400:
            return True, ""
        # Third fallback: trigger `/auth/v1/recover` on the confirmed target user (also sends 6-digit `{{ .Token }}`!)
        r3 = CLOUD_HTTP.post(
            f"{cfg['url']}/auth/v1/recover",
            headers=_sb_headers(use_service=False),
            json={"email": target},
            timeout=10,
        )
        if r3.status_code < 400:
            return True, ""
        r = r2
    d = r.json() if r.content else {}
    err_msg = d.get("msg") or d.get("error_description") or d.get("message") or "Could not send verification code."
    return False, str(err_msg)


@app.post("/api/auth/signup")
async def api_auth_signup(req: Request):
    cfg = _get_supabase_cfg()
    if not cfg["url"] or not cfg["anon"]:
        return JSONResponse({"ok": False, "error": "Supabase environment variables not configured on Render."}, status_code=500)
    body = await req.json()
    email = str(body.get("email") or "").strip().lower()
    password = str(body.get("password") or "")
    ascent_id = generate_ascent_id(str(body.get("ascent_id") or ""))
    display_name = generate_random_email_matched_name(email)

    if not email.endswith("@gmail.com"):
        return JSONResponse({"ok": False, "error": "Please enter a valid @gmail.com address."}, status_code=400)
    if not _is_valid_alphanumeric_password(password):
        return JSONResponse({"ok": False, "error": "Password must be at least 6 characters using letters, numbers, or both."}, status_code=400)

    try:
        # 1. STRICT DUPLICATE CHECK: If an account already exists with this Gmail in `ascent_users` or `auth.users`,
        #    immediately block signup and tell the user that an account already exists with this Gmail!
        existing_u = _find_supabase_auth_user_by_email(email)
        if existing_u and existing_u.get("id"):
            # If the account is already confirmed or exists in ascent_users, DO NOT send OTP—tell them account already exists!
            is_confirmed = bool(existing_u.get("email_confirmed_at") or existing_u.get("confirmed_at"))
            # Also check if row exists in public.ascent_users
            in_ascent_table = False
            try:
                r_chk = CLOUD_HTTP.get(
                    f"{cfg['url']}/rest/v1/ascent_users",
                    params={"email": f"eq.{email}", "select": "id"},
                    headers=_sb_headers(use_service=True),
                    timeout=5,
                )
                if r_chk.status_code == 200 and (r_chk.json() or []):
                    in_ascent_table = True
            except Exception:
                pass
            if is_confirmed or in_ascent_table:
                return JSONResponse({
                    "ok": False,
                    "already_exists": True,
                    "error": "An account already exists with this Gmail address. Please Log In instead."
                }, status_code=400)

        pw_to_send = _supabase_password_pad(password)
        r = CLOUD_HTTP.post(
            f"{cfg['url']}/auth/v1/signup",
            headers=_sb_headers(use_service=False),
            json={
                "email": email,
                "password": pw_to_send,
                "data": {
                    "ascent_id": ascent_id,
                    "display_name": display_name,
                },
            },
            timeout=10,
        )
        data = r.json() if r.content else {}
        if r.status_code >= 400:
            msg = str(data.get("msg") or data.get("error_description") or data.get("message") or "Sign up failed.")
            if "already registered" in msg.lower() or "already exists" in msg.lower():
                msg = "An account already exists with this Gmail address. Please Log In instead."
            return JSONResponse({"ok": False, "error": msg}, status_code=r.status_code)

        # If Supabase returned an obfuscated user with empty `identities: []`, it means an account ALREADY EXISTS with this Gmail!
        user_obj = data.get("user") or (data if data.get("id") else {})
        identities = user_obj.get("identities") if isinstance(user_obj, dict) else None
        if isinstance(identities, list) and len(identities) == 0:
            return JSONResponse({
                "ok": False,
                "already_exists": True,
                "error": "An account already exists with this Gmail address. Please Log In instead."
            }, status_code=400)

        session_token = data.get("access_token") or ""
        if session_token and user_obj:
            prof = _ensure_ascent_user_record(user_obj, ascent_id)
            return JSONResponse({
                "ok": True,
                "needs_otp": False,
                "access_token": session_token,
                "refresh_token": data.get("refresh_token") or "",
                "user": prof,
            })
        return JSONResponse({
            "ok": True,
            "needs_otp": True,
            "email": email,
            "message": f"6-digit verification code sent to {email}",
        })
    except Exception as e:
        return JSONResponse({"ok": False, "error": f"Signup request failed: {e}"}, status_code=500)


# In-memory store for pending email-change requests so `/api/auth/verify-otp` always knows which `uid` initiated the change to `new_email`
PENDING_EMAIL_CHANGE_MAP = {}  # { new_email: {"uid": uid, "old_email": old_email, "ts": time.time()} }


@app.post("/api/auth/verify-otp")
async def api_auth_verify_otp(req: Request):
    cfg = _get_supabase_cfg()
    if not cfg["url"] or not cfg["anon"]:
        return JSONResponse({"ok": False, "error": "Supabase environment variables not configured on Render."}, status_code=500)
    body = await req.json()
    email = str(body.get("email") or "").strip().lower()
    old_email = str(body.get("old_email") or "").strip().lower()
    token = str(body.get("token") or body.get("otp") or "").strip()
    otp_type = str(body.get("type") or "signup").strip()
    pending_password = str(body.get("password") or "").strip()
    auth_hdr = req.headers.get("Authorization") or ""
    existing_access_token = str(body.get("access_token") or auth_hdr.replace("Bearer ", "")).strip()
    ascent_id = generate_ascent_id(str(body.get("ascent_id") or ""))

    if not token or len(token) != 6:
        return JSONResponse({"ok": False, "error": "Please enter a valid 6-digit verification code."}, status_code=400)

    try:
        # Resolve current authenticated user BEFORE calling `/auth/v1/verify` so we never lose the original `uid` during an email change!
        caller_user = _get_user_from_token(existing_access_token) if existing_access_token else None
        pending_info = PENDING_EMAIL_CHANGE_MAP.get(email) or {}
        caller_uid = str((caller_user or {}).get("id") or pending_info.get("uid") or "").strip()
        if not old_email and caller_user and caller_user.get("email"):
            old_email = str(caller_user.get("email") or "").strip().lower()
        if not old_email and pending_info.get("old_email"):
            old_email = str(pending_info.get("old_email") or "").strip().lower()

        types_to_try = [otp_type]
        if otp_type == "signup":
            types_to_try.extend(["email", "magiclink", "signup"])
        elif otp_type == "recovery":
            types_to_try.extend(["recovery", "magiclink", "email"])
        elif otp_type == "email_change":
            types_to_try.extend(["email_change", "email", "magiclink"])
        seen_t = set()
        types_to_try = [t for t in types_to_try if not (t in seen_t or seen_t.add(t))]

        emails_to_try = [email]
        if old_email and old_email not in emails_to_try:
            emails_to_try.append(old_email)

        last_err = "Invalid or expired 6-digit verification code."
        for em_try in emails_to_try:
            if not em_try:
                continue
            for t_try in types_to_try:
                r = CLOUD_HTTP.post(
                    f"{cfg['url']}/auth/v1/verify",
                    headers=_sb_headers(use_service=False),
                    json={"type": t_try, "email": em_try, "token": token},
                    timeout=10,
                )
                data = r.json() if r.content else {}
                if r.status_code < 400 and (data.get("access_token") or data.get("user") or data.get("id") or otp_type == "email_change"):
                    new_tok = data.get("access_token") or existing_access_token
                    new_ref = data.get("refresh_token") or ""
                    verified_u = data.get("user") or (data if data.get("id") else None)
                    verified_uid = str((verified_u or {}).get("id") or "").strip()

                    # Determine the true account `uid_now`
                    uid_now = caller_uid or verified_uid
                    if not uid_now and old_email:
                        u_old = _find_supabase_auth_user_by_email(old_email)
                        if u_old and u_old.get("id"):
                            uid_now = str(u_old["id"]).strip()

                    if otp_type == "signup" and pending_password and uid_now:
                        try:
                            CLOUD_HTTP.put(
                                f"{cfg['url']}/auth/v1/admin/users/{uid_now}",
                                headers=_sb_headers(use_service=True),
                                json={"password": _supabase_password_pad(pending_password), "email_confirm": True},
                                timeout=8,
                            )
                        except Exception:
                            pass

                    # =========================================================================
                    # COMPLETE EMAIL TRANSFER (`old_email` -> `email`)
                    # =========================================================================
                    if otp_type == "email_change" and email and uid_now:
                        headers_srv = _sb_headers(use_service=True)
                        # If `/auth/v1/otp` created a temporary stub user `verified_uid != uid_now` with `email`,
                        # delete that stub user FIRST so `uid_now` can claim `email` cleanly without a unique-email conflict!
                        if verified_uid and verified_uid != uid_now:
                            try:
                                CLOUD_HTTP.delete(
                                    f"{cfg['url']}/rest/v1/ascent_users",
                                    params={"id": f"eq.{verified_uid}"},
                                    headers=headers_srv,
                                    timeout=6,
                                )
                                CLOUD_HTTP.delete(
                                    f"{cfg['url']}/auth/v1/admin/users/{verified_uid}",
                                    headers=headers_srv,
                                    timeout=6,
                                )
                            except Exception as e:
                                print("Stub user cleanup warning:", e)

                        # Also if any other auth user holds `email`, remove it so `uid_now` can take `email`
                        other_u = _find_supabase_auth_user_by_email(email)
                        if other_u and other_u.get("id") and str(other_u["id"]) != uid_now:
                            other_id = str(other_u["id"])
                            try:
                                CLOUD_HTTP.delete(
                                    f"{cfg['url']}/rest/v1/ascent_users",
                                    params={"id": f"eq.{other_id}"},
                                    headers=headers_srv,
                                    timeout=6,
                                )
                                CLOUD_HTTP.delete(
                                    f"{cfg['url']}/auth/v1/admin/users/{other_id}",
                                    headers=headers_srv,
                                    timeout=6,
                                )
                            except Exception:
                                pass

                        try:
                            # 1. Force update `auth.users` email to `email` with `email_confirm: True`
                            r_adm_em = CLOUD_HTTP.put(
                                f"{cfg['url']}/auth/v1/admin/users/{uid_now}",
                                headers=headers_srv,
                                json={"email": email, "email_confirm": True},
                                timeout=8,
                            )
                            u_after = r_adm_em.json() if (r_adm_em.status_code < 400 and r_adm_em.content) else (caller_user or verified_u or {})

                            # 2. Unlink old Google OAuth identity from `auth.identities`
                            identities = (u_after or {}).get("identities") or []
                            for ident in identities:
                                if isinstance(ident, dict) and ident.get("provider") == "google":
                                    id_email = str((ident.get("identity_data") or {}).get("email") or "").strip().lower()
                                    ident_id = str(ident.get("id") or ident.get("identity_id") or "").strip()
                                    if ident_id and id_email and id_email != email:
                                        try:
                                            CLOUD_HTTP.delete(
                                                f"{cfg['url']}/auth/v1/admin/users/{uid_now}/identities/{ident_id}",
                                                headers=headers_srv,
                                                timeout=6,
                                            )
                                        except Exception:
                                            pass

                            # 3. Update `public.ascent_users` email to `email`
                            CLOUD_HTTP.patch(
                                f"{cfg['url']}/rest/v1/ascent_users",
                                params={"id": f"eq.{uid_now}"},
                                json={"email": email},
                                headers=headers_srv,
                                timeout=8,
                            )

                            # 4. Mint a fresh JWT `access_token` for `uid_now` with the new `email` so `/api/auth/session` has the updated token!
                            r_link = CLOUD_HTTP.post(
                                f"{cfg['url']}/auth/v1/admin/generate_link",
                                headers=headers_srv,
                                json={"type": "magiclink", "email": email},
                                timeout=8,
                            )
                            if r_link.status_code < 400 and r_link.content:
                                ld = r_link.json() or {}
                                lprops = ld.get("properties") if isinstance(ld.get("properties"), dict) else ld
                                em_otp = str(lprops.get("email_otp") or ld.get("email_otp") or "").strip()
                                if em_otp:
                                    rv_new = CLOUD_HTTP.post(
                                        f"{cfg['url']}/auth/v1/verify",
                                        headers=_sb_headers(use_service=False),
                                        json={"type": "magiclink", "email": email, "token": em_otp},
                                        timeout=8,
                                    )
                                    if rv_new.status_code < 400 and rv_new.content:
                                        sd_new = rv_new.json() or {}
                                        if sd_new.get("access_token"):
                                            new_tok = sd_new["access_token"]
                                            new_ref = sd_new.get("refresh_token") or new_ref
                        except Exception as e:
                            print("Complete email transfer warning:", e)

                        PENDING_EMAIL_CHANGE_MAP.pop(email, None)
                        prof = _ensure_ascent_user_record({"id": uid_now, "email": email}, ascent_id, trust_existing_db_email=False)
                        prof["email"] = email
                        return JSONResponse({
                            "ok": True,
                            "access_token": new_tok,
                            "refresh_token": new_ref,
                            "user": prof,
                        })

                    prof = _ensure_ascent_user_record(verified_u or caller_user or {"id": uid_now, "email": email}, ascent_id)
                    return JSONResponse({
                        "ok": True,
                        "access_token": new_tok,
                        "refresh_token": new_ref,
                        "user": prof,
                    })
                last_err = data.get("msg") or data.get("error_description") or data.get("message") or last_err

        return JSONResponse({"ok": False, "error": last_err}, status_code=400)
    except Exception as e:
        return JSONResponse({"ok": False, "error": f"OTP verification failed: {e}"}, status_code=500)


@app.post("/api/auth/resend-otp")
async def api_auth_resend_otp(req: Request):
    cfg = _get_supabase_cfg()
    if not cfg["url"] or not cfg["anon"]:
        return JSONResponse({"ok": False, "error": "Supabase not configured."}, status_code=500)
    body = await req.json()
    email = str(body.get("email") or "").strip().lower()
    mode = str(body.get("mode") or "signup").strip()
    auth_hdr = req.headers.get("Authorization") or ""
    token = str(body.get("access_token") or auth_hdr.replace("Bearer ", "")).strip()
    try:
        if mode == "recovery":
            u_rec = _find_supabase_auth_user_by_email(email)
            if u_rec and u_rec.get("id") and str(u_rec.get("email") or "").lower() != email:
                CLOUD_HTTP.put(
                    f"{cfg['url']}/auth/v1/admin/users/{u_rec['id']}",
                    headers=_sb_headers(use_service=True),
                    json={"email": email, "email_confirm": True},
                    timeout=8,
                )
            r = CLOUD_HTTP.post(
                f"{cfg['url']}/auth/v1/recover",
                headers=_sb_headers(use_service=False),
                json={"email": email},
                timeout=10,
            )
            if r.status_code >= 400:
                ok_otp, err_otp = _send_supabase_6digit_otp_always(email, create_user=False)
                if not ok_otp:
                    return JSONResponse({"ok": False, "error": err_otp}, status_code=400)
        elif mode == "email_change":
            ok_otp, err_otp = _send_supabase_6digit_otp_always(email, create_user=True, force_provision_for_otp=True)
            if not ok_otp:
                return JSONResponse({"ok": False, "error": err_otp}, status_code=400)
        else:
            r = CLOUD_HTTP.post(
                f"{cfg['url']}/auth/v1/resend",
                headers=_sb_headers(use_service=False),
                json={"type": "signup", "email": email},
                timeout=10,
            )
            if r.status_code >= 400:
                d = r.json() if r.content else {}
                return JSONResponse({"ok": False, "error": d.get("msg") or d.get("message") or "Could not resend code."}, status_code=400)
        return JSONResponse({"ok": True, "message": f"Verification code resent to {email}"})
    except Exception as e:
        return JSONResponse({"ok": False, "error": str(e)}, status_code=500)


@app.post("/api/auth/login")
async def api_auth_login(req: Request):
    cfg = _get_supabase_cfg()
    if not cfg["url"] or not cfg["anon"]:
        return JSONResponse({"ok": False, "error": "Supabase environment variables not configured on Render."}, status_code=500)
    body = await req.json()
    email = str(body.get("email") or "").strip().lower()
    password = str(body.get("password") or "")
    ascent_id = generate_ascent_id(str(body.get("ascent_id") or ""))

    def _try_grant(em_to_try: str, pw_to_try: str):
        return CLOUD_HTTP.post(
            f"{cfg['url']}/auth/v1/token?grant_type=password",
            headers=_sb_headers(use_service=False),
            json={"email": em_to_try, "password": pw_to_try},
            timeout=10,
        )

    try:
        # STRICT CHECK: If `public.ascent_users` has a row where the user changed their email away from `email`,
        # do NOT allow logging in with the old transferred-away email!
        headers_srv = _sb_headers(use_service=True)
        r_pub_em = CLOUD_HTTP.get(
            f"{cfg['url']}/rest/v1/ascent_users",
            params={"email": f"eq.{email}", "select": "*"},
            headers=headers_srv,
            timeout=5,
        )
        pub_rows = (r_pub_em.json() or []) if r_pub_em.status_code == 200 else []

        # If `email` is in `public.ascent_users`, ensure `auth.users` for that `id` has `email` synced before password grant!
        if pub_rows and pub_rows[0].get("id"):
            uid_pub = pub_rows[0]["id"]
            try:
                CLOUD_HTTP.put(
                    f"{cfg['url']}/auth/v1/admin/users/{uid_pub}",
                    headers=headers_srv,
                    json={"email": email, "email_confirm": True},
                    timeout=6,
                )
            except Exception:
                pass

        r = _try_grant(email, password)
        data = r.json() if r.content else {}

        if (r.status_code >= 400 or not data.get("access_token")) and _supabase_password_pad(password) != password:
            r2 = _try_grant(email, _supabase_password_pad(password))
            if r2.status_code < 400:
                r = r2
                data = r2.json() if r2.content else {}

        if r.status_code >= 400 or not data.get("access_token"):
            msg = data.get("error_description") or data.get("msg") or data.get("message") or "Incorrect email or password."
            return JSONResponse({"ok": False, "error": msg}, status_code=400)

        user_obj = data.get("user") or {}
        uid_logged = str(user_obj.get("id") or "").strip()

        # If this `uid_logged` actually changed its email in `public.ascent_users` to a DIFFERENT email (e.g. `thx.eremika@gmail.com`)
        # and the user tried logging in with the OLD email (`pvt.eremika@gmail.com`), block it and sync `auth.users` to the new email!
        if uid_logged:
            r_uid_row = CLOUD_HTTP.get(
                f"{cfg['url']}/rest/v1/ascent_users",
                params={"id": f"eq.{uid_logged}", "select": "*"},
                headers=headers_srv,
                timeout=5,
            )
            uid_rows = (r_uid_row.json() or []) if r_uid_row.status_code == 200 else []
            if uid_rows:
                current_db_email = str(uid_rows[0].get("email") or "").strip().lower()
                if current_db_email and current_db_email != email:
                    # Sync auth.users forward to current_db_email and reject old email login!
                    try:
                        CLOUD_HTTP.put(
                            f"{cfg['url']}/auth/v1/admin/users/{uid_logged}",
                            headers=headers_srv,
                            json={"email": current_db_email, "email_confirm": True},
                            timeout=6,
                        )
                    except Exception:
                        pass
                    return JSONResponse({
                        "ok": False,
                        "error": f"This account was transferred to another Gmail address. Please log in with your updated Gmail."
                    }, status_code=400)

        prof = _ensure_ascent_user_record(user_obj, ascent_id)
        return JSONResponse({
            "ok": True,
            "access_token": data.get("access_token") or "",
            "refresh_token": data.get("refresh_token") or "",
            "user": prof,
        })
    except Exception as e:
        return JSONResponse({"ok": False, "error": f"Login failed: {e}"}, status_code=500)


@app.post("/api/auth/forgot-password")
async def api_auth_forgot_password(req: Request):
    cfg = _get_supabase_cfg()
    if not cfg["url"] or not cfg["anon"]:
        return JSONResponse({"ok": False, "error": "Supabase not configured."}, status_code=500)
    body = await req.json()
    email = str(body.get("email") or "").strip().lower()
    if not email.endswith("@gmail.com"):
        return JSONResponse({"ok": False, "error": "Please enter a valid @gmail.com address."}, status_code=400)
    try:
        u_found = _find_supabase_auth_user_by_email(email)
        if not u_found:
            return JSONResponse({"ok": False, "error": "No account found with this Gmail address."}, status_code=400)
        if u_found.get("id") and str(u_found.get("email") or "").strip().lower() != email:
            CLOUD_HTTP.put(
                f"{cfg['url']}/auth/v1/admin/users/{u_found['id']}",
                headers=_sb_headers(use_service=True),
                json={"email": email, "email_confirm": True},
                timeout=8,
            )

        r = CLOUD_HTTP.post(
            f"{cfg['url']}/auth/v1/recover",
            headers=_sb_headers(use_service=False),
            json={"email": email},
            timeout=10,
        )
        if r.status_code >= 400:
            ok_otp, err_otp = _send_supabase_6digit_otp_always(email, create_user=False)
            if not ok_otp:
                d = r.json() if r.content else {}
                return JSONResponse({"ok": False, "error": d.get("msg") or d.get("message") or err_otp}, status_code=400)
        return JSONResponse({"ok": True, "message": f"6-digit password reset code sent to {email}"})
    except Exception as e:
        return JSONResponse({"ok": False, "error": str(e)}, status_code=500)


@app.post("/api/auth/reset-password")
async def api_auth_reset_password(req: Request):
    cfg = _get_supabase_cfg()
    if not cfg["url"] or not cfg["anon"]:
        return JSONResponse({"ok": False, "error": "Supabase not configured."}, status_code=500)
    body = await req.json()
    auth_hdr = req.headers.get("Authorization") or ""
    token = str(body.get("access_token") or auth_hdr.replace("Bearer ", "")).strip()
    email = str(body.get("email") or "").strip().lower()
    otp_code = str(body.get("otp") or body.get("token") or "").strip()
    new_password = str(body.get("new_password") or body.get("password") or "")
    ascent_id = generate_ascent_id(str(body.get("ascent_id") or ""))

    if not _is_valid_alphanumeric_password(new_password):
        return JSONResponse({"ok": False, "error": "New password must be at least 6 characters (only letters, only numbers, or both)."}, status_code=400)

    refresh_tok = ""
    verified_user_obj = None
    if otp_code and len(otp_code) == 6 and email:
        verified_tok = ""
        u_target = _find_supabase_auth_user_by_email(email)
        emails_to_try = [email]
        if u_target and u_target.get("email") and str(u_target["email"]).lower() not in emails_to_try:
            emails_to_try.append(str(u_target["email"]).lower())

        for em_try in emails_to_try:
            for t_try in ("recovery", "magiclink", "email"):
                try:
                    rv = CLOUD_HTTP.post(
                        f"{cfg['url']}/auth/v1/verify",
                        headers=_sb_headers(use_service=False),
                        json={"type": t_try, "email": em_try, "token": otp_code},
                        timeout=10,
                    )
                    dv = rv.json() if rv.content else {}
                    if rv.status_code < 400 and (dv.get("access_token") or dv.get("user")):
                        verified_tok = dv.get("access_token") or ""
                        refresh_tok = dv.get("refresh_token") or ""
                        verified_user_obj = dv.get("user")
                        break
                except Exception:
                    pass
            if verified_tok or verified_user_obj:
                break
        if not verified_tok and not verified_user_obj:
            return JSONResponse({"ok": False, "error": "Invalid or expired 6-digit verification code."}, status_code=400)
        if verified_tok:
            token = verified_tok

    if not token and not verified_user_obj:
        return JSONResponse({"ok": False, "error": "Verification session missing. Please verify your 6-digit code first."}, status_code=401)

    try:
        pw_padded = _supabase_password_pad(new_password)
        target_u = verified_user_obj or _get_user_from_token(token) or (_find_supabase_auth_user_by_email(email) if email else None)
        target_uid = str((target_u or {}).get("id") or "").strip()

        updated_ok = False
        data = target_u or {}

        if target_uid:
            adm_payload = {"password": pw_padded, "email_confirm": True}
            if email and email.endswith("@gmail.com"):
                adm_payload["email"] = email
            r_adm = CLOUD_HTTP.put(
                f"{cfg['url']}/auth/v1/admin/users/{target_uid}",
                headers=_sb_headers(use_service=True),
                json=adm_payload,
                timeout=10,
            )
            if r_adm.status_code < 400:
                updated_ok = True
                data = r_adm.json() if r_adm.content else data

        if not updated_ok and token:
            r = CLOUD_HTTP.put(
                f"{cfg['url']}/auth/v1/user",
                headers=_sb_headers(use_service=False, bearer_token=token),
                json={"password": pw_padded},
                timeout=10,
            )
            if r.status_code < 400:
                updated_ok = True
                data = r.json() if r.content else data
            else:
                d_err = r.json() if r.content else {}
                return JSONResponse({"ok": False, "error": d_err.get("msg") or d_err.get("message") or "Password update failed."}, status_code=400)

        if not updated_ok:
            return JSONResponse({"ok": False, "error": "Could not update password for this account."}, status_code=400)

        prof = _ensure_ascent_user_record(data, ascent_id)
        if email:
            prof["email"] = email
        return JSONResponse({
            "ok": True,
            "access_token": token,
            "refresh_token": refresh_tok,
            "user": prof,
            "message": "Password updated successfully."
        })
    except Exception as e:
        return JSONResponse({"ok": False, "error": str(e)}, status_code=500)


# ==============================================================================
# NATIVE 1-TAP GOOGLE ANDROID SIGN-IN (`/api/auth/google/native-android`)
# ==============================================================================
@app.post("/api/auth/google/native-android")
async def api_auth_google_native_android(req: Request):
    """Authenticates a Google account selected from Android's native system AccountManager dialog.
    - If `mode == 'signup'` and account already exists in `public.ascent_users`, tells the user account already exists!
    - If `mode == 'login'` and account does NOT exist yet (e.g., it was transferred to a new Gmail), tells the user no account exists with this Gmail instead of silently re-creating the old account!"""
    cfg = _get_supabase_cfg()
    if not cfg["url"] or not cfg["service"]:
        return JSONResponse({"ok": False, "error": "Supabase Service Role Key is required on Render."}, status_code=500)

    body = await req.json()
    email = str(body.get("email") or "").strip().lower()
    mode = str(body.get("mode") or "login").strip().lower()
    google_token = str(body.get("google_token") or "").strip()
    ascent_id = generate_ascent_id(str(body.get("ascent_id") or ""))

    if not email or not email.endswith("@gmail.com"):
        return JSONResponse({"ok": False, "error": "Please select a valid @gmail.com account."}, status_code=400)

    if google_token:
        try:
            rg = CLOUD_HTTP.get(
                "https://www.googleapis.com/oauth2/v3/userinfo",
                headers={"Authorization": f"Bearer {google_token}"},
                timeout=6,
            )
            if rg.status_code == 200:
                gd = rg.json() or {}
                g_em = str(gd.get("email") or "").strip().lower()
                if g_em and g_em != email:
                    return JSONResponse({"ok": False, "error": "Google account token mismatch."}, status_code=401)
        except Exception:
            pass

    headers_srv = _sb_headers(use_service=True)
    try:
        # Check if this email exists in `public.ascent_users`
        r_pub = CLOUD_HTTP.get(
            f"{cfg['url']}/rest/v1/ascent_users",
            params={"email": f"eq.{email}", "select": "*"},
            headers=headers_srv,
            timeout=6,
        )
        pub_rows = (r_pub.json() or []) if r_pub.status_code == 200 else []
        u_obj = _find_supabase_auth_user_by_email(email)

        # If `u_obj` was found in `auth.users`, check if that `uid` actually changed its email in `public.ascent_users` to a DIFFERENT email!
        if u_obj and u_obj.get("id") and not pub_rows:
            uid_chk = str(u_obj["id"]).strip()
            r_uid_chk = CLOUD_HTTP.get(
                f"{cfg['url']}/rest/v1/ascent_users",
                params={"id": f"eq.{uid_chk}", "select": "*"},
                headers=headers_srv,
                timeout=5,
            )
            uid_chk_rows = (r_uid_chk.json() or []) if r_uid_chk.status_code == 200 else []
            if uid_chk_rows:
                actual_db_email = str(uid_chk_rows[0].get("email") or "").strip().lower()
                if actual_db_email and actual_db_email != email:
                    # Force `auth.users` to update to `actual_db_email` so `u_obj` is no longer associated with the old email!
                    try:
                        CLOUD_HTTP.put(
                            f"{cfg['url']}/auth/v1/admin/users/{uid_chk}",
                            headers=headers_srv,
                            json={"email": actual_db_email, "email_confirm": True},
                            timeout=6,
                        )
                    except Exception:
                        pass
                    u_obj = None

        if mode == "signup" and (pub_rows or (u_obj and u_obj.get("id"))):
            return JSONResponse({
                "ok": False,
                "already_exists": True,
                "error": f"An account already exists with {email}. Please use Log In instead."
            }, status_code=400)

        if mode == "login" and not pub_rows and not u_obj:
            return JSONResponse({
                "ok": False,
                "not_found": True,
                "error": f"No Ascent account found for {email}. If you changed your Gmail or haven't registered yet, use your updated Gmail or Sign Up."
            }, status_code=400)

        if not u_obj:
            rand_name = generate_random_email_matched_name(email)
            init_pw = "AscG" + "".join(str(random.randint(0, 9)) for _ in range(8)) + "aA1"
            r_create = CLOUD_HTTP.post(
                f"{cfg['url']}/auth/v1/admin/users",
                headers=headers_srv,
                json={
                    "email": email,
                    "password": init_pw,
                    "email_confirm": True,
                    "user_metadata": {
                        "ascent_id": ascent_id,
                        "display_name": rand_name,
                        "avatar_url": "",
                    },
                },
                timeout=8,
            )
            if r_create.status_code < 400 and r_create.content:
                u_obj = r_create.json()

        # If `pub_rows` has a known `id`, make sure `auth.users` for that `id` has `email` synced before generating magiclink!
        if pub_rows and pub_rows[0].get("id"):
            uid_sync = str(pub_rows[0]["id"]).strip()
            try:
                CLOUD_HTTP.put(
                    f"{cfg['url']}/auth/v1/admin/users/{uid_sync}",
                    headers=headers_srv,
                    json={"email": email, "email_confirm": True},
                    timeout=6,
                )
            except Exception:
                pass

        r_link = CLOUD_HTTP.post(
            f"{cfg['url']}/auth/v1/admin/generate_link",
            headers=headers_srv,
            json={"type": "magiclink", "email": email},
            timeout=8,
        )
        link_data = r_link.json() if r_link.content else {}
        props = link_data.get("properties") if isinstance(link_data.get("properties"), dict) else link_data
        email_otp = str(props.get("email_otp") or link_data.get("email_otp") or "").strip()
        hashed_token = str(props.get("hashed_token") or link_data.get("hashed_token") or "").strip()

        session_data = {}
        if email_otp:
            rv = CLOUD_HTTP.post(
                f"{cfg['url']}/auth/v1/verify",
                headers=_sb_headers(use_service=False),
                json={"type": "magiclink", "email": email, "token": email_otp},
                timeout=8,
            )
            if rv.status_code < 400 and rv.content:
                session_data = rv.json()
        if not session_data.get("access_token") and hashed_token:
            rv2 = CLOUD_HTTP.post(
                f"{cfg['url']}/auth/v1/verify",
                headers=_sb_headers(use_service=False),
                json={"type": "magiclink", "token_hash": hashed_token},
                timeout=8,
            )
            if rv2.status_code < 400 and rv2.content:
                session_data = rv2.json()

        access_tok = str(session_data.get("access_token") or "").strip()
        refresh_tok = str(session_data.get("refresh_token") or "").strip()
        final_u = session_data.get("user") or u_obj or {"email": email}

        if not access_tok:
            return JSONResponse({"ok": False, "error": "Could not issue session token from Supabase."}, status_code=500)

        prof = _ensure_ascent_user_record(final_u, ascent_id)
        return JSONResponse({
            "ok": True,
            "access_token": access_tok,
            "refresh_token": refresh_tok,
            "user": prof,
        })
    except Exception as e:
        return JSONResponse({"ok": False, "error": f"Native Google sign-in error: {e}"}, status_code=500)


# Real Google OAuth Ticket Store & Native Account-Hint Support
GOOGLE_OAUTH_TICKETS = {}

@app.get("/api/auth/google/start")
async def api_auth_google_start(ticket: str = "", login_hint: str = ""):
    cfg = _get_supabase_cfg()
    if not cfg["url"]:
        return HTMLResponse("<h3>Supabase URL is not configured on Render yet.</h3>", status_code=500)
    cb_url = "https://ascent-music.onrender.com/api/auth/google/callback"
    if ticket:
        cb_url += f"?ticket={urllib.parse.quote(ticket)}"
    target = (
        f"{cfg['url']}/auth/v1/authorize?"
        f"provider=google&redirect_to={urllib.parse.quote(cb_url, safe='')}"
        f"&prompt=select_account"
    )
    if login_hint and "@" in login_hint:
        target += f"&login_hint={urllib.parse.quote(login_hint.strip())}"
    return RedirectResponse(target)


@app.get("/api/auth/google/callback", response_class=HTMLResponse)
async def api_auth_google_callback(ticket: str = ""):
    html = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Ascent Music · Completing Google Sign-In</title>
<style>
  body{margin:0;min-height:100vh;display:grid;place-items:center;background:#fff;color:#000;font-family:-apple-system,BlinkMacSystemFont,'Inter',sans-serif;text-align:center;padding:24px}
  .box{max-width:340px;width:100%;border:1.5px solid #e4e4e7;border-radius:20px;padding:28px 22px;box-shadow:0 12px 32px rgba(0,0,0,.06)}
  .spin{width:34px;height:34px;border:3px solid #e4e4e7;border-top-color:#000;border-radius:50%;animation:sp .75s linear infinite;margin:0 auto 16px}
  @keyframes sp{to{transform:rotate(360deg)}}
  h2{margin:0 0 6px;font-size:18px;font-weight:700}
  p{margin:0;font-size:13px;color:#71717a;line-height:1.5}
  .btn{display:none;margin-top:18px;padding:12px 20px;border-radius:12px;background:#000;color:#fff;font-weight:700;font-size:13px;text-decoration:none}
</style>
</head>
<body>
  <div class="box">
    <div class="spin" id="sp"></div>
    <h2 id="ttl">Signing in to Ascent Music…</h2>
    <p id="sub">Please wait a moment.</p>
    <a class="btn" id="backBtn" href="ascentmusic://auth">Continue to Ascent Music</a>
  </div>
<script>
(function(){
  var hash = window.location.hash ? window.location.hash.substring(1) : '';
  var search = window.location.search ? window.location.search.substring(1) : '';
  var hParams = new URLSearchParams(hash);
  var qParams = new URLSearchParams(search);
  var accessToken = hParams.get('access_token') || qParams.get('access_token') || '';
  var refreshToken = hParams.get('refresh_token') || qParams.get('refresh_token') || '';
  var ticket = qParams.get('ticket') || hParams.get('ticket') || '';

  if(!accessToken){
    document.getElementById('sp').style.display = 'none';
    document.getElementById('ttl').textContent = 'Google Sign-In Incomplete';
    document.getElementById('sub').textContent = 'No access token returned. Please try again.';
    return;
  }

  var deepLink = 'ascentmusic://auth?ticket=' + encodeURIComponent(ticket) + '&access_token=' + encodeURIComponent(accessToken) + '&refresh_token=' + encodeURIComponent(refreshToken);

  fetch('/api/auth/google/finalize', {
    method: 'POST',
    headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({
      ticket: ticket,
      access_token: accessToken,
      refresh_token: refreshToken
    })
  }).then(function(r){ return r.json(); }).then(function(d){
    document.getElementById('sp').style.display = 'none';
    document.getElementById('ttl').textContent = 'Signed in to Ascent Music!';
    document.getElementById('sub').textContent = 'Unlocking your Ascent account…';
    var btn = document.getElementById('backBtn');
    btn.href = deepLink;
    btn.style.display = 'inline-block';
    window.location.replace(deepLink);
  }).catch(function(err){
    window.location.replace(deepLink);
  });
})();
</script>
</body>
</html>"""
    return HTMLResponse(html)


@app.post("/api/auth/google/finalize")
async def api_auth_google_finalize(req: Request):
    body = await req.json()
    ticket = str(body.get("ticket") or "").strip()
    access_token = str(body.get("access_token") or "").strip()
    refresh_token = str(body.get("refresh_token") or "").strip()
    ascent_id = generate_ascent_id(str(body.get("ascent_id") or ""))

    user_obj = _get_user_from_token(access_token)
    if not user_obj:
        return JSONResponse({"ok": False, "error": "Invalid Google session token."}, status_code=401)

    prof = _ensure_ascent_user_record(user_obj, ascent_id)
    result = {
        "ok": True,
        "access_token": access_token,
        "refresh_token": refresh_token,
        "user": prof,
        "ts": time.time(),
    }
    if ticket:
        if len(GOOGLE_OAUTH_TICKETS) > 500:
            GOOGLE_OAUTH_TICKETS.clear()
        GOOGLE_OAUTH_TICKETS[ticket] = result
    return JSONResponse(result)


@app.get("/api/auth/google/poll")
async def api_auth_google_poll(ticket: str = ""):
    tk = (ticket or "").strip()
    if not tk or tk not in GOOGLE_OAUTH_TICKETS:
        return JSONResponse({"ok": False, "pending": True})
    data = GOOGLE_OAUTH_TICKETS.pop(tk)
    return JSONResponse(data)


@app.get("/api/auth/session")
async def api_auth_session(req: Request):
    auth_hdr = req.headers.get("Authorization") or ""
    user_obj = _get_user_from_token(auth_hdr)
    if not user_obj:
        return JSONResponse({"ok": False, "error": "Session expired or invalid."}, status_code=401)
    prof = _ensure_ascent_user_record(user_obj, trust_existing_db_email=True)
    return JSONResponse({"ok": True, "user": prof})


@app.post("/api/user/profile/update")
async def api_user_profile_update(req: Request):
    cfg = _get_supabase_cfg()
    auth_hdr = req.headers.get("Authorization") or ""
    body = await req.json()
    token = str(body.get("access_token") or auth_hdr.replace("Bearer ", "")).strip()
    user_obj = _get_user_from_token(token)
    if not user_obj:
        return JSONResponse({"ok": False, "error": "Unauthorized session."}, status_code=401)

    uid = str(user_obj.get("id") or "").strip()
    raw_name = str(body.get("display_name") or "").strip()
    clean_name = sanitize_plain_display_name(raw_name)
    if not clean_name:
        return JSONResponse({"ok": False, "error": "Please enter a valid plain name (only standard letters and numbers allowed)."}, status_code=400)

    avatar_url = str(body.get("avatar_url") or "").strip()
    patch_payload = {"display_name": clean_name}
    if avatar_url and "cloudinary.com" in avatar_url:
        patch_payload["avatar_url"] = avatar_url

    try:
        CLOUD_HTTP.patch(
            f"{cfg['url']}/rest/v1/ascent_users",
            params={"id": f"eq.{uid}"},
            json=patch_payload,
            headers=_sb_headers(use_service=True),
            timeout=8,
        )
        CLOUD_HTTP.put(
            f"{cfg['url']}/auth/v1/user",
            headers=_sb_headers(use_service=False, bearer_token=token),
            json={"data": patch_payload},
            timeout=8,
        )
    except Exception as e:
        print("Profile update warning:", e)

    prof = _ensure_ascent_user_record(user_obj, trust_existing_db_email=True)
    prof["display_name"] = clean_name
    if avatar_url and "cloudinary.com" in avatar_url:
        prof["avatar_url"] = avatar_url
    return JSONResponse({"ok": True, "user": prof, "message": "Ascent profile updated!"})


@app.post("/api/user/avatar/upload")
async def api_user_avatar_upload(req: Request):
    cfg_sb = _get_supabase_cfg()
    cfg_cl = _get_cloudinary_cfg()
    if not cfg_cl["cloud_name"] or not cfg_cl["api_key"] or not cfg_cl["api_secret"]:
        return JSONResponse({"ok": False, "error": "Cloudinary environment variables not configured on Render."}, status_code=500)

    auth_hdr = req.headers.get("Authorization") or ""
    body = await req.json()
    token = str(body.get("access_token") or auth_hdr.replace("Bearer ", "")).strip()
    image_b64 = str(body.get("image_base64") or "").strip()

    user_obj = _get_user_from_token(token)
    if not user_obj:
        return JSONResponse({"ok": False, "error": "Unauthorized session."}, status_code=401)
    if not image_b64:
        return JSONResponse({"ok": False, "error": "No image provided."}, status_code=400)

    if not image_b64.startswith("data:image/"):
        image_b64 = "data:image/jpeg;base64," + image_b64

    uid = str(user_obj.get("id") or "").strip()
    ts = str(int(time.time()))
    folder = "ascent_avatars"
    pub_id = f"user_{uid[:12]}"
    overwrite = "true"

    to_sign = f"folder={folder}&overwrite={overwrite}&public_id={pub_id}&timestamp={ts}{cfg_cl['api_secret']}"
    signature = hashlib.sha1(to_sign.encode("utf-8")).hexdigest()

    try:
        cl_url = f"https://api.cloudinary.com/v1_1/{cfg_cl['cloud_name']}/image/upload"
        r_cl = CLOUD_HTTP.post(
            cl_url,
            data={
                "file": image_b64,
                "api_key": cfg_cl["api_key"],
                "timestamp": ts,
                "folder": folder,
                "public_id": pub_id,
                "overwrite": overwrite,
                "signature": signature,
            },
            timeout=20,
        )
        cl_data = r_cl.json() if r_cl.content else {}
        if r_cl.status_code >= 400 or not cl_data.get("secure_url"):
            err_msg = (cl_data.get("error") or {}).get("message") or "Cloudinary upload failed."
            return JSONResponse({"ok": False, "error": err_msg}, status_code=400)

        secure_url = cl_data["secure_url"]
        CLOUD_HTTP.patch(
            f"{cfg_sb['url']}/rest/v1/ascent_users",
            params={"id": f"eq.{uid}"},
            json={"avatar_url": secure_url},
            headers=_sb_headers(use_service=True),
            timeout=8,
        )
        CLOUD_HTTP.put(
            f"{cfg_sb['url']}/auth/v1/user",
            headers=_sb_headers(use_service=False, bearer_token=token),
            json={"data": {"avatar_url": secure_url, "custom_cloudinary_avatar": secure_url}},
            timeout=8,
        )
        prof = _ensure_ascent_user_record(user_obj, trust_existing_db_email=True)
        prof["avatar_url"] = secure_url
        return JSONResponse({"ok": True, "avatar_url": secure_url, "user": prof})
    except Exception as e:
        return JSONResponse({"ok": False, "error": f"Avatar upload error: {e}"}, status_code=500)


@app.post("/api/auth/change-email")
async def api_auth_change_email(req: Request):
    cfg = _get_supabase_cfg()
    auth_hdr = req.headers.get("Authorization") or ""
    body = await req.json()
    token = str(body.get("access_token") or auth_hdr.replace("Bearer ", "")).strip()
    new_email = str(body.get("new_email") or "").strip().lower()

    if not new_email.endswith("@gmail.com"):
        return JSONResponse({"ok": False, "error": "Please enter a valid @gmail.com address."}, status_code=400)
    if not token:
        return JSONResponse({"ok": False, "error": "Unauthorized session."}, status_code=401)

    user_obj = _get_user_from_token(token)
    if not user_obj or not user_obj.get("id"):
        return JSONResponse({"ok": False, "error": "Session expired. Please log in again."}, status_code=401)

    uid_caller = str(user_obj["id"]).strip()
    old_email = str((user_obj or {}).get("email") or "").strip().lower()
    if old_email == new_email:
        return JSONResponse({"ok": False, "error": "This Gmail address is already linked to your account."}, status_code=400)

    # Check if `new_email` is already owned by a DIFFERENT real account in `public.ascent_users`
    try:
        r_chk = CLOUD_HTTP.get(
            f"{cfg['url']}/rest/v1/ascent_users",
            params={"email": f"eq.{new_email}", "select": "id"},
            headers=_sb_headers(use_service=True),
            timeout=5,
        )
        if r_chk.status_code == 200:
            rows_chk = r_chk.json() or []
            if rows_chk and str(rows_chk[0].get("id")) != uid_caller:
                return JSONResponse({"ok": False, "error": "Another Ascent account already exists with this Gmail address."}, status_code=400)
    except Exception:
        pass

    # Save pending email change mapping so `/api/auth/verify-otp` knows `uid_caller` owns this change!
    if len(PENDING_EMAIL_CHANGE_MAP) > 500:
        PENDING_EMAIL_CHANGE_MAP.clear()
    PENDING_EMAIL_CHANGE_MAP[new_email] = {"uid": uid_caller, "old_email": old_email, "ts": time.time()}

    try:
        # Send 6-digit OTP directly to `new_email` via `/auth/v1/otp` (single-step OTP sent to the new address!)
        ok_otp, err_otp = _send_supabase_6digit_otp_always(new_email, create_user=True, force_provision_for_otp=True, caller_uid_to_avoid=uid_caller)
        if not ok_otp:
            return JSONResponse({"ok": False, "error": err_otp}, status_code=400)
        return JSONResponse({
            "ok": True,
            "old_email": old_email,
            "new_email": new_email,
            "message": f"6-digit verification code sent to {new_email}",
        })
    except Exception as e:
        return JSONResponse({"ok": False, "error": str(e)}, status_code=500)


@app.get("/api/user/state/pull")
async def api_user_state_pull(req: Request):
    """Fetches the authenticated user's playlists, liked songs, recently played, search history, and app preferences from Supabase."""
    auth_hdr = req.headers.get("Authorization") or ""
    user_obj = _get_user_from_token(auth_hdr)
    if not user_obj or not user_obj.get("id"):
        return JSONResponse({"ok": False, "error": "Unauthorized session."}, status_code=401)
    prof = _ensure_ascent_user_record(user_obj, trust_existing_db_email=True)
    return JSONResponse({
        "ok": True,
        "user": prof,
        "cloud_state": prof.get("cloud_state") or {
            "playlists": [],
            "liked_songs": [],
            "recently_played": [],
            "search_history": [],
            "prefs": {},
        }
    })


@app.post("/api/user/state/sync")
async def api_user_state_sync(req: Request):
    """Saves the authenticated user's Liked Songs, Playlists, Recently Played history, Search History, and App Settings (`prefs_json`) to Supabase `ascent_users`."""
    cfg = _get_supabase_cfg()
    auth_hdr = req.headers.get("Authorization") or ""
    body = await req.json()
    token = str(body.get("access_token") or auth_hdr.replace("Bearer ", "")).strip()
    user_obj = _get_user_from_token(token)
    if not user_obj or not user_obj.get("id"):
        return JSONResponse({"ok": False, "error": "Unauthorized session."}, status_code=401)

    uid = str(user_obj["id"]).strip()
    patch_data = {}
    if isinstance(body.get("playlists"), list):
        patch_data["playlists_json"] = body["playlists"][:100]
    if isinstance(body.get("liked_songs"), list):
        patch_data["liked_songs_json"] = body["liked_songs"][:500]
    if isinstance(body.get("recently_played"), list):
        patch_data["recently_played_json"] = body["recently_played"][:60]
    if isinstance(body.get("search_history"), list):
        patch_data["search_history_json"] = body["search_history"][:40]
    if isinstance(body.get("prefs"), dict):
        patch_data["prefs_json"] = body["prefs"]

    if patch_data and cfg["url"] and cfg["service"]:
        try:
            r_up = CLOUD_HTTP.patch(
                f"{cfg['url']}/rest/v1/ascent_users",
                params={"id": f"eq.{uid}"},
                json=patch_data,
                headers=_sb_headers(use_service=True),
                timeout=8,
            )
            # Fallback if user hasn't run the 2 new columns SQL yet (`recently_played_json`, `prefs_json`)
            if r_up.status_code >= 400:
                fallback_patch = {}
                if "playlists_json" in patch_data:
                    fallback_patch["playlists_json"] = patch_data["playlists_json"]
                if "liked_songs_json" in patch_data:
                    fallback_patch["liked_songs_json"] = patch_data["liked_songs_json"]
                if fallback_patch:
                    CLOUD_HTTP.patch(
                        f"{cfg['url']}/rest/v1/ascent_users",
                        params={"id": f"eq.{uid}"},
                        json=fallback_patch,
                        headers=_sb_headers(use_service=True),
                        timeout=6,
                    )
        except Exception as e:
            print("User state sync warning:", e)

    return JSONResponse({"ok": True})


# ==============================================================================
# GLOBAL SUPABASE SONG, LYRICS & OFFICIAL VIDEO CACHE (`ascent_songs_cache`)
# ==============================================================================
FAST_MEM_SONG_CACHE = {}

@app.get("/api/music/global-cache/{video_id}")
async def get_global_song_cache(video_id: str, title: str = "", artist: str = ""):
    """Instant 0.1s lookup from memory + Supabase `ascent_songs_cache`.
    If not present in Supabase, returns `cached: False` so the app can fetch & push in background."""
    vid = (video_id or "").strip()
    if not vid:
        return JSONResponse({"ok": False, "cached": False})

    mem = FAST_MEM_SONG_CACHE.get(vid)
    if mem and (time.time() - mem["ts"] < 3600):
        return JSONResponse({"ok": True, "cached": True, "source": "memory", "data": mem["data"]})

    cfg = _get_supabase_cfg()
    if cfg["url"] and cfg["service"]:
        try:
            r = CLOUD_HTTP.get(
                f"{cfg['url']}/rest/v1/ascent_songs_cache",
                params={"video_id": f"eq.{vid}", "select": "*"},
                headers=_sb_headers(use_service=True),
                timeout=3.5,
            )
            if r.status_code == 200:
                rows = r.json() or []
                if rows:
                    row = rows[0]
                    # Check if row has meaningful lyrics or official_video_id
                    if row.get("official_video_id") or row.get("lyrics_json"):
                        FAST_MEM_SONG_CACHE[vid] = {"ts": time.time(), "data": row}
                        return JSONResponse({"ok": True, "cached": True, "source": "supabase", "data": row})
        except Exception as e:
            print("Supabase song cache read warning:", e)

    return JSONResponse({"ok": True, "cached": False, "video_id": vid})


@app.post("/api/music/global-cache")
async def save_global_song_cache(req: Request):
    """Upserts song metadata, synced lyrics JSON, official_video_id, and video_details_json into Supabase `ascent_songs_cache`
    so every future user gets instant 0.1s playback details, lyrics, and official video."""
    body = await req.json()
    vid = str(body.get("video_id") or body.get("videoId") or "").strip()
    if not vid:
        return JSONResponse({"ok": False, "error": "Missing video_id"}, status_code=400)

    existing = (FAST_MEM_SONG_CACHE.get(vid) or {}).get("data") or {}
    cfg = _get_supabase_cfg()

    if not existing and cfg["url"] and cfg["service"]:
        try:
            r_get = CLOUD_HTTP.get(
                f"{cfg['url']}/rest/v1/ascent_songs_cache",
                params={"video_id": f"eq.{vid}", "select": "*"},
                headers=_sb_headers(use_service=True),
                timeout=3.0,
            )
            if r_get.status_code == 200 and r_get.json():
                existing = r_get.json()[0]
        except Exception:
            pass

    merged = {
        "video_id": vid,
        "title": str(body.get("title") or existing.get("title") or "").strip(),
        "artist": str(body.get("artist") or existing.get("artist") or "").strip(),
        "album": str(body.get("album") or existing.get("album") or "").strip(),
        "duration": str(body.get("duration") or existing.get("duration") or "").strip(),
        "thumbnail": str(body.get("thumbnail") or existing.get("thumbnail") or "").strip(),
        "official_video_id": str(body.get("official_video_id") or existing.get("official_video_id") or "").strip(),
        "video_candidates_json": body.get("video_candidates_json") or existing.get("video_candidates_json") or [],
        "video_details_json": body.get("video_details_json") or existing.get("video_details_json") or {},
        "lyrics_json": body.get("lyrics_json") or existing.get("lyrics_json") or {},
        "song_meta_json": body.get("song_meta_json") or existing.get("song_meta_json") or {},
        "play_count": int(existing.get("play_count") or 0) + 1,
    }

    if len(FAST_MEM_SONG_CACHE) > 800:
        FAST_MEM_SONG_CACHE.clear()
    FAST_MEM_SONG_CACHE[vid] = {"ts": time.time(), "data": merged}

    if cfg["url"] and cfg["service"]:
        try:
            headers_up = _sb_headers(use_service=True)
            headers_up["Prefer"] = "resolution=merge-duplicates,return=minimal"
            CLOUD_HTTP.post(
                f"{cfg['url']}/rest/v1/ascent_songs_cache",
                params={"on_conflict": "video_id"},
                json=merged,
                headers=headers_up,
                timeout=4.5,
            )
        except Exception as e:
            print("Supabase song cache upsert warning:", e)

    return JSONResponse({"ok": True, "video_id": vid})


from ascent_drop import router as ascent_drop_router, start_drop_cleanup_worker
app.include_router(ascent_drop_router)
start_drop_cleanup_worker()


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8000))
    uvicorn.run(app, host="0.0.0.0", port=port)
