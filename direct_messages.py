"""Private conversations. Never reuse public chat or send content to the guide."""
from datetime import datetime, timedelta
from io import BytesIO
import secrets

from flask import Blueprint, Response, abort, g, jsonify, redirect, render_template, request, session
from sqlalchemy import and_, or_, func
from sqlalchemy.dialects.mysql import MEDIUMBLOB

MAX_UPLOAD = 8 * 1024 * 1024


def normalize(file):
    # Rebuild raster data without filenames, EXIF, GPS or other input metadata.
    from PIL import Image, ImageOps
    raw = file.read(MAX_UPLOAD + 1)
    if len(raw) > MAX_UPLOAD:
        raise ValueError
    with Image.open(BytesIO(raw), formats=["JPEG", "PNG", "GIF", "WEBP"]) as src:
        if src.width * src.height > 16000000 or max(src.size) > 10000:
            raise ValueError
        frames, times = [], []
        for i in range(121):
            try:
                src.seek(i)
            except EOFError:
                break
            if i >= 120 or (i+1)*src.width*src.height > 24000000:
                raise ValueError
            frame = ImageOps.exif_transpose(src).convert("RGBA")
            frame.thumbnail((1920, 1920))
            frame.info.clear()
            frames.append(frame)
            times.append(max(20, min(10000, int(src.info.get("duration", 100)))))
        buf = BytesIO()
        options = dict(save_all=True, append_images=frames[1:], duration=times, loop=0) if len(frames)>1 else {}
        frames[0].save(buf, "WEBP", quality=86, method=2, **options)
        if buf.tell() > 3*1024*1024:
            raise ValueError
        return (buf.getvalue(), *frames[0].size)


