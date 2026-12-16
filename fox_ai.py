"""秋月雾雪对话。仅在服务端调用模型；限额库不保存消息。"""
import fcntl
import json
import sqlite3
import time
from contextlib import closing, contextmanager
from http.client import HTTPSConnection
from pathlib import Path

from flask import g, jsonify, request

STATE = Path('/var/lib/qiu-fox')
KEY = Path('/etc/qiu-web/fox.key')
ORIGINS = {'https://www.xn--rubbish-o27ow52hy3g.xyz', 'https://xn--rubbish-o27ow52hy3g.xyz'}


@contextmanager
def capacity():
    for index in range(2):
        with (STATE / f'slot{index}').open('a') as lock:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                continue
            yield True
            return
    yield False


def reserve(uid):
    now = int(time.time())
    with closing(sqlite3.connect(STATE / 'limits.db', timeout=2)) as db, db:
        db.execute('BEGIN IMMEDIATE')
        db.execute('CREATE TABLE IF NOT EXISTS calls(uid INTEGER, ts INTEGER)')
        db.execute('DELETE FROM calls WHERE ts <= ?', (now-86400,))
        total, daily, minute = db.execute(
            'SELECT count(*), count(CASE WHEN uid=? THEN 1 END), '
            'count(CASE WHEN uid=? AND ts>? THEN 1 END) FROM calls',
            (uid, uid, now-60)).fetchone()
        if total >= 300 or daily >= 30:
            return '24 小时内的对话额度已用完，请稍后再试。'
        if minute >= 5:
            return '每分钟最多发送 5 条，请稍等一下。'
        db.execute('INSERT INTO calls VALUES (?,?)', (uid, now))


NAV_PROMPT = """你是小秋の垃圾桶的看板娘秋月雾雪。正常聊天直接用中文回答。
仅当用户希望你带路或打开本站页面时，单独输出 JSON 对象 {"kind":"work","name":"hanser"}。
kind 可为 work（作品推荐中的作品标题）、profile（群友昵称）、page（页面名）。
页面名仅限：首页、作品推荐、画家专区、二创专区、聊天室、留言板、签到、本周乐色王、开发人员、全部入口。
例如“想瞅瞅群友安利的 hanser，带个路呗”是 work；“去留言的地方”是 page 留言板。
只提及、询问、否定、指代不明时不导航。禁止输出操作命令或链接，不执行签到、删除、发帖等操作。"""


def nav_hint(reply):
    try:
        nav = json.loads(reply)
    except (ValueError, RecursionError):
        return None
    if not isinstance(nav, dict) or nav.get('kind') not in ('work', 'profile', 'page'):
        return None
    name = nav.get('name')
    if not isinstance(name, str) or not 1 <= len(name.strip()) <= 100 or not name.isprintable():
        return None
    return {'kind': nav['kind'], 'name': name.strip()}




def complete(messages):
    messages = [dict(role="system", content=NAV_PROMPT)] + messages
    token = KEY.read_text(encoding='ascii').strip()
    if not token:
        raise ValueError()
    payload = json.dumps(dict(model='deepseek-flash', messages=messages,
                              thinking={'type':'enabled'}, reasoning_effort='low', max_tokens=512,
                              stream=False)).encode()
    with closing(HTTPSConnection('api.deepseek.com', timeout=18)) as client:
        client.request('POST','/chat/completions',payload,
                       {'Content-Type':'application/json','Authorization':'Bearer '+token})
        res = client.getresponse()
        if res.status != 200:
            return res.status, None
        text = json.loads(res.read(131072))['choices'][0]['message']['content'].strip()
        if not text or token in text:
            raise ValueError()
        return 200, text[:2000]


def register(app):
    @app.post('/api/fox/chat')
    def fox_chat():
        def send(code, text, **extra):
            response = jsonify(**({'reply':text, **extra} if code==200 else {'error':text}))
            response.headers['Cache-Control']='private, no-store'
            return response, code
        if not g.user:
            return send(401, '请先登录后再聊天。')
        if not g.user.is_active or g.user.status != 'active':
            return send(403, '当前账号暂不可用。')
        if (request.headers.get('Origin') not in ORIGINS or
                request.headers.get('X-Fox-Chat') != '1' or
                request.headers.get('Sec-Fetch-Site','same-origin') != 'same-origin'):
            return send(403, '请从本站打开聊天。')
        if not request.is_json or not request.content_length or request.content_length>32768:
            return send(400, '请求格式或大小不正确。')
        data = request.get_json(silent=True)
        turns = data.get('messages') if isinstance(data,dict) else None
        if not isinstance(turns,list) or len(turns) not in (1,3,5,7):
            return send(400,'请重新开始对话。')
        messages=[]
        for i, line in enumerate(turns):
            if not isinstance(line,str) or not line.strip() or len(line)>(2000 if i%2 else 500):
                return send(400,'每条消息请填写 1 至 500 字。')
            messages.append(dict(role='assistant' if i%2 else 'user',content=line.strip()))
        try:
            with capacity() as free:
                if not free:
                    return send(429,'正在回复其他群友，稍等一下再发。')
                limit = reserve(g.user.id)
                if limit:
                    return send(429,limit)
                status, reply = complete(messages)
            if reply:
                nav = nav_hint(reply)
                if nav:
                    return send(200, '要我带你去这里吗？', navigation=nav)
                return send(200,reply)
            app.logger.warning('fox chat: provider HTTP %s',status)
        except Exception as exc:
            app.logger.warning('fox chat: %s',type(exc).__name__)
        return send(503,'暂时没有收到回复，请稍后再试。')
