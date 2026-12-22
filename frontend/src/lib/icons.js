// The original app icons are large (ascent-drop-icon.png is 2048x2048 = 2.8 MB). Cards and rows only show 56-72px,
// so lighter 160px copies are used here; the originals stay untouched and are the automatic fallback.
const SMALL = {
  '/assets/ascent-drop-icon.png': '/assets/ascent-drop-icon-160.png',
  '/assets/ascent-music-icon.png': '/assets/ascent-music-icon-160.png',
  '/assets/logo-moviebox.png': '/assets/logo-moviebox-160.png'
};
export const iconCandidates = (u) => (SMALL[u] ? [SMALL[u], u] : [u]);
