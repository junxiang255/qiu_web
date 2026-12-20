(() => {
  'use strict';
  const $ = id => document.getElementById(id);
  const main = document.querySelector('main'), box = $('history'), draft = $('draft');
  const token = document.querySelector('meta[name=csrf-token]').content;
  const el = (tag, text) => {
    const n = document.createElement(tag);
    if (text != null) n.textContent = text;
    return n;
  };
  function avatar(id) {
    const img = el('img');
    img.alt = '';
    img.src = '/avatar/' + id + '?v=2';
    img.onerror = () => { img.onerror = null; img.src = '/static/img/qun_avatar.jpg'; };
    return img;
  }
  const drafts = new Map(), sending = new Set();
  let people = [], current = null, all = false, timer, errorTimer, inboxSeq = 0;
  let initial = Number(new URLSearchParams(location.search).get('to'));
  function error(e) {
    $('error').textContent = e.message || '暂时无法连接，请稍后再试';
    $('error').hidden = false;
    clearTimeout(errorTimer);
    errorTimer = setTimeout(() => $('error').hidden = true, 3500);
  }
  async function api(path = '', form) {
    const res = await fetch('/api/dm' + path, {
      method: form ? 'POST' : 'GET', headers: {'X-CSRF-Token':token},
      body: form instanceof FormData ? form : form ? new URLSearchParams(form) : undefined,
      cache:'no-store', credentials:'same-origin', signal:AbortSignal.timeout(form instanceof FormData ? 60000 : 15000)
    });
    const data = await res.json().catch(() => null);
    if (res.status === 401 || (res.status === 403 && !data)) {
      document.body.replaceChildren();
      location.replace('/messages');
      throw Error('会话已失效');
    }
    if (res.status===413) throw Error('图片太大，请选择更小的文件');
    if (!res.ok || !data) throw Error(data?.error || '暂时无法加载，请稍后重试');
    return data;
  }

  function drawList() {
    const term = $('search').value.trim().toLowerCase();
    const rows = people.filter(p => term ? p.name.toLowerCase().includes(term) || String(p.id) === term.replace(/^0+/,'') : all || p.last || p.blocked);
    const unread = people.reduce((sum,p) => sum+p.unread,0);
    $('count').hidden = !unread;
    $('count').textContent = unread;
    document.title = (unread ? '('+unread+') ' : '') + '我的私信 · 小秋の垃圾桶';
    $('recent').setAttribute('aria-pressed', String(!all && !term));
    $('all').setAttribute('aria-pressed', String(all || !!term));
    const list = $('people'), focused = document.activeElement?.dataset.peer;
    list.replaceChildren();
    if (!rows.length) list.append(el('p',term ? '没有找到这位群友' : all ? '暂无其他群友' : '暂无私信，点「群友」开始聊天'));
    for (const p of rows) {
      const button = el('button'), info = el('div');
      button.dataset.peer = p.id;
      button.className = 'person';
      if (current?.id === p.id) button.setAttribute('aria-current','true');
      info.append(el('strong',p.name),el('time',p.time || ''),el('span',p.blocked ? '已屏蔽' : p.preview || 'UID '+String(p.id).padStart(5,'0')));
      if (p.unread) info.append(el('b',p.unread));
      button.append(avatar(p.id),info);
      button.onclick = () => open(p);
      list.append(button);
      if (focused === String(p.id)) button.focus({preventScroll:true});
    }
  }
  function mode(showAll) {
    all = showAll;
    $('search').value = '';
    $('people').scrollTop = 0;
    drawList();
  }
  $('search').oninput = drawList;
  $('recent').onclick = () => mode(false);
  $('new').onclick = $('start').onclick = $('all').onclick = () => { mode(true); $('search').focus(); };

  function controls() {
    if (!current) return;
    const n = Array.from(draft.value).length;
    $('length').textContent = n+' / 1000';
    $('length').classList.toggle('over',n>1000);
    $('block').textContent = current.blocked ? '解除屏蔽' : '屏蔽';
    draft.disabled = current.blocked;
    $('faces').disabled=$('photo').disabled=current.blocked||sending.has(current.id);
    if(current.blocked){ hidePanel(); if(viewer.open && pending)viewer.close(); }
    draft.placeholder = current.blocked ? '已屏蔽对方，解除后可继续聊天' : '写一条私信…';
    $('send').firstChild.textContent=sending.has(current.id)?'发送中':'发送';
    $('send').disabled = draft.disabled || !draft.value.trim() || n>1000 || sending.has(current.id);
  }
  const panel=$('picker'), viewer=$('lightbox');
  let catalog, pageIndex=0, pending, localURL;
  function hidePanel() {
    panel.hidden=true;
    $('faces').setAttribute('aria-expanded','false');
  }
  function renderStickers() {
    const key=$('find').value.trim().toLowerCase();
    const items=(catalog||[]).filter(s=>s.name.toLowerCase().includes(key));
    const last=Math.max(0,Math.ceil(items.length/12)-1);
    pageIndex=Math.min(last,Math.max(0,pageIndex));
    $('prev').disabled=!pageIndex;
    $('next').disabled=pageIndex===last;
    $('page').textContent=!catalog?'加载中…':items.length?(pageIndex+1)+' / '+(last+1)+' · '+items.length+' 个表情':'没有匹配的表情';
    $('stickers').replaceChildren();
    for (const item of items.slice(pageIndex*12,pageIndex*12+12)) {
      const b=el('button'), img=el('img');
      b.type='button'; b.title=img.alt=item.name;
      img.src=item.url;
      b.append(img);
      b.onclick=()=>{ hidePanel(); send({action:'send',sticker:item.name}); };
      $('stickers').append(b);
    }
  }
  $('prev').onclick=()=>{ pageIndex--; renderStickers(); };
  $('next').onclick=()=>{ pageIndex++; renderStickers(); };
  $('find').oninput=()=>{ pageIndex=0; renderStickers(); };
  $('find').onkeydown=e=>{ if(e.key==='Enter')e.preventDefault(); };
  $('faces').onclick=async()=>{
    if(!panel.hidden) return hidePanel();
    panel.hidden=false;
    $('faces').setAttribute('aria-expanded','true');
    if(catalog) return;
    renderStickers();
    try {
      const res=await fetch('/api/emoji');
      const {items}=await res.json();
      if(!items?.length)throw Error();
      catalog=items;
      if(!panel.hidden)renderStickers();
    } catch { hidePanel(); error(Error('暂时无法加载表情包')); }
  };
  document.addEventListener('pointerdown',e=>{
    if(!panel.contains(e.target) && !$('faces').contains(e.target)) hidePanel();
  });
  document.addEventListener('keydown',e=>{ if(e.key==='Escape')hidePanel(); });
  function preview(src,file) {
    hidePanel();
    pending=file;
    $('preview').src=src;
    $('target').textContent=file?'发给 '+$('peer').textContent:'';
    $('confirm').hidden=!file;
    $('close').textContent=file?'取消':'关闭';
    viewer.showModal();
  }
  viewer.onclose=()=>{
    $('preview').removeAttribute('src');
    if(localURL)URL.revokeObjectURL(localURL);
    localURL=pending=null;
  };
  $('close').onclick=()=>viewer.close();
  $('confirm').onclick=()=>{
    if(!pending)return;
    const data=new FormData();
    data.set('action','send');
    data.set('image',pending);
    viewer.close();
    send(data);
  };
  function choose(file) {
    if(!file||!current||$('photo').disabled||viewer.open)return;
    if(!/^image\/(jpeg|png|gif|webp)$/i.test(file.type)||file.size>8388608)
      return error(Error('请选择 8 MB 以内的 JPG、PNG、GIF 或 WebP 图片'));
    localURL=URL.createObjectURL(file);
    preview(localURL,file);
  }
  $('photo').onclick=()=>$('file').click();
  $('file').onchange=e=>{ choose(e.target.files[0]); e.target.value=''; };
  draft.onpaste=e=>{
    const file=e.clipboardData?.files[0];
    if(file){ e.preventDefault(); choose(file); }
  };

  function open(person) {
    hidePanel();
    if(viewer.open)viewer.close();
    if (current) drafts.set(current.id,draft.value);
    current = person ? {id:person.id, blocked:person.blocked, first:0, last:0, read:0} : null;
    main.classList.toggle('open',!!current);
    $('thread').hidden = !current;
    $('empty').hidden = !!current;
    $('log').replaceChildren();
    $('jump').hidden = $('older').hidden = $('first').hidden = true;
    draft.value = drafts.get(person?.id) || '';
    history.replaceState(null,'',person ? '/messages?to='+person.id : '/messages');
    drawList();
    if (!person) return;
    $('peer').href = '/u/'+person.id;
    $('peer').replaceChildren(avatar(person.id),el('span',person.name));
    controls();
    update(current).catch(error);
  }
  $('back').onclick = () => open(null);
  async function refresh() {
    const seq = ++inboxSeq;
    const data = await api();
    if (seq !== inboxSeq) return;
    const changed = JSON.stringify(people) !== JSON.stringify(data.people);
    people = data.people;
    if (initial) {
      const peer = people.find(p => p.id === initial);
      initial = 0;
      if (peer) { open(peer); return; }
      error(Error('无法与该账号私信'));
    }
    if (current) {
      const peer = people.find(p => p.id === current.id);
      if (!peer) { open(null); return; }
      current.blocked = peer.blocked;
      controls();
      if (peer.last > current.last) await update(current);
    }
    if (changed) drawList();
  }
  function message(m, id) {
    const row = el('div');
    row.className = m.mine ? 'line mine' : 'line';
    row.dataset.time = m.time;
    row.title = m.time;
    row.append(m.mine ? document.querySelector('.me img').cloneNode() : avatar(id));
    if(m.image){
      const b=el('button'),img=el('img');
      b.className='media';
      b.style.width=Math.min(m.width,245,240*m.width/m.height)+'px';
      img.style.aspectRatio=m.width+'/'+m.height;
      img.width=m.width; img.height=m.height;
      img.alt=m.text; img.loading='lazy'; img.src=m.image;
      b.onclick=()=>preview(m.image);
      b.append(img);
      row.append(b);
    } else row.append(el('p',m.text));
    return row;
  }
  function nearEnd() { return box.scrollHeight-box.clientHeight-box.scrollTop < 40; }
  async function mark(c) {
    if (!c || current!==c || !c.last || c.read>=c.last || c.marking || document.hidden || !nearEnd() || !box.clientHeight) return;
    c.marking = true;
    const through = c.last;
    try {
      await api('/'+c.id,{action:'read',through});
      c.read = through;
      if (c === current) await refresh();
    } catch(e) { error(e); }
    finally { c.marking = false; }
  }
  async function update(c, earlier=false) {
    if (!c || current!==c) return;
    if (c.loading) { c.again = true; return; }
    c.loading = true;
    try {
      const page = await api('/'+c.id+(earlier?'?before='+c.first:c.last?'?after='+c.last:''));
      if (c!==current) return;
      const pin = !c.last || nearEnd() || c.sent;
      const log = $('log'), height = box.scrollHeight, top = box.scrollTop;
      if (!c.last || earlier) $('older').hidden = !page.more;
      if (page.messages.length) {
        const rows = page.messages.map(m => message(m,c.id));
        if (!c.last || earlier) c.first = page.messages[0].id;
        if (earlier) log.prepend(...rows);
        else { c.last = page.messages.at(-1).id; log.append(...rows); }
        log.querySelectorAll('time').forEach(n=>n.remove());
        let prev;
        for (const node of log.querySelectorAll('.line')) {
          const stamp = node.dataset.time;
          if (stamp!==prev) node.before(el('time',stamp));
          prev = stamp;
        }
      }
      $('first').hidden = !!c.last;
      if (earlier) box.scrollTop = top+box.scrollHeight-height;
      else {
        if (pin) box.scrollTop = box.scrollHeight;
        $('jump').hidden = pin || nearEnd();
        c.sent = false;
        if (page.more && page.messages[0]?.id !== c.first) c.again = true;
        mark(c);
      }
    } finally {
      c.loading = false;
      if (c.again && c===current) { c.again = false; update(c).catch(error); }
    }
  }
  $('older').onclick = () => update(current,true).catch(error);
  $('jump').onclick = () => { box.scrollTop=box.scrollHeight; };
  box.onscroll = () => { if(nearEnd()){ $('jump').hidden=true; mark(current); } };
  $('block').onclick = async () => {
    const c=current;
    if (!c.blocked && !confirm('屏蔽后双方都不能继续发私信，已有消息会保留。确定屏蔽吗？')) return;
    try {
      await api('/'+c.id,{action:c.blocked?'unblock':'block'});
      await refresh();
    } catch(e) { error(e); }
  };
  draft.oninput = controls;
  draft.onkeydown = e => {
    if (e.key==='Enter' && !e.shiftKey && !e.isComposing && e.keyCode!==229 && !matchMedia('(pointer:coarse)').matches) {
      e.preventDefault();
      if (!$('send').disabled) draft.form.requestSubmit();
    }
  };
  draft.form.onsubmit = async e => {
    e.preventDefault();
    if (!current || $('send').disabled) return;
    send({action:'send',text:draft.value});
  };
  async function send(data) {
    if(!current || current.blocked || sending.has(current.id))return;
    const c=current, text=data.text;
    sending.add(c.id); controls();
    try {
      await api('/'+c.id,data);
      if (drafts.get(c.id)===text) drafts.delete(c.id);
      if (current?.id===c.id) {
        if (draft.value===text) draft.value='';
        current.sent=true;
        await update(current);
      }
      await refresh();
    } catch(e) { error(e); }
    finally { sending.delete(c.id); controls(); }
  };
  async function poll() {
    clearTimeout(timer);
    if (document.hidden) return;
    try { await refresh(); mark(current); } catch(e) { error(e); }
    clearTimeout(timer);
    if (!document.hidden) timer=setTimeout(poll,4500);
  }
  document.addEventListener('visibilitychange',poll);
  window.addEventListener('pageshow',e=>{ if(e.persisted) location.reload(); });
  poll();
})();
