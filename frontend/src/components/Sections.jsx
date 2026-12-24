import { useEffect, useState } from 'react';
import { m } from 'motion/react';
import { APP_UI, DEFAULT_UI } from '../lib/data.js';
import { useStore } from '../lib/store.jsx';
import { appHref, parseLog } from '../lib/util.js';
import Scene3D from './Scene3D.jsx';
import { AppIcon, BlurFade, DlButton, DlIcon, Glass, LazyVideo, Marquee, SectionHead, ShareButton, Verified } from './ui.jsx';

export function uiFor(a) {
  return { ...DEFAULT_UI, ...(APP_UI[a.id] || {}) };
}

/* ---------- active-section tracking for the nav ---------- */
function useActive(ids) {
  const [active, setActive] = useState('');
  useEffect(() => {
    if (typeof IntersectionObserver === 'undefined') return undefined;
    const els = ids.map((i) => document.getElementById(i)).filter(Boolean);
    const io = new IntersectionObserver(
      (entries) => entries.forEach((e) => { if (e.isIntersecting) setActive(e.target.id); }),
      { rootMargin: '-35% 0px -55% 0px' }
    );
    els.forEach((el) => io.observe(el));
    return () => io.disconnect();
  }, [ids.join('|')]);
  return active;
}

/* ---------- floating glass navigation ---------- */
export function Nav({ appId, brand, links }) {
  const active = useActive(links.map((l) => l.href.replace('#', '')).filter((h) => h && !h.startsWith('/')));
  return (
    <m.header className="nav-wrap" initial={{ opacity: 0, y: -16 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.6, ease: [0.22, 1, 0.36, 1] }}>
      <div className="nav glass">
        {brand}
        <nav aria-label="Main" className="nav-links">
          {links.map((l) => (
            <a key={l.href} href={l.href} className={active && l.href === '#' + active ? 'on' : ''}>{l.label}</a>
          ))}
        </nav>
        <DlButton app={appId} fmt="nav" className="btn-sm" />
      </div>
    </m.header>
  );
}

export const BrandLogo = ({ id, onClick, href }) => (
  <a href={href} id={id} className="brand" onClick={onClick}>
    <img src={location.pathname.startsWith('/ascent-music') ? '/assets/ascent-music-icon-160.png' : location.pathname.startsWith('/ascent-drop') ? '/assets/ascent-drop-icon-160.png' : '/favicon.png'} alt="" width="36" height="36" decoding="async" onError={(e) => { e.currentTarget.style.visibility = 'hidden'; }} />
    <span>ASCENT</span>
  </a>
);

/* ---------- hero shell ---------- */
export function Hero({ id, poster, video, vpos, children, dock }) {
  return (
    <section className="hero" id={id} style={{ backgroundImage: 'url(' + poster + ')' }}>
      <LazyVideo src={video} poster={poster} style={vpos ? { objectPosition: vpos } : undefined} />
      <div className="hero-veil" />
      <Scene3D />
      <div className="hero-light" aria-hidden="true" />
      <div className="hero-grid" aria-hidden="true" />
      {children}
      {dock}
    </section>
  );
}

export function HeroCopy({ lines, sub, actions, card }) {
  return (
    <div className="wrap hero-body">
      <div className="hero-left">
        <BlurFade className="pill"><span className="dot" />OFFICIAL HUB</BlurFade>
        {lines}
        <BlurFade delay={0.45}><p className="lead hero-sub">{sub}</p></BlurFade>
        <BlurFade delay={0.55} className="acts hero-acts">{actions}</BlurFade>
      </div>
      <BlurFade delay={0.65} className="hero-right">{card}</BlurFade>
    </div>
  );
}

export function NowCard({ icon, name, line, lineId }) {
  return (
    <Glass className="now" beam>
      {icon && <AppIcon className="now-ic" src={icon} name={name} size={56} />}
      <div>
        <div className="now-name">{name}<Verified /></div>
        <div className="now-line" id={lineId}>{line}</div>
      </div>
    </Glass>
  );
}

export const FEATURE_STRIP = ['Ad-free listening', 'Official video in one tap', 'Live synced lyrics', '4K / 2K playback', 'Picture-in-picture', 'Offline downloads', 'Global cloud song cache'];

/* ---------- stats ---------- */
export function Stat({ value, label, id, accent }) {
  const n = String(value).length;
  const size = n > 9 ? 'clamp(28px,3.2vw,46px)' : n > 6 ? 'clamp(34px,4vw,58px)' : undefined;
  return (
    <BlurFade>
      <Glass className="stat">
        <b id={id} className={accent ? 'shine' : undefined} style={size ? { fontSize: size } : undefined}>{value}</b>
        <p>{label}</p>
      </Glass>
    </BlurFade>
  );
}

