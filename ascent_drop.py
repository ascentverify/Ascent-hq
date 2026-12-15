import os
import re
import time
import uuid
import html
import random
import sqlite3
import threading
from datetime import datetime, timezone, timedelta

import boto3
from botocore.config import Config
from botocore.exceptions import ClientError
from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "ascent_drop.db")
MAX_FILE_SIZE = 2 * 1024 * 1024 * 1024  # 2 GB
MIN_EXPIRY_MIN = 5
MAX_EXPIRY_MIN = 30

router = APIRouter()
_DB_LOCK = threading.Lock()
_CLEANER_STARTED = False

WORDS_A = [
    "lunar", "velvet", "obsidian", "silver", "polar", "silent", "crystal", "frost",
    "shadow", "prism", "nova", "quartz", "drift", "cobalt", "amber", "mist",
    "echo", "onyx", "zenith", "pulse", "vapor", "glacier", "orbit", "spark"
]
WORDS_B = [
    "wave", "glass", "bloom", "ridge", "beam", "stone", "cloud", "tide",
    "crest", "spire", "flare", "trail", "vault", "frame", "arc", "core",
    "leaf", "dune", "peak", "halo", "ray", "drop", "line", "wind"
]
WORDS_C = [
    "fox", "owl", "lynx", "hawk", "wolf", "swan", "kite", "seal",
    "moth", "wren", "stag", "orca", "dove", "crow", "hare", "ibis",
    "koi", "puma", "lark", "fern", "pine", "reed", "moss", "sage"
]


def _blomp_cfg() -> dict:
    return {
        "endpoint": (os.environ.get("BLOMP_ENDPOINT") or "https://storage.blomp.com").strip(),
        "region": (os.environ.get("BLOMP_REGION") or "us-east-1").strip(),
        "bucket": (os.environ.get("BLOMP_BUCKET") or "").strip(),
        "access_key": (os.environ.get("BLOMP_ACCESS_KEY") or "").strip(),
        "secret_key": (os.environ.get("BLOMP_SECRET_KEY") or "").strip(),
        "apk_url": (os.environ.get("ASCENT_DROP_APK_URL") or "").strip(),
        "public_url": (os.environ.get("ASCENT_PUBLIC_URL") or "https://ascent-hq.onrender.com").strip().rstrip("/"),
    }


def _s3_client():
    cfg = _blomp_cfg()
    if not (cfg["bucket"] and cfg["access_key"] and cfg["secret_key"]):
        return None, cfg
    client = boto3.client(
        "s3",
        endpoint_url=cfg["endpoint"],
        region_name=cfg["region"],
        aws_access_key_id=cfg["access_key"],
        aws_secret_access_key=cfg["secret_key"],
        config=Config(signature_version="s3v4", s3={"addressing_style": "path"}),
    )
    return client, cfg


