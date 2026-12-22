import { useEffect, useRef, useState } from 'react';
import { m, useInView, useReducedMotion, useScroll, useSpring } from 'motion/react';
import { useStore } from '../lib/store.jsx';
import { dlLabel } from '../lib/util.js';
import { iconCandidates } from '../lib/icons.js';

/* ---------- icons ---------- */
export const DlIcon = () => (
  <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d="M12 4v11M7 11l5 5 5-5M5 20h14" /></svg>
);
export const ShareIcon = () => (
  <svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true"><circle cx="18" cy="5" r="3" /><circle cx="6" cy="12" r="3" /><circle cx="18" cy="19" r="3" /><path d="m8.59 13.51 6.83 3.98M15.41 6.51l-6.82 3.98" /></svg>
);
export const Verified = () => (
  <svg className="verified" width="20" height="20" viewBox="0 0 24 24" aria-label="Verified" role="img"><path fill="currentColor" d="M12 1l2.4 2.2 3.2-.4 1.1 3 2.9 1.5-.7 3.1 1.6 2.8-2.3 2.2-.1 3.2-3.1.9-1.8 2.7L12 21.6 9.8 23.2l-1.8-2.7-3.1-.9-.1-3.2L2.5 14.2l1.6-2.8-.7-3.1 2.9-1.5 1.1-3 3.2.4z" /><path d="M8 12.3l2.7 2.7L16.2 9.5" fill="none" stroke="#000" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" /></svg>
);

/* ---------- scroll-triggered blur-fade (Magic UI pattern) ---------- */
export function BlurFade({ children, delay = 0, y = 18, className = '', as = 'div', ...rest }) {
  const reduce = useReducedMotion();
  const Tag = m[as] || m.div;
  if (reduce) return <Tag className={className} {...rest}>{children}</Tag>;
  return (
    <Tag
      className={className}
      initial={{ opacity: 0, y, filter: 'blur(8px)' }}
      whileInView={{ opacity: 1, y: 0, filter: 'blur(0px)' }}
      viewport={{ once: true, margin: '0px 0px -8% 0px' }}
      transition={{ duration: 0.7, delay, ease: [0.22, 1, 0.36, 1] }}
      {...rest}
    >
      {children}
    </Tag>
  );
}

/* ---------- headline: one line per row, staggered blur-in on mount ---------- */
export function Headline({ lines, className = '' }) {
  const reduce = useReducedMotion();
  return (
    <h1 className={'display ' + className}>
      {lines.map((l, i) => (
        <span className="line" key={i}>
          <m.span
            className={i === lines.length - 1 ? 'shine' : undefined}
            style={{ display: 'inline-block' }}
            initial={reduce ? false : { opacity: 0, y: 36, filter: 'blur(14px)' }}
            animate={{ opacity: 1, y: 0, filter: 'blur(0px)' }}
            transition={{ duration: 0.9, delay: 0.12 * i + 0.1, ease: [0.22, 1, 0.36, 1] }}
          >
            {l}
          </m.span>
        </span>
      ))}
    </h1>
  );
}

/* ---------- pointer spotlight on glass surfaces ---------- */
export function Glass({ children, className = '', beam = false, spotlight = true, as: Tag = 'div', ...rest }) {
  const onMove = (e) => {
    const r = e.currentTarget.getBoundingClientRect();
    e.currentTarget.style.setProperty('--mx', e.clientX - r.left + 'px');
    e.currentTarget.style.setProperty('--my', e.clientY - r.top + 'px');
  };
  return (
    <Tag className={'glass ' + (spotlight ? 'spot ' : '') + (beam ? 'beam ' : '') + className} onMouseMove={spotlight ? onMove : undefined} {...rest}>
      {children}
    </Tag>
  );
}

