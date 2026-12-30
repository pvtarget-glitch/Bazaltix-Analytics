'use strict'
const button=document.getElementById('step'),info=document.getElementById('status')
const site=location.hash.slice(1)
if(/^[a-f0-9]{24}$/.test(site)){
  const script=document.createElement('script')
  script.src='/static/tracker.js'
  script.dataset.site=site
  script.onload=()=>{
    if(!window.bzTrack){
      info.textContent='Сбор данных отключён настройками приватности браузера.'
      return
    }
    button.disabled=false
    info.textContent='Нажмите «Начать», чтобы вызвать событие start.'
  }
  script.onerror=()=>{info.textContent='Не удалось загрузить счётчик.'}
  document.head.append(script)
  let started=false
  button.onclick=async()=>{
    button.disabled=true
    const event=started?'form_sent':'start'
    const ok=await window.bzTrack(event)
    if(!ok){
      info.textContent='Событие не принято. Проверьте подключение и адрес сайта.'
      button.disabled=false
      return
    }
    if(!started){
      started=true
      button.textContent='Отправить тестовую заявку'
      info.textContent='Последний шаг вызовет событие form_sent.'
      button.disabled=false
    }else{
      button.hidden=true
      info.textContent='Событие принято. Вернитесь в Analytics и нажмите «Обновить».'
    }
  }
}else info.textContent='Откройте демосайт из панели Analytics.'
