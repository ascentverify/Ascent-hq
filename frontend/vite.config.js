import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

// Build output goes to <repo>/dist. Hashed JS/CSS live in /_app so they never clash with the
// existing /assets (images, videos) that FastAPI already serves from <repo>/assets.
export default defineConfig({
  plugins: [react()],
  publicDir: false,
  build: {
    outDir: '../dist',
    emptyOutDir: true,
    assetsDir: '_app',
    target: 'es2019',
    sourcemap: false
  },
  server: {
    port: 5173,
    proxy: {
      '/api': 'http://127.0.0.1:8000',
      '/download': 'http://127.0.0.1:8000',
      '/version.json': 'http://127.0.0.1:8000',
      '/assets': 'http://127.0.0.1:8000',
      '/favicon.png': 'http://127.0.0.1:8000',
      '/logo.png': 'http://127.0.0.1:8000'
    }
  },
  test: { environment: 'jsdom', globals: true, setupFiles: ['./tests/setup.js'] }
});
