// Keep the hand-written milestones available even without the GitHub snapshot.
(async () => {
  const create = (tag, text) => {
    const node = document.createElement(tag);
    if (text) node.textContent = text;
    return node;
  };
  try {
    const response = await fetch('/static/data/site-history.json', {cache:'no-store'});
    if (!response.ok) return;
    const {items} = await response.json();
    const months = new Map();
    for (const item of items) {
      if (!/^[a-f0-9]{40}$/.test(item.sha) || !/^\d{4}-\d\d-\d\d$/.test(item.date)) continue;
      const key = item.date.slice(0,7);
      if (!months.has(key)) months.set(key, []);
      months.get(key).push(item);
    }
    if (!months.size) return;
    const fragment = document.createDocumentFragment();
    for (const [key, entries] of [...months].sort(([a],[b]) => b.localeCompare(a))) {
      const details = create('details'), list = create('ol');
      details.open = !fragment.childElementCount;
      const summary = create('summary', key.slice(0,4)+' 年 '+Number(key.slice(5))+' 月');
      summary.append(create('small',entries.length+' 次提交'));
      details.append(summary,list);
      for (const {date,sha,title} of entries) {
        const row = create('li'), time = create('time',date.slice(5).replace('-',' / '));
        time.dateTime = date;
        const refs = create('div'), link = create('a',sha.slice(0,7));
        refs.className = 'revs';
        link.href = 'https://github.com/junxiang255/qiu_web/commit/'+sha;
        link.target = '_blank';
        link.rel = 'noopener';
        link.setAttribute('aria-label','查看提交 '+sha.slice(0,7));
        refs.append(link);
        row.append(time,create('h3',title),refs);
        list.append(row);
      }
      fragment.append(details);
    }
    const feed = document.getElementById('updates');
    feed.querySelector('.chronicle').append(fragment);
    feed.hidden = false;
  } catch {
    // A missing snapshot must not affect the static timeline.
  }
})();
