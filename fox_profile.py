"""Public profile narrations, cached by public snapshot and voice."""
import hashlib,json,re,sqlite3,time
from contextlib import closing
from flask import request,Response,jsonify
import fox_ai as ai

def clean(value):
    value=re.sub(r'https?://\S+|\d{6,}|[\[\]<>\x00-\x1f]', '',str(value or ''))
    return value.strip()[:32]

def compose(facts):
    name,role,count,titles,comments,posts,days=facts
    slots={'{昵称}':name,'{身份}':role}
    if titles:
        slots['{作品}']='、'.join('《'+t+'》' for t in titles)
    if count:slots['{推荐数}']=str(count)
    if comments:slots['{评论数}']=str(comments)
    if posts:slots['{留言数}']=str(posts)
    if days:slots['{签到数}']=str(days)
    prompt="""你是小秋の垃圾桶的看板娘秋月雾雪。为首次来访的群友写一段口语化中文介绍，直接介绍主页主人，不要解释页面按钮。只用提供的占位符，必须包含{昵称}和{身份}，身份指本站身份。有{作品}一定说推荐过{作品}，可以再选一项站内活动。签到是累计而非连续，评论留言是发出的。不要自行写数字、推测性别职业性格或夸大贡献。缺少活动就只打招呼。不写标题、情绪标签或括号说明。只输出两三句，最多70字。占位符原样保留。"""
    status,raw=ai.complete([{'role':'user','content':prompt+'可用占位符：'+'、'.join(slots)}])
    if status!=200 or not raw:raise ValueError('model')
    raw=re.sub(r'^\[[a-z]+\]\s*','',raw.strip())
    required=['{昵称}','{身份}']+(['{作品}'] if titles else [])
    if (not all(x in raw for x in required) or len(raw)>100 or re.search(r'[0-9<>\[\]]|https?:|连续|职业|活跃度',raw)
            or set(re.findall(r'\{[^}]*\}',raw))-slots.keys()):
        raw='这是{昵称}的主页，本站的{身份}就在这里啦！'+('推荐过{作品}，要不要看看？' if titles else '来打个招呼吧！')
    return re.sub(r'\{[^}]*\}',lambda m:slots[m[0]],raw)

def cached(key,kind,make):
    with closing(sqlite3.connect(ai.STATE/'profiles.db',timeout=3)) as db:
        db.execute('CREATE TABLE IF NOT EXISTS intro(k TEXT PRIMARY KEY,ts INTEGER,val BLOB)')
        db.execute('CREATE TABLE IF NOT EXISTS spend(ts INTEGER,kind TEXT)')
        now=int(time.time())
        with db:
            db.execute('BEGIN IMMEDIATE')
            row=db.execute('SELECT val FROM intro WHERE k=?',(key,)).fetchone()
            if row:return row[0]
            db.execute('DELETE FROM spend WHERE ts<?',(now-86400,))
            db.execute('DELETE FROM intro WHERE ts<?',(now-30*86400,))
            if db.execute('SELECT count(*) FROM spend WHERE kind=?',(kind,)).fetchone()[0]>=100:
                raise RuntimeError('quota')
            db.execute('INSERT INTO spend VALUES(?,?)',(now,kind))
        val=make()
        if not val:raise ValueError('empty')
        with db:db.execute('INSERT OR REPLACE INTO intro VALUES(?,?,?)',(key,now,val))
        return val

def register(app,profile):
    @app.post('/api/fox/profile/<int:uid>')
    def intro(uid):
        if request.headers.get('Origin') not in ai.ORIGINS or request.headers.get('X-Fox-Chat')!='1':
            return '',403
        if not 0<uid<2147483648 or not request.is_json or not 0<(request.content_length or 0)<512:return '',400
        data=request.get_json(silent=True)
        if not isinstance(data,dict):return '',400
        voice=data.get('voice')
        if voice is not None and voice not in ('new','original'):return '',400
        facts=profile(uid,guide=True)
        key=hashlib.sha256(json.dumps([uid,facts]).encode()).hexdigest()
        try:
            with ai.capacity() as free:
                if not free:return '',429
                text=cached(key,'text',lambda:compose(facts))
                rev=hashlib.sha256(text.encode()).hexdigest()
                if not voice:return jsonify(text=text,rev=rev)
                if data.get('rev')!=rev:return '',409
                clip=cached(key+rev+voice,'audio',lambda:ai.speak(text,'happy',voice)[1])
                return Response(clip,mimetype='audio/mpeg',headers={'Cache-Control':'private, no-store'})
        except Exception as exc:
            app.logger.warning('profile guide %s',type(exc).__name__)
            return '',503

