// Extracted verbatim from the original store.html (var -> export const). Do not hand-edit values unless the content changes.
export const COVERS=[
 {src:'/assets/cover-otp.jpg',alt:'Six-box OTP code entry screen'},
 {src:'/assets/cover-profile.jpg',alt:'Profile avatars with glowing rings'},
 {src:'/assets/cover-cloud.jpg',alt:'Glowing cloud with a global network of nodes'},
 {src:'/assets/cover-seek.jpg',alt:'Ten second seek arrows with a motion trail'},
 {src:'/assets/cover-dock.jpg',alt:'Fullscreen video player with a 4K badge'},
 {src:'/assets/cover-speed.jpg',alt:'Play button with light streaks'}
];
export const DEFAULT_UI={sub:'Download the latest version straight from the Ascent App Store.',video:'/assets/hero-loop.mp4',poster:'/assets/hero-poster.jpg',covers:COVERS,cta:'/assets/art-waves.jpg'};
export const APP_UI={'movie-box':{
 h1:['Your','Pocket','Cinema.'],
 sub:'Browse movies and TV shows, pick your video quality and subtitles, and save titles for offline viewing, all in one app.',
 video:'/assets/moviebox-hero.mp4',poster:'/assets/moviebox-poster.jpg',vpos:'38% center',
 reel:'/assets/mb-reel.jpg',phone:'/assets/mb-phone.jpg',cinema:'/assets/mb-cinema.jpg',strip:'/assets/mb-filmstrip.mp4',cta:'/assets/mb-beams.jpg',
 covers:[{src:'/assets/mb-c1.jpg',alt:'Video player with HD, 1080p and 4K quality chips'},{src:'/assets/mb-c2.jpg',alt:'Language chips and a subtitle line'},{src:'/assets/mb-c3.jpg',alt:'Download list with progress bars'},{src:'/assets/mb-c4.jpg',alt:'Grid of movie poster tiles'}],
 note:'Movie Box is a third-party app that Ascent shares for convenience. The titles you can watch depend on the app and on where you live, so stream only what you are allowed to.'
}};
export const STORE_APPS=[
 {id:'ascent-music',name:'Ascent Music',developer:'Ascent Official · Music & Audio',icon:'/assets/ascent-music-icon.png',
  tagline:'Ad-free music player with one-tap official video, live synced lyrics and 4K / 2K playback.',
  tags:['Smooth Glass Look','100% Ad-Free','Free Download'],rating:'4.9 ★',versionName:'1.1.8',size:'Checking…',
  apkUrl:'/download/Ascent-music-v1.1.8.apk',apkFilename:'Ascent-music-v1.1.8.apk',apkAvailable:true,updatedOn:'Dec 2026',
  worksOn:'All Android Phones (7.0+)',sha256Short:'100% Safe & Verified',dataPrivacy:'Saved Safely on Phone',
  changelog:'• Ascent Account Cloud Auth (Sign Up, Log In, 6-Digit Gmail OTP & Real 1-Tap Google OAuth)\n• Dedicated Ascent Account Profile Manager with Cloudinary Avatar Upload, Change Gmail & Reset Password\n• Global Cloud Song Cache & Background Official Video Prefetch for a smoother Lyrics & Video Switch\n• Faster Native Stream Resolver, Fullscreen Video Dock & 10s Blur Seek',
  features:[
   {title:'NextPlayer HW+',desc:'Watch 4K/2K videos with PiP & gesture controls'},
   {title:'Audio / Video Switch',desc:'Switch between song & official video in 1 tap'},
   {title:'Live Lyrics',desc:'Sing along with glowing line-by-line lyrics'},
   {title:'Full Privacy',desc:'Your playlists & liked songs stay on your phone'}]},
 {id:'movie-box',name:'Movie Box',developer:'Ascent Hub · Movies, Series & TV',icon:'/assets/logo-moviebox.png',
  tags:['HD & 4K Movies','Hindi & Dual Audio','100% Ad-Free'],rating:'4.9 ★',versionName:'4.0.04.1127.03',size:'Ready to Download',
  apkUrl:'/download/MovieBox.apk',apkFilename:'MovieBox.apk',apkAvailable:true,updatedOn:'Dec 2026',
  worksOn:'All Android Phones & TV (7.0+)',sha256Short:'100% Safe & Verified',dataPrivacy:'Zero Tracking · Safe Streaming',
  changelog:'• Stream & download HD / 1080p / 4K Movies, Web Series & Anime for free\n• Multi-language audio & subtitles with Hindi dubbed and dual audio support\n• Fast built-in hardware video player with offline downloads and zero ads\n• Daily updated catalog',
  features:[
   {title:'HD & 4K Streaming',desc:'Watch latest movies & web series in crystal-clear HD'},
   {title:'Multi-Language Audio',desc:'Hindi dubbed, English & regional audio with subtitles'},
   {title:'Fast Offline Downloads',desc:'Save full movies directly to your phone for offline play'},
   {title:'100% Ad-Free Experience',desc:'Clean cinema playback with zero pop-up interruptions'}]}
];