def _init_db():
    with _DB_LOCK:
        conn = sqlite3.connect(DB_PATH)
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS drops (
                slug TEXT PRIMARY KEY,
                object_key TEXT NOT NULL,
                filename TEXT NOT NULL,
                file_size INTEGER NOT NULL,
                content_type TEXT NOT NULL,
                created_at REAL NOT NULL,
                expires_at REAL NOT NULL
            )
            """
        )
        conn.commit()
        conn.close()


def _sanitize_filename(name: str) -> str:
    base = os.path.basename(str(name or "file.bin")).strip()
    clean = re.sub(r"[^A-Za-z0-9._ -]+", "_", base).strip(" ._")
    return (clean or "ascent-file.bin")[:140]


def _format_size(num: int) -> str:
    n = float(max(0, int(num or 0)))
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024.0 or unit == "GB":
            return f"{n:.2f} {unit}" if unit != "B" else f"{int(n)} B"
        n /= 1024.0
    return f"{n:.2f} GB"


def _generate_unique_slug(conn: sqlite3.Connection) -> str:
    for _ in range(25):
        slug = f"{random.choice(WORDS_A)}-{random.choice(WORDS_B)}-{random.choice(WORDS_C)}"
        cur = conn.execute("SELECT 1 FROM drops WHERE slug = ?", (slug,))
        if cur.fetchone() is None:
            return slug
    return f"drop-{uuid.uuid4().hex[:8]}"


def _delete_s3_object(object_key: str):
    if not object_key:
        return
    s3, cfg = _s3_client()
    if not s3:
        return
    try:
        s3.delete_object(Bucket=cfg["bucket"], Key=object_key)
    except Exception as e:
        print(f"[AscentDrop] S3 delete warning ({object_key}): {e}")


def cleanup_expired_drops(scan_bucket: bool = False):
    now = time.time()
    expired_keys = []
    with _DB_LOCK:
        conn = sqlite3.connect(DB_PATH)
        rows = conn.execute(
            "SELECT slug, object_key FROM drops WHERE expires_at <= ?", (now,)
        ).fetchall()
        if rows:
            conn.executemany("DELETE FROM drops WHERE slug = ?", [(r[0],) for r in rows])
            conn.commit()
            expired_keys = [r[1] for r in rows]
        conn.close()

    for key in expired_keys:
        _delete_s3_object(key)

    if scan_bucket:
        s3, cfg = _s3_client()
        if not s3:
            return
        try:
            paginator = s3.get_paginator("list_objects_v2")
            for page in paginator.paginate(Bucket=cfg["bucket"], Prefix="drops/"):
                for obj in page.get("Contents") or []:
                    key = obj.get("Key") or ""
                    last_mod = obj.get("LastModified")
                    if not key:
                        continue
                    try:
                        head = s3.head_object(Bucket=cfg["bucket"], Key=key)
                        exp_meta = float((head.get("Metadata") or {}).get("expires_at") or 0)
                        if exp_meta > 0 and exp_meta <= now:
                            _delete_s3_object(key)
                            continue
                    except Exception:
                        pass
                    if last_mod and (datetime.now(timezone.utc) - last_mod) > timedelta(minutes=35):
                        _delete_s3_object(key)
        except Exception as e:
            print(f"[AscentDrop] Startup bucket sweep warning: {e}")


def start_drop_cleanup_worker():
    global _CLEANER_STARTED
    _init_db()
    if _CLEANER_STARTED:
        return
    _CLEANER_STARTED = True

    def _loop():
        cleanup_expired_drops(scan_bucket=True)
        while True:
            time.sleep(60)
            try:
                cleanup_expired_drops(scan_bucket=False)
            except Exception as e:
                print(f"[AscentDrop] Cleanup loop warning: {e}")

    threading.Thread(target=_loop, daemon=True).start()


@router.post("/api/drop/init")
async def api_drop_init(req: Request):
    s3, cfg = _s3_client()
    if not s3:
        return JSONResponse(
            {"ok": False, "error": "Blomp storage environment variables are not configured on Render."},
            status_code=500,
        )
    try:
        body = await req.json()
    except Exception:
        return JSONResponse({"ok": False, "error": "Invalid JSON body."}, status_code=400)

    filename = _sanitize_filename(body.get("filename") or "file.bin")
    file_size = int(body.get("file_size") or 0)
    content_type = str(body.get("content_type") or "application/octet-stream").strip() or "application/octet-stream"
    expiry_minutes = int(body.get("expiry_minutes") or 15)

    if file_size <= 0 or file_size > MAX_FILE_SIZE:
        return JSONResponse(
            {"ok": False, "error": "File size must be between 1 byte and 2 GB."},
            status_code=400,
        )
    if expiry_minutes < MIN_EXPIRY_MIN or expiry_minutes > MAX_EXPIRY_MIN:
        return JSONResponse(
            {"ok": False, "error": "Expiry must be between 5 and 30 minutes."},
            status_code=400,
        )

    upload_id = uuid.uuid4().hex
    object_key = f"drops/{upload_id}/{filename}"
    est_expires = int(time.time() + (expiry_minutes * 60) + 180)

    try:
        presigned_put = s3.generate_presigned_url(
            "put_object",
            Params={
                "Bucket": cfg["bucket"],
                "Key": object_key,
                "ContentType": content_type,
                "Metadata": {"expires_at": str(est_expires)},
            },
            ExpiresIn=1800,
        )
        return JSONResponse(
            {
                "ok": True,
                "upload_id": upload_id,
                "object_key": object_key,
                "upload_url": presigned_put,
                "headers": {
                    "Content-Type": content_type,
                    "x-amz-meta-expires_at": str(est_expires),
                },
                "expires_in": 1800,
            }
        )
    except Exception as e:
        return JSONResponse({"ok": False, "error": f"Failed to initialize upload: {e}"}, status_code=500)


@router.post("/api/drop/complete")
async def api_drop_complete(req: Request):
    s3, cfg = _s3_client()
    if not s3:
        return JSONResponse({"ok": False, "error": "Blomp storage not configured."}, status_code=500)
    try:
        body = await req.json()
    except Exception:
        return JSONResponse({"ok": False, "error": "Invalid JSON body."}, status_code=400)

    object_key = str(body.get("object_key") or "").strip()
    filename = _sanitize_filename(body.get("filename") or "file.bin")
    content_type = str(body.get("content_type") or "application/octet-stream").strip() or "application/octet-stream"
    expiry_minutes = int(body.get("expiry_minutes") or 15)

    if not object_key.startswith("drops/"):
        return JSONResponse({"ok": False, "error": "Invalid object key."}, status_code=400)
    if expiry_minutes < MIN_EXPIRY_MIN or expiry_minutes > MAX_EXPIRY_MIN:
        return JSONResponse({"ok": False, "error": "Expiry must be between 5 and 30 minutes."}, status_code=400)

    try:
        head = s3.head_object(Bucket=cfg["bucket"], Key=object_key)
        real_size = int(head.get("ContentLength") or body.get("file_size") or 0)
    except ClientError:
        return JSONResponse({"ok": False, "error": "Uploaded file not found in storage."}, status_code=404)
    except Exception as e:
        return JSONResponse({"ok": False, "error": f"Storage verification failed: {e}"}, status_code=500)

    if real_size <= 0 or real_size > MAX_FILE_SIZE:
        _delete_s3_object(object_key)
        return JSONResponse({"ok": False, "error": "File exceeds 2 GB limit."}, status_code=400)

    now = time.time()
    expires_at = now + (expiry_minutes * 60)

    with _DB_LOCK:
        conn = sqlite3.connect(DB_PATH)
        slug = _generate_unique_slug(conn)
        conn.execute(
            """
            INSERT INTO drops (slug, object_key, filename, file_size, content_type, created_at, expires_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (slug, object_key, filename, real_size, content_type, now, expires_at),
        )
        conn.commit()
        conn.close()

    exp_iso = datetime.fromtimestamp(expires_at, tz=timezone.utc).isoformat()
    return JSONResponse(
        {
            "ok": True,
            "slug": slug,
            "url": f"{cfg['public_url']}/ascent-drop/{slug}",
            "filename": filename,
            "file_size": real_size,
            "expires_at": exp_iso,
            "remaining_seconds": int(expires_at - now),
        }
    )


