import { vi } from 'vitest';

class IO { observe() {} unobserve() {} disconnect() {} takeRecords() { return []; } }
globalThis.IntersectionObserver = IO;
window.IntersectionObserver = IO;
window.matchMedia = window.matchMedia || ((q) => ({ matches: false, media: q, addEventListener() {}, removeEventListener() {}, addListener() {}, removeListener() {} }));
window.scrollTo = vi.fn();
HTMLMediaElement.prototype.play = vi.fn(() => Promise.resolve());
HTMLMediaElement.prototype.pause = vi.fn();
URL.createObjectURL = vi.fn(() => 'blob:mock');
URL.revokeObjectURL = vi.fn();

// the real page ships these in index.html; the app reads/updates them
document.head.innerHTML = `
<meta name="description" content="Base desc">
<link rel="canonical" href="https://ascent-hq.onrender.com/">
<meta property="og:url" content="https://ascent-hq.onrender.com/">
<meta property="og:title" content="t"><meta property="og:description" content="d">
<meta name="twitter:title" content="t"><meta name="twitter:description" content="d">`;
