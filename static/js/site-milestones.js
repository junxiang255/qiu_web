// Preserve the curated entries. Build links only from validated commit IDs.
(async () => {
  const root = document.querySelector('#history .chronicle');
  const make = (tag, text) => {
    const node = document.createElement(tag);
    if (text) node.textContent = text;
    return node;
  };
  try {
    const response = await fetch('/static/data/site-milestones.json', {cache:'no-store'});
    if (!response.ok) return;
    const days = await response.json();
    const months = new Map([...root.querySelectorAll('details')].map(d =>
      [d.querySelector('time').dateTime.slice(0,7), d]));
    for (const date of Object.keys(days).sort()) {
      if (!/^\d{4}-\d\d-\d\d$/.test(date)) continue;
      for (const {title,desc,refs} of days[date].events) {
        if (!refs.length || !refs.every(id => /^[a-f0-9]{40}$/.test(id))) continue;
        const row = make('li'), time = make('time',date.slice(5).replace('-',' / '));
        time.dateTime = date;
        const body = make('div'), heading = make('h3',title);
        heading.append(make('small','DeepSeek 生成'));
        body.append(heading,make('p',desc));
        const links = make('div');
        links.className = 'revs';
        for (const id of refs) {
          const a = make('a',id.slice(0,7));
          a.href = 'https://github.com/junxiang255/qiu_web/commit/'+id;
          a.target = '_blank';
          a.rel = 'noopener';
          links.append(a);
        }
        row.append(time,body,links);
        const key = date.slice(0,7);
        if (!months.has(key)) {
          const group = make('details');
          const summary = make('summary',key.slice(0,4)+' 年 '+Number(key.slice(5))+' 月');
          summary.append(make('small'));
          group.append(summary,make('ol'));
          if (root.firstElementChild) root.firstElementChild.open=false;
          group.open=true;
          root.prepend(group);
          months.set(key,group);
        }
        const group = months.get(key), list = group.querySelector('ol');
        list.prepend(row);
        group.querySelector('summary small').textContent = list.childElementCount+' 个里程碑';
      }
    }
  } catch {
    // The original milestones remain available offline.
  }
})();
