import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from 'react';
import { STORE_APPS } from './data.js';
import { getApp as pick } from './util.js';

const Ctx = createContext(null);
export const useStore = () => useContext(Ctx);

const clone = (x) => JSON.parse(JSON.stringify(x));

/** Same merge rules as the original store.html: live /version.json overrides the built-in defaults. */
export function mergeVersion(current, d) {
  const apps = clone(current);
  const asc = pick(apps, 'ascent-music');
  ['versionName', 'size', 'sha256Short', 'updatedOn', 'changelog', 'apkUrl', 'apkFilename'].forEach((k) => {
    if (d[k]) asc[k] = d[k];
  });
  if (typeof d.apkAvailable === 'boolean') asc.apkAvailable = d.apkAvailable;
  if (Array.isArray(d.apps)) {
    d.apps.forEach((s) => {
      if (!s || !s.id) return;
      const local = apps.find((x) => x.id === s.id);
      if (local) {
        Object.keys(s).forEach((k) => {
          if (s[k] !== undefined && s[k] !== null && s[k] !== '') local[k] = s[k];
        });
      } else {
        apps.push(s);
      }
    });
  }
  return apps;
}

export function StoreProvider({ children }) {
  const [apps, setApps] = useState(() => clone(STORE_APPS));
  const appsRef = useRef(apps);
  appsRef.current = apps;

  /* ---------- toast ---------- */
  const [toastState, setToast] = useState({ msg: '', on: false });
  const toastT = useRef();
  const toast = useCallback((msg) => {
    setToast({ msg, on: true });
    clearTimeout(toastT.current);
    toastT.current = setTimeout(() => setToast((t) => ({ ...t, on: false })), 2600);
  }, []);

  /* ---------- live data from /version.json ---------- */
  useEffect(() => {
    let dead = false;
    fetch('/version.json?t=' + Date.now())
      .then((r) => r.json())
      .then((d) => { if (!dead) setApps((cur) => mergeVersion(cur, d)); })
      .catch(() => {});
    return () => { dead = true; };
  }, []);

  /* ---------- direct download with progress (same flow as the original) ---------- */
  const [dl, setDl] = useState({ on: false, status: 'Starting download…', pct: '0%', fill: 0 });
  const downloading = useRef(false);
  const hideT = useRef();
  const frameRef = useRef(null);

  const endDownload = useCallback(() => {
    downloading.current = false;
    clearTimeout(hideT.current);
    hideT.current = setTimeout(() => setDl((s) => ({ ...s, on: false })), 6000);
  }, []);

  const startDownload = useCallback((appId) => {
    const app = pick(appsRef.current, appId);
    if (downloading.current) return;
    if (app.apkAvailable === false) { toast('App file is being uploaded, please try again shortly'); return; }
    const url = app.apkUrl || '/download/' + app.apkFilename;
    const fname = app.apkFilename || app.id + '.apk';
    if (app.id.indexOf('ascent-') === 0) {
      const a = document.createElement('a');
      a.href = '/download/' + encodeURIComponent(fname); a.download = fname;
      document.body.appendChild(a); a.click(); a.remove();
      toast('Download started: ' + fname);
      return;
    }
    downloading.current = true;
    clearTimeout(hideT.current);
    setDl({ on: true, status: 'Downloading ' + fname + '…', pct: '0%', fill: 0 });

    fetch(url).then((resp) => {
      if (!resp.ok) {
        return resp.text().then((body) => {
          let msg = 'Download failed (HTTP ' + resp.status + ')';
          try { const data = JSON.parse(body); if (data && data.error) msg = data.error; } catch (_) { /* not json */ }
          const err = new Error(msg); err.serverResponse = true; throw err;
        });
      }
      const total = parseInt(resp.headers.get('Content-Length') || '0', 10);
      if (!resp.body || !resp.body.getReader) return resp.blob();
      const reader = resp.body.getReader();
      let received = 0;
      const chunks = [];
      const pump = () => reader.read().then((r) => {
        if (r.done) return new Blob(chunks, { type: 'application/vnd.android.package-archive' });
        chunks.push(r.value);
        received += r.value.byteLength;
        if (total > 0) {
          const p = Math.min(100, Math.round((received / total) * 100));
          setDl((s) => ({ ...s, pct: p + '%', fill: p, status: 'Downloading (' + (received / 1048576).toFixed(1) + ' / ' + (total / 1048576).toFixed(1) + ' MB)' }));
        } else {
          setDl((s) => ({ ...s, status: 'Downloading (' + (received / 1048576).toFixed(1) + ' MB)…' }));
        }
        return pump();
      });
      return pump();
    }).then((blob) => {
      const u = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = u; a.download = fname; a.style.display = 'none';
      document.body.appendChild(a); a.click(); document.body.removeChild(a);
      setTimeout(() => URL.revokeObjectURL(u), 15000);
      setDl((s) => ({ ...s, pct: '100%', fill: 100, status: 'Saved ' + fname + ' to Downloads!' }));
      toast('Download complete: ' + fname);
      endDownload();
    }).catch((err) => {
      if (err && err.serverResponse) {
        setDl((s) => ({ ...s, status: 'Download failed: ' + (err.message || 'The server could not retrieve this file.'), pct: '!', fill: 0 }));
        toast('Download failed. Check the link and file-sharing access.');
        endDownload();
        return;
      }
      if (app.remoteSourceUrl && app.remoteSourceUrl.indexOf('mega.nz') !== -1) window.open(app.remoteSourceUrl, '_blank');
      else if (frameRef.current) frameRef.current.src = url;
      setDl((s) => ({ ...s, status: 'Trying browser download…', pct: '…', fill: 0 }));
      endDownload();
    });
  }, [toast, endDownload]);

  const value = useMemo(
    () => ({ apps, getApp: (id) => pick(apps, id), toast, toastState, dl, startDownload, frameRef }),
    [apps, toast, toastState, dl, startDownload]
  );
  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}
