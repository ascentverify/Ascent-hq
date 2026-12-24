import { useCallback, useEffect, useRef, useState } from 'react';
import { m, useReducedMotion } from 'motion/react';
import { BASE_TITLE, PAGE_SEO } from './lib/data.js';
import { useStore } from './lib/store.jsx';
import { fitUi, jumpTop, pagePath, pathId, setSeo } from './lib/util.js';
import Fx from './components/Fx.jsx';
import Home from './components/Home.jsx';
import HQHome from './components/HQHome.jsx';
import AppPage from './components/AppPage.jsx';
import { DownloadBar, ScrollProgress, Toast } from './components/ui.jsx';
import { Footer } from './components/Sections.jsx';

// Captured once at load: the server may already have injected a page-specific description.
const BASE_DESC = (document.querySelector('meta[name="description"]') || {}).content || '';

export default function App() {
  const { apps, toast, frameRef } = useStore();
  const reduce = useReducedMotion();
  const [cur, setCur] = useState(null);
  const curRef = useRef(null);
  const appsRef = useRef(apps);
  appsRef.current = apps;

  const showHome = useCallback(() => {
    curRef.current = null; setCur(null);
    const hp = PAGE_SEO[pathId()];
    if (hp) setSeo('/' + pathId(), hp.t, hp.d); else setSeo('/', BASE_TITLE, BASE_DESC);
    jumpTop();
  }, []);

  const showHQ = useCallback(() => {
    curRef.current = '__hq-home'; setCur('__hq-home');
    setSeo('/home', 'Ascent HQ — A Connected Digital Ecosystem', 'Discover Ascent HQ: an independent digital ecosystem of thoughtful products, useful tools and carefully crafted experiences.');
    jumpTop();
  }, []);

  const showApp = useCallback((a) => {
    curRef.current = a.id; setCur(a.id);
    const ps = PAGE_SEO[a.id];
    setSeo('/' + a.id,
      ps ? ps.t : a.name + ' APK Download \u2014 Official App | Ascent HQ',
      ps ? ps.d : 'Download ' + a.name + ' (v' + (a.versionName || '1.0') + ') for Android from Ascent HQ (Ascent Headquarter). Free, safe and verified APK.');
    jumpTop();
  }, []);

  /* same routing rules as the original: /<app-id>, legacy #<app-id>, / and /ascent-music = home */
  const route = useCallback((initial) => {
    let id = pathId(), legacy = false;
    if (!id) { id = (location.hash || '').replace('#', ''); legacy = true; }
    const a = appsRef.current.find((x) => x.id === id && x.id !== 'ascent-music');
    if (id === 'home') { if (curRef.current !== '__hq-home') showHQ(); }
    else if (a) {
      if (legacy) { try { history.replaceState(null, '', '/' + a.id); } catch (e) { /* ignore */ } }
      if (curRef.current !== a.id) { showApp(a); if (!initial) toast('Viewing ' + a.name + ' (v' + (a.versionName || '1.0') + ')'); }
    } else if (id === '' || id === 'ascent-music' || id === 'top') {
      if (curRef.current) showHome(); else if (!initial && id !== 'top') jumpTop();
    } else if ((pathId() === '' || pathId() === 'ascent-music') && curRef.current) {
      showHome(); // e.g. Back from /movie-box to /#install: the home view must come back
    }
  }, [showApp, showHome, showHQ, toast]);

  // initial route, and again whenever live /version.json adds an app
  useEffect(() => { route(true); }, [apps, route]);

  useEffect(() => {
    const goPath = (p) => {
      if (p === '/' || p === '/home') { location.href = '/'; return; }
      if (pagePath() === p && !location.hash) { jumpTop(); return; }
      try { history.pushState(null, '', p); } catch (e) { location.href = p; return; }
      route(false);
    };
    const onClick = (e) => {
      if (e.defaultPrevented || e.button || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
      const t = e.target;
      const l = t.closest ? t.closest('a[href]') : null;
      if (!l || l.target === '_blank' || l.hasAttribute('download')) return;
      const h = l.getAttribute('href') || '';
      if (h === '/home') { e.preventDefault(); goPath(h); }
      else if (h === '/' || h === '/ascent-music' || h === '/movie-box') { e.preventDefault(); goPath(h); }
      else if (h.charAt(0) === '/' && h.indexOf('/', 1) < 0 && h.indexOf('?') < 0 && h.indexOf('#') < 0) {
        const id = h.slice(1);
        const ok = appsRef.current.some((x) => x.id === id);
        if (ok) { e.preventDefault(); goPath(h); }
      }
    };
    const onNav = () => route(false);
    document.addEventListener('click', onClick);
    window.addEventListener('hashchange', onNav);
    window.addEventListener('popstate', onNav);
    fitUi();
    window.addEventListener('resize', fitUi);
    window.addEventListener('orientationchange', fitUi);
    return () => {
      document.removeEventListener('click', onClick);
      window.removeEventListener('hashchange', onNav);
      window.removeEventListener('popstate', onNav);
      window.removeEventListener('resize', fitUi);
      window.removeEventListener('orientationchange', fitUi);
    };
  }, [route]);

  const view = cur === '__hq-home' ? <HQHome /> : cur ? <AppPage id={cur} /> : <Home />;
  return (
    <>
      <ScrollProgress />
      <Fx page={cur || 'music-home'} />
      <div id="top" />
      <m.div key={cur || 'home'} initial={reduce ? false : { opacity: 0 }} animate={{ opacity: 1 }} transition={{ duration: 0.4 }}>
        {view}
      </m.div>
      {cur !== '__hq-home' && <Footer />}
      {cur !== '__hq-home' && <DownloadBar />}
      <iframe id="dlFrame" ref={frameRef} title="Direct App Downloader" />
      <Toast />
    </>
  );
}
