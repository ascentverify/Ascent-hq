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
    const fname = app.apkFilename || app.id + '.apk';
    /* Always the same-origin route: the server streams the file (Drive, MEGA, share links) as an attachment. */
    const url = '/download/' + encodeURIComponent(fname);
    downloading.current = true;
    clearTimeout(hideT.current);

    /* Hand the file straight to the browser's download manager, inside the tap itself. Buffering the APK in
       page memory first is unreliable on Android Chrome and leaves nothing in the download history. */
    const a = document.createElement('a');
    a.href = url; a.download = fname; a.style.display = 'none';
    document.body.appendChild(a); a.click(); document.body.removeChild(a);

    setDl({ on: true, status: 'Download started. Check your Chrome notifications.', pct: '', fill: 100 });
    toast(fname + ' is downloading');
    endDownload();
  }, [toast, endDownload]);

  const value = useMemo(
    () => ({ apps, getApp: (id) => pick(apps, id), toast, toastState, dl, startDownload, frameRef }),
    [apps, toast, toastState, dl, startDownload]
  );
  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}