def _fetch_valid_drop(slug: str):
    if not re.match(r"^[a-z0-9-]{3,64}$", slug or ""):
        return None
    now = time.time()
    with _DB_LOCK:
        conn = sqlite3.connect(DB_PATH)
        row = conn.execute(
            "SELECT slug, object_key, filename, file_size, content_type, created_at, expires_at FROM drops WHERE slug = ?",
            (slug,),
        ).fetchone()
        if not row:
            conn.close()
            return None
        if row[6] <= now:
            conn.execute("DELETE FROM drops WHERE slug = ?", (slug,))
            conn.commit()
            conn.close()
            _delete_s3_object(row[1])
            return None
        conn.close()
    return {
        "slug": row[0],
        "object_key": row[1],
        "filename": row[2],
        "file_size": row[3],
        "content_type": row[4],
        "created_at": row[5],
        "expires_at": row[6],
        "remaining_seconds": max(0, int(row[6] - now)),
    }


@router.get("/api/drop/info/{slug}")
async def api_drop_info(slug: str):
    item = _fetch_valid_drop(slug)
    if not item:
        return JSONResponse({"ok": False, "expired": True, "error": "Drop not found or expired."}, status_code=410)
    return JSONResponse(
        {
            "ok": True,
            "slug": item["slug"],
            "filename": item["filename"],
            "file_size": item["file_size"],
            "size_label": _format_size(item["file_size"]),
            "remaining_seconds": item["remaining_seconds"],
            "expires_at": datetime.fromtimestamp(item["expires_at"], tz=timezone.utc).isoformat(),
        }
    )


