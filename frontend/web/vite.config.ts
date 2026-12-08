import react from '@vitejs/plugin-react';
import { defineConfig } from 'vite';

// Local dev proxies /api to the FastAPI container; on Vercel, vercel.json rewrites it (ADR 0006).
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5174,
    strictPort: true,
    proxy: { '/api': 'http://localhost:8000' },
  },
  preview: { port: 5174, strictPort: true },
});
