(()=>{
'use strict';
const inbox=document.getElementById('dm-entry');
const count=document.getElementById('site-online');
const summary=!!count || !!document.querySelector('[data-presence-profile]');
let timer,controller,last=null;
function paint(){
    if(inbox){
        inbox.hidden=!last?.logged_in;
        const badge=inbox.querySelector('b'), n=last?.unread||0;
        badge.hidden=!n;
        badge.textContent=n>99?'99+':n;
        inbox.setAttribute('aria-label',n?'我的私信，'+n+' 条未读':'我的私信');
    }
    if(!summary)return;
    if(count){
        count.hidden=!last;
        if(last)count.textContent=last.count+' 在线';
    }
    const ids=last && last.ids;
    const live=new Set(ids||[]);
    document.querySelectorAll('[data-presence-uid]').forEach(node=>{
        node.hidden=!ids;
        if(!ids)return;
        const online=live.has(Number(node.dataset.presenceUid));
        const label=online?(last.labels?.[node.dataset.presenceUid]||'在线'):'离线';
        node.dataset.online=online?'yes':'no';
        node.title=online && label!=='在线'?'在线 · '+label:label;
        node.setAttribute('aria-label',node.title);
        if(node.hasAttribute('data-presence-profile') && node.textContent!==label)node.textContent=label;
    });
}
async function pulse(){
    clearTimeout(timer);
    if(document.hidden||controller)return;
    const current=new AbortController();
    controller=current;
    const timeout=setTimeout(()=>current.abort(),8000);
    let repeat=true;
    try{
        const res=await fetch('/api/presence'+(inbox?'?inbox=1&summary=1':summary?'?summary=1':''),{
            method:'POST',credentials:'same-origin',cache:'no-store',
            headers:{'X-Qiu-Presence':'1'},signal:current.signal
        });
        if(!res.ok)throw Error(res.status);
        const data=await res.json();
        if(controller!==current)return;
        repeat=summary||data.logged_in;
        last=data;paint();
    }catch{
        if(controller===current){last=null;paint()}
    }finally{
        clearTimeout(timeout);
        if(controller===current){
            controller=null;
            if(!document.hidden&&repeat)timer=setTimeout(pulse,30000);
        }
    }
}
function stop(){
    clearTimeout(timer);
    if(controller)controller.abort();
    controller=null;
    last=null;paint();
}
document.addEventListener('qiu:members',paint);
document.addEventListener('visibilitychange',()=>document.hidden?stop():pulse());
window.addEventListener('pagehide',stop);
window.addEventListener('pageshow',e=>{if(e.persisted)pulse()});
pulse();
})();
