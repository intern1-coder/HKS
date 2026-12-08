import react from '@vitejs/plugin-react';
import { defineConfig } from 'vite';
import { VitePWA } from 'vite-plugin-pwa';

// Local dev proxies /api to the FastAPI container; on Vercel, vercel.json rewrites it (ADR 0006).
// The PWA setup here is the minimum for P0 (manifest + service worker are built). Install flow,
// offline behaviour and real icons come with milestone B1. Icons are placeholders.
export default defineConfig({
  plugins: [
    react(),
    VitePWA({
      registerType: 'autoUpdate',
      manifest: {
        name: 'Lakshmi Staff',
        short_name: 'Lakshmi',
        description: 'Lakshmi Enterprises staff app',
        display: 'standalone',
        start_url: '/',
        scope: '/',
        background_color: '#333333',
        theme_color: '#333333',
        icons: [
          { src: '/icons/icon-192.png', sizes: '192x192', type: 'image/png' },
          { src: '/icons/icon-512.png', sizes: '512x512', type: 'image/png' },
          { src: '/icons/icon-maskable-512.png', sizes: '512x512', type: 'image/png', purpose: 'maskable' },
        ],
      },
      workbox: {
        // API calls are never served from the service worker cache.
        navigateFallbackDenylist: [/^\/api\//],
      },
    }),
  ],
  server: {
    port: 5173,
    strictPort: true,
    proxy: { '/api': 'http://localhost:8000' },
  },
  preview: { port: 5173, strictPort: true },
});