@router.get("/api/drop/file/{slug}")
async def api_drop_download_redirect(slug: str):
    item = _fetch_valid_drop(slug)
    if not item:
        return RedirectResponse(f"/ascent-drop/{slug}")
    s3, cfg = _s3_client()
    if not s3:
        return JSONResponse({"ok": False, "error": "Storage unavailable."}, status_code=500)
    try:
        safe_fn = item["filename"].replace('"', "")
        dl_url = s3.generate_presigned_url(
            "get_object",
            Params={
                "Bucket": cfg["bucket"],
                "Key": item["object_key"],
                "ResponseContentDisposition": f'attachment; filename="{safe_fn}"',
            },
            ExpiresIn=min(300, max(30, item["remaining_seconds"])),
        )
        return RedirectResponse(dl_url)
    except Exception as e:
        return JSONResponse({"ok": False, "error": f"Could not generate download link: {e}"}, status_code=500)


_GLASS_CSS = """
*{box-sizing:border-box}
html{scroll-behavior:smooth}
body{margin:0;background:#000;color:#fff;font-family:'Inter Tight',-apple-system,BlinkMacSystemFont,'SF Pro Display',sans-serif;-webkit-font-smoothing:antialiased;overflow-x:hidden}
a{color:inherit;text-decoration:none}
.bg-glow{position:fixed;inset:0;pointer-events:none;z-index:0;background:
  radial-gradient(600px 420px at 18% 12%,rgba(255,255,255,.11),transparent 65%),
  radial-gradient(520px 380px at 84% 78%,rgba(255,255,255,.08),transparent 65%)}
.wrap{position:relative;z-index:1;max-width:1180px;margin:0 auto;padding:0 clamp(18px,4vw,48px)}
.glass{background:linear-gradient(145deg,rgba(255,255,255,.11),rgba(255,255,255,.03));border:1px solid rgba(255,255,255,.16);box-shadow:0 24px 70px rgba(0,0,0,.65),inset 0 1px 0 rgba(255,255,255,.22);backdrop-filter:blur(26px) saturate(140%);-webkit-backdrop-filter:blur(26px) saturate(140%);border-radius:28px}
.pill{display:inline-flex;align-items:center;justify-content:center;gap:10px;min-height:50px;padding:0 28px;border-radius:999px;font-weight:700;font-size:15px;letter-spacing:-.01em;transition:transform .18s ease,opacity .18s ease,background .18s ease;cursor:pointer;border:1px solid transparent}
.pill:active{transform:scale(.97)}
.pill-w{background:#fff;color:#000}
.pill-w:hover{opacity:.9}
.pill-g{background:rgba(255,255,255,.07);color:#fff;border-color:rgba(255,255,255,.22);backdrop-filter:blur(16px)}
.pill-g:hover{background:rgba(255,255,255,.14)}
.badge{display:inline-flex;align-items:center;gap:8px;padding:7px 14px;border-radius:999px;font-size:12px;font-weight:600;letter-spacing:.14em;text-transform:uppercase;background:rgba(255,255,255,.08);border:1px solid rgba(255,255,255,.18);color:#e5e5e5}
.dot{width:7px;height:7px;border-radius:50%;background:#fff;box-shadow:0 0 10px #fff}
.nav{display:flex;align-items:center;justify-content:space-between;gap:16px;padding:26px 0;flex-wrap:wrap}
.brand{display:flex;align-items:center;gap:12px;font-weight:800;font-size:20px;letter-spacing:.26em}
.brand img{width:40px;height:40px;border-radius:11px}
.nav-links{display:flex;align-items:center;gap:24px;font-size:14px;color:#b8b8b8;flex-wrap:wrap}
.nav-links a:hover{color:#fff}
"""


@router.get("/ascent-drop", response_class=HTMLResponse)
async def ascent_drop_showcase():
    cfg = _blomp_cfg()
    apk_url = cfg["apk_url"]
    if apk_url:
        dl_btn = f'<a class="pill pill-w" href="{html.escape(apk_url)}">Download Ascent Drop APK</a>'
    else:
        dl_btn = '<span class="pill pill-w" style="opacity:.65;cursor:default">APK Coming Soon · v1.0</span>'

    page = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="theme-color" content="#000000">