export const BASE = 'https://ascent-hq.onrender.com';
export const BASE_TITLE = 'Ascent HQ \u2014 Official Site | Ascent Headquarter';
export const PAGE_SEO = {
  'ascent-music': { t: 'Ascent Music APK \u2014 Ad-Free Music Player | Ascent HQ', d: 'Download Ascent Music for Android from Ascent HQ (Ascent Headquarter): ad-free music streaming, one-tap switch to the official video and live synced lyrics.' },
  'movie-box': { t: 'Movie Box APK Download \u2014 Official App | Ascent HQ', d: 'Download Movie Box for Android from Ascent HQ (Ascent Headquarter). Free HD movies, series and TV in one app \u2014 official, safe and verified APK.' }
};

/* ---- Ascent Drop (added in the redesign) ----
 * Ascent Drop normally arrives through /version.json. These defaults make it appear in "Other apps"
 * and on /ascent-drop even if that request is slow or fails. Live values from /version.json still win. */
STORE_APPS.push({
 "id": "ascent-drop",
 "name": "Ascent Drop",
 "developer": "Ascent Official · Cloud File Sharing",
 "icon": "/assets/ascent-drop-icon.png",
 "tags": [
  "Up to 2 GB",
  "5–30 Min Auto-Delete",
  "Liquid Glass UI"
 ],
 "rating": "4.9 ★",
 "versionName": "1.0.0",
 "size": "Ready to Download",
 "apkUrl": "/download/Ascent-Drop-v1.0.apk",
 "apkFilename": "Ascent-Drop-v1.0.apk",
 "apkAvailable": true,
 "updatedOn": "Dec 2026",
 "worksOn": "All Android Phones (7.0+)",
 "sha256Short": "100% Safe & Verified",
 "dataPrivacy": "Zero Trace · Auto-Deleted on Expiry",
 "changelog": "• Universal file sharing up to 2 GB per file with direct high-speed cloud transfer\n• Custom 5 to 30 minute self-destruct timer with automatic cloud wipe on expiry\n• Instant Delete Kill-Switch to manually expire links and erase files anytime\n• Clean short links (/ascent-drop/random-words), QR code sharing & iPhone Liquid Glass UI",
 "features": [
  {
   "title": "2 GB Universal Transfers",
   "desc": "Share any file type (videos, APKs, ZIPs, docs) up to 2 GB directly"
  },
  {
   "title": "5–30 Min Auto-Destruct",
   "desc": "Links & cloud files wipe themselves automatically when time runs out"
  },
  {
   "title": "Instant Kill-Switch",
   "desc": "Delete any active link and cloud file immediately with one confirmation"
  },
  {
   "title": "iPhone Liquid Glass UI",
   "desc": "Pure black & white glassmorphism with live countdowns and QR sharing"
  }
 ],
 "tagline": "Universal file sharing up to 2 GB per file with direct high-speed cloud transfer"
});
APP_UI['ascent-drop'] = {
 "h1": [
  "Drop it.",
  "Share it.",
  "Vanish."
 ],
 "sub": "Send files up to 2 GB with a clean short link that self-destructs in 5 to 30 minutes. Zero clutter, zero permanent storage.",
 "video": "/assets/drop-hero.mp4",
 "poster": "/assets/drop-hero-poster.jpg",
 "reel": "/assets/drop-vault.jpg",
 "phone": "/assets/drop-phone.jpg",
 "cinema": "/assets/drop-wide.jpg",
 "cta": "/assets/drop-vault.jpg",
 "covers": [
  {
   "src": "/assets/drop-phone.jpg",
   "alt": "Ascent Drop app on a smartphone"
  },
  {
   "src": "/assets/drop-vault.jpg",
   "alt": "Frosted glass vault dissolving into light"
  },
  {
   "src": "/assets/drop-wide.jpg",
   "alt": "Light beams through frosted glass"
  }
 ],
 "note": "",
 "copy": {
  "reel": {
   "eyebrow": "02 · Zero Trace",
   "h": [
    "When time is up,",
    "it is gone."
   ],
   "p": "Every drop cleans itself from the database and cloud bucket after the countdown expires.",
   "cap": [
    "Zero Trace",
    "Cloud wipe on expiry"
   ],
   "alt": "Frosted glass vault dissolving into light"
  },
  "phone": {
   "eyebrow": "01 · Drop from anywhere",
   "h": [
    "Designed",
    "for the hand."
   ],
   "p": "One focused screen for selecting a file, setting a timer and copying a private link.",
   "alt": "Ascent Drop app on a smartphone"
  },
  "cinema": {
   "eyebrow": "03 · Direct transfer",
   "head": [
    "Large files.",
    "No bottleneck."
   ],
   "h": [
    "Direct,",
    "high-speed."
   ],
   "p": "Uploads and downloads travel directly between your browser and Blomp S3-compatible storage. Receivers do not need the app: they open the link and download straight from the browser.",
   "alt": "Light beams through frosted glass"
  }
 }
};
PAGE_SEO['ascent-drop'] = { t: 'Ascent Drop APK \u2014 Share Files up to 2 GB | Ascent HQ', d: 'Download Ascent Drop for Android from Ascent HQ (Ascent Headquarter). Send files up to 2 GB with a short link that self-destructs in 5 to 30 minutes.' };
