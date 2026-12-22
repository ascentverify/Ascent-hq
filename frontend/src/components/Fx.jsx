import { useEffect } from 'react';

/* Presentation-only effects: 3D card tilt and scroll-driven depth. No data or logic here. */
const TILT = '.glass.feat,.glass.stat,.glass.upd,.glass.step,.glass.link-row';

export default function Fx({ page }) {
  useEffect(() => {
    if (!window.matchMedia || window.matchMedia('(prefers-reduced-motion: reduce)').matches) return undefined;
    let last = null;
    const reset = () => { if (last) { last.style.transform = ''; last = null; } };
    const onMove = (e) => {
      if (e.pointerType !== 'mouse') return;
      const c = e.target.closest ? e.target.closest(TILT) : null;
      if (c !== last) reset();
      if (!c) return;
      const r = c.getBoundingClientRect();
      const x = (e.clientX - r.left) / r.width - 0.5, y = (e.clientY - r.top) / r.height - 0.5;
      c.style.transform = 'perspective(900px) rotateX(' + (-y * 9).toFixed(2) + 'deg) rotateY(' + (x * 11).toFixed(2) + 'deg) translateY(-4px)';
      last = c;
    };
    document.addEventListener('pointermove', onMove, { passive: true });
    let dead = false, ctx = null;
    Promise.all([import('gsap'), import('gsap/ScrollTrigger')]).then(([{ gsap }, { ScrollTrigger }]) => {
      if (dead) return;
      gsap.registerPlugin(ScrollTrigger);
      ctx = gsap.context(() => {
        gsap.utils.toArray('.media').forEach((el) => {
          gsap.fromTo(el, { rotateX: 22, scale: 0.9, transformPerspective: 1100 }, { rotateX: 0, scale: 1, ease: 'none', scrollTrigger: { trigger: el, start: 'top 95%', end: 'top 35%', scrub: 0.6 } });
        });
        gsap.utils.toArray('.hero-body').forEach((el) => {
          gsap.to(el, { y: -130, opacity: 0.15, ease: 'none', scrollTrigger: { trigger: el.parentElement, start: 'top top', end: 'bottom top', scrub: true } });
        });
        gsap.utils.toArray('.giant span').forEach((el) => {
          gsap.fromTo(el, { xPercent: 4 }, { xPercent: -28, ease: 'none', scrollTrigger: { trigger: el.parentElement, start: 'top bottom', end: 'bottom top', scrub: 0.5 } });
        });
      });
    }).catch(() => {});
    return () => { dead = true; reset(); document.removeEventListener('pointermove', onMove); if (ctx) ctx.revert(); };
  }, [page]);
  return null;
}
