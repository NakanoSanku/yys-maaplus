const CACHE = 'yys-console-shell-__YYS_BUILD_FINGERPRINT__';
const ASSETS = new Set(/* __YYS_ASSETS__ */ []);
const BOOT = new Set(['/', '/manifest.webmanifest', '/icon.svg', '/apple-touch-icon.png', '/pwa-192.png', '/pwa-512.png']);

function isStatic(url) {
  return url.origin === self.location.origin && !url.search &&
    (BOOT.has(url.pathname) || ASSETS.has(url.pathname));
}

async function prune(cache) {
  const entries = await cache.keys();
  await Promise.all(entries.filter(entry => !isStatic(new URL(entry.url))).map(entry => cache.delete(entry)));
}

self.addEventListener('install', (event) => {
  event.waitUntil((async () => {
    const cache = await caches.open(CACHE);
    const request = new Request(new URL('/', self.location.origin), { cache: 'reload', credentials: 'omit' });
    const shell = await fetch(request);
    if (!shell.ok || !shell.headers.get('content-type')?.includes('text/html')) throw new Error('静态壳不可用');
    const html = await shell.clone().text();
    await cache.put(request, shell);
    const referenced = [...html.matchAll(/\b(?:src|href)="(\/assets\/[^"]+)"/g)].map((match) => match[1]);
    await Promise.allSettled([...BOOT, ...referenced].filter((path) => path !== '/').map(async (path) => {
      const url = new URL(path, self.location.origin);
      if (!isStatic(url)) return;
      const asset = new Request(url, { cache: 'reload', credentials: 'omit' });
      const result = await fetch(asset);
      if (result.ok && !result.redirected) await cache.put(asset, result);
    }));
    await self.skipWaiting();
  })());
});

self.addEventListener('activate', (event) => {
  event.waitUntil((async () => {
    const old = (await caches.keys()).filter((name) => name.startsWith('yys-console-shell-') && name !== CACHE);
    await Promise.all(old.map((name) => caches.delete(name)));
    await prune(await caches.open(CACHE));
    await self.clients.claim();
  })());
});

self.addEventListener('fetch', (event) => {
  const url = new URL(event.request.url);
  if (event.request.method !== 'GET' || url.origin !== self.location.origin) return;
  if (!isStatic(url)) {
    if (url.pathname.startsWith('/assets/')) event.waitUntil(caches.open(CACHE).then(cache => cache.delete(event.request)));
    return;
  }
  if (url.pathname === '/') event.waitUntil(caches.open(CACHE).then(prune));
  event.respondWith((async () => {
    const request = new Request(url, { credentials: 'omit' });
    const cache = await caches.open(CACHE);
    try {
      const response = await fetch(request);
      if (response.ok && !response.redirected) await cache.put(request, response.clone());
      return response;
    } catch (error) {
      const saved = await cache.match(request);
      if (saved) return saved;
      throw error;
    }
  })());
});

self.addEventListener('notificationclick', (event) => {
  event.notification.close();
  event.waitUntil((async () => {
    const windows = await self.clients.matchAll({ type: 'window', includeUncontrolled: true });
    if (windows.length) await windows[0].focus();
    else await self.clients.openWindow('/');
  })());
});