/* ---------- features ---------- */
export function FeatureList({ items, id }) {
  return (
    <div className="feat-grid" id={id}>
      {items.map((f, i) => (
        <BlurFade key={f.title + i} delay={(i % 3) * 0.06}>
          <Glass className="feat">
            <span className="feat-n">{String(i + 1).padStart(2, '0')}</span>
            <h3>{f.title}</h3>
            <p>{f.desc}</p>
          </Glass>
        </BlurFade>
      ))}
    </div>
  );
}

/* ---------- what's new ---------- */
export function Updates({ id, a, covers, stampId }) {
  return (
    <section id={id} className="section wrap">
      <SectionHead eyebrow="Changelog" aside={<span className="stamp" id={stampId}>v{a.versionName || '1.0'} · {a.updatedOn || ''}</span>}>What&rsquo;s new</SectionHead>
      <div className="updates">
        {parseLog(a.changelog).map((t, i) => {
          const c = covers[i % covers.length];
          return (
            <BlurFade key={i} delay={(i % 3) * 0.07}>
              <Glass className="upd">
                <img src={c.src} alt={c.alt} loading="lazy" />
                <div className="upd-body"><div className="muted sm">{a.updatedOn || ''}</div><div className="upd-t">{t}</div></div>
              </Glass>
            </BlurFade>
          );
        })}
      </div>
    </section>
  );
}

/* ---------- specs ---------- */
export function specRows(a) {
  return [['App Name', a.name], ['Version', 'v' + (a.versionName || '1.0') + ' (Latest)'], ['File Size', a.size || 'Original APK'], ['Works On', a.worksOn || 'All Android Phones (7.0+)'], ['Safety Check', a.sha256Short || '100% Safe & Verified'], ['Data & Privacy', a.dataPrivacy || 'Saved Safely on Phone']];
}
export function Details({ id, a, note }) {
  return (
    <section id={id} className="section wrap">
      <SectionHead eyebrow="Specifications">App<br />details</SectionHead>
      <BlurFade>
        <Glass className="speclist" spotlight={false}>
          <dl>
            {specRows(a).map((r) => (<div key={r[0]}><dt>{r[0]}</dt><dd>{r[1]}</dd></div>))}
          </dl>
        </Glass>
        {note && <p className="note">{note}</p>}
      </BlurFade>
    </section>
  );
}

/* ---------- install + faq ---------- */
export function Install({ id, a, faq }) {
  const name = a.name, ver = 'v' + (a.versionName || '1.0');
  const steps = [
    <>Tap <b id={id === 'install' ? 'stepDl' : undefined}>Download {name} ({ver})</b> above. The file saves directly to your phone.</>,
    <>Open the downloaded <b id={id === 'install' ? 'stepFile' : undefined}>{a.apkFilename || (a.id + '.apk')}</b> from your notification bar or Downloads folder.</>,
    <>If your phone asks, tap <b>Allow from this source</b>, then <b>Install</b>.</>
  ];
  return (
    <section id={id} className="section wrap">
      <SectionHead eyebrow="Setup">Install in<br />three taps</SectionHead>
      <div className="steps">
        {steps.map((s, i) => (
          <BlurFade key={i} delay={i * 0.08}><Glass className="step"><span className="step-n">0{i + 1}</span><p>{s}</p></Glass></BlurFade>
        ))}
      </div>
      <BlurFade><h3 className="h3 faq-h">Common questions</h3></BlurFade>
      <BlurFade><Glass className="faq-box" spotlight={false}>
        {faq.map((f) => (
          <details className="faq" key={f[0]}><summary><span>{f[0]}</span><i aria-hidden="true" /></summary><p className="faq-a">{f[1]}</p></details>
        ))}
      </Glass></BlurFade>
    </section>
  );
}

/* ---------- app cards ---------- */
export function AppCard({ a }) {
  const ver = 'v' + (a.versionName || '1.0');
  const feats = a.features || [];
  const logs = a.tagline || parseLog(a.changelog)[0];
  return (
    <BlurFade>
      <Glass as="article" className="appc" id={'app-' + a.id} beam>
        <div className="appc-head">
          <AppIcon className="appc-ic" src={a.icon} name={a.name} size={72} alt={a.name + ' logo'} />
          <div><div className="eyebrow sm">{a.developer || ''}</div><h3 className="appc-name">{a.name}</h3></div>
        </div>
        <div className="tags">{(a.tags || []).map((t) => <span className="tag" key={t}>{t}</span>)}</div>
        {logs && <p className="lead sm">{logs}</p>}
        <dl className="specs">
          <div><dt>Version</dt><dd>{ver}</dd></div>
          <div><dt>File size</dt><dd>{a.size || 'Original APK'}</dd></div>
          <div><dt>Rating</dt><dd>{a.rating || '4.9 ★'}</dd></div>
          <div><dt>Works on</dt><dd>{a.worksOn || 'All Android Phones (7.0+)'}</dd></div>
        </dl>
        {feats.length > 0 && <ul className="feats">{feats.map((f) => <li key={f.title}><b>{f.title}</b>{f.desc}</li>)}</ul>}
        <div className="acts appc-acts">
          <DlButton app={a.id} fmt="full" className="dl-card" />
          <a className="btn btn-glass" href={a.id === 'ascent-music' ? '#about' : appHref(a.id)}>{a.id === 'ascent-music' ? 'About the app' : 'View app'}</a>
        </div>
        <p className="muted sm">{a.dlNote || 'Downloads directly on this page · 100% Safe & Verified'}</p>
      </Glass>
    </BlurFade>
  );
}

