import { defineConfig } from 'vitest/config';
import react from '@vitejs/plugin-react';
import { createHash } from 'node:crypto';
import { readFile, writeFile } from 'node:fs/promises';
import { resolve } from 'node:path';
import type { Plugin } from 'vite';

function versionConsoleWorker(): Plugin {
  let root = '';
  return {
    name: 'version-console-worker', apply: 'build',
    configResolved(config) { root = config.root; },
    async writeBundle(output, bundle) {
      if (!output.dir) return;
      const paths = [...new Set(['index.html', 'manifest.webmanifest', 'icon.svg', 'apple-touch-icon.png', 'pwa-192.png', 'pwa-512.png',
        ...Object.keys(bundle).filter(name => /^assets\/[\w./-]+\.(js|css|woff2?|ttf|png|jpe?g|svg|webp)$/.test(name))])].sort();
      const worker = await readFile(resolve(root, 'public/sw.js'), 'utf8');
      const hash = createHash('sha256').update(worker);
      for (const name of paths) hash.update(name + '\0').update(await readFile(resolve(output.dir, name)));
      const assets = paths.map(name => name === 'index.html' ? '/' : '/' + name);
      await writeFile(resolve(output.dir, 'sw.js'), worker
        .replace('__YYS_BUILD_FINGERPRINT__', hash.digest('hex').slice(0, 16))
        .replace('/* __YYS_ASSETS__ */ []', JSON.stringify(assets)), 'utf8');
    },
  };
}

export default defineConfig({
  plugins: [react(), versionConsoleWorker()],
  build: { outDir: process.env.YYS_E2E_DIST || 'dist' },
  server: {
    host: '127.0.0.1',
    port: 5173,
    proxy: {
      '/api/ws': {
        target: 'ws://127.0.0.1:8765',
        ws: true,
      },
      '/metrics': 'http://127.0.0.1:8765',
      '/api': {
        target: 'http://127.0.0.1:8765',
        changeOrigin: true,
      },
    },
  },
  test: {
    environment: 'jsdom',
    globals: true,
    setupFiles: ['./src/test-setup.ts'],
    css: false,
  },
});
