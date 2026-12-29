const prefix='finances:'+self.registration.scope+':'
const version=prefix+'1.0.3'
const local=path=>new URL(path,self.registration.scope).href
const shell=['index.html','app.js','style.css','manifest.webmanifest','icon-192.png','icon-512.png','apple-touch-icon.png'].map(local)
const fx=local('rates.json')
self.addEventListener('install',event=>{
 event.waitUntil((async()=>{
  const cache=await caches.open(version)
  await cache.addAll(shell.map(url=>new Request(url,{cache:'reload'})))
  try{await cache.add(new Request(fx,{cache:'reload'}))}catch{}
  await self.skipWaiting()
 })())
})
self.addEventListener('activate',event=>{
 event.waitUntil((async()=>{
  for(const key of await caches.keys())if(key.startsWith(prefix)&&key!==version)await caches.delete(key)
  await self.clients.claim()
 })())
})
self.addEventListener('fetch',event=>{
 const req=event.request
 if(req.method!=='GET')return
 const url=new URL(req.url)
 const key=url.origin+url.pathname
 const page=key===local('./')||key===local('index.html')
 if(!page&&!shell.includes(key)&&key!==fx)return
 event.respondWith((async()=>{
  const cache=await caches.open(version)
  if(key===fx){
   try{
    const response=await fetch(req,{cache:'no-store'})
    if(response.ok){
     const data=await response.clone().json()
     const prev=await cache.match(fx)
     if(prev&&(await prev.clone().json()).through>data.through)return prev
     if(data.through&&data.table)await cache.put(fx,response.clone())
     return response
    }
   }catch{}
   return (await cache.match(fx))||Response.error()
  }
  return (await cache.match(page?shell[0]:key))||fetch(req)
 })())
})
