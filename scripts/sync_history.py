"""Run every 10 minutes as the site user. Only publishes public main-branch titles."""
from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import re
import tempfile
from urllib.request import Request, urlopen

BASE = '9670023f9bde0c81006062cb6430bbc84f3c2dc0'
OUT = Path(__file__).resolve().parents[1] / 'static/data/site-history.json'
CST = timezone(timedelta(hours=8))


def fetch(ref):
    if ref != 'main' and not re.fullmatch('[0-9a-f]{40}', ref):
        raise ValueError('Invalid revision')
    url = 'https://api.github.com/repos/junxiang255/qiu_web/commits?sha=' + ref + '&per_page=100'
    with urlopen(Request(url, headers={'User-Agent': 'qiu-web-history'}), timeout=15) as response:
        return json.load(response)


def sync(path=OUT):
    cache = json.loads(path.read_text('utf-8')) if path.exists() else {'head': BASE, 'items': []}
    page = fetch('main')
    head = ref = page[0]['sha']
    if head == cache['head']:
        return
    items = []
    for _ in range(12):
        by_id = {c['sha']: c for c in page}
        while ref in by_id and ref not in (BASE, cache['head']):
            row = by_id[ref]
            commit = row['commit']
            parents = row['parents']
            title = commit['message'].strip().splitlines()
            if len(parents) == 1 and title and re.fullmatch('[0-9a-f]{40}', ref):
                stamp = datetime.fromisoformat(commit['committer']['date'].replace('Z', '+00:00'))
                items.append(dict(sha=ref, date=stamp.astimezone(CST).date().isoformat(), title=title[0][:180]))
            ref = parents[0]['sha']
        if ref == cache['head']:
            items.extend(cache['items'])
            break
        if ref == BASE:
            break
        page = fetch(ref)
    else:
        raise RuntimeError('Missing history anchor; preserving previous snapshot')
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile('w', encoding='utf-8', dir=path.parent, delete=False) as f:
        tmp = Path(f.name)
        json.dump(dict(head=head, items=items), f, ensure_ascii=False)
    try:
        tmp.chmod(0o644)
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


if __name__ == '__main__':
    sync()
