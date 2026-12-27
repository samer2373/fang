// Lets the game use all processor cores: browsers share memory between threads only on pages that came with these headers,
// and the server of this site cannot send them. It looks after this folder only and keeps nothing.
addEventListener('install', () => skipWaiting());
addEventListener('activate', e => e.waitUntil(clients.claim()));
addEventListener('fetch', e => {
  if (e.request.mode != 'navigate') return;
  e.respondWith(fetch(e.request).then(r => {
    if (r.type == 'opaqueredirect' || !r.ok) return r;
    const headers = new Headers(r.headers);
    headers.set('Cross-Origin-Opener-Policy', 'same-origin'); headers.set('Cross-Origin-Embedder-Policy', 'require-corp');
    headers.set('Document-Isolation-Policy', 'isolate-and-require-corp'); // inside another page; Chrome and Edge know it
    return new Response(r.body, { status: r.status, statusText: r.statusText, headers });
  }));
});
