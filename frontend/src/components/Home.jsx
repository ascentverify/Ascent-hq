import { COVERS } from '../lib/data.js';
import { useStore } from '../lib/store.jsx';
import { BlurFade, DlButton, Glass, Headline, LazyVideo, Marquee, SectionHead, ShareButton } from './ui.jsx';
import { BrandLogo, Cta, Details, FEATURE_STRIP, FeatureList, Hero, HeroCopy, Install, LinkRows, Giant, Nav, NowCard, OtherApps, Showcase, Stat, Updates } from './Sections.jsx';

const FAQ = [
  ['Will updating delete my playlists or saved data?', 'No! All your playlists, liked songs, downloads, and settings are saved safely on your phone and stay untouched when you install a new update.'],
  ['Why does my phone ask for permission before installing?', 'Because you are downloading directly from our official Ascent Store hub instead of the Play Store. Simply tap "Allow" or "Install anyway" once.'],
  ['Does music play when the screen is off?', 'Yes! Just allow Notification permission when you open the app for the first time so music continues playing in the background and on your lock screen.']
];

const NAV = [
  { href: '#about', label: 'About' }, { href: '#features', label: 'Features' }, { href: '#video', label: 'Video' },
  { href: '#apps', label: 'Other Apps' }, { href: '#updates', label: "What's New" }, { href: '#install', label: 'Install' }
];

const scrollTopSmooth = (e) => {
  e.preventDefault();
  try { history.replaceState(null, '', location.pathname); } catch (x) { /* ignore */ }
  window.scrollTo({ top: 0, behavior: 'smooth' });
};

