/* 小秋の垃圾桶 · 春日白狐 | local artwork, no remote dependencies */
(() => {
  'use strict';
  if (window.top !== window.self || document.querySelector('qiu-fox')) return;
  const host=document.createElement('qiu-fox');
  const root=host.attachShadow({mode:'open'});
  const sprite='/static/img/qiu-fox-v1.webp', pref='qiu.fox.folded.v1';
  const read=k=>{try{return localStorage.getItem(k)==='1'}catch{return false}};
  const media=matchMedia('(prefers-reduced-motion: reduce)');
  const icon=d=>'<svg width="17" height="17" viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="2.3" stroke-linecap="round" stroke-linejoin="round"><path d="'+d+'"/></svg>';
  root.innerHTML=`<style>
    :host{all:initial;position:fixed;display:block;z-index:5;right:max(4px,env(safe-area-inset-right));bottom:max(12px,env(safe-area-inset-bottom));width:min(clamp(116px,10.7vw,186px),31vh);font:500 14px/1.6 system-ui,"PingFang SC","Microsoft YaHei",sans-serif;color:#193c64;pointer-events:none;user-select:none;-webkit-user-select:none;isolation:isolate}
    *{box-sizing:border-box}
    [hidden],:host([hidden]){display:none!important}
    button{font:inherit;cursor:pointer;color:inherit;border:none;padding:0;background:none;pointer-events:auto;-webkit-tap-highlight-color:transparent}
    button:focus-visible{outline:3px solid #126edf;outline-offset:3px}
    .stage{position:relative;filter:drop-shadow(0 4px 5px #1d42752e)}
    .stage:before{content:"";position:absolute;bottom:-2%;left:21%;width:51%;height:5%;border-radius:50%;background:radial-gradient(ellipse,#34426f4f,transparent 70%)}
    .figure{display:block;width:100%;aspect-ratio:2/3;position:relative;touch-action:none;clip-path:polygon(28% 0,72% 0,70% 29%,83% 30%,94% 42%,89% 61%,66% 70%,52% 70%,51% 100%,36% 100%,32% 69%,11% 66%,8% 54%,22% 36%,25% 22%);cursor:grab}
    .figure:active{cursor:grabbing}
    .figure:focus-visible{outline:none;filter:drop-shadow(0 0 3px #1976fa) drop-shadow(0 0 2px white)}
    canvas{width:100%;height:100%;display:block;transform-origin:45% 97%;pointer-events:none;animation:breathe 4.4s ease-in-out infinite}
    @keyframes breathe{0%,100%{transform:rotate(-.55deg) scaleY(.993)}50%{transform:rotate(.62deg) scaleY(1.007)}}
    :host([still]) canvas{animation:none}
    .fold,.mini{display:grid;place-items:center;position:absolute;right:0;top:0;border:1px solid #d7e5fa;color:#497399;border-radius:50%;width:30px;height:30px;background:#fffffff2;box-shadow:0 2px 8px #20456d15}
    .fold:hover,.mini:hover{background:#eaf5ff;color:#076eda}
    .mini{position:relative;width:48px;height:48px;background:#fdf6fa;border:2px solid white;box-shadow:0 3px 12px #26426736}
    .mini span{display:block;width:100%;height:100%;border-radius:50%;background:linear-gradient(145deg,#ffe7ef,#d2eaff)}
    .mini span:before{content:"";display:block;width:100%;height:100%;border-radius:50%;background:url("${sprite}") 49% 2% / 220% auto no-repeat}
    .mini:after{content:"";position:absolute;bottom:1px;right:0;background:#fc7f9e;border:2px solid white;width:8px;height:8px;border-radius:50%}
    :host([folded]){width:48px;right:max(12px,env(safe-area-inset-right))}
    .note{position:absolute;bottom:calc(100% + 8px);right:0;display:flex;align-items:center;gap:8px;max-width:calc(100vw - 20px);width:max-content;padding:10px 14px;font-size:14px;color:#25476b;letter-spacing:.02em;line-height:1.6;background:#fff;border:1px solid #eedde9;border-radius:18px 18px 5px 18px;box-shadow:0 5px 19px #2948731a;pointer-events:none}
    .note:before{content:"✦";color:#ff829c;font-size:17px}
    .note span{max-width:min(16em,70vw);white-space:normal;text-wrap:pretty}
    .note.under{bottom:auto;top:calc(100% + 6px)}
    :host([chat]){bottom:max(155px,24vh)}
    @media(max-width:1100px){:host{width:108px}}
    @media(max-width:760px),(max-height:520px){:host{width:80px;right:max(3px,env(safe-area-inset-right));bottom:max(8px,env(safe-area-inset-bottom))}.fold{right:-1px;top:-9px;width:28px;height:28px}.note{font-size:13px;bottom:calc(100% + 16px)}}
    @media print{ :host{display:none!important} }
  </style>
  <div class="stage">
    <button class="figure" type="button" aria-label="和小秋打招呼，可拖动立绘" title="点点狐耳、衣袖或尾巴，也可以拖动我"><canvas width="384" height="576" aria-hidden="true"></canvas></button>
    <button class="fold" type="button" title="收起小秋" aria-label="收起小秋">${icon('M5 12h14')}</button>
  </div>
  <button class="mini" type="button" title="唤醒小秋" aria-label="展开小秋" hidden><span></span></button>
  <div class="note" hidden role="status" aria-live="polite"><span></span></div>`;
  const $=s=>root.querySelector(s), stage=$('.stage'),figure=$('.figure'),fold=$('.fold'),mini=$('.mini'),note=$('.note');
  const canvas=$('canvas'),ctx=canvas.getContext('2d'),img=new Image();
  if(!ctx)return;
  const w=canvas.width,h=canvas.height;
  const lid=document.createElement('canvas');lid.width=w;lid.height=h;
  const eye=lid.getContext('2d');
  let quiet=false, folded=read(pref), raf=0,blinkTimer,noteTimer,blink=false;
  let look=0,target=0,drag=null,moved=false,pose='',start=-2000,last=0;
  const counts={head:0,body:0,tail:0};
  const clamp=(x,a,b)=>Math.max(a,Math.min(b,x)),active=()=>!quiet&&!folded&&!host.hidden&&!document.hidden;
  // Draw a second expression over the eye area only, in the artist's original coordinates.
  function closed(){
    eye.drawImage(img,0,0,w,h);
    eye.save();eye.scale(w/1024,h/1536);
    const eyes=[[463,286,-.09],[563,275,-.1]];
    for(const [x,y,a] of eyes){
      eye.save();eye.translate(x,y);eye.rotate(a);
      const g=eye.createLinearGradient(0,-22,0,27);
      g.addColorStop(0,'#ffd8d4');g.addColorStop(1,'#ffdfdd');
      eye.fillStyle=g;eye.beginPath();eye.ellipse(0,0,30,21,0,0,Math.PI*2);eye.fill();
      eye.strokeStyle='#69343e';eye.lineWidth=5;eye.lineCap='round';
      eye.beginPath();eye.moveTo(-23,4);eye.quadraticCurveTo(0,-14,22,4);eye.stroke();eye.restore()
    }
    eye.restore()
  }
  // Moving strips keep the feet planted while the head follows the cursor.
  function draw(t){
    const age=quiet?9999:t-start;
    const f=clamp(age/850,0,1),pulse=Math.sin(Math.PI*f);
    const src=blink||((pose==='head'||pose==='tail')&&age>60&&age<480)?lid:img;
    const nod=pose==='head'?pulse*6:0, wave=pose==='tail'?Math.sin(4*Math.PI*f)*pulse:0;
    ctx.clearRect(0,0,w,h);
    if(Math.abs(look)<.005&&age>850){ctx.drawImage(src,0,0,w,h);return}
    const ratio=src.width/w;
    for(let y=0;y<h;y+=4){
      const v=y/h,up=clamp((.63-v)*2.7,0,1);
      const dx=look*up*8+nod*up+Math.sin(f*Math.PI*3)*pulse*clamp((.15-v)*9,0,1)*7;
      const tail=clamp(1-Math.abs(v-.4)*4,0,1);
      const split=Math.round(w*(.66+Math.max(0,v-.43)*.56)),dy=pose==='body'?pulse*-7*up:0;
      const bend=pose==='body'?(1-clamp((.63-(y+4)/h)*2.7,0,1))*7*pulse-(dy+7*pulse):0;
      if(wave&&tail){
        ctx.drawImage(src,0,y*ratio,split*ratio,4*ratio,dx,y,split,4);
        ctx.drawImage(src,split*ratio,y*ratio,(w-split)*ratio,4*ratio,dx+split-.5,y,w-split+wave*tail*17,4)
      }else ctx.drawImage(src,0,y*ratio,src.width,4*ratio,dx,y+dy,w,4+Math.max(0,bend)+.35)
    }
  }
  function animate(t){
    raf=0;
    if(!active())return;
    if(t-last>=31){
      last=t;look+=(target-look)*.23;
      if(Math.abs(look-target)<.005)look=target;
      draw(t)
    }
    if(look!==target||last-start<880)raf=requestAnimationFrame(animate)
  }
  function wake(){if(!raf&&active())raf=requestAnimationFrame(animate)}
  function planBlink(){
    clearTimeout(blinkTimer);blink=false;
    if(!active())return;
    blinkTimer=setTimeout(()=>{
      if(!active())return;
      blink=true;draw(performance.now());
      blinkTimer=setTimeout(()=>{blink=false;draw(performance.now());planBlink()},135)
    },3200+Math.random()*3200)
  }
  function sync(){
    quiet=media.matches||read('qiu.hero.still')||!!document.querySelector('.hero.still');
    host.toggleAttribute('still',quiet);
    look=target=0;start=-2000;planBlink();draw(performance.now())
  }
  function hideNote(){clearTimeout(noteTimer);note.hidden=true}
  function placeNote(){
    if(note.hidden)return;
    note.style.transform='none';
    note.classList.toggle('under',host.getBoundingClientRect().top<note.offsetHeight+20);
    const b=note.getBoundingClientRect();
    note.style.transform='translateX('+(Math.max(0,8-b.left)-Math.max(0,b.right-innerWidth+8))+'px)'
  }
  function say(message){
    hideNote();$('.note span').textContent=message;note.hidden=false;placeNote();
    noteTimer=setTimeout(hideNote,3800)
  }
  function react(e){
    if(moved&&e.detail){moved=false;return}
    const r=figure.getBoundingClientRect(),u=(e.clientX-r.left)/r.width,v=(e.clientY-r.top)/r.height;
    const part=!e.detail?'body':v<.255?'head':u>.665&&v<.64?'tail':'body';
    const messages={
      head:['耳朵会痒啦！','再摸一下，就只许一下哦。','嘘，听见花瓣落下的声音了吗？'],
      tail:['这是狐狸尾巴，才不是猫尾巴呢！','尾巴借你当枕头，五分钟哦。','蓬松度检查，合格！'],
      body:['你好呀，我是小秋！送你一朵樱花。','最近有什么好玩的 Galgame 吗？','今天的第一首歌，想听什么？','去留言板写一句今天的心情吧。']
    };
    const list=messages[part];say(list[counts[part]++%list.length]);
    if(!active())return;
    pose=part;start=performance.now();wake();
    stage.getAnimations().forEach(a=>a.cancel());
    stage.animate([{transform:'translateY(0)'},{transform:'translateY(-6px) rotate(-2deg)',offset:.32},{transform:'translateY(0)'}],{duration:460,easing:'ease-out'})
  }
  function reset(){host.style.left=host.style.top=host.style.bottom=host.style.right='';hideNote()}
  function toggle(v,action){
    folded=v;reset();host.toggleAttribute('folded',v);stage.hidden=v;mini.hidden=!v;sync();
    if(action){
      try{localStorage.setItem(pref,v?'1':'0')}catch{}
      (v?mini:figure).focus({preventScroll:true});
      if(!v)say('我回来啦！')
    }
  }
  function init(){
    closed();host.toggleAttribute('chat',!!document.querySelector('.room #sendBtn'));
    document.body.append(host);toggle(folded,false);
    fold.onclick=()=>toggle(true,true);mini.onclick=()=>toggle(false,true);figure.onclick=react;
    figure.onpointerdown=e=>{
      if(!e.isPrimary||e.button!==0)return;
      const b=host.getBoundingClientRect();
      drag={id:e.pointerId,x:e.clientX,y:e.clientY,b};moved=false;
      figure.setPointerCapture(e.pointerId)
    };
    figure.onpointermove=e=>{
      if(!drag||drag.id!==e.pointerId)return;
      const dx=e.clientX-drag.x,dy=e.clientY-drag.y,b=drag.b;
      if(!moved&&Math.hypot(dx,dy)<7)return;
      moved=true;hideNote();
      Object.assign(host.style,{right:'auto',bottom:'auto',left:clamp(b.x+dx,3,innerWidth-b.width-4)+'px',top:clamp(b.y+dy,12,innerHeight-b.height-5)+'px'})
    };
    figure.onlostpointercapture=()=>{drag=null};
    addEventListener('pointermove',e=>{
      if(e.pointerType!=='mouse'||!active()||drag)return;
      const b=host.getBoundingClientRect();
      target=clamp((e.clientX-b.x-b.width*.5)/440,-1,1);
      if(Math.abs(target-look)>.01)wake()
    },{passive:true});
    document.addEventListener('pointerleave',()=>{target=0;wake()});
    document.addEventListener('keydown',e=>{if(e.key==='Escape'&&!note.hidden)hideNote()});
    addEventListener('resize',reset,{passive:true});
    document.addEventListener('visibilitychange',sync);
    media.addEventListener('change',sync);
    const hero=document.querySelector('.hero');
    if(hero)new MutationObserver(sync).observe(hero,{attributes:true,attributeFilter:['class']});
    addEventListener('storage',e=>{if(e.key===pref)toggle(read(pref),false);if(e.key==='qiu.hero.still')sync()});
    function avoid(){
      host.hidden=!!document.querySelector('dialog[open],:fullscreen,input:focus,textarea:focus,[contenteditable="true"]:focus,select:focus');
      sync()
    }
    document.addEventListener('focusin',avoid);document.addEventListener('focusout',()=>setTimeout(avoid,0));
    document.addEventListener('fullscreenchange',avoid);
    document.querySelectorAll('dialog').forEach(d=>new MutationObserver(avoid).observe(d,{attributes:true,attributeFilter:['open']}));
    avoid()
  }
  img.onload=init;img.decoding='async';img.fetchPriority='low';img.src=sprite;
})();
