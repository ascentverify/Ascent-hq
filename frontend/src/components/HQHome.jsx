import { useStore } from '../lib/store.jsx';

const glyph = (s) => <span aria-hidden="true" className="hq-glyph">{s}</span>;

export default function HQHome() {
  const { apps } = useStore();
  const featured = apps.filter((a) => ['ascent-music', 'ascent-drop', 'movie-box'].includes(a.id));
  return (
    <div className="hq-home" id="hqHome">
      <div className="hq-shell">
        <header className="hq-nav">
          <a className="hq-brand" href="/home" aria-label="Ascent HQ home"><span className="hq-brand-mark">A</span><span>ASCENT<span className="hq-brand-light"> HQ</span></span></a>
          <nav className="hq-nav-links" aria-label="Main navigation">
            <a href="#hq-about">About</a><a href="#hq-ecosystem">Ecosystem</a><a href="#hq-principles">Principles</a>
          </nav>
          <div className="hq-nav-actions"><a className="hq-icon-link" href="https://github.com/ascentverify" target="_blank" rel="noreferrer" aria-label="GitHub">↗</a><a className="hq-nav-cta" href="#hq-ecosystem">Explore Ascent <span>↗</span></a></div>
        </header>

        <main>
          <section className="hq-hero" aria-labelledby="hq-title">
            <div className="hq-hero-topline"><span><i className="hq-live-dot"/> INDEPENDENT DIGITAL ECOSYSTEM</span><span>EST. 2025&nbsp; · &nbsp;BUILT TO ASCEND</span></div>
            <div className="hq-hero-copy">
              <div className="hq-kicker">A WORLD OF ITS OWN <span>— 01 / 04</span></div>
              <h1 id="hq-title">Ideas become<br/><em>elevation.</em></h1>
              <p>We build thoughtful digital experiences, useful tools and products that make technology feel a little more human.</p>
              <div className="hq-hero-actions"><a className="hq-button hq-button-dark" href="#hq-ecosystem">Explore the ecosystem <span>↗</span></a><a className="hq-button hq-button-quiet" href="#hq-about">Discover Ascent <span>↓</span></a></div>
            </div>
            <div className="hq-world-wrap">
              <div className="hq-world-frame">
                <img className="hq-world-image" src="/assets/ascent-hq-world.png" alt="A floating miniature landscape with ivory architecture, evergreen trees and translucent mint glass ribbons" />
                <div className="hq-world-label hq-world-label-left"><span className="hq-label-index">A / 01</span><b>Built with intention</b><small>Digital, considered.</small></div>
                <div className="hq-world-label hq-world-label-right"><span className="hq-label-orbit">✳</span><b>Explore the world</b><small>One ecosystem. Many ideas.</small></div>
                <div className="hq-world-caption"><span>THE ASCENT LANDSCAPE</span><span>FIG. 001 — A LIVING ECOSYSTEM</span></div>
              </div>
              <div className="hq-world-shadow" aria-hidden="true"/>
            </div>
            <div className="hq-hero-foot"><span>DESIGNED FOR WHAT'S NEXT</span><span>SCROLL TO EXPLORE&nbsp; ↓</span></div>
          </section>

          <section className="hq-intro" id="hq-about">
            <div className="hq-section-index">01 <span>— THE IDEA</span></div>
            <div className="hq-intro-main"><h2>Not just apps.<br/><em>A connected vision.</em></h2><p>Ascent is an independent digital ecosystem bringing together products, experiments and experiences under one thoughtful identity. Each project has its own purpose, while sharing the same belief: technology should be useful, clear and beautifully made.</p><a className="hq-text-link" href="#hq-ecosystem">Meet the ecosystem <span>↗</span></a></div>
            <div className="hq-intro-aside"><span className="hq-aside-symbol">A<span>↗</span></span><p>MAKE ROOM<br/>FOR BETTER<br/>POSSIBILITIES.</p></div>
          </section>

          <section className="hq-ecosystem" id="hq-ecosystem">
            <div className="hq-section-heading"><div><div className="hq-section-index">02 <span>— THE ECOSYSTEM</span></div><h2>Different paths.<br/><em>One ascent.</em></h2></div><p>Purpose-built products, connected by a shared standard of craft.</p></div>
            <div className="hq-product-grid">
              {featured.map((a, i) => <a className={`hq-product-card hq-product-${i}`} href={a.id === 'ascent-music' ? '/ascent-music' : `/${a.id}`} key={a.id}>
                <div className="hq-product-top"><span>0{i + 1} / PRODUCT</span><span className="hq-product-arrow">↗</span></div>
                <div className="hq-product-art"><div className="hq-product-orb"/><div className="hq-product-ring"/><img src={a.icon} alt=""/></div>
                <div className="hq-product-info"><div><h3>{a.name}</h3><p>{a.tagline || a.developer}</p></div><span className="hq-product-open">Explore {glyph('↗')}</span></div>
              </a>)}
            </div>
          </section>

          <section className="hq-principles" id="hq-principles">
            <div className="hq-section-index">03 <span>— OUR PRINCIPLES</span></div>
            <div className="hq-principles-head"><h2>Quietly ambitious.<br/><em>Intentionally different.</em></h2><p>Good experiences are never accidental. These principles shape every detail we put into the world.</p></div>
            <div className="hq-principle-grid">
              <article><span>01</span><h3>Clarity first</h3><p>Less friction, fewer distractions and interfaces that make sense from the first interaction.</p></article>
              <article><span>02</span><h3>Craft matters</h3><p>Thoughtful details, cohesive systems and a visual language with a reason behind it.</p></article>
              <article><span>03</span><h3>Built to be useful</h3><p>Products should solve real problems and earn their place in your everyday life.</p></article>
              <article><span>04</span><h3>Always evolving</h3><p>We keep learning, refining and making each release more considered than the last.</p></article>
            </div>
          </section>
          <section className="hq-end-card"><div className="hq-end-orb"/><span>THE NEXT CHAPTER STARTS HERE</span><h2>Find your next<br/><em>possibility.</em></h2><a className="hq-button hq-button-dark" href="#hq-ecosystem">Explore Ascent <span>↗</span></a></section>
        </main>
        <footer className="hq-footer"><a className="hq-brand" href="/home"><span className="hq-brand-mark">A</span><span>ASCENT<span className="hq-brand-light"> HQ</span></span></a><span>INDEPENDENTLY BUILT. ALWAYS ASCENDING.</span><a href="/ascent-music">Visit Ascent Music ↗</a><small>© 2026 ASCENT HQ</small></footer>
      </div>
    </div>
  );
}
