import { act, cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { StoreProvider, mergeVersion } from '../src/lib/store.jsx';
import { STORE_APPS } from '../src/lib/data.js';
import App from '../src/App.jsx';

const VERSION = {
  versionName: '9.9.9', size: '12.34 MB', updatedOn: 'Jan 2027', changelog: '• New thing one\n• New thing two',
  apkUrl: '/download/Ascent-music-v9.9.9.apk', apkFilename: 'Ascent-music-v9.9.9.apk', apkAvailable: true,
  apps: [{ id: 'movie-box', size: '88 MB' }, { id: 'ascent-drop', name: 'Ascent Drop', versionName: '1.0.0', apkFilename: 'Ascent-Drop-v1.0.apk', apkAvailable: true, size: '9 MB', features: [] }]
};

function apkResponse(ok = true, status = 200, body = null) {
  if (!ok) return { ok: false, status, text: () => Promise.resolve(JSON.stringify(body || {})) };
  const chunks = [new Uint8Array(3), new Uint8Array(3)];
  let i = 0;
  return { ok: true, status: 200, headers: { get: (k) => (k === 'Content-Length' ? '6' : null) },
    body: { getReader: () => ({ read: () => Promise.resolve(i < 2 ? { done: false, value: chunks[i++] } : { done: true }) }) } };
}

let apkFetch;
beforeEach(() => {
  history.replaceState(null, '', '/');
  apkFetch = vi.fn(() => Promise.resolve(apkResponse()));
  globalThis.fetch = vi.fn((url) => String(url).startsWith('/version.json')
    ? Promise.resolve({ json: () => Promise.resolve(VERSION) })
    : apkFetch(url));
});
afterEach(() => { cleanup(); vi.useRealTimers(); });

const mount = () => render(<StoreProvider><App /></StoreProvider>);
const dlButtons = () => [...document.querySelectorAll('.js-dl')];

describe('home page', () => {
  it('renders every original section and live data from /version.json', async () => {
    mount();
    for (const id of ['about', 'video', 'features', 'apps', 'updates', 'details', 'install', 'ascent-music']) expect(document.getElementById(id), id).toBeTruthy();
    await waitFor(() => expect(document.getElementById('stVer').textContent).toBe('v9.9.9'));
    expect(document.getElementById('stSize').textContent).toBe('12.34 MB');
    expect(document.getElementById('stepFile').textContent).toBe('Ascent-music-v9.9.9.apk');
    expect(screen.getByText('New thing two')).toBeTruthy();
    expect(dlButtons().some((b) => b.textContent === 'Download v9.9.9')).toBe(true);
    // merged third app (ascent-drop) is listed and links out to the server-rendered page
    expect(document.querySelector('#app-ascent-drop')).toBeTruthy();
    expect(document.querySelector('a[href="/ascent-drop"]')).toBeTruthy();
  });

  it('keeps all external links (Instagram, WhatsApp)', () => {
    mount();
    expect(document.querySelectorAll('a[href^="https://wa.me/919235574628"]').length).toBeGreaterThanOrEqual(2);
    expect(document.querySelectorAll('a[href^="https://www.instagram.com/iqoo_xauusd"]').length).toBeGreaterThanOrEqual(2);
  });
});

describe('downloads', () => {
  it('streams the APK with progress and triggers a file save', async () => {
    mount();
    await waitFor(() => expect(document.getElementById('stVer').textContent).toBe('v9.9.9'));
    const click = vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(() => {});
    fireEvent.click(dlButtons()[0]);
    await waitFor(() => expect(apkFetch).toHaveBeenCalledWith('/download/Ascent-music-v9.9.9.apk'));
    await waitFor(() => expect(document.querySelector('.dlp-top').textContent).toContain('Saved Ascent-music-v9.9.9.apk to Downloads!'));
    expect(document.querySelector('.dlp-fill').style.width).toBe('100%');
    expect(click).toHaveBeenCalled();
    expect(screen.getByText('Download complete: Ascent-music-v9.9.9.apk')).toBeTruthy();
  });

  it('shows the server error message when the file cannot be fetched', async () => {
    apkFetch.mockImplementation(() => Promise.resolve(apkResponse(false, 502, { error: 'Drive quota exceeded' })));
    mount();
    fireEvent.click(dlButtons()[0]);
    await waitFor(() => expect(document.querySelector('.dlp-top').textContent).toContain('Download failed: Drive quota exceeded'));
  });

  it('falls back to the browser downloader on network errors', async () => {
    apkFetch.mockImplementation(() => Promise.reject(new TypeError('network')));
    mount();
    await waitFor(() => expect(document.getElementById('stVer').textContent).toBe('v9.9.9'));
    fireEvent.click(dlButtons()[0]);
    await waitFor(() => expect(document.getElementById('dlFrame').getAttribute('src')).toBe('/download/Ascent-music-v9.9.9.apk'));
    expect(document.querySelector('.dlp-top').textContent).toContain('Trying browser download');
  });

  it('tells the user when an app file is not uploaded yet', async () => {
    globalThis.fetch = vi.fn(() => Promise.resolve({ json: () => Promise.resolve({ ...VERSION, apkAvailable: false }) }));
    mount();
    await waitFor(() => expect(dlButtons()[0].textContent).toContain('Coming Soon'));
    fireEvent.click(dlButtons()[0]);
    expect(screen.getByText('App file is being uploaded, please try again shortly')).toBeTruthy();
  });
});

describe('routing and SEO', () => {
  it('opens the Movie Box page from a link and goes back home', async () => {
    mount();
    const link = document.querySelector('a[href="/movie-box"]');
    expect(link).toBeTruthy();
    fireEvent.click(link);
    await waitFor(() => expect(location.pathname).toBe('/movie-box'));
    await waitFor(() => expect(document.getElementById('av-features')).toBeTruthy());
    expect(document.title).toBe('Movie Box APK Download \u2014 Official App | Ascent HQ');
    expect(document.querySelector('link[rel="canonical"]').getAttribute('href')).toBe('https://ascent-hq.onrender.com/movie-box');
    expect(screen.getByText('Viewing Movie Box (v4.0.04.1127.03)')).toBeTruthy();
    for (const id of ['av-about', 'av-updates', 'av-details', 'av-install', 'av-others']) expect(document.getElementById(id), id).toBeTruthy();
    // back to home
    fireEvent.click(document.querySelector('a[href="/"]'));
    await waitFor(() => expect(document.getElementById('about')).toBeTruthy());
    expect(document.title).toContain('Ascent HQ');
  });

  it('returns to the home view when Back lands on /#section', async () => {
    mount();
    fireEvent.click(document.querySelector('a[href="/movie-box"]'));
    await waitFor(() => expect(document.getElementById('av-features')).toBeTruthy());
    act(() => { history.replaceState(null, '', '/#install'); window.dispatchEvent(new PopStateEvent('popstate')); });
    await waitFor(() => expect(document.getElementById('about')).toBeTruthy());
    expect(document.title).toContain('Ascent HQ');
  });

  it('supports direct visits and legacy #movie-box links', async () => {
    history.replaceState(null, '', '/#movie-box');
    mount();
    await waitFor(() => expect(document.getElementById('av-features')).toBeTruthy());
    expect(location.pathname).toBe('/movie-box');
  });

  it('opens the Ascent Drop page in-app and keeps the receiver pages on the server', async () => {
    mount();
    fireEvent.click(document.querySelector('#app-ascent-drop a[href="/ascent-drop"]'));
    await waitFor(() => expect(location.pathname).toBe('/ascent-drop'));
    await waitFor(() => expect(document.getElementById('av-features')).toBeTruthy());
    expect(document.title).toBe('Ascent Drop APK \u2014 Share Files up to 2 GB | Ascent HQ');
    expect(screen.getAllByText('Share it.').length).toBeGreaterThan(0);
    for (const id of ['av-about', 'av-updates', 'av-details', 'av-install', 'av-others']) expect(document.getElementById(id), id).toBeTruthy();
    // a drop receiver link (/ascent-drop/<slug>) is NOT a client route
    const a = document.createElement('a'); a.href = '/ascent-drop/blue-tiger-lamp'; a.setAttribute('href', '/ascent-drop/blue-tiger-lamp'); document.body.appendChild(a);
    const evt = new MouseEvent('click', { bubbles: true, cancelable: true, button: 0 });
    a.dispatchEvent(evt);
    expect(evt.defaultPrevented).toBe(false);
  });

  it('shows Ascent Drop in Other apps even when /version.json fails', async () => {
    globalThis.fetch = vi.fn(() => Promise.reject(new Error('offline')));
    mount();
    expect(document.querySelector('#app-ascent-drop')).toBeTruthy();
    expect(document.querySelector('#app-ascent-drop .dl-card').textContent).toContain('Ascent Drop');
  });
});

describe('icons', () => {
  it('uses the light icon first, then the original, then a letter badge (never a broken image)', () => {
    mount();
    const card = document.querySelector('#app-ascent-drop');
    let img = card.querySelector('img.appc-ic');
    expect(img.getAttribute('src')).toBe('/assets/ascent-drop-icon-160.png');
    fireEvent.error(img);
    img = card.querySelector('img.appc-ic');
    expect(img.getAttribute('src')).toBe('/assets/ascent-drop-icon.png');
    fireEvent.error(img);
    expect(card.querySelector('img.appc-ic')).toBeNull();
    expect(card.querySelector('.appc-ic.ph').textContent).toBe('A');
  });
});

describe('mergeVersion', () => {
  it('only overrides with non-empty values and appends unknown apps', () => {
    const out = mergeVersion(STORE_APPS, { apps: [{ id: 'movie-box', size: '', versionName: '5.0' }, { id: 'x', name: 'X' }] });
    const mb = out.find((a) => a.id === 'movie-box');
    expect(mb.versionName).toBe('5.0');
    expect(mb.size).toBe('Ready to Download');
    expect(out.find((a) => a.id === 'x')).toBeTruthy();
    expect(STORE_APPS.find((a) => a.id === 'movie-box').versionName).toBe('4.0.04.1127.03'); // defaults untouched
  });
});