<link rel="icon" type="image/png" href="/favicon.png">
<title>Ascent Drop — 2 GB Instant Self-Destruct File Sharing | Ascent HQ</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Inter+Tight:wght@400;500;600;700;800&display=swap" rel="stylesheet">
<style>
{_GLASS_CSS}
.hero{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(320px,100%),1fr));gap:48px;align-items:center;padding:42px 0 84px}
h1{margin:18px 0 0;font-weight:800;font-size:clamp(48px,7.8vw,108px);line-height:.92;letter-spacing:-.045em}
.sub{margin:24px 0 0;font-size:18px;line-height:1.6;color:#a8a8a8;max-width:500px}
.cta-row{display:flex;flex-wrap:wrap;gap:12px;margin-top:30px}
.phone{max-width:340px;margin:0 auto;padding:20px;border-radius:42px}
.phone-top{width:96px;height:24px;border-radius:999px;background:#000;border:1px solid rgba(255,255,255,.15);margin:0 auto 20px}
.drop-zone{border:1px dashed rgba(255,255,255,.32);border-radius:22px;padding:28px 18px;text-align:center;background:rgba(255,255,255,.04)}
.ring{width:64px;height:64px;border-radius:50%;margin:0 auto 14px;display:grid;place-items:center;background:rgba(255,255,255,.1);border:1px solid rgba(255,255,255,.28);animation:pulse 2.6s ease-in-out infinite}
@keyframes pulse{{0%,100%{{transform:scale(1);box-shadow:0 0 0 0 rgba(255,255,255,.28)}}50%{{transform:scale(1.05);box-shadow:0 0 0 14px rgba(255,255,255,0)}}}}
.chips{display:flex;justify-content:space-between;gap:6px;margin-top:18px}
.chip{flex:1;padding:9px 0;text-align:center;border-radius:12px;font-size:12px;font-weight:700;background:rgba(255,255,255,.06);border:1px solid rgba(255,255,255,.14);color:#bbb}
.chip.on{background:#fff;color:#000;border-color:#fff}
.mock-link{margin-top:16px;padding:12px 14px;border-radius:14px;background:rgba(255,255,255,.06);border:1px solid rgba(255,255,255,.14);font-size:12px;color:#d4d4d4;display:flex;justify-content:space-between;align-items:center}
.stats{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:18px;padding:10px 0 80px}
.stat-card{padding:26px}
.stat-card b{display:block;font-size:clamp(34px,4.5vw,52px);font-weight:800;letter-spacing:-.04em}
.stat-card span{display:block;margin-top:6px;color:#9e9e9e;font-size:15px}
.sec-title{font-size:clamp(34px,5vw,64px);font-weight:800;letter-spacing:-.035em;margin:0 0 36px;line-height:1}
.grid3{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(280px,100%),1fr));gap:20px;margin-bottom:90px}
.feat{padding:28px}
.feat h3{margin:0 0 10px;font-size:21px;font-weight:700;letter-spacing:-.02em}
.feat p{margin:0;color:#a3a3a3;font-size:15px;line-height:1.6}
.step-num{font-size:12px;font-weight:700;letter-spacing:.2em;color:#8a8a8a;margin-bottom:10px}
footer{border-top:1px solid rgba(255,255,255,.12);padding:32px 0;color:#8e8e8e;font-size:14px;display:flex;justify-content:space-between;flex-wrap:wrap;gap:14px}
</style>
</head>
<body>
<div class="bg-glow"></div>
<div class="wrap">
  <header class="nav">
    <a class="brand" href="/"><img src="/favicon.png" alt="Ascent">ASCENT</a>
    <nav class="nav-links">
      <a href="/">Ascent Music</a>
      <a href="/#movie-box">Movie Box</a>
      <a href="#features">Features</a>
      <a href="#how">How it Works</a>
    </nav>
  </header>

  <section class="hero">
    <div>
      <span class="badge"><span class="dot"></span>ASCENT DROP · LIQUID GLASS</span>
      <h1>Drop it.<br>Share it.<br><span style="color:#9e9e9e">Vanish.</span></h1>
      <p class="sub">Send files up to 2 GB with a clean short link that self-destructs in 5 to 30 minutes. Zero clutter, zero permanent storage, pure black-and-white Liquid Glass.</p>
      <div class="cta-row">
        {dl_btn}
        <a class="pill pill-g" href="#features">Explore Specs</a>
      </div>
    </div>

    <div class="glass phone" aria-label="Ascent Drop App Preview">
      <div class="phone-top"></div>
      <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:16px">
        <strong style="font-size:17px">Ascent Drop</strong>
        <span style="font-size:12px;color:#a3a3a3">Max 2 GB</span>
      </div>
      <div class="drop-zone">
        <div class="ring">
          <svg width="26" height="26" viewBox="0 0 24 24" fill="none" stroke="#fff" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 16V4M7 9l5-5 5 5M4 20h16"/></svg>
        </div>
        <div style="font-weight:700;font-size:16px">Tap to Select File</div>
        <div style="font-size:12px;color:#999;margin-top:4px">Direct high-speed cloud transfer</div>
      </div>
      <div style="font-size:12px;color:#9a9a9a;margin-top:18px;letter-spacing:.08em;text-transform:uppercase">Auto-Delete Timer</div>
      <div class="chips">
        <div class="chip">5m</div>
        <div class="chip">10m</div>
        <div class="chip on">15m</div>
        <div class="chip">20m</div>
        <div class="chip">30m</div>
      </div>
      <div class="mock-link">
        <span>/ascent-drop/lunar-wave-fox</span>
        <strong style="color:#fff">Copy</strong>
      </div>
    </div>
  </section>

  <section class="stats">
    <div class="glass stat-card"><b>2 GB</b><span>Max file size per drop</span></div>
    <div class="glass stat-card"><b>5–30m</b><span>Custom self-destruct window</span></div>
    <div class="glass stat-card"><b>0 Trace</b><span>Auto-deleted from cloud bucket</span></div>
    <div class="glass stat-card"><b>Direct</b><span>No server bottleneck</span></div>
  </section>

  <section id="features">
    <h2 class="sec-title">Built for speed &amp; privacy.</h2>
    <div class="grid3">
      <div class="glass feat"><h3>Up to 2 GB Transfers</h3><p>Direct cloud upload pipeline handles large APKs, 4K videos, and ZIP archives without slowing down.</p></div>
      <div class="glass feat"><h3>5 to 30 Min Auto-Destruct</h3><p>Pick the exact lifetime for your link. Once the countdown hits zero, the file is wiped from storage.</p></div>
      <div class="glass feat"><h3>Memorable Short Links</h3><p>Every upload generates a clean, readable URL like /ascent-drop/lunar-wave-fox ready to paste anywhere.</p></div>
      <div class="glass feat"><h3>iPhone Liquid Glass UI</h3><p>Pure black primary and crisp white secondary aesthetic with frosted glass depth and smooth motion.</p></div>
      <div class="glass feat"><h3>Instant Browser Download</h3><p>Receivers do not need the app — open the link in any browser and download directly at full speed.</p></div>
      <div class="glass feat"><h3>Zero Account Needed</h3><p>No sign-ups, no ads, and no tracking. Just drop your file, share the link, and move on.</p></div>
    </div>
  </section>

  <section id="how">
    <h2 class="sec-title">Three steps. Gone in minutes.</h2>
    <div class="grid3">
      <div class="glass feat"><div class="step-num">STEP 01</div><h3>Select Any File</h3><p>Pick any photo, video, document, or archive up to 2 GB inside the Ascent Drop app.</p></div>
      <div class="glass feat"><div class="step-num">STEP 02</div><h3>Set Timer (5–30 Min)</h3><p>Choose how long the link stays alive before automatic cloud deletion kicks in.</p></div>
      <div class="glass feat"><div class="step-num">STEP 03</div><h3>Share &amp; Auto-Vanish</h3><p>Copy the short link or share the QR code. When time expires, the drop disappears forever.</p></div>
    </div>
  </section>

  <footer>
    <span>© 2026 Ascent Official · Ascent Drop</span>
    <a href="/">Back to Ascent App Store</a>
  </footer>
</div>
</body>
</html>"""
    return HTMLResponse(page)


@router.get("/ascent-drop/{slug}", response_class=HTMLResponse)
async def ascent_drop_download_page(slug: str):
    item = _fetch_valid_drop(slug)
    if not item:
        expired_html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="theme-color" content="#000000">
<link rel="icon" type="image/png" href="/favicon.png">
<title>Drop Vanished · Ascent Drop</title>
<link href="https://fonts.googleapis.com/css2?family=Inter+Tight:wght@400;600;700;800&display=swap" rel="stylesheet">
<style>
{_GLASS_CSS}
.center{{min-height:100vh;display:grid;place-items:center;padding:24px}}
.box{{max-width:440px;width:100%;padding:38px 30px;text-align:center}}
</style>
</head>
<body>
<div class="bg-glow"></div>
<div class="center">
  <div class="glass box">
    <span class="badge"><span class="dot" style="opacity:.4;box-shadow:none"></span>EXPIRED</span>
    <h1 style="margin:20px 0 10px;font-size:32px;letter-spacing:-.03em">This Drop Has Vanished</h1>
    <p style="margin:0 0 28px;color:#9f9f9f;font-size:15px;line-height:1.6">The timer ran out and the file was permanently deleted from Ascent Drop storage.</p>
    <a class="pill pill-w" href="/ascent-drop">Explore Ascent Drop</a>
  </div>
</div>
</body>
</html>"""
        return HTMLResponse(expired_html, status_code=410)

    safe_name = html.escape(item["filename"])
    size_label = html.escape(_format_size(item["file_size"]))
    rem = int(item["remaining_seconds"])
    safe_slug = html.escape(item["slug"])

    valid_html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="theme-color" content="#000000">
<link rel="icon" type="image/png" href="/favicon.png">
<title>{safe_name} · Ascent Drop</title>
<link href="https://fonts.googleapis.com/css2?family=Inter+Tight:wght@400;600;700;800&display=swap" rel="stylesheet">
<style>
{_GLASS_CSS}
.center{{min-height:100vh;display:grid;place-items:center;padding:24px}}
.box{{max-width:470px;width:100%;padding:36px 28px;text-align:center}}
.fname{{margin:18px 0 6px;font-size:24px;font-weight:800;letter-spacing:-.02em;word-break:break-word}}
.meta{{color:#a3a3a3;font-size:15px;margin-bottom:24px}}
.timer{{display:inline-flex;align-items:center;gap:10px;padding:12px 20px;border-radius:16px;background:rgba(255,255,255,.06);border:1px solid rgba(255,255,255,.16);font-size:20px;font-weight:800;letter-spacing:.04em;margin-bottom:26px}}
</style>
</head>
<body>
<div class="bg-glow"></div>
<div class="center">
  <div class="glass box" id="card">
    <span class="badge"><span class="dot"></span>ASCENT DROP · LIVE</span>
    <div class="fname">{safe_name}</div>
    <div class="meta">{size_label} · Auto-deletes when timer hits 00:00</div>
    <div class="timer" id="timerBox"><span>Expires in</span><span id="cd">--:--</span></div>
    <div style="display:grid;gap:12px">
      <a class="pill pill-w" id="dlBtn" href="/api/drop/file/{safe_slug}">Download File</a>
      <a class="pill pill-g" href="/ascent-drop">Get Ascent Drop App</a>
    </div>
  </div>
</div>
<script>
(function(){{
  var left = {rem};
  var cd = document.getElementById('cd');
  function fmt(s){{
    var m = Math.floor(s / 60), r = s % 60;
    return (m < 10 ? '0' : '') + m + ':' + (r < 10 ? '0' : '') + r;
  }}
  function tick(){{
    if(left <= 0){{
      document.getElementById('card').innerHTML =
        '<span class="badge">EXPIRED</span>' +
        '<h1 style="margin:20px 0 10px;font-size:30px;letter-spacing:-.03em">This Drop Has Vanished</h1>' +
        '<p style="margin:0 0 26px;color:#9f9f9f;font-size:15px;line-height:1.6">The timer ran out and this file has been removed.</p>' +
        '<a class="pill pill-w" href="/ascent-drop">Explore Ascent Drop</a>';
      return;
    }}
    cd.textContent = fmt(left);
    left -= 1;
    setTimeout(tick, 1000);
  }}
  tick();
}})();
</script>
</body>
</html>"""
    return HTMLResponse(valid_html)