/* ---------- buttons ---------- */
export function DlButton({ app, fmt = 'full', variant = 'primary', className = '', style }) {
  const { getApp, startDownload } = useStore();
  const a = getApp(app);
  return (
    <button
      type="button"
      className={'btn btn-' + variant + ' shimmer js-dl' + (a.apkAvailable === false ? ' disabled' : '') + ' ' + className}
      data-app={app}
      data-fmt={fmt}
      style={style}
      onClick={(e) => { e.preventDefault(); startDownload(app); }}
    >
      {fmt !== 'nav' && <DlIcon />}
      <span className="dl-l">{dlLabel(a, fmt)}</span>
    </button>
  );
}

export function ShareButton({ app }) {
  const { toast } = useStore();
  return (
    <button
      type="button"
      className="btn btn-glass btn-icon js-share"
      aria-label="Copy app link"
      title="Copy app link"
      onClick={() => {
        const u = location.origin + '/' + app;
        if (navigator.clipboard) navigator.clipboard.writeText(u).catch(() => {});
        toast('App link copied: ' + u);
      }}
    >
      <ShareIcon />
    </button>
  );
}

/* ---------- marquee (CSS only, pauses on hover) ---------- */
export function Marquee({ items }) {
  const row = items.concat(items);
  return (
    <div className="marquee" aria-hidden="true">
      <div className="marquee-track">
        {row.map((t, i) => (<span className="marquee-item" key={i}><i />{t}</span>))}
      </div>
    </div>
  );
}

/* ---------- thin scroll progress bar ---------- */
export function ScrollProgress() {
  const { scrollYProgress } = useScroll();
  const x = useSpring(scrollYProgress, { stiffness: 120, damping: 28, restDelta: 0.001 });
  return <m.div className="scroll-progress" style={{ scaleX: x }} />;
}

/* ---------- global toast + download bar ---------- */
export function Toast() {
  const { toastState } = useStore();
  return <div className={'toast' + (toastState.on ? ' on' : '')} role="status" aria-live="polite">{toastState.msg}</div>;
}
export function DownloadBar() {
  const { dl } = useStore();
  return (
    <div className={'dlp' + (dl.on ? ' on' : '')} role="status" aria-live="polite">
      <div className="dlp-top"><span>{dl.status}</span><span>{dl.pct}</span></div>
      <div className="dlp-track"><div className="dlp-fill" style={{ width: dl.fill + '%' }} /></div>
    </div>
  );
}

/* ---------- small helpers ---------- */
export function SectionHead({ eyebrow, children, aside }) {
  return (
    <BlurFade className="sec-head">
      <div>
        {eyebrow && <div className="eyebrow">{eyebrow}</div>}
        <h2 className="h2">{children}</h2>
      </div>
      {aside}
    </BlurFade>
  );
}

export function useOnceInView() {
  const ref = useRef(null);
  const seen = useInView(ref, { once: true, margin: '0px 0px -10% 0px' });
  return [ref, seen];
}

/* App icon: light copy first, then the original, then a letter badge - never a broken-image box. */
export function AppIcon({ src, name, size = 56, className = '', alt = '' }) {
  const [stage, setStage] = useState(0);
  const list = src ? iconCandidates(src) : [];
  if (!src || stage >= list.length) {
    return <div className={className + ' ph'} aria-hidden="true">{(name || '?').charAt(0).toUpperCase()}</div>;
  }
  return <img className={className} src={list[stage]} alt={alt} width={size} height={size} decoding="async" onError={() => setStage((n) => n + 1)} />;
}

/* Background video that only plays while it is on screen (saves data, memory and battery on phones). */
export function LazyVideo({ src, poster, className, style }) {
  const ref = useRef(null);
  useEffect(() => {
    const v = ref.current;
    if (!v) return undefined;
    const still = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    const play = () => { if (!still && v.play) { const r = v.play(); if (r && r.catch) r.catch(() => {}); } };
    if (typeof IntersectionObserver === 'undefined') { play(); return undefined; }
    const io = new IntersectionObserver(([e]) => { if (e.isIntersecting) play(); else if (v.pause) v.pause(); }, { threshold: 0.05 });
    io.observe(v);
    return () => io.disconnect();
  }, [src]);
  return <video ref={ref} className={className} style={style} poster={poster} src={src} muted loop playsInline preload="metadata" aria-hidden="true" />;
}
