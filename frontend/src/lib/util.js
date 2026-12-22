import { BASE } from './data.js';

export function parseLog(t) {
  return String(t == null ? '' : t)
    .split('\n')
    .map((l) => l.replace(/^[\s•\-*]+/, '').trim())
    .filter(Boolean);
}

export function pagePath() {
  const p = (location.pathname || '/').replace(/\/+$/, '');
  return p === '' ? '/' : p;
}
export const pathId = () => pagePath().replace(/^\//, '');

export function getApp(apps, id) {
  for (let i = 0; i < apps.length; i++) if (apps[i].id === id) return apps[i];
  return apps[0];
}

export function dlLabel(app, fmt) {
  const ver = 'v' + (app.versionName || '1.0');
  if (app.apkAvailable === false) return app.name + ' Coming Soon (' + ver + ')';
  if (fmt === 'nav') return 'Download';
  if (fmt === 'short') return 'Download ' + ver;
  return 'Download ' + app.name + ' (' + ver + ')';
}

export function setSeo(path, title, desc) {
  try {
    const url = BASE + path;
    document.title = title;
    const q = (sel) => document.querySelector(sel);
    const set = (sel, attr, val) => { const el = q(sel); if (el) el.setAttribute(attr, val); };
    set('meta[name="description"]', 'content', desc);
    set('link[rel="canonical"]', 'href', url);
    set('meta[property="og:url"]', 'content', url);
    set('meta[property="og:title"]', 'content', title);
    set('meta[property="og:description"]', 'content', desc);
    set('meta[name="twitter:title"]', 'content', title);
    set('meta[name="twitter:description"]', 'content', desc);
  } catch (e) { /* never break the page for SEO */ }
}

// The site intentionally keeps the 980px desktop layout on phones (viewport width=980).
// These two CSS variables keep toasts and the download bar readable at that zoom.
export function fitUi() {
  const iw = window.innerWidth || 980;
  const sw = (window.screen && window.screen.width) || iw;
  const z = Math.max(1, Math.min(3, iw / Math.min(sw, iw)));
  const s = document.documentElement.style;
  s.setProperty('--z', z.toFixed(3));
  s.setProperty('--uw', (iw * 0.92 / z).toFixed(0) + 'px');
}

export function jumpTop() {
  try { window.scrollTo({ top: 0, left: 0, behavior: 'instant' }); } catch (e) { window.scrollTo(0, 0); }
}

export function appHref(id) {
  return id === 'ascent-music' ? '/ascent-music' : id === 'ascent-drop' ? '/ascent-drop' : '/' + id;
}
