"""Private text conversations. Never reuse public chat or send content to the guide."""
from datetime import datetime, timedelta
import secrets

from flask import Blueprint, abort, g, jsonify, redirect, render_template, request, session
from sqlalchemy import and_, or_, func


def register(app, db, User):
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

    def payload(m):
        return dict(id=m.id, mine=m.sender == g.user.id, text=m.body,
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
        if request.method == "POST":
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
            q = db.select(Message).where(or_(incoming, outgoing))
            if before:
                q = q.where(Message.id < before)
            if after:
                q = q.where(Message.id > after)
            rows = db.session.scalars(q.order_by(Message.id if after else Message.id.desc()).limit(41)).all()
            batch = rows[:40]
            if not after:
                batch.reverse()
            return jsonify(messages=[payload(m) for m in batch], more=len(rows) > 40)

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
            if not 1 <= len(body) <= 1000 or "\x00" in body:
                return jsonify(error="请输入 1 到 1000 字的消息"), 400
            if db.session.get(Block, (uid, peer)) or db.session.get(Block, (peer, uid)):
                return jsonify(error="目前无法向该用户发送私信"), 403
            recent = db.session.scalar(db.select(func.count()).select_from(Message).where(
                Message.sender == uid, Message.created > datetime.now() - timedelta(minutes=1)))
            if recent >= 30:
                return jsonify(error="发送太频繁，请稍后再试"), 429
            db.session.add(Message(sender=uid, recipient=peer, body=body))
        else:
            abort(400)
        db.session.commit()
        return jsonify(ok=True)

    app.register_blueprint(bp)
    return unread