export function OtherApps({ id }) {
  const { apps, getApp } = useStore();
  const list = apps.filter((x) => x.id !== 'ascent-music').concat(getApp('ascent-music'));
  return (
    <section id={id} className="section sec-apps">
      <div className="wrap">
        <SectionHead eyebrow="The Ascent store">Other apps<br />from Ascent</SectionHead>
        <BlurFade><p className="lead">More apps live in the same place. Every APK on the Ascent App Store installs in one tap, with no third-party redirects.</p></BlurFade>
        <div className="app-cards">{list.map((a) => <AppCard a={a} key={a.id} />)}</div>
      </div>
    </section>
  );
}

/* ---------- other apps rows (app pages) ---------- */
export function OtherAppsRows({ id, current }) {
  const { apps } = useStore();
  return (
    <section id={id} className="section wrap">
      <SectionHead eyebrow="The Ascent store">Other apps<br />from Ascent</SectionHead>
      <BlurFade>
        <Glass className="rows" spotlight={false}>
          {apps.map((x) => {
            const href = appHref(x.id);
            return (
              <div className="row" key={x.id}>
                <a href={href} className="row-app">
                  <AppIcon className="appc-ic sm" src={x.icon} name={x.name} size={56} alt={x.name + ' logo'} />
                  <span><span className="row-name">{x.name}</span><span className="muted sm">{(x.developer || '') + ' · v' + (x.versionName || '1.0') + ' · ' + (x.size || '')}</span></span>
                </a>
                <span className="acts">
                  {x.id === current ? <span className="viewing">Viewing ✓</span> : <a className="btn btn-glass" href={href}>View app</a>}
                  <DlButton app={x.id} fmt="short" />
                </span>
              </div>
            );
          })}
        </Glass>
      </BlurFade>
    </section>
  );
}

/* ---------- links, cta, footer ---------- */
export const IG = 'https://www.instagram.com/iqoo_xauusd?avpt=czJzbXdrdXBtODJ2';
export const WA = 'https://wa.me/919235574628?text=Hello%20Ascent%20Store%20Support%2C%20I%20need%20help%20with%20Ascent%20Store%3A';

export function LinkRows() {
  return (
    <section className="section wrap tight">
      <div className="link-rows">
        <BlurFade><Glass as="a" className="link-row" href={IG} target="_blank" rel="noopener"><span className="rn">Follow on Instagram</span><span className="muted">Connect with @iqoo_xauusd for updates &amp; news ↗</span></Glass></BlurFade>
        <BlurFade delay={0.08}><Glass as="a" className="link-row" href={WA} target="_blank" rel="noopener"><span className="rn">Need help installing?</span><span className="muted">Chat directly with Ascent Support on WhatsApp ↗</span></Glass></BlurFade>
      </div>
    </section>
  );
}

export function Cta({ image, name, metaId, meta, app }) {
  return (
    <section className="cta">
      <img src={image} alt="" aria-hidden="true" loading="lazy" />
      <div className="cta-veil" />
      <div className="wrap cta-body">
        <BlurFade><h2 className="h2 display-sm">Download<br /><span className="shine">{name}</span></h2></BlurFade>
        <BlurFade delay={0.1} className="acts"><DlButton app={app} fmt="short" /><span className="muted" id={metaId}>{meta}</span></BlurFade>
      </div>
    </section>
  );
}

export function Footer() {
  return (
    <footer className="footer">
      <div className="wrap foot">
        <nav aria-label="Footer"><a href={WA} target="_blank" rel="noopener">Contact</a><a href="/">Ascent HQ</a><a href={IG} target="_blank" rel="noopener">Instagram</a></nav>
        <span>© 2026 Ascent HQ (Ascent Headquarter), All Rights Reserved</span>
      </div>
    </footer>
  );
}

export function Showcase({ image, ratio = '4/5', alt, cap, children, flip }) {
  return (
    <section className="section wrap">
      <div className={'grid-2' + (flip ? ' flip' : '')}>
        <BlurFade className="media-wrap">
          <Glass className="media" spotlight={false}>
            <img src={image} alt={alt} loading="lazy" style={{ aspectRatio: ratio }} />
            {cap && <div className="cap"><b>{cap[0]}</b><span>{cap[1]}</span></div>}
          </Glass>
        </BlurFade>
        <BlurFade delay={0.1} className="copy">{children}</BlurFade>
      </div>
    </section>
  );
}

export { DlIcon, ShareButton, Marquee };
