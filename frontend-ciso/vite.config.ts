import { fileURLToPath, URL } from 'node:url';
import { defineConfig } from 'vitest/config';
import vue from '@vitejs/plugin-vue';
import { quasar, transformAssetUrls } from '@quasar/vite-plugin';

const hmrClientPort = process.env.HMR_CLIENT_PORT;
const devApiTarget = process.env.DEV_API_TARGET ?? 'http://localhost:8000';
// Docker Desktop on Windows does not forward file events into bind mounts, so the dev
// server in compose never sees an edit. Polling fixes that at some CPU cost; opt in.
const watchPolling = process.env.VITE_WATCH_POLLING === 'true';

export default defineConfig({
  // The edge proxy serves the panel under /ciso/ and forwards the prefix unchanged.
  base: '/ciso/',
  plugins: [
    vue({ template: { transformAssetUrls } }),
    quasar({
      sassVariables: fileURLToPath(new URL('./src/quasar-variables.sass', import.meta.url)),
    }),
  ],
  resolve: {
    alias: { '@': fileURLToPath(new URL('./src', import.meta.url)) },
  },
  server: {
    proxy: {
      // nginx proxies /api/ -> gateway root, so the dev proxy strips the prefix too.
      '/api/': {
        target: devApiTarget,
        changeOrigin: true,
        rewrite: (path) => path.replace(/^\/api/, ''),
      },
    },
    hmr: hmrClientPort ? { clientPort: Number(hmrClientPort) } : undefined,
    watch: watchPolling ? { usePolling: true, interval: 300 } : undefined,
  },
  test: {
    environment: 'jsdom',
    setupFiles: ['./src/test/setup.ts'],
    css: false,
  },
});