export default function Home() {
  const { getApp } = useStore();
  const a = getApp('ascent-music');
  const ver = a.versionName || '1.1.8';
  const stamp = 'v' + ver + ' · ' + (a.updatedOn || 'Dec 2026');
  const features = (Array.isArray(a.features) ? a.features : []).concat([
    { title: 'Offline downloads', desc: 'Save MP3s and 4K / 2K videos to your phone.' },
    { title: 'Ascent Account', desc: 'Sign up and log in with a 6-digit Gmail OTP or 1-tap Google. Manage your profile, avatar and password.' },
    { title: 'Global cloud song cache', desc: 'Songs and official videos are cached in the cloud and prefetched in the background for smooth playback.' }
  ]);

  return (
    <div id="homeView">
      <Hero
        id="ascent-music" poster="/assets/hero-poster.jpg" video="/assets/hero-loop.mp4"
        dock={<Marquee items={FEATURE_STRIP} />}
      >
        <Nav appId="ascent-music" links={NAV} brand={<BrandLogo id="brand" href="#top" onClick={scrollTopSmooth} />} />
        <HeroCopy
          lines={<Headline lines={['Ad-Free', 'Music.', 'Video.', 'Lyrics.']} />}
          sub="New to Ascent or need a refresher? Keep scrolling, or jump to the install guide to get started."
          actions={<><DlButton app="ascent-music" fmt="short" /><a className="btn btn-glass" href="#about">About Ascent</a><ShareButton app="ascent-music" /></>}
          card={<NowCard icon={a.icon} name="Ascent Music" line={stamp} lineId="capVer" />}
        />
      </Hero>

      <main>
        <section id="about" className="section wrap">
          <SectionHead eyebrow="01 — About">By the<br />numbers</SectionHead>
          <BlurFade><p className="lead">Ascent Music is built for listening without interruptions: no ads in between, the official video one tap away, and lyrics that glow line by line.</p></BlurFade>
          <div className="stats">
            <Stat id="stVer" value={'v' + ver} label="Latest version" accent />
            <Stat id="stSize" value={a.size || 'Original APK'} label="App size" />
            <Stat id="stRating" value={a.rating || '4.9 ★'} label="100% safe & verified" />
            <Stat value="0 ads" label="100% ad-free" />
          </div>
        </section>

        <Showcase image="/assets/headphones.jpg" alt="3D render of glowing green headphones" cap={['Ad-Free Listening', 'Zero interruptions']}>
          <div className="eyebrow">Ascent For Listeners</div>
          <h2 className="h3">Your music,<br />your way.</h2>
          <p className="lead">Ascent Music streams ad-free, switches from audio to the official video in a single tap and keeps the lyrics glowing line by line. Your playlists and liked songs stay on your phone.</p>
          <div className="acts"><a className="btn btn-primary shimmer" href="#features">Learn More</a></div>
        </Showcase>

        <section id="video" className="section wrap">
          <SectionHead eyebrow="02 — Video">Watch<br />Official Videos</SectionHead>
          <div className="split">
            <BlurFade className="vid-wrap"><Glass className="media" spotlight={false}><LazyVideo className="vid" src="/assets/video-grid.mp4" /></Glass></BlurFade>
            <BlurFade delay={0.1} className="copy">
              <div className="copy-t">Official Video Switch</div>
              <div className="muted">NextPlayer HW+ · 4K / 2K · PiP</div>
              <p className="lead">Official videos are prefetched in the background, so switching from audio feels smooth. Pick up with picture-in-picture, gestures and a 10-second double-tap seek.</p>
              <div className="acts"><a className="btn btn-glass" href="#features">Explore</a><a className="textlink" href="#features">Playback features →</a></div>
            </BlurFade>
          </div>
          <BlurFade><Glass className="media wide" spotlight={false}><img src="/assets/lyrics-wide.jpg" alt="Karaoke-style lyric lines glowing as the song plays" loading="lazy" /></Glass></BlurFade>
          <div className="split tail">
            <BlurFade><div className="h3">Sing along,<br />line by line.</div></BlurFade>
            <BlurFade delay={0.1} className="copy">
              <p className="lead">Real-time synced lyrics in Hinglish and English glow as the song moves, backed by the cloud song cache.</p>
              <div className="acts"><DlButton app="ascent-music" fmt="short" /></div>
            </BlurFade>
          </div>
        </section>

        <Showcase image="/assets/phone.jpg" alt="Ascent Music player on a phone showing lyrics" flip>
          <div className="eyebrow">The App</div>
          <h2 className="h3">Built for<br />your phone.</h2>
          <p className="lead">Ascent Music runs on every Android phone from version 7.0 up. Sign in with a Gmail OTP or Google, and your playlists, liked songs and settings stay right on your device.</p>
          <div className="acts"><DlButton app="ascent-music" fmt="short" /><a className="btn btn-glass" href="#install">How to install</a></div>
        </Showcase>

        <Giant text="ASCENT MUSIC" />

        <section id="features" className="section wrap">
          <SectionHead eyebrow="03 — Features">Everything<br />inside Ascent</SectionHead>
          <FeatureList items={features} id="featDyn" />
        </section>

        <OtherApps id="apps" />
        <Updates id="updates" a={a} covers={COVERS} stampId="upDate" />
        <Details id="details" a={a} />
        <Install id="install" a={a} faq={FAQ} />
        <LinkRows />

        <section className="section wrap tight">
          <BlurFade className="about-store">
            <div className="eyebrow">About Ascent App Store</div>
            <p><b>Ascent App Store</b> (also known as <b>Ascent Store</b>, <b>Ascent Official Store</b>, and <b>Ascent Official App Store</b>) is the official distribution hub for every <b>Ascent app</b> and <b>Ascent apps</b> collection built by <b>Ascent Official</b>. Every APK hosted on Ascent App Store is verified for safety, zero background tracking, and instant one-tap direct installation without third-party redirects.</p>
            <p>Our flagship <b>Ascent app</b>, <b>Ascent Music (v<span id="aboutVer">{ver}</span>)</b>, delivers native audio streaming, a fullscreen HD video dock, 10-second double-tap seek blur effects, NextPlayer HW+ 60 FPS GPU video playback, real-time synced Hinglish/English lyrics, and offline MP3 &amp; 4K/2K video downloads—while keeping all your playlists and liked tracks stored safely on your device.</p>
          </BlurFade>
        </section>

        <Cta image="/assets/art-waves.jpg" name="Ascent Music" app="ascent-music" metaId="ctaMeta" meta={(a.worksOn || 'All Android Phones (7.0+)') + ' · Free · Ad-free'} />
      </main>
    </div>
  );
}
