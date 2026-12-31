;(()=>{
  const script=document.currentScript
  if(!script?.dataset.site||navigator.doNotTrack==='1'||navigator.globalPrivacyControl)return
  const site=script.dataset.site,endpoint=new URL('/api/collect/'+site,script.src)
  let ticket,session,queue=Promise.resolve()
  const key='bz.visit.'+site
  function visit(){
    const now=Date.now()
    try{session=JSON.parse(sessionStorage.getItem(key))||session}catch{}
    if(!session||now-session.at>=1800000||!/^([a-f0-9]{32})$/.test(session.id)){
      const id=Array.from(crypto.getRandomValues(new Uint8Array(16)),b=>b.toString(16).padStart(2,'0')).join('')
      session={id}
    }
    session.at=now
    try{sessionStorage.setItem(key,JSON.stringify(session))}catch{}
    return session.id
  }
  function track(event){
    if(typeof event!=='string'||!/^[a-zA-Z][a-zA-Z0-9_-]{0,47}$/.test(event))return
    const params=new URLSearchParams(location.search)
    function utm(k){
      const v=params.get('utm_'+k)||''
      return /^[\p{L}\p{N}_ .+-]{0,64}$/u.test(v)?v:''
    }
    let ref=''
    try{
      const from=new URL(document.referrer)
      if(from.origin!==location.origin)ref=from.hostname
    }catch{}
    const path=(script.dataset.path||location.pathname).split('/').map(s=>
      /^[a-zA-Z_-][a-zA-Z0-9_-]{0,31}(?:\.html?)?$/.test(s)||!s?s:'~').join('/').slice(0,160)
    const body=JSON.stringify({sid:visit(),event,path,ref,source:utm('source'),medium:utm('medium'),campaign:utm('campaign')})
    queue=queue.then(()=>fetch(endpoint,{method:'POST',body,mode:'cors',credentials:'omit',
      referrerPolicy:'no-referrer',keepalive:true,redirect:'error'})).then(res=>{
        if(event==='view')ticket=res.headers.get('X-Visit')
        return res.ok
      }).catch(()=>false)
    return queue
  }
  window.addEventListener('message',async e=>{
    if(e.data!=='bz.forms.visit' || !e.ports[0])return
    const frame=[...document.querySelectorAll('iframe[data-bz-forms]')].find(f=>f.contentWindow===e.source)
    if(!frame||new URL(frame.src).origin!==e.origin)return
    await queue
    if(ticket&&frame.isConnected)e.ports[0].postMessage(ticket)
  })
  window.bzTrack=track
  track('view')
})()
