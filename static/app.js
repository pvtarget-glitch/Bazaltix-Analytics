'use strict'
const $=id=>document.getElementById(id)
const node=(tag,text='')=>Object.assign(document.createElement(tag),{textContent:text})
const fmt=n=>n.toLocaleString('ru-RU')
const percent=(n,d)=>d?fmt(Math.round(n*1000/d)/10)+' %':'—'
const short=d=>d.slice(8)+'.'+d.slice(5,7)
let sites=[],site,days=30,series='visits',daily=[],seq=0,timer
let token=sessionStorage.getItem('analytics')
function notice(text){
  $('notice').textContent=text;$('notice').hidden=false
  clearTimeout(timer);timer=setTimeout(()=>$('notice').hidden=true,3600)
}
window.onunhandledrejection=e=>{
  const message=e.reason?.message||'Ошибка запроса'
  if($('modal').open)$('error').textContent=message
  else notice(message)
}
async function api(route,method='GET',body){
  const res=await fetch('/api/'+route,{method,headers:{Authorization:'Bearer '+token,'Content-Type':'application/json'},body:JSON.stringify(body)})
  const data=await res.json()
  if(res.status===401){
    sessionStorage.removeItem('analytics')
    $('modal').close();$('dashboard').hidden=true;$('logout').hidden=true;$('login').hidden=false
    token=null
  }
  if(!res.ok)throw Error(typeof data.detail==='string'?data.detail:'Проверьте значения полей')
  return data
}
function theme(light){
  document.documentElement.dataset.theme=light?'light':'dark'
  $('theme').textContent=light?'☾ Тёмная':'☀ Светлая'
  localStorage.setItem('analytics.theme',light?'light':'dark')
}
theme(localStorage.getItem('analytics.theme')==='light')
$('theme').onclick=()=>theme(document.documentElement.dataset.theme!=='light')
$('login').onsubmit=async e=>{
  e.preventDefault()
  const form=e.target
  token=(await api('login','POST',{password:form.elements.password.value})).token
  form.reset();sessionStorage.setItem('analytics',token);await load()
}
$('logout').onclick=async()=>{
  try{await api('logout','POST')}finally{sessionStorage.removeItem('analytics');location.reload()}
}
async function load(id=site?.id){
  const data=await api('sites')
  sites=data.sites
  $('version').textContent='v'+data.version
  $('sites').replaceChildren(...sites.map(s=>new Option(s.origin,s.id)))
  $('login').hidden=true;$('dashboard').hidden=$('logout').hidden=false
  $('welcome').hidden=!!sites.length
  $('settings').hidden=$('sites').hidden=!sites.length
  if(!sites.length){seq++;site=null;$('report').hidden=true;return}
  $('sites').value=sites.find(s=>s.id===id)?.id||sites[0].id
  await select()
}
async function select(){
  site=sites.find(s=>s.id===$('sites').value)
  $("openDemo").hidden=site.origin!==location.origin
  $("openDemo").href="/static/demo.html?utm_source=local&utm_campaign=demo#"+site.id
  $('report').hidden=true
  await refresh()
}
$('sites').onchange=select
function modal(create){
  $('error').textContent=''
  $('title').textContent=create?'Добавить сайт':'Счётчик и цели'
  $('create').hidden=!create;$('rules').hidden=create
  if(!create){
    $('code').value='<script defer referrerpolicy="no-referrer" src="'+location.origin+'/static/tracker.js" data-site="'+site.id+'"></script>'
    $('partner').open=false
    resetPartner()
    const f=$('rules').elements
    f.keep.value=site.keep;f.steps.value=site.steps;example()
    $('copy').textContent='Скопировать код'
  }
  $('modal').showModal()
}
$('start').onclick=$('add').onclick=()=>modal(true)
$('settings').onclick=()=>modal(false)
$('close').onclick=()=>$('modal').close()
$('create').onsubmit=async e=>{
  e.preventDefault()
  const result=await api('sites','POST',{origin:e.target.elements.origin.value})
  e.target.reset();$('modal').close();await load(result.id);modal(false)
}
$('copy').onclick=async()=>{
  try{await navigator.clipboard.writeText($('code').value);$('copy').textContent='Скопировано'}
  catch{$('code').select();$('copy').textContent='Нажмите Ctrl+C'}
}
const steps=()=>$('rules').elements.steps.value.split(',').map(s=>s.trim())
function example(){
  $('example').textContent=steps().map(s=>'window.bzTrack?.('+JSON.stringify(s)+')').join('\n')
}
$('rules').elements.steps.oninput=example
$('rules').onsubmit=async e=>{
  e.preventDefault()
  const keep=Number(e.target.elements.keep.value)
  if(keep<site.keep&&!confirm('Удалить данные за пределами нового срока хранения?'))return
  await api('sites/'+site.id,'PUT',{steps:steps(),keep})
  $('modal').close();await load();notice('Настройки сохранены')
}
$('remove').onclick=async()=>{
  if(!confirm('Удалить '+site.origin+' и всю историю без возможности восстановления?'))return
  await api('sites/'+site.id,'DELETE');$('modal').close();await load()
}
function tabs(id,choices,selected,action){
  $(id).replaceChildren(...Object.entries(choices).map(([k,v])=>{
    const button=node('button',v)
    button.classList.toggle('active',k===String(selected))
    button.setAttribute('aria-pressed',String(k===String(selected)))
    button.onclick=()=>action(k)
    return button
  }))
}
function bars(id,rows){
  const max=Math.max(1,...rows.map(r=>r[1]))
  $(id).replaceChildren(...rows.map(([label,n])=>{
    const row=node('div'),fill=node('i')
    row.className='bar';fill.style.width=n/max*100+'%'
    row.append(fill,node('span',label),node('b',fmt(n)))
    return row
  }))
  if(!rows.length)$(id).append(node('small','За этот период данных нет'))
}
const labels={visits:'Визиты',views:'Просмотры',goals:'Цели'}
function chart(){
  if(!daily.length||$('report').hidden)return
  tabs('series',labels,series,k=>{series=k;chart()})
  const width=$('chart').clientWidth,h=178,pad=43
  const svg=document.createElementNS('http://www.w3.org/2000/svg','svg')
  svg.setAttribute('height',220)
  function add(tag,attrs,parent=svg){
    const e=document.createElementNS(svg.namespaceURI,tag)
    for(const [k,v] of Object.entries(attrs))e.setAttribute(k,v)
    parent.append(e);return e
  }
  const gradient=add('linearGradient',{id:'shade',x2:0,y2:1},add('defs',{}))
  for(const [offset,opacity] of [[0,.32],[1,0]])add('stop',{offset,'stop-color':'var(--bz-accent)','stop-opacity':opacity},gradient)
  const max=Math.ceil(Math.max(1,...daily.map(d=>d[series]))/4)*4
  const w=(width-pad-22)/Math.max(1,daily.length-1)
  const x=i=>pad+i*w,y=n=>h+10-h*n/max
  for(let i=0;i<=4;i++){
    const n=max*i/4
    add('line',{x1:pad,x2:width-20,y1:y(n),y2:y(n),stroke:'var(--bz-line)','stroke-dasharray':'4 5'})
    add('text',{x:0,y:y(n)+4}).textContent=fmt(n)
  }
  const points=daily.map((d,i)=>x(i)+','+y(d[series])).join(' ')
  add('polygon',{points:pad+','+y(0)+' '+points+' '+x(daily.length-1)+','+y(0),fill:'url(#shade)'})
  add('polyline',{points,stroke:'var(--bz-accent)','stroke-width':3,'stroke-linejoin':'round',fill:'none'})
  const dot=add('circle',{r:5,fill:'var(--bz-accent)',stroke:'var(--bz-panel)','stroke-width':2})
  const stride=Math.max(1,Math.ceil(60/w))
  daily.forEach((d,i)=>{
    if(i===daily.length-1||i%stride===0&&daily.length-1-i>=stride)
      add('text',{x:x(i),y:212,'text-anchor':'middle'}).textContent=short(d.date)
    const col=add('rect',{x:x(i)-w/2,y:0,width:w,height:218,fill:'transparent'})
    col.onpointerenter=col.onclick=()=>{
      dot.setAttribute('cx',x(i));dot.setAttribute('cy',y(d[series]))
      $('point').textContent=short(d.date)+'  ·  '+Object.entries(labels).map(([k,v])=>v+' '+fmt(d[k])).join('   ·   ')
    }
    if(i===daily.length-1)col.onclick()
  })
  $('chart').replaceChildren(svg)
}
window.addEventListener('resize',chart)
async function refresh(){
  const n=++seq
  const data=await api('sites/'+site.id+'/report?days='+days)
  if(n!==seq)return
  daily=data.daily
  $('report').hidden=false
  tabs('periods',{7:'7 дней',14:'14 дней',30:'30 дней',90:'90 дней'},days,k=>{days=Number(k);refresh()})
  $('range').textContent=short(daily[0].date)+' — '+short(daily.at(-1).date)+' · UTC'
  const sum=k=>daily.reduce((total,row)=>total+row[k],0)
  const v=sum('visits'),g=sum('goals'),p=sum('views')
  $('metrics').replaceChildren(...[
    ['Визиты',fmt(v),'Сеансы за период'],['Просмотры',fmt(p),v?fmt(Math.round(100*p/v)/100)+' на визит':'Нет просмотров'],
    ['Целевые визиты',fmt(g),data.funnel.at(-1)[0]],['Конверсия',percent(g,v),'Доля целевых визитов']
  ].map(([label,value,hint])=>{
    const card=node('section');card.className='bz-card'
    card.append(node('small',label),node('strong',value),node('small',hint));return card
  }))
  chart()
  for(const key of ['pages','refs','events'])bars(key,data[key])
  bars('funnel',[['Все визиты',v],...data.funnel])
  $('campaigns').replaceChildren(...data.campaigns.map(c=>{
    const row=node('tr')
    for(const val of [c.source,c.medium,c.campaign,fmt(c.visits),fmt(c.goals),percent(c.goals,c.visits),fmt(c.orders),fmt(c.done)])
      row.append(node('td',val||'—'))
    return row
  }))
  if(!v){
    const row=node('tr'),cell=node('td','Нет визитов. Проверьте подключение в разделе «Счётчик и цели».')
    cell.colSpan=8;row.append(cell);$('campaigns').append(row)
  }
}
$('refresh').onclick=refresh
if(token){
  const siteLink=location.hash.match(/^#site=([a-f0-9]{24})$/)
  if(siteLink)history.replaceState(null,'','/')
  load(siteLink?.[1])
}
else $('login').hidden=false
$('demo').onclick=async()=>{
  const result=await api('sites','POST',{origin:location.origin})
  await load(result.id)
  $('openDemo').focus()
  notice('Нажмите «Открыть демосайт» и отправьте тестовую заявку')
}

function resetPartner(){
  $('secret').value='';$('secret').hidden=true
  $('issue').textContent=site.linked?'Заменить ключ':'Создать ключ'
  $('revoke').hidden=!site.linked
}
$('modal').addEventListener('close',()=>{$('secret').value=''})
$('issue').onclick=async()=>{
  if(site.linked&&!confirm('Заменить ключ Forms? Старый ключ перестанет работать.'))return
  const current=site
  const data=await api('sites/'+site.id+'/partner','POST')
  current.linked=true
  if(current!==site||!$('modal').open)return
  resetPartner()
  $('secret').hidden=false
  $('secret').value='ANALYTICS_URL='+location.origin+'\nANALYTICS_KEY='+data.secret
  $('secret').select()
}
$('revoke').onclick=async()=>{
  if(!confirm('Отключить новые события Forms и CRM? История сохранится.'))return
  await api('sites/'+site.id+'/partner','DELETE')
  site.linked=false;resetPartner()
}
