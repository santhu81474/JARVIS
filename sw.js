const CACHE_NAME = 'jarvis-v3';
const CACHE_ASSETS = ['/', '/UI.html'];

self.addEventListener('install', (e) => {
  e.waitUntil(
    caches.open(CACHE_NAME).then(cache => cache.addAll(CACHE_ASSETS))
  );
  self.skipWaiting();
});

self.addEventListener('activate', (e) => {
  e.waitUntil(
    caches.keys().then(keys =>
      Promise.all(keys.filter(k => k !== CACHE_NAME).map(k => caches.delete(k)))
    )
  );
  self.clients.claim();
});

self.addEventListener('fetch', (e) => {
  const req = e.request;

  // ── SKIP everything that can't be cached safely ──
  if (req.method !== 'GET') return;
  if (!req.url.startsWith('http')) return;

  // ── SKIP API calls to JARVIS backend and Ollama ──
  if (
    req.url.includes('127.0.0.1:8765') ||
    req.url.includes('127.0.0.1:11434') ||
    req.url.includes('localhost:8765') ||
    req.url.includes('localhost:11434')
  ) return;

  e.respondWith(
    caches.match(req).then(cached => {
      if (cached) return cached;
      return fetch(req).then(response => {
        // Only cache valid same-origin GET responses
        if (
          response &&
          response.status === 200 &&
          response.type === 'basic'
        ) {
          const clone = response.clone();
          caches.open(CACHE_NAME).then(cache => {
            try {
              cache.put(req, clone);
            } catch (err) {
              // Silently skip uncacheable responses
            }
          });
        }
        return response;
      }).catch(() => cached || new Response('Offline', { status: 503 }));
    })
  );
});
