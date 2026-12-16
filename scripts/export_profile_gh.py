"""Refresh the public GitHub calendar. Run hourly; keep last good snapshot on failure."""
import json, os, tempfile, sys
from datetime import date, timedelta
from pathlib import Path
from html.parser import HTMLParser
from urllib.request import Request, urlopen
import re

LOGIN = "junxiang255"
OUTPUT = Path(__file__).resolve().parents[1] / "static/data/profile-junxiang255.json"

class Calendar(HTMLParser):
    def __init__(self):
        super().__init__()
        self.grid, self.counts = {}, {}
        self.tip = None

    def handle_starttag(self, tag, attrs):
        d = dict(attrs)
        if tag == 'td' and d.get('data-date') and 'data-level' in d:
            self.grid[d['id']] = (date.fromisoformat(d['data-date']), int(d['data-level']))
        if tag == 'tool-tip':
            self.tip = d.get('for')

    def handle_endtag(self, tag):
        if tag == 'tool-tip':
            self.tip = None

    def handle_data(self, text):
        if self.tip:
            match = re.match(r'\s*(No|[\d,]+) contributions? on ', text)
            if match:
                raw = match[1]
                self.counts[self.tip] = 0 if raw == 'No' else int(raw.replace(',', ''))

def parse(html):
    parser = Calendar()
    parser.feed(html)
    rows = sorted((day, parser.counts[key], level) for key,(day,level) in parser.grid.items())
    if not 365 <= len(rows) <= 371 or rows[0][0].weekday()!=6:
        raise ValueError('Unexpected calendar range')
    for i,(day,n,level) in enumerate(rows):
        if day!=rows[0][0]+timedelta(days=i) or not 0<=level<=4 or bool(n)!=bool(level):
            raise ValueError('Invalid calendar day')
    return dict(login=LOGIN, start=rows[0][0].isoformat(), days=[[n,level] for _,n,level in rows])

def refresh():
    req = Request('https://github.com/users/'+LOGIN+'/contributions',
                  headers={'Accept-Language':'en-US','User-Agent':'qiu-web-profile/1.0'})
    with urlopen(req,timeout=18) as response:
        data = parse(response.read(3000000).decode())
    if OUTPUT.exists() and json.loads(OUTPUT.read_text())==data:
        return
    with tempfile.NamedTemporaryFile(dir=OUTPUT.parent, delete=False,mode='w') as out:
        json.dump(data,out,separators=(',',':'))
    os.chmod(out.name,0o644)
    os.replace(out.name,OUTPUT)

if __name__ == '__main__':
    refresh()