def register(app, db, User, stickers):
    bp = Blueprint("dm", __name__)

    def member_id():
        return db.Column(db.Integer, db.ForeignKey("user.id", ondelete="CASCADE"), nullable=False)

    class Message(db.Model):
        __tablename__ = "direct_message"
        id = db.Column(db.Integer, primary_key=True)
        sender = member_id()
        recipient = member_id()
        body = db.Column(db.Text, nullable=False)
        created = db.Column(db.DateTime, nullable=False, default=datetime.now)
        seen = db.Column(db.Boolean, nullable=False, default=False)
        __table_args__ = (
            db.Index("dm_pair", "sender", "recipient", "id"),
            db.Index("dm_inbox", "recipient", "seen", "sender"),
            db.Index("dm_recent", "sender", "created"),
        )

    class Media(db.Model):
        __tablename__ = "direct_media"
        message_id = db.Column(db.Integer, db.ForeignKey("direct_message.id", ondelete="CASCADE"), primary_key=True)
        sticker = db.Column(db.String(128))
        data = db.Column(db.LargeBinary().with_variant(MEDIUMBLOB(), "mysql"))
        size = db.Column(db.Integer, nullable=False, default=0)
        width = db.Column(db.Integer, nullable=False)
        height = db.Column(db.Integer, nullable=False)

    class Block(db.Model):
        __tablename__ = "direct_block"
        owner = member_id()
        peer = member_id()
        __table_args__ = (db.PrimaryKeyConstraint("owner", "peer"),
                          db.Index("dm_block_peer", "peer"))

    @bp.before_request
    def authorize():
        u = g.user
        if not u or not u.is_active or u.status != "active":
            if request.endpoint == "dm.page":
                return redirect("/login")
            abort(401)
        if request.endpoint != "dm.page":
            if request.headers.get("Sec-Fetch-Site", "same-origin") != "same-origin":
                abort(403)
            if request.endpoint == "dm.picture":
                return
            if (request.content_length or 0) > MAX_UPLOAD + 65536:
                abort(413)
            token = request.headers.get("X-CSRF-Token", "")
            if not token or not token.isascii() or not secrets.compare_digest(token, session.get("_csrf", "")):
                abort(403)

    @bp.after_request
    def private(response):
        response.headers["Cache-Control"] = "private, no-store"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["X-Robots-Tag"] = "noindex"
        return response

    @bp.get("/messages")
    def page():
        return render_template("messages.html")

    def unread(uid):
        return db.session.scalar(db.select(func.count()).select_from(Message).join(
            User, Message.sender == User.id).where(User.status == "active", User.is_active.is_(True),
            Message.recipient == uid, Message.seen.is_(False)))

    @bp.get("/api/dm/image/<int:mid>")
    def picture(mid):
        if not 0 < mid < 2**31:
            abort(404)
        data = db.session.scalar(db.select(Media.data).join(Message).where(
            Media.message_id == mid, or_(Message.recipient == g.user.id, Message.sender == g.user.id)))
        if not data:
            abort(404)
        return Response(data, mimetype="image/webp", headers={
            "X-Content-Type-Options": "nosniff", "Cross-Origin-Resource-Policy": "same-origin"})

    def payload(m, sticker, width, height):
        image = None
        if width:
            if not sticker:
                image = "/api/dm/image/" + str(m.id)
            elif sticker in stickers:
                image = "/static/emoji/" + stickers[sticker]
        return dict(id=m.id, mine=m.sender == g.user.id, text=m.body, image=image, sticker=sticker, width=width, height=height,
                    time=m.created.strftime("%Y-%m-%d %H:%M"))

    @bp.get("/api/dm")
    def inbox():
        uid = g.user.id
        # One latest row per conversation; don't load entire histories.
        edges = db.union_all(
            db.select(Message.recipient.label("peer"), Message.id).where(Message.sender == uid),
            db.select(Message.sender.label("peer"), Message.id).where(Message.recipient == uid)
        ).subquery()
        latest = db.select(func.max(edges.c.id)).group_by(edges.c.peer)
        previews = {}
        for m in db.session.scalars(db.select(Message).where(Message.id.in_(latest))):
            previews[m.recipient if m.sender == uid else m.sender] = dict(
                last=m.id, preview=m.body[:70], time=m.created.strftime("%m-%d %H:%M"))
        counts = dict(db.session.execute(db.select(Message.sender, func.count()).where(
            Message.recipient == uid, Message.seen.is_(False)).group_by(Message.sender)).all())
        blocked = set(db.session.scalars(db.select(Block.peer).where(Block.owner == uid)))
        people = []
        for u in db.session.scalars(db.select(User).where(
                User.id != uid, User.status == "active", User.is_active.is_(True))):
            people.append(dict(id=u.id, name=u.display_name, blocked=u.id in blocked,
                               unread=counts.get(u.id, 0), **previews.get(u.id, {})))
        people.sort(key=lambda p: (-p.get("last", 0), p["id"]))
        return jsonify(people=people)

    @bp.route("/api/dm/<int:peer>", methods=["GET", "POST"])
    def conversation(peer):
        uid = g.user.id
        if not 0 < peer < 2**31 or peer == uid:
            abort(400)
        query = db.select(User.id).where(User.id.in_([uid, peer]), User.status == "active",
                                         User.is_active.is_(True)).order_by(User.id)
        attachment = None
        if request.method == "POST":
            if request.form.get("action") == "send":
                sticker = request.form.get("sticker")
                if sticker is not None:
                    if sticker not in stickers or request.files:
                        abort(400)
                    attachment = Media(sticker=sticker, width=98, height=98)
                elif request.files:
                    if "image" not in request.files:
                        abort(400)
                    attachment = Media()
            # Serialize sends/blocks and the sender's rate check in a stable lock order.
            query = query.with_for_update()
        if len(db.session.scalars(query).all()) != 2:
            abort(404)
        incoming = and_(Message.sender == peer, Message.recipient == uid)
        outgoing = and_(Message.sender == uid, Message.recipient == peer)
        if request.method == "GET":
            before = request.args.get("before", 0, type=int)
            after = request.args.get("after", 0, type=int)
            if not 0 <= before < 2**31 or not 0 <= after < 2**31 or (after and before):
                abort(400)
            q = db.select(Message, Media.sticker, Media.width, Media.height).outerjoin(Media).where(or_(incoming, outgoing))
            if before:
                q = q.where(Message.id < before)
            if after:
                q = q.where(Message.id > after)
            rows = db.session.execute(q.order_by(Message.id if after else Message.id.desc()).limit(41)).all()
            batch = rows[:40]
            if not after:
                batch.reverse()
            return jsonify(messages=[payload(*m) for m in batch], more=len(rows) > 40)

        action = request.form.get("action")
        if action == "read":
            through = request.form.get("through", type=int)
            if not through or not 0 < through < 2**31:
                abort(400)
            db.session.execute(db.update(Message).where(
                incoming, Message.id <= through, Message.seen.is_(False)).values(seen=True))
        elif action in ("block", "unblock"):
            rule = db.session.get(Block, (uid, peer))
            if rule is None and action == "block":
                db.session.add(Block(owner=uid, peer=peer))
            elif rule and action == "unblock":
                db.session.delete(rule)
        elif action == "send":
            body = request.form.get("text", "").strip()
            if attachment:
                body = "[表情包] " + attachment.sticker if attachment.sticker else "[图片]"
            if not 1 <= len(body) <= 1000 or "\x00" in body:
                return jsonify(error="请输入 1 到 1000 字的消息"), 400
            if db.session.get(Block, (uid, peer)) or db.session.get(Block, (peer, uid)):
                return jsonify(error="目前无法向该用户发送私信"), 403
            recent = db.session.scalar(db.select(func.count()).select_from(Message).where(
                Message.sender == uid, Message.created > datetime.now() - timedelta(minutes=1)))
            if recent >= 30:
                return jsonify(error="发送太频繁，请稍后再试"), 429
            if attachment and not attachment.sticker:
                used = db.session.scalar(db.select(func.sum(Media.size)).join(Message).where(
                    Message.sender == uid, Message.created > datetime.now() - timedelta(days=1))) or 0
                if used >= 30*1024*1024:
                    return jsonify(error="24 小时图片额度已用完，请稍后再试"), 429
                try:
                    attachment.data, attachment.width, attachment.height = normalize(request.files["image"])
                except Exception:
                    return jsonify(error="图片无法读取或尺寸过大，请换一张较小的图片"), 400
                attachment.size = len(attachment.data)
                if used + attachment.size > 30*1024*1024:
                    return jsonify(error="超过 24 小时图片额度（30 MB）"), 429
            message = Message(sender=uid, recipient=peer, body=body)
            db.session.add(message)
            if attachment:
                db.session.flush()
                attachment.message_id = message.id
                db.session.add(attachment)
        else:
            abort(400)
        db.session.commit()
        return jsonify(ok=True)

    app.register_blueprint(bp)
    return unread
