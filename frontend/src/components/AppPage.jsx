import { Fragment } from 'react';
import { useStore } from '../lib/store.jsx';
import { BlurFade, DlButton, Glass, Headline, LazyVideo, SectionHead, ShareButton } from './ui.jsx';
import { BrandLogo, Cta, Details, FeatureList, Hero, HeroCopy, Install, LinkRows, Nav, NowCard, OtherAppsRows, Showcase, Stat, Updates, uiFor } from './Sections.jsx';

const NAV = [
  { href: '/ascent-music', label: 'Ascent Music' }, { href: '#av-features', label: 'Features' }, { href: '#av-details', label: 'Details' },
  { href: '#av-install', label: 'Install' }, { href: '#av-others', label: 'Other Apps' }
];

const br = (arr) => arr.map((t, i) => <Fragment key={i}>{i > 0 && <br />}{t}</Fragment>);

/* Copy of the showcase blocks. Movie Box text is the original; other apps bring their own via ui.copy. */
const MB = (name) => ({
  reel: { eyebrow: name + ' For Viewers', h: ['Movie night,', 'in your pocket.'], p: 'Browse movies and TV shows, search by title and pick the video quality that suits your connection.', cap: ['Movie Night', 'Pocket-sized cinema'], alt: '3D render of a film reel with a glowing rim' },
  strip: { eyebrow: '02 — Playback', head: ['Watch', 'Your Way'], t: 'Subtitles & audio', meta: 'Subtitles · Audio languages · Video quality', p: 'Turn subtitles on, switch between the audio languages a title offers and choose the quality that fits your data plan.' },
  cinema: { eyebrow: '02 — Playback', head: ['Watch', 'Your Way'], h: ['Pick a seat.', 'Press play.'], p: 'A built-in hardware video player keeps playback smooth, and titles you download stay on your phone for offline viewing.', alt: 'Empty cinema seats facing a glowing screen' },
  phone: { eyebrow: 'The App', h: ['Built for', 'your screen.'], p: null, alt: name + ' home screen on a phone' }
});

export default function AppPage({ id }) {
  const { getApp } = useStore();
  const a = getApp(id);
  const ui = uiFor(a);
  const ver = 'v' + (a.versionName || '1.0');
  const name = a.name;
  const android = ((String(a.worksOn || '').match(/\(([^)]+)\)/) || [])[1]) || 'Android';
  const T = { ...MB(name) };
  Object.keys(ui.copy || {}).forEach((k) => { T[k] = { ...T[k], ...ui.copy[k] }; });
  const phoneP = T.phone.p || (name + ' works on ' + (a.worksOn || 'Android phones') + '. Browse by category, search for a title and start watching.');
  const faq = [
    ['Will updating delete my saved data?', 'No. Your settings, downloads and saved items stay on your phone when you install a new update.'],
    ['Why does my phone ask for permission before installing?', 'Because you are downloading directly from the Ascent Store hub instead of the Play Store. Simply tap "Allow" or "Install anyway" once.'],
    ['Which devices are supported?', name + ' works on ' + (a.worksOn || 'Android phones') + '.'],
    ['Where do I get help?', 'Message Ascent Support on WhatsApp using the link below and we will help you install.']
  ];

  return (
    <div id="appView-inner">
      <Hero id={'hero-' + a.id} poster={ui.poster} video={ui.video} vpos={ui.vpos}>
        <Nav appId={a.id} links={NAV} brand={<BrandLogo href="/" />} />
        <HeroCopy
          lines={<Headline lines={ui.h1 || [a.name]} />}
          sub={ui.sub}
          actions={<><DlButton app={a.id} fmt="short" /><a className="btn btn-glass" href="#av-details">App details</a><ShareButton app={a.id} /></>}
          card={<NowCard icon={a.icon} name={name} line={ver + ' · ' + (a.updatedOn || '')} />}
        />
      </Hero>

      <main>
        <section id="av-about" className="section wrap">
          <SectionHead eyebrow="01 — About">By the<br />numbers</SectionHead>
          <div className="stats">
            <Stat value={ver} label="Latest version" accent />
            <Stat value={a.size || 'Original APK'} label="File size" />
            <Stat value={a.rating || '4.9 ★'} label="Rating" />
            <Stat value={android} label="Android required" />
          </div>
        </section>

        {ui.reel && (
          <Showcase image={ui.reel} ratio="4/5" alt={T.reel.alt} cap={T.reel.cap}>
            <div className="eyebrow">{T.reel.eyebrow}</div>
            <h2 className="h3">{br(T.reel.h)}</h2>
            <p className="lead">{T.reel.p}</p>
            <div className="acts"><DlButton app={a.id} fmt="short" /></div>
          </Showcase>
        )}

        {(ui.strip || ui.cinema) && (
          <section className="section wrap">
            {ui.strip && (
              <>
                <SectionHead eyebrow={T.strip.eyebrow}>{br(T.strip.head)}</SectionHead>
                <div className="split">
                  <BlurFade className="vid-wrap"><Glass className="media" spotlight={false}><LazyVideo className="vid" src={ui.strip} /></Glass></BlurFade>
                  <BlurFade delay={0.1} className="copy">
                    <div className="copy-t">{T.strip.t}</div>
                    <div className="muted">{T.strip.meta}</div>
                    <p className="lead">{T.strip.p}</p>
                    <div className="acts"><a className="btn btn-glass" href="#av-features">Explore features</a></div>
                  </BlurFade>
                </div>
              </>
            )}
            {ui.cinema && (
              <>
                {!ui.strip && <SectionHead eyebrow={T.cinema.eyebrow}>{br(T.cinema.head)}</SectionHead>}
                <BlurFade><Glass className="media wide" spotlight={false}><img src={ui.cinema} alt={T.cinema.alt} loading="lazy" /></Glass></BlurFade>
                <div className="split tail">
                  <BlurFade><div className="h3">{br(T.cinema.h)}</div></BlurFade>
                  <BlurFade delay={0.1} className="copy"><p className="lead">{T.cinema.p}</p></BlurFade>
                </div>
              </>
            )}
          </section>
        )}

        {ui.phone && (
          <Showcase image={ui.phone} alt={T.phone.alt} flip>
            <div className="eyebrow">{T.phone.eyebrow}</div>
            <h2 className="h3">{br(T.phone.h)}</h2>
            <p className="lead">{phoneP}</p>
            <div className="acts"><DlButton app={a.id} fmt="short" /><a className="btn btn-glass" href="#av-install">How to install</a></div>
          </Showcase>
        )}

        <section id="av-features" className="section wrap">
          <SectionHead eyebrow="03 — Features">Everything<br />inside {name}</SectionHead>
          <FeatureList items={a.features || []} />
        </section>

        <Updates id="av-updates" a={a} covers={ui.covers} />
        <Details id="av-details" a={a} note={ui.note} />
        <Install id="av-install" a={a} faq={faq} />
        <OtherAppsRows id="av-others" current={a.id} />
        <LinkRows />
        <Cta image={ui.cta} name={name} app={a.id} meta={(a.worksOn || 'Android') + ' · Free'} />
      </main>
    </div>
  );
}
