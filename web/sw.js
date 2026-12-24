const cache='yf-shell-1',files=['/','/manifest.webmanifest','/icon-192.png','/icon-512.png','/icon-180.png']
self.oninstall=e=>e.waitUntil(caches.open(cache).then(c=>c.addAll(files)).then(()=>self.skipWaiting()))
self.onactivate=e=>e.waitUntil(caches.keys().then(keys=>Promise.all(keys.filter(k=>k.startsWith('yf-shell-')&&k!==cache).map(k=>caches.delete(k)))).then(()=>self.clients.claim()))
self.onfetch=e=>{
 const u=new URL(e.request.url)
 if(e.request.method!=='GET'||u.origin!==location.origin||!files.includes(u.pathname))return
 e.respondWith((async()=>{
 const c=await caches.open(cache)
 try{const r=await fetch(e.request);if(r.ok){await c.put(u.pathname,r.clone());return r}return await c.match(u.pathname)||r}
 catch{return await c.match(u.pathname)||Response.error()}
 })())
}
