import os
import re
import json
import uuid
import time
import secrets
import bili_oauth as bili
from functools import wraps
from pathlib import Path

from flask import *
import pymysql
from flask_cors import CORS
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy.orm import Mapped, mapped_column, DeclarativeBase
from sqlalchemy import MetaData, Integer, String, UniqueConstraint
from sqlalchemy import Text, Boolean, DateTime, Date, func
from datetime import datetime, timedelta, date
import random
from flask_migrate import Migrate
from werkzeug.security import generate_password_hash, check_password_hash
from sqlalchemy import Text
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.exc import IntegrityError
from sqlalchemy.dialects.mysql import MEDIUMTEXT

from config import DB_CONFIG, SECRET_KEY, SQLALCHEMY_DATABASE_URI
BASE_DIR   = Path("/www/wwwroot/qiu_web")      # 站点根目录
IMAGE_SUB  = "recworksimg"                     # 图片子目录名
UPLOAD_DIR = BASE_DIR / IMAGE_SUB              # 图片落盘位置
URL_PREFIX = "/" + IMAGE_SUB                   # 图片访问前缀,必须与子目录同名
app = Flask(__name__)
app.json.ensure_ascii = False
CORS(app)
app.secret_key = SECRET_KEY

# 登录状态保持 30 天。不加这几行的话 Flask 发的是会话级 cookie，
# 浏览器一关就掉登录。
app.config["PERMANENT_SESSION_LIFETIME"] = timedelta(days=7)   # 原来 30 天太长
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
app.config["SESSION_COOKIE_SECURE"] = True                      # 全站 HTTPS

# 登录失败限流：同一个 IP + 用户名，5 次锁 15 分钟
LOGIN_MAX_FAILS = 5
LOGIN_LOCK_MINUTES = 15
_login_fails = {}       # (ip, username) -> [失败次数, 最后失败时间]


@app.after_request
def add_security_headers(resp):
    """补齐基础安全响应头。"""
    resp.headers.setdefault("X-Content-Type-Options", "nosniff")
    resp.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
    resp.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    resp.headers.setdefault(
        "Permissions-Policy", "geolocation=(), microphone=(), camera=()"
    )
    # 站点有内联 <script>/<style> 和 q.qlogo.cn 头像，这里用宽松但能挡外域脚本的策略
    # 仅在使用 URL.createObjectURL 预览本地图片的表单允许 blob 图片。
    preview_pages = {"art_upload", "fanwork_upload", "manager_wallpaper", "recworks_new", "recworks_edit"}
    preview_src = "blob: " if request.endpoint in preview_pages else ""
    # 只在 B 站账号页允许加载公开头像，不放开其他图床路径或脚本来源。
    avatar_src = ""
    if request.endpoint == "bili_page":
        avatar_src = "".join(f"https://i{i}.hdslb.com/bfs/face/ " for i in range(3))
    resp.headers.setdefault(
        "Content-Security-Policy",
        "default-src 'self'; media-src 'self' blob:; "
        f"img-src 'self' data: {preview_src}{avatar_src}https://q.qlogo.cn https://www.clarity.ms; "
        "script-src 'self' 'unsafe-inline' https://www.clarity.ms https://scripts.clarity.ms; "
        "style-src 'self' 'unsafe-inline'; "
        "font-src 'self' data:; "
        "connect-src 'self' https://www.clarity.ms https://*.clarity.ms; "
        "frame-ancestors 'self'",
    )
    return resp
app.config['SQLALCHEMY_DATABASE_URI'] = SQLALCHEMY_DATABASE_URI
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
UPLOAD_DIR = Path("/www/wwwroot/qiu_web/recworksimg")
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
URL_PREFIX = "/recworksimg"

# 画家专区：画作图片单独一个目录，原图大，上限放宽到 20MB
ART_MAX_BYTES = 20 * 1024 * 1024
ART_DIR = Path("/www/wwwroot/qiu_web/artimg")
ART_DIR.mkdir(parents=True, exist_ok=True)
ART_URL_PREFIX = "/artimg"

# 单张图片上限，与 manager.html 前端的 5MB 校验保持一致
MAX_BYTES = 5 * 1024 * 1024

_SAFE_RE = re.compile(r"[^\w-]+")


def build_business_stem(qq_name: str, work_name: str) -> str:
    """昵称 + 作品名 -> 人类可读的文件名主干，顺手去掉路径分隔符之类的危险字符。"""
    parts = []
    for raw in (qq_name, work_name):
        s = _SAFE_RE.sub("_", (raw or "").strip()).strip("_")[:40].strip("_")
        if s:
            parts.append(s)
    return "_".join(parts) or "recworks"


def unique_link(tmp: Path, upload_dir: Path, stem: str, ext: str) -> str:
    """把临时文件落成不重名的最终文件，返回文件名（不含目录）。"""
    n = 1
    while True:
        name = f"{stem}{ext}" if n == 1 else f"{stem}_{n}{ext}"
        target = Path(upload_dir) / name
        try:
            # O_CREAT|O_EXCL：并发同时上传同一个名字时，只有一个能建成
            fd = os.open(target, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o644)
        except FileExistsError:
            n += 1
            continue
        os.close(fd)
        os.replace(tmp, target)
        return name


_MAGIC: list[tuple[bytes, str, str]] = [
    (b"\xff\xd8\xff", "image/jpeg", ".jpg"),
    (b"\x89PNG\r\n\x1a\n", "image/png", ".png"),
    (b"GIF87a", "image/gif", ".gif"),
    (b"GIF89a", "image/gif", ".gif"),
]
def sniff_image(head: bytes) -> tuple[str, str] | None:
    """返回 (mime, ext);认不出返回 None。"""
    for sig, mime, ext in _MAGIC:
        if head.startswith(sig):
            return mime, ext
    # WebP: RIFF....WEBP
    if len(head) >= 12 and head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        return "image/webp", ".webp"
    return None
class Bass (DeclarativeBase):
    metadata = MetaData(naming_convention={
        # ix = index，索引
        "ix": "ix_%(column_0_label)s",
        # uq = unique，唯一索引
        "uq": "uq_%(table_name)s_%(column_0_name)s",
        # ck = check，检查约束
        "ck": "ck_%(table_name)s_%(constraint_name)s",
        # fk = foreign key，外键约束
        "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
        # pk = primary key，主键约束
        "pk": "pk_%(table_name)s"
    })


 
db = SQLAlchemy(app=app , model_class=Bass)
migrate = Migrate(app,db)

class Ranking(db.Model):
    __tablename__='ranking'
    id:Mapped[int]=mapped_column(Integer,primary_key=True,autoincrement=True)
    top1_qqid:Mapped[str]=mapped_column(String(255),nullable=True)
    top1_name:Mapped[str]=mapped_column(String(255),nullable=True)
    top2_qqid:Mapped[str]=mapped_column(String(255),nullable=True)
    top2_name:Mapped[str]=mapped_column(String(255),nullable=True)
    top3_qqid:Mapped[str]=mapped_column(String(255),nullable=True)
    top3_name:Mapped[str]=mapped_column(String(255),nullable=True)

"""这个是作品推荐MySQL"""
class recWorks(db.Model):

    __tablename__='rec_Works'
    # (QQ号, 作品名) 唯一：同一个人的同一个作品只能推荐一次。
    # 应用层还会先查一遍给出友好提示，这条索引负责并发下的兜底。
    __table_args__ = (
        UniqueConstraint("rw_qq_id", "rw_work_name", name="uq_rec_Works_qq_work"),
    )
    id:Mapped[int]=mapped_column(Integer,primary_key=True,autoincrement=True)
    rw_qq_id:Mapped[str | None]=mapped_column("rw_qq_id",String(255),nullable=True)
    rw_qq_name:Mapped[str | None]=mapped_column("rw_qq_name",String(255),nullable=True)
    rw_work_name:Mapped[str| None]=mapped_column("rw_work_name",String(255),nullable=True)
    rw_recwork:Mapped[str] = mapped_column( "rw_recwork", Text().with_variant(MEDIUMTEXT, "mysql"), nullable=False) 
    rw_img_path:Mapped[str | None]=mapped_column("rw_img_Path",String(500),nullable=True)
    rw_tag:Mapped[str | None]=mapped_column("rw_tag",String(120),nullable=True)
    rw_gal_url:Mapped[str | None]=mapped_column("rw_gal_url",String(500),nullable=True)
    rw_links:Mapped[str | None]=mapped_column("rw_links",Text().with_variant(MEDIUMTEXT,"mysql"),nullable=True)
    pinned:Mapped[bool]=mapped_column(Boolean,nullable=False,default=False,server_default="0")
 
    def __init__(self,qq_id: str | None = None, qq_name: str | None = None,
                 work_name: str | None = None, recwork: str = "",
                 img_path: str | None = None, tag: str | None = None):
        self.rw_qq_id = qq_id
        self.rw_qq_name = qq_name
        self.rw_work_name = work_name
        self.rw_recwork = recwork
        self.rw_img_path = img_path
        self.rw_tag = tag

    def __repr__(self) -> str:
        return f"<RecWorks id={self.id} qq={self.rw_qq_id}>"





def login_required(func):
    @wraps(func)
    def inner(*args, **kwargs):
        if g.user:
            return func(*args, **kwargs)
        return redirect("/login")
    return inner


def admin_required(func):
    """在 login_required 之上再加一层管理员校验。"""
    @wraps(func)
    def inner(*args,**kwargs):
        if not g.user:
            return redirect(url_for("login"))
        if not g.user.is_admin:
            flash("这个操作需要管理员权限", "error")
            return redirect(url_for("home"))
        return func(*args,**kwargs)
    return inner


@app.route("/manager/recWorks", methods=["POST"])
@admin_required
def recWorks_get():
    qq_id     = (request.form.get("rw_qq_id") or "").strip()
    qq_name   = (request.form.get("rw_qq_name") or "").strip()
    work_name = (request.form.get("rw_work_name") or "").strip()
    recwork   = (request.form.get("rw_recwork") or "").strip()
    tag       = normalize_tags(request.form.get("rw_tag"))

    # ---- 1. 去重前置 ----
    dup = db.session.query(recWorks.id).filter_by(
        rw_qq_id=qq_id, rw_work_name=work_name
    ).first()
    if dup is not None:
        flash("你已经推荐过这个作品了", "warning")
        return redirect(url_for("manager"))

    # ---- 2. 图片校验 ----
    f = request.files.get("rw_img_path")
    if f is None or not f.filename:
        flash("请选择图片", "error")
        return redirect(url_for("manager"))

    head = f.stream.read(64)
    f.stream.seek(0)
    sniffed = sniff_image(head)
    if sniffed is None:
        flash("不是有效的图片(仅支持 jpg/png/gif/webp)", "error")
        return redirect(url_for("manager"))

    mime, ext = sniffed

    # ---- 3. 大小 ----
    f.stream.seek(0, os.SEEK_END)
    size = f.stream.tell()
    f.stream.seek(0)
    if size <= 0:
        flash("图片是空文件", "error")
        return redirect(url_for("manager"))
    if size > MAX_BYTES:
        flash(f"图片不能超过 {MAX_BYTES // 1048576}MB", "error")
        return redirect(url_for("manager"))

    # ---- 4. 落盘 ----
    stem = build_business_stem(qq_name, work_name)
    tmp = UPLOAD_DIR / f".upload-{uuid.uuid4().hex}.part"
    try:
        f.save(tmp)
        name = unique_link(tmp, UPLOAD_DIR, stem, ext)
    except Exception:
        tmp.unlink(missing_ok=True)
        app.logger.exception("保存图片失败")
        flash("图片保存失败,请稍后重试", "error")
        return redirect(url_for("manager"))

    # ---- 5. 入库 ----
    row = recWorks(
        qq_id=qq_id,
        qq_name=qq_name,
        work_name=work_name,
        recwork=recwork,
        img_path=name,
        tag=tag,
    )
    row.rw_links = parse_links(request.form)
    try:
        db.session.add(row)
        # 推荐人如果注册过账号，给 TA +50 经验
        author_user = db.session.scalar(db.select(User).where(User.qq_id == qq_id))
        bonus = ""
        if author_user is not None:
            author_user.add_exp(50)
            author_user.catchup_cards = int(author_user.catchup_cards or 0) + 1
            bonus = "，推荐人 +50 经验 +1 张补签卡"
        db.session.commit()
        flash("推荐成功" + bonus, "success")
    except IntegrityError:
        db.session.rollback()
        (UPLOAD_DIR / name).unlink(missing_ok=True)
        flash("你已经推荐过这个作品了", "warning")
    except Exception:
        db.session.rollback()
        (UPLOAD_DIR / name).unlink(missing_ok=True)
        app.logger.exception("插入 recWorks 失败")
        flash("保存失败,请稍后重试", "error")

    else:
        if not sync_recworks_json():
            flash("推荐已保存，前台列表将在定时刷新后更新，无需重复提交。", "warning")
        return redirect(url_for("recworks_admin"))
    return redirect(url_for("manager"))


def sync_recworks_json():
    """增删改之后立刻刷新一次前端 JSON。

    失败不影响主流程 —— cron 每 2 分钟还会兜一次。
    """
    try:
        import subprocess
        import sys
        script = os.path.join(str(BASE_DIR), "scripts", "export_recworks.py")
        # uWSGI 下 sys.executable 可能指向服务程序，而非 Python。
        python = Path(sys.prefix) / "bin" / "python3"
        subprocess.run([str(python) if python.is_file() else sys.executable, script], capture_output=True,
                       timeout=20, check=True)
        return True
    except Exception:
        app.logger.warning("刷新 recworks.json 失败", exc_info=True)
        return False


@app.route("/manager/recWorks", methods=["GET"])
@admin_required
def recworks_admin():
    """推荐管理：列出全部推荐，可勾选批量删除。"""
    items = db.session.scalars(
        db.select(recWorks).order_by(recWorks.id.desc())
    ).all()
    return render_template("recworks_admin.html", items=items)


@app.post("/manager/recWorks/delete")
@admin_required
def recworks_delete():
    ids = [int(x) for x in request.form.getlist("ids") if x.isdigit()]
    if not ids:
        flash("没有选中任何推荐", "warning")
        return redirect(url_for("recworks_admin"))

    rows = db.session.scalars(
        db.select(recWorks).where(recWorks.id.in_(ids))
    ).all()

    removed_img = 0
    for row in rows:
        if row.rw_img_path:
            target = UPLOAD_DIR / row.rw_img_path
            try:
                if target.exists():
                    target.unlink()
                    removed_img += 1
            except OSError:
                app.logger.warning("删除图片失败: %s", target)
        db.session.delete(row)
    db.session.commit()

    sync_recworks_json()
    flash("已删除 %d 条推荐（连带 %d 张图片）" % (len(rows), removed_img), "success")
    return redirect(url_for("recworks_admin"))


@app.route("/manager/recWorks/edit/<int:rid>", methods=["GET", "POST"])
@admin_required
def recworks_edit(rid):
    """编辑单条推荐：昵称、作品名、正文，图片可选替换。"""
    row = db.session.get(recWorks, rid)
    if row is None:
        flash("这条推荐不存在，可能已被删除", "warning")
        return redirect(url_for("recworks_admin"))

    if request.method == "GET":
        return render_template("recworks_edit.html", item=row,
                               links=load_links(row), link_kinds=LINK_KINDS)

    qq_id = (request.form.get("rw_qq_id") or "").strip()
    qq_name = (request.form.get("rw_qq_name") or "").strip()
    work_name = (request.form.get("rw_work_name") or "").strip()
    recwork = (request.form.get("rw_recwork") or "").strip()
    tag = normalize_tags(request.form.get("rw_tag"))

    if not (qq_id and qq_name and work_name and recwork):
        flash("QQ 号、昵称、作品标题、推荐内容都不能为空", "error")
        return redirect(url_for("recworks_edit", rid=rid))
    if not qq_id.isdigit():
        flash("QQ 号只能是数字", "error")
        return redirect(url_for("recworks_edit", rid=rid))

    # ---- 可选替换图片 ----
    new_name = None
    f = request.files.get("rw_img_path")
    if f is not None and f.filename:
        head = f.stream.read(64)
        f.stream.seek(0)
        sniffed = sniff_image(head)
        if sniffed is None:
            flash("不是有效的图片(仅支持 jpg/png/gif/webp)", "error")
            return redirect(url_for("recworks_edit", rid=rid))
        mime, ext = sniffed

        f.stream.seek(0, os.SEEK_END)
        size = f.stream.tell()
        f.stream.seek(0)
        if size <= 0:
            flash("图片是空文件", "error")
            return redirect(url_for("recworks_edit", rid=rid))
        if size > MAX_BYTES:
            flash("图片不能超过 %dMB" % (MAX_BYTES // 1048576), "error")
            return redirect(url_for("recworks_edit", rid=rid))

        stem = build_business_stem(qq_name, work_name)
        tmp = UPLOAD_DIR / (".upload-%s.part" % uuid.uuid4().hex)
        try:
            f.save(tmp)
            new_name = unique_link(tmp, UPLOAD_DIR, stem, ext)
        except Exception:
            tmp.unlink(missing_ok=True)
            app.logger.exception("保存图片失败")
            flash("图片保存失败,请稍后重试", "error")
            return redirect(url_for("recworks_edit", rid=rid))

    old_name = row.rw_img_path
    row.rw_qq_id = qq_id
    row.rw_qq_name = qq_name
    row.rw_work_name = work_name
    row.rw_recwork = recwork
    row.rw_tag = tag
    row.rw_links = parse_links(request.form)
    if new_name:
        row.rw_img_path = new_name

    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        if new_name:
            (UPLOAD_DIR / new_name).unlink(missing_ok=True)
        flash("已经有相同的（QQ 号 + 作品名）推荐了", "warning")
        return redirect(url_for("recworks_edit", rid=rid))
    except Exception:
        db.session.rollback()
        if new_name:
            (UPLOAD_DIR / new_name).unlink(missing_ok=True)
        app.logger.exception("更新 recWorks 失败")
        flash("保存失败,请稍后重试", "error")
        return redirect(url_for("recworks_edit", rid=rid))

    # 换了图就把旧的清掉，不留孤儿文件
    if new_name and old_name and old_name != new_name:
        try:
            (UPLOAD_DIR / old_name).unlink(missing_ok=True)
        except OSError:
            app.logger.warning("删除旧图片失败: %s", old_name)

    sync_recworks_json()
    flash("已保存修改", "success")
    return redirect(url_for("recworks_admin"))


@app.post("/manager/recWorks/<int:rid>/pin")
@admin_required
def recworks_pin(rid):
    """置顶 / 取消置顶。"""
    row = db.session.get(recWorks, rid)
    if row is None:
        return jsonify(ok=False, msg="这条推荐不存在"), 404

    row.pinned = not bool(row.pinned)
    db.session.commit()
    sync_recworks_json()

    return jsonify(ok=True, pinned=bool(row.pinned))


# 网站开发者：这些 QQ 在后台会被额外标一个「开发者」标签
DEVELOPER_QQS = {"2847407092"}

# ---- 邮件（注册验证码发到 <QQ号>@qq.com） ----
SMTP_HOST = os.environ.get("QIU_SMTP_HOST", "smtp.qq.com")
SMTP_PORT = int(os.environ.get("QIU_SMTP_PORT", "465"))
SMTP_USER = os.environ.get("QIU_SMTP_USER", "")
SMTP_PASS = os.environ.get("QIU_SMTP_PASS", "")
MAIL_FROM_NAME = os.environ.get("QIU_MAIL_FROM_NAME", "小秋の垃圾桶")
MAIL_ENABLED = bool(SMTP_USER and SMTP_PASS)
CODE_TTL_MINUTES = 10
CODE_COOLDOWN_SECONDS = 60
# 同一个验证码最多试 5 次，超过作废（防 6 位数字穷举）
CODE_MAX_ATTEMPTS = 5
# 同一 IP 每小时最多请求多少次验证码
CODE_IP_HOURLY_LIMIT = 10


def send_register_mail(to_addr, code):
    """发送注册邮件，保留纯文本备选正文，返回 (是否成功, 错误信息)。"""
    if not MAIL_ENABLED:
        return False, "邮件服务未配置"
    import smtplib
    from email.message import EmailMessage
    from email.utils import formataddr, make_msgid

    msg = EmailMessage()
    msg["From"] = formataddr((MAIL_FROM_NAME, SMTP_USER))
    msg["To"] = to_addr
    msg["Subject"] = "【小秋の垃圾桶】注册验证码"
    msg.set_content(
        f"你的注册验证码是：{code}，{CODE_TTL_MINUTES} 分钟内有效。\n\n"
        "请勿将验证码告诉任何人。如果不是你本人申请注册，请忽略这封邮件。"
    )
    try:
        image = Path(app.static_folder, "img", "wuxue-mail.png").read_bytes()
    except OSError:
        image = None
    try:
        cid = make_msgid(domain="qiu.invalid") if image else None
        html = render_template("register_mail.html", code=code, minutes=CODE_TTL_MINUTES,
                               mascot=cid[1:-1] if cid else None)
        msg.add_alternative(html, subtype="html")
        if image:
            msg.get_payload()[-1].add_related(image, maintype="image", subtype="png",
                                              cid=cid, disposition="inline")
    except Exception:
        app.logger.warning("注册邮件排版失败，保留纯文本正文", exc_info=True)

    try:
        with smtplib.SMTP_SSL(SMTP_HOST, SMTP_PORT, timeout=20) as s:
            s.login(SMTP_USER, SMTP_PASS)
            s.send_message(msg)
        return True, ""
    except Exception as exc:
        app.logger.warning("发送邮件到 %s 失败: %s", to_addr, exc)
        return False, str(exc)


class EmailCode(db.Model):
    """注册邮箱验证码：发给 <QQ号>@qq.com，用来证明这个 QQ 号是他的。"""
    __tablename__ = 'email_code'
    id:Mapped[int]=mapped_column(Integer,primary_key=True,autoincrement=True)
    qq_id:Mapped[str]=mapped_column(String(20),nullable=False,index=True)
    email:Mapped[str]=mapped_column(String(120),nullable=False)
    code:Mapped[str]=mapped_column(String(10),nullable=False)
    status:Mapped[str]=mapped_column(String(20),nullable=False,default="pending")
    tries:Mapped[int]=mapped_column(Integer,nullable=False,default=0)
    expires_at:Mapped[datetime|None]=mapped_column(DateTime,nullable=True)
    attempts:Mapped[int]=mapped_column(Integer,nullable=False,default=0,server_default="0")
    ip:Mapped[str|None]=mapped_column(String(64),nullable=True,index=True)
    created_at:Mapped[datetime|None]=mapped_column(DateTime,nullable=True,default=datetime.now)

    def __repr__(self) -> str:
        return f"<EmailCode {self.qq_id} {self.status}>"


class GroupMember(db.Model):
    """群成员白名单：只有在这里面的 QQ 号才能注册。

    由 scripts/sync_group_members.py 从群成员列表同步进来。
    role 取腾讯的群身份：owner（群主）/ admin（管理员）/ member（成员）。
    """
    __tablename__ = 'group_member'
    id:Mapped[int]=mapped_column(Integer,primary_key=True,autoincrement=True)
    qq_id:Mapped[str]=mapped_column(String(20),unique=True,nullable=False)
    nickname:Mapped[str|None]=mapped_column(String(100),nullable=True)
    role:Mapped[str]=mapped_column(String(20),nullable=False,default="member")
    card:Mapped[str|None]=mapped_column(String(100),nullable=True)
    group_tag:Mapped[str|None]=mapped_column(String(50),nullable=True)
    synced_at:Mapped[datetime|None]=mapped_column(DateTime,nullable=True)
    created_at:Mapped[datetime|None]=mapped_column(DateTime,nullable=True,default=datetime.now)

    def __repr__(self) -> str:
        return f"<GroupMember {self.qq_id} {self.role}>"

    @property
    def role_label(self):
        return {"owner": "群主", "admin": "管理员", "member": "成员"}.get(self.role, self.role)

    @property
    def is_developer(self):
        return self.qq_id in DEVELOPER_QQS

    # ---- 等级 ----
    # 每 100 经验升一级，普通用户封顶 LV100，开发者可以到 LV255
    EXP_PER_LEVEL = 100
    LEVEL_CAP_NORMAL = 100
    LEVEL_CAP_DEV = 255

    @property
    def level(self) -> int:
        raw = int(self.exp or 0) // self.EXP_PER_LEVEL + 1
        cap = self.LEVEL_CAP_DEV if self.is_developer else self.LEVEL_CAP_NORMAL
        return max(1, min(raw, cap))

    @property
    def level_cap(self) -> int:
        return self.LEVEL_CAP_DEV if self.is_developer else self.LEVEL_CAP_NORMAL

    @property
    def level_exp_in(self) -> int:
        """当前等级内已积累的经验（0-99），满级时固定 0。"""
        if self.level >= self.level_cap:
            return 0
        return int(self.exp or 0) % self.EXP_PER_LEVEL

    @property
    def level_exp_need(self) -> int:
        return self.EXP_PER_LEVEL

    @property
    def level_percent(self) -> int:
        if self.level >= self.level_cap:
            return 100
        return int(self.level_exp_in * 100 / self.EXP_PER_LEVEL)

    @property
    def level_tier(self) -> str:
        """给前端上色用。"""
        lv = self.level
        if self.is_developer:
            return "dev"
        if lv >= 90:
            return "gold"
        if lv >= 60:
            return "purple"
        if lv >= 30:
            return "blue"
        if lv >= 10:
            return "green"
        return "gray"

    def add_exp(self, amount: int) -> int:
        """加经验，返回实际加了多少（封顶后不再增加）。"""
        if amount <= 0:
            return 0
        cap_exp = self.level_cap * self.EXP_PER_LEVEL
        cur = int(self.exp or 0)
        if cur >= cap_exp:
            return 0
        new_exp = min(cur + amount, cap_exp)
        gained = new_exp - cur
        self.exp = new_exp
        return gained


class WatchRoom(db.Model):
    """一起看：一个房间 = 一个 B 站视频 + 一群人 + 一条弹幕流。

    播放位置靠「基准秒数 + 基准时刻」算：在播时用 now - base_at 累加，
    暂停时就用 base_seconds。新进来的人拿 player_url 从当前秒数开始，
    天然对齐；已经在看的人如果漂了，前端提示点一下重新对齐。
    """
    __tablename__ = "watch_room"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(12), nullable=False, unique=True, index=True)
    bvid: Mapped[str] = mapped_column(String(20), nullable=False)
    title: Mapped[str | None] = mapped_column(String(120), nullable=True)
    owner_id: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    playing: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default="0")
    base_seconds: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    base_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True, default=datetime.now)

    @property
    def position(self) -> int:
        """现在应该播到第几秒。"""
        base = max(0, int(self.base_seconds or 0))
        if self.playing and self.base_at:
            delta = (datetime.now() - self.base_at).total_seconds()
            return max(0, base + int(delta))
        return base

    @property
    def player_url(self) -> str:
        """B 站官方播放器，t 参数从当前秒数开始。"""
        return (
            "https://player.bilibili.com/player.html"
            "?bvid=%s&page=1&t=%d&autoplay=%d&danmaku=0&high_quality=1"
            % (self.bvid, self.position, 1 if self.playing else 0)
        )

    @property
    def watch_url(self) -> str:
        return "/watch/" + self.code

    def __repr__(self) -> str:
        return f"<WatchRoom {self.code} {self.bvid}>"


class WatchMessage(db.Model):
    """房间里的评论。"""
    __tablename__ = "watch_message"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    room_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    user_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    name: Mapped[str] = mapped_column(String(50), nullable=False, default="")
    content: Mapped[str] = mapped_column(String(300), nullable=False)
    created_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True, default=datetime.now)


class WatchPresence(db.Model):
    """谁在房间里（每 10 秒一次心跳，30 秒没心跳算走）。"""
    __tablename__ = "watch_presence"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    room_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    key: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(50), nullable=False, default="")
    last_seen: Mapped[datetime | None] = mapped_column(DateTime, nullable=True, default=datetime.now)


class Commission(db.Model):
    """约稿：画师接稿的画风与价目。"""
    __tablename__ = "commission"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    artist_name: Mapped[str] = mapped_column(String(60), nullable=False)
    style_desc: Mapped[str | None] = mapped_column(String(200), nullable=True)
    contact: Mapped[str | None] = mapped_column(String(120), nullable=True)
    # 画师的 QQ 号：填了之后前台点画师名能直接弹 QQ
    qq_id: Mapped[str | None] = mapped_column("qq_id", String(20), nullable=True)
    # 价目：JSON 数组 [{"item": "全身", "price": "35"}, ...]
    prices: Mapped[str | None] = mapped_column(Text().with_variant(MEDIUMTEXT, "mysql"), nullable=True)
    img_path: Mapped[str | None] = mapped_column(String(255), nullable=True)
    thumb_path: Mapped[str | None] = mapped_column(String(255), nullable=True)
    # 样图：JSON 数组，存 artimg 里的文件名
    samples: Mapped[str | None] = mapped_column(Text().with_variant(MEDIUMTEXT, "mysql"), nullable=True)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="visible")
    pinned: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default="0")
    created_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True, default=datetime.now)

    @property
    def image_url(self):
        return "%s/%s" % (ART_URL_PREFIX, self.img_path) if self.img_path else ""

    @property
    def thumb_url(self):
        if self.thumb_path:
            return "%s/%s" % (ART_URL_PREFIX, self.thumb_path)
        return self.image_url or ""

    def sample_urls(self):
        """样图 URL 列表（封面不算在内）。"""
        if not self.samples:
            return []
        try:
            data = json.loads(self.samples)
            if isinstance(data, list):
                return ["%s/%s" % (ART_URL_PREFIX, n) for n in data if isinstance(n, str) and n]
        except Exception:
            pass
        return []

    def qq_link(self):
        """填了 QQ 就给一个能打开的聊天链接；没填返回空串。"""
        qq = (self.qq_id or "").strip()
        if not qq.isdigit():
            return ""
        return "https://wpa.qq.com/msgrd?v=3&uin=%s&site=qq&menu=yes" % qq

    def price_rows(self):
        """解析价目 JSON，坏数据当空。"""
        if not self.prices:
            return []
        try:
            data = json.loads(self.prices)
            if isinstance(data, list):
                return [d for d in data if isinstance(d, dict) and d.get("item")]
        except Exception:
            pass
        return []

    def __repr__(self) -> str:
        return f"<Commission {self.id} {self.artist_name}>"


class ArtComment(db.Model):
    """画作评论。"""
    __tablename__ = "art_comment"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    art_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    user_id: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="visible")
    created_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True, default=datetime.now)

    def __repr__(self) -> str:
        return f"<ArtComment {self.id} art={self.art_id}>"

class WorkLike(db.Model):
    """作品点赞（已停用，前端入口已移除；表先留着，需要时可恢复）。"""
    __tablename__ = 'work_like'
    id:Mapped[int]=mapped_column(Integer,primary_key=True,autoincrement=True)
    work_id:Mapped[int]=mapped_column(Integer,nullable=False,index=True)
    ip:Mapped[str]=mapped_column(String(64),nullable=False)
    user_id:Mapped[int|None]=mapped_column(Integer,nullable=True)
    created_at:Mapped[datetime|None]=mapped_column(DateTime,nullable=True,default=datetime.now)

    __table_args__ = (
        UniqueConstraint("work_id", "ip", name="uq_work_like_work_ip"),
    )


# ============ 作品外链（多链接） ============
# 预设的快捷标签：kind 决定前端按钮配色
LINK_KINDS = {
    "touchgal": "TouchGal",
    "bilibili": "哔哩哔哩",
    "steam": "Steam",
    "bangumi": "Bangumi",
    "other": "链接",
}


def parse_links(form):
    """从表单读出链接数组 -> JSON 字符串（没链接返回 None）。

    表单字段：link_kind[] / link_label[] / link_url[]（三组等长）
    """
    kinds = form.getlist("link_kind[]")
    labels = form.getlist("link_label[]")
    urls = form.getlist("link_url[]")
    n = max(len(kinds), len(labels), len(urls))

    out = []
    for i in range(n):
        kind = (kinds[i] if i < len(kinds) else "other").strip() or "other"
        label = (labels[i] if i < len(labels) else "").strip()
        url = (urls[i] if i < len(urls) else "").strip()
        if not url:
            continue
        if not url.lower().startswith(("http://", "https://")):
            url = "https://" + url
        if not label:
            label = LINK_KINDS.get(kind, "链接")
        out.append({"kind": kind, "label": label[:40], "url": url[:500]})

    if not out:
        return None
    return json.dumps(out, ensure_ascii=False)


def load_links(row):
    """把 row 的链接读成 list[dict]，兼容只有 rw_gal_url 的老数据。"""
    raw = getattr(row, "rw_links", None)
    if raw:
        try:
            data = json.loads(raw)
            if isinstance(data, list):
                return [d for d in data if isinstance(d, dict) and d.get("url")]
        except Exception:
            pass
    gal = getattr(row, "rw_gal_url", None)
    if gal:
        return [{"kind": "touchgal", "label": "TouchGal", "url": gal}]
    return []


class WorkComment(db.Model):
    """作品评论：要登录才能发。"""
    __tablename__ = 'work_comment'
    id:Mapped[int]=mapped_column(Integer,primary_key=True,autoincrement=True)
    work_id:Mapped[int]=mapped_column(Integer,nullable=False,index=True)
    user_id:Mapped[int|None]=mapped_column(Integer,nullable=True)
    nickname:Mapped[str|None]=mapped_column(String(50),nullable=True)
    qq_id:Mapped[str|None]=mapped_column(String(20),nullable=True)
    content:Mapped[str]=mapped_column(Text,nullable=False)
    status:Mapped[str]=mapped_column(String(20),nullable=False,default="visible")
    created_at:Mapped[datetime|None]=mapped_column(DateTime,nullable=True,default=datetime.now)

    def __repr__(self) -> str:
        return f"<WorkComment {self.id} work={self.work_id}>"


class ChatMessage(db.Model):
    """群友聊天室的消息。"""
    __tablename__ = 'chat_message'
    id:Mapped[int]=mapped_column(Integer,primary_key=True,autoincrement=True)
    user_id:Mapped[int|None]=mapped_column(Integer,nullable=True,index=True)
    nickname:Mapped[str|None]=mapped_column(String(50),nullable=True)
    qq_id:Mapped[str|None]=mapped_column(String(20),nullable=True)
    content:Mapped[str]=mapped_column(Text,nullable=False)
    status:Mapped[str]=mapped_column(String(20),nullable=False,default="visible")
    created_at:Mapped[datetime|None]=mapped_column(DateTime,nullable=True,default=datetime.now,index=True)

    def __repr__(self) -> str:
        return f"<ChatMessage {self.id} user={self.user_id}>"


class GuestbookEntry(db.Model):
    """留言板的一条留言，管理员可以回复。"""
    __tablename__ = 'guestbook_entry'
    id:Mapped[int]=mapped_column(Integer,primary_key=True,autoincrement=True)
    user_id:Mapped[int|None]=mapped_column(Integer,nullable=True,index=True)
    nickname:Mapped[str|None]=mapped_column(String(50),nullable=True)
    qq_id:Mapped[str|None]=mapped_column(String(20),nullable=True)
    content:Mapped[str]=mapped_column(Text,nullable=False)
    reply:Mapped[str|None]=mapped_column(Text,nullable=True)
    reply_by:Mapped[str|None]=mapped_column(String(50),nullable=True)
    replied_at:Mapped[datetime|None]=mapped_column(DateTime,nullable=True)
    status:Mapped[str]=mapped_column(String(20),nullable=False,default="visible")
    created_at:Mapped[datetime|None]=mapped_column(DateTime,nullable=True,default=datetime.now,index=True)

    def __repr__(self) -> str:
        return f"<GuestbookEntry {self.id} user={self.user_id}>"


class CheckIn(db.Model):
    """每日签到记录，一个用户一天一条。"""
    __tablename__ = 'checkin'
    __table_args__ = (
        UniqueConstraint("user_id", "checkin_date", name="uq_checkin_user_date"),
    )
    id:Mapped[int]=mapped_column(Integer,primary_key=True,autoincrement=True)
    user_id:Mapped[int]=mapped_column(Integer,nullable=False,index=True)
    checkin_date:Mapped[date]=mapped_column(Date,nullable=False,index=True)
    exp_gained:Mapped[int]=mapped_column(Integer,nullable=False,default=0)
    streak:Mapped[int]=mapped_column(Integer,nullable=False,default=1)
    created_at:Mapped[datetime|None]=mapped_column(DateTime,nullable=True,default=datetime.now)

    def __repr__(self) -> str:
        return f"<CheckIn user={self.user_id} {self.checkin_date}>"


class Artwork(db.Model):
    """画家专区：用户上传的画作。"""
    __tablename__ = "artwork"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(80), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    img_path: Mapped[str] = mapped_column(String(255), nullable=False)
    thumb_path: Mapped[str | None] = mapped_column(String(255), nullable=True)
    tags: Mapped[str | None] = mapped_column(String(120), nullable=True)
    # art = 画家专区（原创画作）；fanwork = 二创专区（同人/改编/梗图）
    kind: Mapped[str] = mapped_column(String(20), nullable=False, default="art", server_default="art", index=True)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="visible")
    featured: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default="0")
    feature_rewarded: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default="0")
    pinned: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default="0")
    created_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True, default=datetime.now)

    @property
    def image_url(self):
        return "%s/%s" % (ART_URL_PREFIX, self.img_path)

    @property
    def thumb_url(self):
        """列表用：有缩略图就用，没有就退回原图。"""
        if self.thumb_path:
            return "%s/%s" % (ART_URL_PREFIX, self.thumb_path)
        return self.image_url


class Fanwork(db.Model):
    """二创专区：同人图、梗图、同人游戏、改编视频……独立的一套，不和画家专区共用。

    两种形态靠 kind 分：
      image —— 上传的图，走 img_path / thumb_path
      link  —— 外链作品（游戏、视频、站外页面），走 link_url + cover_path 封面
    """
    __tablename__ = "fanwork"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(80), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    kind: Mapped[str] = mapped_column(String(16), nullable=False, default="image", server_default="image", index=True)
    img_path: Mapped[str | None] = mapped_column(String(255), nullable=True)
    thumb_path: Mapped[str | None] = mapped_column(String(255), nullable=True)
    link_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    cover_path: Mapped[str | None] = mapped_column(String(255), nullable=True)
    tags: Mapped[str | None] = mapped_column(String(120), nullable=True)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="visible")
    pinned: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default="0")
    created_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True, default=datetime.now)

    @property
    def cover_url(self) -> str:
        """卡片用的图：封面优先，其次原图。"""
        name = self.cover_path or self.thumb_path or self.img_path
        return "%s/%s" % (ART_URL_PREFIX, name) if name else ""

    @property
    def image_url(self) -> str:
        return "%s/%s" % (ART_URL_PREFIX, self.img_path) if self.img_path else ""

    @property
    def is_link(self) -> bool:
        return self.kind in ("link", "wallpaper") and bool(self.link_url)

    def __repr__(self) -> str:
        return f"<Fanwork {self.id} {self.kind} {self.title}>"


class FanworkComment(db.Model):
    """二创专区的评论（和画作评论分开）。"""
    __tablename__ = "fanwork_comment"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    fanwork_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    user_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="visible")
    created_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True, default=datetime.now)


class User(db.Model):
    __tablename__='user'
    id:Mapped[int]=mapped_column(Integer,primary_key=True,autoincrement=True)
    username:Mapped[str]=mapped_column(String(50),unique=True,nullable=False)
    qq_id:Mapped[str|None]=mapped_column(String(20),unique=True,nullable=True)
    presence_text:Mapped[str|None]=mapped_column(String(5),nullable=True)
    nickname:Mapped[str|None]=mapped_column(String(50),nullable=True)
    password_hash:Mapped[str]=mapped_column(String(200),nullable=False)
    role:Mapped[str]=mapped_column(String(20),nullable=False,default="user")
    status:Mapped[str]=mapped_column(String(20),nullable=False,default="active")
    is_active:Mapped[bool]=mapped_column(Boolean,nullable=False,default=True)
    created_at:Mapped[datetime|None]=mapped_column(DateTime,nullable=True,default=datetime.now)
    last_login:Mapped[datetime|None]=mapped_column(DateTime,nullable=True)
    exp:Mapped[int]=mapped_column(Integer,nullable=False,default=0,server_default="0")
    bio:Mapped[str|None]=mapped_column(String(200),nullable=True)
    tag_colors:Mapped[str|None]=mapped_column(String(120),nullable=True)
    # 会话锚点：登录时随机生成，改密码/踢下线时重置。密钥泄露也伪造不出能用的 cookie
    # 补签卡：推荐一次作品得一张，用来补上漏签的日子
    catchup_cards:Mapped[int]=mapped_column(Integer,nullable=False,default=0,server_default="0")
    session_salt:Mapped[str|None]=mapped_column(String(64),nullable=True)
    session_iat:Mapped[datetime|None]=mapped_column(DateTime,nullable=True)

    def __init__(self,*args,**kwargs):
        password = kwargs.pop("password", None)
        super().__init__(*args,**kwargs)
        if password:
            self.password=password

    @property
    def password(self):
        return self.password_hash

    @password.setter
    def password(self,raw_password):
        self.password_hash=generate_password_hash(raw_password)

    def check_password(self,raw_password):
        return check_password_hash(self.password_hash,raw_password)

    @property
    def display_name(self):
        return self.nickname or self.username

    @property
    def is_admin(self):
        return self.role == "admin"

    @property
    def is_developer(self):
        return self.qq_id in DEVELOPER_QQS

    # ---- 等级 ----
    # 每 100 经验升一级，普通用户封顶 LV100，开发者可以到 LV255
    EXP_PER_LEVEL = 100
    LEVEL_CAP_NORMAL = 100
    LEVEL_CAP_DEV = 255

    @property
    def level(self) -> int:
        raw = int(self.exp or 0) // self.EXP_PER_LEVEL + 1
        cap = self.LEVEL_CAP_DEV if self.is_developer else self.LEVEL_CAP_NORMAL
        return max(1, min(raw, cap))

    @property
    def level_cap(self) -> int:
        return self.LEVEL_CAP_DEV if self.is_developer else self.LEVEL_CAP_NORMAL

    @property
    def level_exp_in(self) -> int:
        """当前等级内已积累的经验（0-99），满级时固定 0。"""
        if self.level >= self.level_cap:
            return 0
        return int(self.exp or 0) % self.EXP_PER_LEVEL

    @property
    def level_exp_need(self) -> int:
        return self.EXP_PER_LEVEL

    @property
    def level_percent(self) -> int:
        if self.level >= self.level_cap:
            return 100
        return int(self.level_exp_in * 100 / self.EXP_PER_LEVEL)

    @property
    def level_tier(self) -> str:
        """给前端上色用。"""
        lv = self.level
        if self.is_developer:
            return "dev"
        if lv >= 90:
            return "gold"
        if lv >= 60:
            return "purple"
        if lv >= 30:
            return "blue"
        if lv >= 10:
            return "green"
        return "gray"

    def add_exp(self, amount: int) -> int:
        """加经验，返回实际加了多少（封顶后不再增加）。"""
        if amount <= 0:
            return 0
        cap_exp = self.level_cap * self.EXP_PER_LEVEL
        cur = int(self.exp or 0)
        if cur >= cap_exp:
            return 0
        new_exp = min(cur + amount, cap_exp)
        gained = new_exp - cur
        self.exp = new_exp
        return gained

    @property
    def is_pending(self):
        return self.status == "pending"





# 注册是否开放（环境变量 QIU_ALLOW_REGISTER=0 可关闭）
REGISTER_OPEN = os.environ.get("QIU_ALLOW_REGISTER", "1") != "0"


@app.post("/api/register/send-code")
def send_register_code():
    """给 <QQ号>@qq.com 发验证码，用来证明这个 QQ 号确实是本人的。"""
    qq_id = (request.form.get("qq_id") or request.json and request.json.get("qq_id") or "").strip()
    if not re.fullmatch(r"[1-9]\d{4,11}", qq_id):
        return jsonify(ok=False, msg="QQ 号格式不对")

    # 同一 IP 每小时最多 10 次，挡批量枚举白名单
    ip = client_ip()
    hour_ago = datetime.now() - timedelta(hours=1)
    ip_count = db.session.scalar(
        db.select(func.count()).select_from(EmailCode)
        .where(EmailCode.ip == ip, EmailCode.created_at >= hour_ago)
    ) or 0
    if ip_count >= CODE_IP_HOURLY_LIMIT:
        return jsonify(ok=False, msg="请求太频繁，请稍后再试")

    # 下面三种失败（不在群 / 已注册 / 邮件没配）统一回同一句话，
    # 不然就成了「这个 QQ 在不在白名单」的查询接口。
    VAGUE = "如果这个 QQ 在群里且还没注册过，验证码会发到它的 QQ 邮箱"

    member = db.session.scalar(
        db.select(GroupMember).where(GroupMember.qq_id == qq_id)
    )
    if member is None:
        app.logger.info("[send-code] %s 不在白名单", qq_id)
        return jsonify(ok=True, msg=VAGUE)

    dup = db.session.scalar(db.select(User).where(User.qq_id == qq_id))
    if dup is not None:
        app.logger.info("[send-code] %s 已注册", qq_id)
        return jsonify(ok=True, msg=VAGUE)

    # 冷却：同一 QQ 60 秒内只能发一次
    last = db.session.scalar(
        db.select(EmailCode).where(EmailCode.qq_id == qq_id)
        .order_by(EmailCode.id.desc())
    )
    if last is not None and last.created_at is not None:
        gap = (datetime.now() - last.created_at).total_seconds()
        if gap < CODE_COOLDOWN_SECONDS:
            return jsonify(ok=False, msg="发得太快了，请 %d 秒后再试" % int(CODE_COOLDOWN_SECONDS - gap))

    code = "%06d" % random.randint(0, 999999)
    email = qq_id + "@qq.com"
    row = EmailCode(qq_id=qq_id, email=email, code=code, status="pending",
                    ip=ip,
                    expires_at=datetime.now() + timedelta(minutes=CODE_TTL_MINUTES))
    db.session.add(row)
    db.session.commit()

    if not MAIL_ENABLED:
        app.logger.warning("[MAIL-OFF] %s 的验证码是 %s", qq_id, code)
        return jsonify(ok=True, msg=VAGUE)

    ok, err = send_register_mail(email, code)
    if not ok:
        row.status = "failed"
        db.session.commit()
        return jsonify(ok=False, msg="验证码发送失败，请稍后再试")

    app.logger.info("已向 %s 发送注册验证码", email)
    return jsonify(ok=True, msg=f"验证码已发到 {email}，{CODE_TTL_MINUTES} 分钟内有效")


@app.route("/register", methods=["GET","POST"])
def register():
    if not REGISTER_OPEN:
        return render_template("register.html", closed=True), 403
    if g.user:
        return redirect(url_for("manager"))

    if request.method == "GET":
        return render_template("register.html", closed=False)

    username = (request.form.get("username") or "").strip()
    qq_id = (request.form.get("qq_id") or "").strip()
    nickname = (request.form.get("nickname") or "").strip()
    password = request.form.get("password") or ""
    password2 = request.form.get("password2") or ""

    if not re.fullmatch(r"[A-Za-z0-9_]{3,20}", username):
        flash("用户名只能是 3-20 位字母、数字或下划线", "error")
        return redirect(url_for("register"))
    if not re.fullmatch(r"[1-9]\d{4,11}", qq_id):
        flash("请填写正确的 QQ 号", "error")
        return redirect(url_for("register"))
    if len(password) < 6:
        flash("密码至少 6 位", "error")
        return redirect(url_for("register"))
    if password != password2:
        flash("两次输入的密码不一致", "error")
        return redirect(url_for("register"))

    # ---- 邮箱验证码：证明这个 QQ 号是本人的 ----
    verified_code = None
    if MAIL_ENABLED:
        email_code = (request.form.get("email_code") or "").strip()
        if not email_code:
            flash("请先填邮箱验证码（QQ 号对应的 QQ 邮箱会收到）", "error")
            return redirect(url_for("register"))

        # 取该 QQ 最近一条 pending 码，失败次数记在它身上
        latest = db.session.scalar(
            db.select(EmailCode).where(
                EmailCode.qq_id == qq_id,
                EmailCode.status == "pending",
            ).order_by(EmailCode.id.desc())
        )

        if latest is not None and int(latest.attempts or 0) >= CODE_MAX_ATTEMPTS:
            flash("验证码输错太多次，请重新获取", "error")
            return redirect(url_for("register"))

        verified_code = None
        if latest is not None and latest.code == email_code:
            verified_code = latest
        elif latest is not None:
            latest.attempts = int(latest.attempts or 0) + 1
            if latest.attempts >= CODE_MAX_ATTEMPTS:
                latest.status = "invalidated"
            db.session.commit()

        if verified_code is None:
            flash("验证码不对", "error")
            return redirect(url_for("register"))
        if verified_code is None:
            flash("验证码不对，请重新获取", "error")
            return redirect(url_for("register"))
        if verified_code.expires_at and verified_code.expires_at < datetime.now():
            flash("验证码已过期，请重新获取", "error")
            return redirect(url_for("register"))
        verified_code.status = "verified"

    # ---- 群成员白名单：在名单里直接通过，不在名单的先挂起等管理员审核 ----
    member = db.session.scalar(
        db.select(GroupMember).where(GroupMember.qq_id == qq_id)
    )

    dup_user = db.session.scalar(db.select(User).where(User.username == username))
    if dup_user:
        flash("这个用户名已经被注册了", "error")
        return redirect(url_for("register"))

    dup_qq = db.session.scalar(db.select(User).where(User.qq_id == qq_id))
    if dup_qq:
        if dup_qq.is_pending:
            flash("QQ %s 已经提交过申请了，正在等管理员审核" % qq_id, "warning")
        else:
            flash("QQ %s 已经注册过账号了" % qq_id, "error")
        return redirect(url_for("register"))

    total = db.session.scalar(db.select(func.count()).select_from(User)) or 0

    if member is not None:
        # 白名单成员注册：账号直接激活，但角色一律给 user。
        # 群主/管理员的身份不再自动映射成后台管理员——必须管理员在后台手动提权，
        # 否则「抢注群管理的 QQ」就等于拿到后台。
        status = "active"
        role = "admin" if total == 0 else "user"
        nick = nickname or (member.card or member.nickname) or None
    else:
        # 不在白名单：先建一个待审核账号，管理员在后台点通过后才会生效
        status = "pending"
        role = "admin" if total == 0 else "user"
        nick = nickname or None

    u = User(username=username, nickname=nick, qq_id=qq_id, role=role, status=status)
    u.password = password
    u.exp = 0                                   # 新账号从 LV1 开始，靠活跃慢慢涨

    try:
        db.session.add(u)
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        flash("用户名或 QQ 号已被占用", "error")
        return redirect(url_for("register"))

    if status == "pending":
        flash("已提交注册申请，等管理员审核通过后就能登录了", "success")
        return redirect(url_for("login"))

    issue_session(u)
    flash("注册成功，欢迎 %s" % u.display_name, "success")
    if u.is_admin:
        return redirect(url_for("manager"))
    return redirect(url_for("home"))


@app.route("/account", methods=["GET","POST"])
@login_required
def account():
    if request.method == "GET":
        return render_template("account.html",
                               bili_link=db.session.get(BiliLink, g.user.id),
                               bili_ready=bool(bili.CLIENT and bili.SECRET))

    action = request.form.get("action")

    if action == "profile":
        nickname = (request.form.get("nickname") or "").strip()
        bio = (request.form.get("bio") or "").strip()
        if len(nickname) > 50:
            flash("昵称最多 50 个字", "error")
            return redirect(url_for("account"))
        if len(bio) > 200:
            flash("个性签名最多 200 字", "error")
            return redirect(url_for("account"))

        # 开发者才能自定义流光配色
        if "tag_colors" in request.form and g.user.is_developer:
            raw = (request.form.get("tag_colors") or "").strip()
            colors = []
            for c in raw.replace(" ", "").split(","):
                if not c:
                    continue
                if not c.startswith("#"):
                    c = "#" + c
                if len(c) in (4, 7):
                    colors.append(c)
            g.user.tag_colors = ",".join(colors[:6]) or None
        if "presence_text" in request.form:
            label = request.form["presence_text"].strip()
            if len(label) > 5 or not label.isprintable():
                flash("在线状态最多 5 个字，不能包含控制字符", "error")
                return redirect(url_for("account"))
            g.user.presence_text = label or None
        g.user.nickname = nickname or None
        g.user.bio = bio or None
        db.session.commit()
        flash("资料已更新", "success")
        return redirect(url_for("account"))

    if action == "password":
        old = request.form.get("old_password") or ""
        new = request.form.get("new_password") or ""
        new2 = request.form.get("new_password2") or ""
        if not g.user.check_password(old):
            flash("原密码不对", "error")
            return redirect(url_for("account"))
        if len(new) < 6:
            flash("新密码至少 6 位", "error")
            return redirect(url_for("account"))
        if new != new2:
            flash("两次输入的新密码不一致", "error")
            return redirect(url_for("account"))
        g.user.password = new
        db.session.commit()
        flash("密码已修改", "success")
        return redirect(url_for("account"))

    flash("无效的请求", "error")
    return redirect(url_for("account"))


@app.post("/manager/members/add")
@admin_required
def members_add():
    """手动把新群友加进白名单（入群收录）。"""
    qq_id = (request.form.get("qq_id") or "").strip()
    nickname = (request.form.get("nickname") or "").strip()
    card = (request.form.get("card") or "").strip()
    group_tag = (request.form.get("group_tag") or "").strip()[:50]
    role = (request.form.get("role") or "member").strip()

    if not qq_id:
        flash("QQ 号不能为空", "error")
        return redirect(url_for("users_admin"))
    if not qq_id.isdigit() or not (5 <= len(qq_id) <= 12):
        flash("QQ 号格式不对（5-12 位数字）", "error")
        return redirect(url_for("users_admin"))
    if role not in ("owner", "admin", "member"):
        role = "member"

    label = {"owner": "群主", "admin": "管理员", "member": "群成员"}[role]

    exists = db.session.scalar(
        db.select(GroupMember).where(GroupMember.qq_id == qq_id)
    )
    if exists is not None:
        # 已收录 -> 更新资料
        changed = []
        if card and card != (exists.card or ""):
            exists.card = card
            changed.append("群名片")
        if nickname and nickname != (exists.nickname or ""):
            exists.nickname = nickname
            changed.append("昵称")
        if group_tag != (exists.group_tag or ""):
            exists.group_tag = group_tag or None
            changed.append("群标签")
        if role != exists.role:
            exists.role = role
            changed.append("身份")
        if not changed:
            flash("QQ %s 的资料没有变化" % qq_id, "warning")
            return redirect(url_for("users_admin"))
        exists.synced_at = datetime.now()
        db.session.commit()
        flash("已更新 %s 的%s，现在是%s" % (
            exists.card or exists.nickname or qq_id, "、".join(changed), label), "success")
        return redirect(url_for("users_admin"))

    row = GroupMember(
        qq_id=qq_id,
        nickname=nickname or None,
        card=card or None,
        group_tag=group_tag or None,
        role=role,
        synced_at=datetime.now(),
    )
    db.session.add(row)
    db.session.commit()

    flash("已收录 %s（%s）为%s，现在可以注册了" % (
        qq_id, card or nickname or "无备注", label), "success")
    return redirect(url_for("users_admin"))


@app.route("/manager/users")
@admin_required
def users_admin():
    items = db.session.scalars(
        db.select(User).order_by(User.status.desc(), User.id)
    ).all()
    pending = [u for u in items if u.is_pending]
    active = [u for u in items if not u.is_pending]

    member_total = db.session.scalar(
        db.select(func.count()).select_from(GroupMember)
    ) or 0
    recent_members = db.session.scalars(
        db.select(GroupMember).order_by(GroupMember.id.desc()).limit(10)
    ).all()
    all_members = db.session.scalars(
        db.select(GroupMember).order_by(GroupMember.card, GroupMember.nickname)
    ).all()

    return render_template("users.html", items=items, pending=pending, active=active,
                           member_total=member_total, recent_members=recent_members,
                           all_members=all_members)


@app.post("/manager/users/<int:uid>/role")
@admin_required
def users_role(uid):
    u = db.session.get(User, uid)
    if u is None:
        flash("用户不存在", "warning")
        return redirect(url_for("users_admin"))
    if u.id == g.user.id:
        flash("不能修改自己的角色", "warning")
        return redirect(url_for("users_admin"))
    u.role = "user" if u.is_admin else "admin"
    db.session.commit()
    flash("%s 现在是%s" % (u.display_name, "管理员" if u.is_admin else "普通用户"), "success")
    return redirect(url_for("users_admin"))


@app.post("/manager/users/<int:uid>/toggle")
@admin_required
def users_toggle(uid):
    u = db.session.get(User, uid)
    if u is None:
        flash("用户不存在", "warning")
        return redirect(url_for("users_admin"))
    if u.id == g.user.id:
        flash("不能停用自己的账号", "warning")
        return redirect(url_for("users_admin"))
    u.is_active = not u.is_active
    db.session.commit()
    flash("%s 已%s" % (u.display_name, "启用" if u.is_active else "停用"), "success")
    return redirect(url_for("users_admin"))


@app.post("/manager/users/<int:uid>/reset")
@admin_required
def users_reset(uid):
    u = db.session.get(User, uid)
    if u is None:
        flash("用户不存在", "warning")
        return redirect(url_for("users_admin"))
    new = request.form.get("new_password") or ""
    if len(new) < 6:
        flash("新密码至少 6 位", "error")
        return redirect(url_for("users_admin"))
    u.password = new
    db.session.commit()
    flash("已重置 %s 的密码" % u.display_name, "success")
    return redirect(url_for("users_admin"))


@app.post("/manager/users/<int:uid>/delete")
@admin_required
def users_delete(uid):
    u = db.session.get(User, uid)
    if u is None:
        flash("用户不存在", "warning")
        return redirect(url_for("users_admin"))
    if u.id == g.user.id:
        flash("不能删除自己的账号", "warning")
        return redirect(url_for("users_admin"))

    other_admins = db.session.scalar(
        db.select(func.count()).select_from(User)
        .where(User.role == "admin", User.id != uid)
    ) or 0
    if u.is_admin and other_admins == 0:
        flash("至少要保留一个管理员", "warning")
        return redirect(url_for("users_admin"))

    name = u.username
    db.session.delete(u)
    db.session.commit()
    flash("已删除账号 %s" % name, "success")
    return redirect(url_for("users_admin"))


@app.post("/manager/users/<int:uid>/approve")
@admin_required
def users_approve(uid):
    """通过注册申请：同时写进群成员白名单，之后同 QQ 注册直接放行。"""
    u = db.session.get(User, uid)
    if u is None:
        flash("用户不存在", "warning")
        return redirect(url_for("users_admin"))
    if not u.is_pending:
        flash("这个账号已经审核过了", "warning")
        return redirect(url_for("users_admin"))

    role = request.form.get("role") or "member"
    if role not in ("owner", "admin", "member"):
        role = "member"

    if u.qq_id:
        m = db.session.scalar(
            db.select(GroupMember).where(GroupMember.qq_id == u.qq_id)
        )
        if m is None:
            db.session.add(GroupMember(
                qq_id=u.qq_id, nickname=u.nickname, role=role,
                synced_at=datetime.now()))
        else:
            m.role = role
            m.synced_at = datetime.now()

    u.status = "active"
    u.role = "admin" if role in ("owner", "admin") else "user"
    db.session.commit()

    label = {"owner": "群主", "admin": "管理员", "member": "成员"}[role]
    flash("已通过 %s 的申请，身份记为%s" % (u.display_name, label), "success")
    return redirect(url_for("users_admin"))


@app.post("/manager/users/<int:uid>/reject")
@admin_required
def users_reject(uid):
    u = db.session.get(User, uid)
    if u is None:
        flash("用户不存在", "warning")
        return redirect(url_for("users_admin"))
    if not u.is_pending:
        flash("只能拒绝待审核的申请", "warning")
        return redirect(url_for("users_admin"))
    name = u.username
    db.session.delete(u)
    db.session.commit()
    flash("已拒绝并删除 %s 的申请" % name, "success")
    return redirect(url_for("users_admin"))







# 获取登录的user_id
@app.before_request
def before_request():
    """认人：账号存在 + salt 对得上 + 没超 7 天，三条都过才算登录。"""
    uid = session.get("user_id")
    if not uid:
        g.user = None
        return

    user = db.session.get(User, uid)
    if user is None:
        session.clear()
        g.user = None
        return

    salt = getattr(user, "session_salt", None)
    if not salt or session.get("sid") != salt:
        session.clear()
        g.user = None
        return

    try:
        iat = float(session.get("iat") or 0)
    except (TypeError, ValueError):
        iat = 0
    if not iat or (time.time() - iat) > 7 * 86400:
        session.clear()
        g.user = None
        return

    g.user = user


@app.template_global()
def csrf_token():
    """仅在后台模板需要时，为当前会话生成令牌。"""
    if not session.get('_csrf'):
        session['_csrf'] = secrets.token_urlsafe(32)
    return session['_csrf']


@app.before_request
def csrf_guard():
    """后台写操作同时支持普通表单和同站 fetch 请求。"""
    if request.method not in ('POST', 'PUT', 'PATCH', 'DELETE'):
        return
    if not request.path.startswith('/manager/') and request.endpoint not in (
            'member_review', 'bili_page', 'bili_scan', 'bili_qr', 'bili_confirm'):
        return

    expected = session.get('_csrf')
    sent = request.headers.get('X-CSRF-Token') or request.form.get('_csrf', '')
    if not expected or not sent.isascii() or not secrets.compare_digest(expected, sent):
        abort(400, '页面已过期，请刷新后重试。')


@app.context_processor
def context_processor():
    return{
        'user':g.user

    }





@app.route("/api/top_name")
def get_top_name():
    conn = None
    cursor = None
    
    
    top1_name=""
    top2_name=""
    top3_name=""
    try:
        conn = pymysql.connect(**DB_CONFIG)
        cursor = conn.cursor()
        cursor.execute("SELECT top1_name,top2_name,top3_name FROM ranking")
        results = cursor.fetchall()
        for row in results:
            top1_name=row[0]
            top2_name=row[1]
            top3_name=row[2]
        return dict(top1_name=top1_name,top2_name=top2_name,top3_name=top3_name)

    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()

@app.route("/api/top_qqid")
def get_top_qqid():
    conn = None
    cursor = None
    
    top1_qqid=""
    top2_qqid=""
    top3_qqid=""
    try:
        conn = pymysql.connect(**DB_CONFIG)
        cursor = conn.cursor()
        cursor.execute("SELECT top1_qqid,top2_qqid,top3_qqid FROM ranking")
        results = cursor.fetchall()
        
        for row in results:
            top1_qqid=row[0]
            top2_qqid=row[1]
            top3_qqid=row[2]
            
        return dict(top1_qqid=top1_qqid,top2_qqid=top2_qqid,top3_qqid=top3_qqid)
    finally:
            if cursor:
                cursor.close()
            if conn:
                conn.close()


def humanize_time(dt):
    """把时间变成「刚刚 / 8 分钟前 / 3 小时前 / 2 天前」这种。"""
    if not dt:
        return ""
    delta = datetime.now() - dt
    sec = delta.total_seconds()
    if sec < 60:
        return "刚刚"
    if sec < 3600:
        return "%d 分钟前" % int(sec // 60)
    if sec < 86400:
        return "%d 小时前" % int(sec // 3600)
    if sec < 86400 * 7:
        return "%d 天前" % int(sec // 86400)
    return dt.strftime("%Y-%m-%d")


def issue_session(user):
    """发一个新会话：清掉旧的，写入服务端锚点。

    这个 salt 存在 DB 里，伪造 cookie 时不知道它，load_user 会直接判无效。
    """
    user.session_salt = secrets.token_urlsafe(32)
    user.session_iat = datetime.now()
    db.session.commit()

    session.clear()
    session.permanent = True
    session["user_id"] = user.id
    session["sid"] = user.session_salt
    session["iat"] = user.session_iat.timestamp()


@app.template_filter("humanize")
def _humanize_filter(dt):
    return humanize_time(dt)


def normalize_tags(raw: str | None) -> str:
    """把「妹系,治愈 战斗」统一成「妹系 治愈 战斗」，最多保留 6 个。"""
    parts = [p.strip() for p in re.split(r"[\s,，、/|／｜]+", raw or "") if p.strip()]
    seen = []
    for p in parts:
        if p not in seen:
            seen.append(p)
    return " ".join(seen[:6])[:120]


def make_art_thumb(src: Path, dst: Path, max_w: int = 1200, quality: int = 85) -> bool:
    """给画作生成缩略图：最长边宽 1200，JPEG q85，透明区域填白。

    失败返回 False（原图照常可用，只是列表会拉原图）。
    """
    try:
        from PIL import Image

        im = Image.open(src)
        im.load()

        w, h = im.size
        if w > max_w:
            new_h = max(1, int(h * max_w / w))
            im = im.resize((max_w, new_h), Image.LANCZOS)

        if im.mode in ("RGBA", "LA", "P"):
            im = im.convert("RGBA")
            bg = Image.new("RGB", im.size, (255, 255, 255))
            bg.paste(im, mask=im.split()[-1])
            im = bg
        else:
            im = im.convert("RGB")

        im.save(dst, "JPEG", quality=quality, optimize=True)
        return True
    except Exception:
        app.logger.exception("生成画作缩略图失败")
        return False


def split_tags(raw: str | None) -> list[str]:
    """把存进去的标签串拆回列表。normalize_tags 用空格拼接，这里按所有分隔符切。"""
    return [p for p in re.split(r"[\s,，、/|／｜]+", raw or "") if p]


def client_ip():
    """nginx 反代后 remote_addr 是 127.0.0.1，真实 IP 在 X-Real-IP 里。"""
    return (request.headers.get("X-Real-IP") or request.remote_addr or "").strip()


@app.route("/works/<int:rid>")
def work_detail(rid):
    """作品详情页：正文、配图、评论。"""
    item = db.session.get(recWorks, rid)
    if item is None:
        abort(404)


    comments = db.session.scalars(
        db.select(WorkComment)
        .where(WorkComment.work_id == rid, WorkComment.status == "visible")
        .order_by(WorkComment.id.desc())
    ).all()


    # 推荐人的入站状态
    qq = (item.rw_qq_id or "").strip()
    if qq in ("", "9999999", "99999999"):
        author_state, author_label = "anon", "匿名"
    else:
        au = db.session.scalar(db.select(User).where(User.qq_id == qq))
        if au is None:
            author_state, author_label = "absent", "未入站"
        elif qq in DEVELOPER_QQS:
            author_state, author_label = "dev", "开发者"
        else:
            gm = db.session.scalar(
                db.select(GroupMember).where(GroupMember.qq_id == qq)
            )
            if gm is not None and gm.role == "owner":
                author_state, author_label = "owner", "群主"
            elif au.role == "admin":
                author_state, author_label = "admin", "管理员"
            elif gm is not None and gm.group_tag:
                author_state, author_label = "gtag", gm.group_tag
            else:
                author_state, author_label = "member", "成员"

    return render_template("works_detail.html", item=item,
                           comments=comments,
                           author_state=author_state, author_label=author_label)


@app.post("/api/works/<int:rid>/comment")
def work_add_comment(rid):
    """发评论，必须登录。"""
    if not g.user:
        return jsonify(ok=False, msg="请先登录再评论"), 401

    item = db.session.get(recWorks, rid)
    if item is None:
        return jsonify(ok=False, msg="作品不存在"), 404

    content = (request.form.get("content") or "").strip()
    if not content:
        return jsonify(ok=False, msg="评论不能为空")
    if len(content) > 1000:
        return jsonify(ok=False, msg="评论最多 1000 字")

    row = WorkComment(work_id=rid, user_id=g.user.id, nickname=g.user.display_name,
                      qq_id=g.user.qq_id, content=content)
    db.session.add(row)
    db.session.commit()

    return jsonify(ok=True, comment={
        "id": row.id,
        "nickname": row.nickname,
        "qq_id": row.qq_id or "",
        "content": row.content,
        "created_at": row.created_at.strftime("%Y-%m-%d %H:%M"),
        "when": humanize_time(row.created_at),
    })


@app.post("/api/comments/<int:cid>/delete")
def delete_comment(cid):
    """删评论：自己的能删，管理员能删所有。"""
    if not g.user:
        return jsonify(ok=False, msg="请先登录"), 401

    row = db.session.get(WorkComment, cid)
    if row is None:
        return jsonify(ok=False, msg="评论不存在，可能已经被删了"), 404

    if row.user_id != g.user.id and not g.user.is_admin:
        return jsonify(ok=False, msg="只能删除自己的评论"), 403

    db.session.delete(row)
    db.session.commit()
    return jsonify(ok=True)


@app.route("/api/users/list")
def api_users_list():
    """给首页的「群友」区块用：列出已激活的账号（不暴露 QQ 号）。"""
    rows = db.session.scalars(
        db.select(User).where(User.status == "active", User.is_active == True)
    ).all()

    # 群主身份和群标签只在 group_member 里有
    owners = set()
    gm_tags = {}
    for qq_id, role, tag in db.session.execute(
        db.select(GroupMember.qq_id, GroupMember.role, GroupMember.group_tag)
    ).all():
        if role == "owner":
            owners.add(qq_id)
        if tag:
            gm_tags[qq_id] = tag

    rows = sorted(rows, key=lambda u: (
        0 if u.is_developer else 1,
        0 if (u.qq_id in owners) else 1,
        0 if u.is_admin else 1,
        u.id,
    ))

    users = []
    for u in rows:
        is_owner = (u.qq_id in owners)
        if u.is_developer:
            role_label = "开发者"
        elif is_owner:
            role_label = "群主"
        elif u.is_admin:
            role_label = "管理员"
        elif gm_tags.get(u.qq_id or ""):
            role_label = gm_tags[u.qq_id]
        else:
            role_label = "成员"

        users.append({
            "id": u.id,
            "nickname": u.display_name,
            # 不再下发真实 QQ 号：头像走 /avatar/<uid> 服务端 302
            "avatar_url": "/avatar/%d?v=2" % u.id,
            "role": u.role,
            "role_label": role_label,
            "group_tag": gm_tags.get(u.qq_id or "", ""),
            "is_owner": is_owner,
            "is_developer": u.is_developer,
            "level": u.level,
            "level_cap": u.level_cap,
            "level_tier": u.level_tier,
            "exp": int(u.exp or 0),
            "joined": u.created_at.strftime("%Y-%m-%d") if u.created_at else "",
        })

    # 分页：?page=1&per_page=12
    try:
        page = max(1, int(request.args.get("page", 1)))
    except (TypeError, ValueError):
        page = 1
    try:
        per_page = int(request.args.get("per_page", 12))
    except (TypeError, ValueError):
        per_page = 12
    per_page = max(1, min(60, per_page))

    total = len(users)
    pages = max(1, (total + per_page - 1) // per_page)
    if page > pages:
        page = pages
    start = (page - 1) * per_page
    page_users = users[start:start + per_page]

    return jsonify(
        count=total,
        users=page_users,
        page=page,
        per_page=per_page,
        pages=pages,
        total=total,
    )


@app.route("/chat")
def chat_page():
    """群友聊天室。"""
    return render_template("chat.html")


def _chat_payload(row):
    return {
        "id": row.id,
        "user_id": row.user_id,
        "nickname": row.nickname or "匿名",
        "qq_id": row.qq_id or "",
        "content": row.content,
        "created_at": row.created_at.strftime("%H:%M") if row.created_at else "",
        "when": humanize_time(row.created_at),
    }


@app.get("/api/chat/messages")
@login_required
def chat_messages():
    """拉消息，after 传上次拿到的最大 id 就只返回新的。"""
    after = request.args.get("after", type=int) or 0

    stmt = db.select(ChatMessage).where(ChatMessage.status == "visible")
    if after:
        stmt = stmt.where(ChatMessage.id > after)
    else:
        # 首屏只给最近 60 条
        stmt = stmt.order_by(ChatMessage.id.desc()).limit(60)
        rows = db.session.scalars(stmt).all()
        rows.reverse()
        return jsonify(ok=True, messages=[_chat_payload(r) for r in rows],
                       me=(g.user.id if g.user else None))

    rows = db.session.scalars(stmt.order_by(ChatMessage.id).limit(200)).all()
    return jsonify(ok=True, messages=[_chat_payload(r) for r in rows],
                   me=(g.user.id if g.user else None))


@app.post("/api/chat/send")
def chat_send():
    if not g.user:
        return jsonify(ok=False, msg="请先登录再发言"), 401

    content = (request.form.get("content") or "").strip()
    if not content:
        return jsonify(ok=False, msg="说点什么吧")
    if len(content) > 500:
        return jsonify(ok=False, msg="一条最多 500 字")

    # 防刷：同一个人 3 秒内只能发一条
    last = db.session.scalar(
        db.select(ChatMessage)
        .where(ChatMessage.user_id == g.user.id)
        .order_by(ChatMessage.id.desc())
    )
    if last is not None and last.created_at is not None:
        gap = (datetime.now() - last.created_at).total_seconds()
        if gap < 3:
            return jsonify(ok=False, msg="发得有点快，等 %d 秒再发" % max(1, int(3 - gap)))

    row = ChatMessage(user_id=g.user.id, nickname=g.user.display_name,
                      qq_id=g.user.qq_id, content=content)
    db.session.add(row)
    db.session.commit()

    return jsonify(ok=True, message=_chat_payload(row))


@app.post("/api/chat/<int:cid>/delete")
def chat_delete(cid):
    """删自己发的消息，管理员能删所有。"""
    if not g.user:
        return jsonify(ok=False, msg="请先登录"), 401

    row = db.session.get(ChatMessage, cid)
    if row is None:
        return jsonify(ok=False, msg="消息不存在"), 404

    if row.user_id != g.user.id and not g.user.is_admin:
        return jsonify(ok=False, msg="只能删自己的消息"), 403

    db.session.delete(row)
    db.session.commit()
    return jsonify(ok=True)


# ============ 表情包 ============

# [表情名] → 文件名。启动时从 static/emoji/manifest.json 读一次，丢了就空着。
_EMOJI_MAP = {}


def _load_emoji():
    """把表情清单读进内存。清单丢了不影响站点，只是发不出表情。"""
    global _EMOJI_MAP
    try:
        path = os.path.join(app.static_folder, "emoji", "manifest.json")
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        _EMOJI_MAP = {
            str(d["name"]): str(d["file"])
            for d in data
            if isinstance(d, dict) and d.get("name") and d.get("file")
        }
        print("[emoji] 载入 %d 个表情" % len(_EMOJI_MAP))
    except Exception as exc:
        print("[emoji] 清单读取失败: %s" % exc)
        _EMOJI_MAP = {}


_load_emoji()


def emoji_names():
    """给前端用的名字列表（按清单顺序）。"""
    return list(_EMOJI_MAP.keys())


@app.template_filter("emoji")
def emoji_filter(text):
    """把评论里的 [表情名] 换成 <img>。

    先 escape 再替换，所以评论本身的 HTML 不会被当标签渲染。
    """
    if not text:
        return ""

    from markupsafe import Markup, escape

    safe = str(escape(str(text)))
    for name, fname in _EMOJI_MAP.items():
        token = "[%s]" % str(escape(name))
        if token not in safe:
            continue
        img = (
            '<img class="emoji" src="/static/emoji/%s" alt="%s" '
            'loading="lazy" decoding="async">'
            % (str(escape(fname)), token)
        )
        safe = safe.replace(token, img)

    return Markup(safe)


@app.route("/api/emoji")
def api_emoji():
    """表情清单（前端选择器用）。"""
    return jsonify(
        ok=True,
        count=len(_EMOJI_MAP),
        items=[{"name": n, "url": "/static/emoji/" + f} for n, f in _EMOJI_MAP.items()],
    )


@app.route("/guestbook")
def guestbook_page():
    """留言板。"""
    rows = db.session.scalars(
        db.select(GuestbookEntry)
        .where(GuestbookEntry.status == "visible")
        .order_by(GuestbookEntry.id.desc())
        .limit(200)
    ).all()
    total = db.session.scalar(
        db.select(func.count()).select_from(GuestbookEntry)
        .where(GuestbookEntry.status == "visible")
    ) or 0
    return render_template("guestbook.html", entries=rows, total=total)


@app.post("/api/guestbook/post")
def guestbook_post():
    if not g.user:
        return jsonify(ok=False, msg="请先登录再留言"), 401

    content = (request.form.get("content") or "").strip()
    if not content:
        return jsonify(ok=False, msg="留言不能为空")
    if len(content) > 1000:
        return jsonify(ok=False, msg="一条留言最多 1000 字")

    # 防刷：同一个人 10 秒内只能留一条
    last = db.session.scalar(
        db.select(GuestbookEntry)
        .where(GuestbookEntry.user_id == g.user.id)
        .order_by(GuestbookEntry.id.desc())
    )
    if last is not None and last.created_at is not None:
        gap = (datetime.now() - last.created_at).total_seconds()
        if gap < 10:
            return jsonify(ok=False, msg="留得有点勤，等 %d 秒再发" % max(1, int(10 - gap)))

    row = GuestbookEntry(user_id=g.user.id, nickname=g.user.display_name,
                         qq_id=g.user.qq_id, content=content)
    db.session.add(row)
    db.session.commit()

    return jsonify(ok=True, entry={
        "id": row.id,
        "nickname": row.nickname,
        "qq_id": row.qq_id or "",
        "content": row.content,
        "when": humanize_time(row.created_at),
        "created_at": row.created_at.strftime("%Y-%m-%d %H:%M"),
        "mine": True,
        "reply": "",
        "reply_by": "",
    })


@app.post("/api/guestbook/<int:eid>/delete")
def guestbook_delete(eid):
    if not g.user:
        return jsonify(ok=False, msg="请先登录"), 401

    row = db.session.get(GuestbookEntry, eid)
    if row is None:
        return jsonify(ok=False, msg="这条留言不存在"), 404
    if row.user_id != g.user.id and not g.user.is_admin:
        return jsonify(ok=False, msg="只能删自己的留言"), 403

    db.session.delete(row)
    db.session.commit()
    return jsonify(ok=True)


@app.post("/api/guestbook/<int:eid>/reply")
def guestbook_reply(eid):
    """管理员回复留言。"""
    if not g.user:
        return jsonify(ok=False, msg="请先登录"), 401
    if not g.user.is_admin:
        return jsonify(ok=False, msg="只有管理员能回复"), 403

    row = db.session.get(GuestbookEntry, eid)
    if row is None:
        return jsonify(ok=False, msg="这条留言不存在"), 404

    text = (request.form.get("reply") or "").strip()
    if not text:
        return jsonify(ok=False, msg="回复不能为空")
    if len(text) > 1000:
        return jsonify(ok=False, msg="回复最多 1000 字")

    row.reply = text
    row.reply_by = g.user.display_name
    row.replied_at = datetime.now()
    db.session.commit()

    return jsonify(ok=True, reply=text, reply_by=row.reply_by,
                   when=humanize_time(row.replied_at))


CHECKIN_BASE_EXP = 10          # 每天签到固定 +10，没有连续奖励


def _checkin_info(uid):
    """返回某个用户的签到概况。"""
    today = date.today()
    mine = db.session.scalars(
        db.select(CheckIn).where(CheckIn.user_id == uid).order_by(CheckIn.checkin_date.desc())
    ).all()

    done_today = any(c.checkin_date == today for c in mine)

    # 连续天数：从今天或昨天往前数
    streak = 0
    if mine:
        cur = mine[0].checkin_date
        if cur == today or cur == today - timedelta(days=1):
            streak = 1
            for prev in mine[1:]:
                if prev.checkin_date == cur - timedelta(days=1):
                    streak += 1
                    cur = prev.checkin_date
                else:
                    break

    # 最近 30 天的打卡日期，给前端画格子
    days = [c.checkin_date.strftime("%Y-%m-%d") for c in mine[:30]]

    u = db.session.get(User, uid)
    return {
        "done_today": done_today,
        "streak": streak,
        "total": len(mine),
        "days": days,
        "today": today.strftime("%Y-%m-%d"),
        "catchup_cards": int(getattr(u, "catchup_cards", 0) or 0) if u else 0,
    }


@app.route("/checkin")
def checkin_page():
    """签到页。"""
    return render_template("checkin.html")


@app.get("/api/checkin/status")
def checkin_status():
    if not g.user:
        return jsonify(ok=True, logged_in=False)

    info = _checkin_info(g.user.id)
    info.update({
        "ok": True,
        "logged_in": True,
        "level": g.user.level,
        "level_cap": g.user.level_cap,
        "level_tier": g.user.level_tier,
        "exp": int(g.user.exp or 0),
        "level_percent": g.user.level_percent,
        "percent_in_level": g.user.level_exp_in,
    })
    return jsonify(**info)


@app.post("/api/checkin/catchup")
def checkin_catchup():
    """用补签卡补一天。推荐一个作品得一张，只能补最近 30 天、且没签过的日子。"""
    if not g.user:
        return jsonify(ok=False, msg="请先登录"), 401

    cards = int(g.user.catchup_cards or 0)
    if cards <= 0:
        return jsonify(ok=False, msg="补签卡不够了，推荐一个作品就能拿一张"), 400

    raw = (request.form.get("date") or "").strip()
    try:
        target = datetime.strptime(raw, "%Y-%m-%d").date()
    except ValueError:
        return jsonify(ok=False, msg="日期格式不对"), 400

    today = date.today()
    if target >= today:
        return jsonify(ok=False, msg="只能补今天之前的日子"), 400
    if (today - target).days > 30:
        return jsonify(ok=False, msg="只能补最近 30 天"), 400

    exists = db.session.scalar(
        db.select(CheckIn).where(
            CheckIn.user_id == g.user.id, CheckIn.checkin_date == target
        )
    )
    if exists is not None:
        return jsonify(ok=False, msg="这天已经签过了"), 400

    # 连续天数：看前一天有没有记录
    yday = db.session.scalar(
        db.select(CheckIn).where(
            CheckIn.user_id == g.user.id,
            CheckIn.checkin_date == target - timedelta(days=1),
        )
    )
    streak = (int(yday.streak) + 1) if yday is not None else 1

    gain = CHECKIN_BASE_EXP
    row = CheckIn(
        user_id=g.user.id,
        checkin_date=target,
        exp_gained=gain,
        streak=streak,
    )
    db.session.add(row)

    g.user.catchup_cards = cards - 1
    gained = g.user.add_exp(gain)
    db.session.commit()

    info = _checkin_info(g.user.id)
    return jsonify(
        ok=True,
        date=target.strftime("%Y-%m-%d"),
        gained=gained,
        cards_left=int(g.user.catchup_cards or 0),
        streak=info["streak"],
        total=info["total"],
        exp=int(g.user.exp or 0),
        level=g.user.level,
        level_tier=g.user.level_tier,
        level_percent=g.user.level_percent,
        info=info,
    )


@app.post("/api/checkin")
def checkin_do():
    if not g.user:
        return jsonify(ok=False, msg="请先登录再签到"), 401

    today = date.today()
    exists = db.session.scalar(
        db.select(CheckIn).where(CheckIn.user_id == g.user.id,
                                 CheckIn.checkin_date == today)
    )
    if exists is not None:
        return jsonify(ok=False, msg="今天已经签过啦，明天再来")

    # 算连续天数
    yday = db.session.scalar(
        db.select(CheckIn).where(CheckIn.user_id == g.user.id,
                                 CheckIn.checkin_date == today - timedelta(days=1))
    )
    prev_streak = int(yday.streak) if yday is not None else 0
    streak = prev_streak + 1

    # 固定 +10，不再有连续奖励
    gain = CHECKIN_BASE_EXP

    row = CheckIn(user_id=g.user.id, checkin_date=today, exp_gained=gain, streak=streak)
    db.session.add(row)
    gained = g.user.add_exp(gain)
    db.session.commit()

    info = _checkin_info(g.user.id)

    return jsonify(ok=True, gained=gained, streak=info["streak"],
                   exp=int(g.user.exp or 0), level=g.user.level,
                   level_tier=g.user.level_tier, level_percent=g.user.level_percent,
                   info=info)


def _profile_art(uid):
    filters = (Artwork.user_id == uid, Artwork.kind == "art", Artwork.status == "visible")
    total = db.session.scalar(db.select(func.count()).select_from(Artwork).where(*filters)) or 0
    pages = max(1, (total + 11) // 12)
    page = min(pages, max(1, request.args.get("art_page", 1, type=int)))
    rows = db.session.scalars(
        db.select(Artwork).where(*filters).order_by(Artwork.id.desc())
        .offset((page - 1) * 12).limit(12)
    ).all() if total else []
    return dict(n_art=total, my_art=rows, art_page=page, art_pages=pages)


class MemberReview(db.Model):
    __tablename__ = "member_review"
    target_id = db.Column(Integer, db.ForeignKey("user.id", ondelete="CASCADE"), primary_key=True)
    author_id = db.Column(Integer, db.ForeignKey("user.id", ondelete="CASCADE"), primary_key=True)
    stars = db.Column(Integer, nullable=False)
    note = db.Column(String(200), nullable=False)
    updated_at = db.Column(DateTime, nullable=False, default=datetime.now)


def _profile_reviews(uid):
    query = (db.select(MemberReview, User).join(User, User.id == MemberReview.author_id)
             .where(MemberReview.target_id == uid, User.is_active.is_(True), User.status == "active"))
    count, avg = db.session.execute(query.with_only_columns(
        func.count(MemberReview.author_id), func.avg(MemberReview.stars))).one()
    pages = max(1, (count + 9) // 10)
    page = min(pages, max(1, request.args.get("review_page", 1, type=int)))
    items = db.session.execute(query.order_by(MemberReview.updated_at.desc(), MemberReview.author_id)
                               .offset((page - 1) * 10).limit(10)).all()
    mine = db.session.get(MemberReview, (uid, g.user.id)) if g.user else None
    return dict(review_count=count, review_avg=avg, review_items=items,
                review_page=page, review_pages=pages, my_review=mine)


@app.post("/u/<int:uid>/reviews")
def member_review(uid):
    viewer = g.user
    if not viewer or not viewer.is_active or viewer.status != "active":
        abort(403)
    target = db.session.get(User, uid)
    if not target or not target.is_active or target.status != "active":
        abort(404)
    action = request.form.get("action")
    if action == "remove":
        author = request.form.get("author_id", type=int)
        if author != viewer.id and not (viewer.is_admin or viewer.is_developer):
            abort(403)
        row = db.session.get(MemberReview, (uid, author)) if author else None
        if not row:
            abort(404)
        db.session.delete(row)
    elif action == "save":
        if uid == viewer.id:
            abort(403)
        stars = request.form.get("stars", "")
        note = request.form.get("note", "").replace("\r\n", "\n").strip()
        if stars not in ("1", "2", "3", "4", "5") or len(note) > 200:
            abort(400)
        row = db.session.get(MemberReview, (uid, viewer.id))
        if row is None:
            row = MemberReview(target_id=uid, author_id=viewer.id)
            db.session.add(row)
        row.stars, row.note, row.updated_at = int(stars), note, datetime.now()
    else:
        abort(400)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        abort(409, "评价已变更，请刷新后重试。")
    return redirect(url_for("user_profile", uid=uid, _anchor="p-reviews"), code=303)



@app.route("/u/<int:uid>")
def user_profile(uid, guide=False):
    """公开的个人主页。"""
    u = db.session.get(User, uid)
    if u is None or not u.is_active:
        abort(404)

    # 统计数据
    n_rec = db.session.scalar(
        db.select(func.count()).select_from(recWorks).where(recWorks.rw_qq_id == (u.qq_id or ""))
    ) or 0
    n_comment = db.session.scalar(
        db.select(func.count()).select_from(WorkComment)
        .where(WorkComment.user_id == uid, WorkComment.status == "visible")
    ) or 0
    n_guest = db.session.scalar(
        db.select(func.count()).select_from(GuestbookEntry)
        .where(GuestbookEntry.user_id == uid, GuestbookEntry.status == "visible")
    ) or 0
    n_chat = db.session.scalar(
        db.select(func.count()).select_from(ChatMessage)
        .where(ChatMessage.user_id == uid, ChatMessage.status == "visible")
    ) or 0
    n_checkin = db.session.scalar(
        db.select(func.count()).select_from(CheckIn).where(CheckIn.user_id == uid)
    ) or 0

    # 三个 tab 的内容
    my_recs = db.session.scalars(
        db.select(recWorks).where(recWorks.rw_qq_id == (u.qq_id or ""))
        .order_by(recWorks.id.desc()).limit(20)
    ).all()
    my_comments = db.session.scalars(
        db.select(WorkComment)
        .where(WorkComment.user_id == uid, WorkComment.status == "visible")
        .order_by(WorkComment.id.desc()).limit(20)
    ).all()
    my_guests = db.session.scalars(
        db.select(GuestbookEntry)
        .where(GuestbookEntry.user_id == uid, GuestbookEntry.status == "visible")
        .order_by(GuestbookEntry.id.desc()).limit(20)
    ).all()

    # 身份
    gm = db.session.scalar(db.select(GroupMember).where(GroupMember.qq_id == (u.qq_id or "")))
    if u.is_developer:
        role_label, role_tier = "开发者", "dev"
    elif gm is not None and gm.role == "owner":
        role_label, role_tier = "群主", "owner"
    elif u.is_admin:
        role_label, role_tier = "管理员", "admin"
    elif gm is not None and gm.group_tag:
        # 普通成员有群头衔，用紫色流光
        role_label, role_tier = gm.group_tag, "gtag"
    else:
        role_label, role_tier = "成员", "member"

    if guide:
        from fox_profile import clean
        titles = [clean(it.rw_work_name) for it in my_recs[:2]] if u.qq_id else []
        return (clean(u.display_name) or '这位群友',role_label if role_tier!='gtag' else '成员',
                n_rec if u.qq_id else 0,[t for t in titles if t],n_comment,n_guest,n_checkin)

    # 评论所属的作品标题
    work_titles = {}
    if my_comments:
        ids = {c.work_id for c in my_comments}
        for w in db.session.scalars(db.select(recWorks).where(recWorks.id.in_(ids))).all():
            work_titles[w.id] = w.rw_work_name or "未命名作品"

    return render_template("user_profile.html", u=u, is_me=(g.user is not None and g.user.id == uid),
                                can_manage=(g.user is not None and (g.user.is_admin or g.user.is_developer)),
                           role_label=role_label, role_tier=role_tier,
                           n_rec=n_rec, n_comment=n_comment, n_guest=n_guest,
                           n_chat=n_chat, n_checkin=n_checkin,
                           my_recs=my_recs, my_comments=my_comments, my_guests=my_guests,
                           work_titles=work_titles, **_profile_art(uid), **_profile_reviews(uid))


@app.route("/avatar/<int:uid>")
def avatar_proxy(uid):
    """头像代理：服务端 302 到 QQ 头像，前端不再需要知道 QQ 号。"""
    u = db.session.get(User, uid)
    if u is None or not u.qq_id:
        return redirect(url_for("static", filename="img/qun_avatar.jpg"))
    return redirect(
        "https://q.qlogo.cn/headimg_dl?dst_uin=%s&spec=640&img_type=jpg" % u.qq_id,
        code=302,
    )


@app.get("/api/theme")
def api_theme():
    """给静态页用：开发者标签的流光配色（全局统一）。"""
    dev = db.session.scalar(
        db.select(User).where(User.qq_id.in_(list(DEVELOPER_QQS)))
        .where(User.tag_colors.isnot(None))
    ) or db.session.scalar(
        db.select(User).where(User.qq_id.in_(list(DEVELOPER_QQS)))
    )
    colors = []
    if dev is not None and dev.tag_colors:
        colors = [c for c in dev.tag_colors.split(",") if c]
    return jsonify(colors=colors)


SITE_BASE = "https://www.xn--rubbish-o27ow52hy3g.xyz"



class BiliLink(db.Model):
    __tablename__ = "bili_link"
    user_id = db.Column(Integer, db.ForeignKey("user.id", ondelete="CASCADE"), primary_key=True)
    identity = db.Column(String(64), unique=True, nullable=False)
    nickname = db.Column(String(80), nullable=False)


class BiliPair(db.Model):
    """Only the initiating browser has the claim secret; the phone sees a scan link."""
    __tablename__ = "bili_pair"
    ticket = db.Column(String(64), primary_key=True)
    claim = db.Column(String(64), nullable=False)
    target = db.Column(Integer, db.ForeignKey("user.id", ondelete="CASCADE"), nullable=False)
    pin = db.Column(String(4), nullable=False)
    expires = db.Column(DateTime, nullable=False, index=True)
    scanned = db.Column(Boolean, nullable=False, default=False)
    identity = db.Column(String(64))
    nickname = db.Column(String(80))


@app.after_request
def bili_private(response):
    if request.path.startswith("/account/bilibili"):
        response.headers["Cache-Control"] = "private, no-store"
        response.headers["Referrer-Policy"] = "no-referrer"
    return response


def _bili_uid():
    if not g.user:
        abort(401)
    if not g.user.is_active or g.user.status != "active":
        abort(403)
    return g.user.id


def _bili_start(ticket=None):
    state = secrets.token_hex(24)
    # The scanning phone may be a guest. It only supplies a Bilibili identity;
    # the logged-in browser that created the pair must still confirm it.
    owner = None if ticket else _bili_uid()
    session["bili_flow"] = [owner, state, time.time(), ticket]
    mobile = ticket or re.search("Android|iPhone|iPad|Mobile", request.user_agent.string, re.I)
    return redirect(bili.authorize(state, SITE_BASE + "/account/bilibili/callback", mobile), 303)


def _bili_pair():
    pair = session.get("bili_pair")
    if not pair:
        return None
    row = db.session.get(BiliPair, pair[0])
    if (row and row.target == _bili_uid() and row.expires > datetime.now()
            and secrets.compare_digest(row.claim, pair[1])):
        return row
    return None


def _bili_clear():
    pair = session.pop("bili_pair", None)
    if pair:
        db.session.execute(db.delete(BiliPair).where(BiliPair.ticket == pair[0],
                                                    BiliPair.claim == pair[1]))
        db.session.commit()


@app.route("/account/bilibili/qr", methods=["POST", "GET"])
def bili_qr():
    uid = _bili_uid()
    if not (bili.CLIENT and bili.SECRET):
        abort(404)
    if request.method == "GET":
        row = _bili_pair()
        if not row or row.ticket != request.args.get("ticket"):
            return jsonify(status="expired")
        if row.identity:
            return jsonify(status="ready", nickname=row.nickname)
        return jsonify(status="scanned" if row.scanned else "waiting")
    if db.session.get(BiliLink, uid):
        abort(409)
    if time.time() - session.get("bili_started", 0) < 2:
        abort(429)
    session["bili_started"] = time.time()
    session.pop("bili_flow", None)
    _bili_clear()
    now = datetime.now()
    db.session.execute(db.delete(BiliPair).where(BiliPair.expires <= now))
    ticket = secrets.token_hex(24)
    claim = secrets.token_hex(24)
    pin = f"{secrets.randbelow(10000):04}"
    image = bili.qr_image(SITE_BASE + "/account/bilibili/scan/" + ticket)
    db.session.add(BiliPair(ticket=ticket, claim=claim, target=uid,
                            pin=pin, expires=now + timedelta(minutes=5)))
    db.session.commit()
    session["bili_pair"] = [ticket, claim]
    return jsonify(image=image, pin=pin, ticket=ticket)


def _bili_phone(message):
    return render_template("bilibili.html", phone=True, result=message)


@app.route("/account/bilibili/scan/<ticket>", methods=["GET", "POST"])
def bili_scan(ticket):
    if not re.fullmatch("[a-f0-9]{48}", ticket) or not (bili.CLIENT and bili.SECRET):
        abort(404)
    row = db.session.get(BiliPair, ticket)
    if not row or row.expires <= datetime.now() or row.scanned:
        return _bili_phone("二维码已失效，请在电脑上刷新。")
    target = db.session.get(User, row.target)
    if not target or not target.is_active or target.status != "active":
        return _bili_phone("无法绑定此账号，请重新发起。")
    if request.method == "GET":
        return render_template("bilibili.html", phone=True, target=target)
    # A wrong code invalidates the ticket rather than allowing repeated guesses.
    updated = db.session.execute(db.update(BiliPair).where(
        BiliPair.ticket == ticket, BiliPair.scanned.is_(False),
        BiliPair.expires > datetime.now()).values(scanned=True))
    if updated.rowcount != 1:
        return _bili_phone("二维码已失效，请重新发起。")
    if row.pin != request.form.get("pin"):
        db.session.delete(row)
        db.session.commit()
        return _bili_phone("核对码不匹配，请在电脑上刷新二维码。")
    db.session.commit()
    return _bili_start(ticket)


@app.post("/account/bilibili/confirm")
def bili_confirm():
    _bili_uid()
    row = _bili_pair()
    if not row or not row.identity or request.form.get("ticket") != row.ticket:
        return bili_back("授权已失效，请重新扫码。")
    identity, nickname = row.identity, row.nickname
    removed = db.session.execute(db.delete(BiliPair).where(
        BiliPair.ticket == row.ticket, BiliPair.claim == row.claim,
        BiliPair.expires > datetime.now()))
    if removed.rowcount != 1:
        return bili_back("授权已失效，请重新扫码。")
    session.pop("bili_pair", None)
    db.session.commit()
    return _bili_bind(identity, nickname)


def bili_back(message=None):
    if message:
        flash(message)
    return redirect("/account/bilibili", code=303)


@app.get("/bili")
@app.route("/account/bilibili", methods=["GET", "POST"])
@login_required
def bili_page():
    uid = _bili_uid()
    link = db.session.get(BiliLink, uid)
    if request.method == "GET":
        return render_template("bilibili.html", link=link, bili_ready=bool(bili.CLIENT and bili.SECRET))
    _bili_clear()
    session.pop("bili_flow", None)
    if request.form.get("action") == "unlink":
        if not link:
            abort(403)
        db.session.delete(link)
        db.session.commit()
        return bili_back("已解除群站绑定。")
    if link or not (bili.CLIENT and bili.SECRET):
        return bili_back("暂时无法授权，请刷新页面。")
    return _bili_start()


@app.get("/account/bilibili/callback")
def bili_callback():
    flow = session.pop("bili_flow", None)
    ticket = flow[3] if flow and len(flow) == 4 else None
    fail = _bili_phone if ticket else bili_back
    state = request.args.get("state", "")
    code = request.args.get("code", "")
    if (not flow or len(flow) != 4 or (not ticket and (not g.user or _bili_uid() != flow[0]))
            or not 0 <= time.time() - flow[2] <= 300
            or not state.isascii() or not secrets.compare_digest(state, flow[1])
            or not code or len(code) > 1024 or not (bili.CLIENT and bili.SECRET)):
        return fail("授权已取消或已过期，请重新发起。")
    try:
        key, nickname = bili.identity(code)
    except (OSError, ValueError, TypeError, KeyError, bili.http.client.HTTPException):
        return fail("暂时无法确认哔哩哔哩账号，请稍后重试。")
    if ticket:
        changed = db.session.execute(db.update(BiliPair).where(
            BiliPair.ticket == ticket, BiliPair.scanned.is_(True),
            BiliPair.identity.is_(None), BiliPair.expires > datetime.now()
        ).values(identity=key, nickname=nickname))
        db.session.commit()
        if changed.rowcount != 1:
            return _bili_phone("二维码已失效，请在电脑上刷新。")
        return _bili_phone("授权成功，请回到电脑核对昵称并确认。")
    return _bili_bind(key, nickname)


def _bili_bind(key, nickname):
    uid = _bili_uid()
    existing = db.session.scalar(db.select(BiliLink).where(BiliLink.identity == key))
    if existing or db.session.get(BiliLink, uid):
        return bili_back("账号已有绑定，请先解除原绑定。")
    db.session.add(BiliLink(user_id=uid, identity=key, nickname=nickname))
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return bili_back("账号已有绑定，请刷新查看。")
    return bili_back("已绑定哔哩哔哩账号。")



# ── GitHub 贡献图 ──
# ghchart.rshah.org 一次要 2 秒左右，所以抓下来存到 static/img 里当缓存。
# 页面通过 /api/github-contributions.svg 拿图，服务端负责按 TTL 更新。
GITHUB_LOGIN      = os.environ.get("QIU_GITHUB_LOGIN", "junxiang255")
GITHUB_CHART_URL  = "https://ghchart.rshah.org/%s"
GITHUB_CHART_TTL  = int(os.environ.get("QIU_GITHUB_TTL", "3600"))     # 秒
GITHUB_CHART_PATH = BASE_DIR / "static" / "img" / ("github-contributions-%s.svg" % GITHUB_LOGIN)

# ghchart 只会出绿色系，颜色参数也不认。抓下来之后自己换一遍，
# 让热力图和站点的紫色主题对得上（键是 ghchart 原色，值是替换色）。
GITHUB_CHART_PALETTE = {
    b"#eeeeee": b"#eceef4",   # 0 次
    b"#c6e48b": b"#ddd2fa",   # 1 次
    b"#7bc96f": b"#bda6f5",   # 2 次
    b"#239a3b": b"#9370ec",   # 3 次
    b"#196127": b"#6439d4",   # 4 次以上
    b"#767676": b"#8b8fa3",   # 月份 / 星期文字
}


# ============ 画家专区 ============

ART_PER_PAGE = 12


def _art_owner_or_admin(art):
    """当前登录用户能不能删这张画。"""
    if g.user is None:
        return False
    return art.user_id == g.user.id or g.user.is_admin or g.user.is_developer


# ============ 约稿 ============

def _parse_prices(form):
    """从表单读价目：price_item[] / price_value[]。"""
    items = form.getlist("price_item[]")
    values = form.getlist("price_value[]")
    out = []
    for i in range(max(len(items), len(values))):
        name = (items[i] if i < len(items) else "").strip()
        price = (values[i] if i < len(values) else "").strip()
        if not name:
            continue
        out.append({"item": name[:30], "price": price[:20]})
    return json.dumps(out, ensure_ascii=False) if out else None


# ============ 一起看 ============

WATCH_ONLINE_WINDOW = 30      # 秒：多久没心跳算离线
WATCH_POLL_LIMIT = 60         # 一次最多回多少条新评论


def _watch_code() -> str:
    """6 位短码，避开容易看混的字符。"""
    alphabet = "abcdefghjkmnpqrstuvwxyz23456789"
    return "".join(secrets.choice(alphabet) for _ in range(6))


def _watch_identity():
    """房间里的身份：登录了用 user:<id>，没登录用浏览器 session 的随机 key。"""
    if g.user is not None:
        return "user:%d" % g.user.id, g.user.display_name
    sk = session.get("watch_key")
    if not sk:
        sk = "guest:" + uuid.uuid4().hex[:16]
        session["watch_key"] = sk
        session.permanent = True
    nick = session.get("watch_nick") or ("游客" + sk[-4:])
    return sk, nick


def _touch_presence(room_id, key, name):
    """更新心跳。"""
    row = db.session.scalar(
        db.select(WatchPresence).where(
            WatchPresence.room_id == room_id, WatchPresence.key == key
        )
    )
    now = datetime.now()
    if row is None:
        db.session.add(WatchPresence(room_id=room_id, key=key, name=name, last_seen=now))
    else:
        row.last_seen = now
        row.name = name
    db.session.commit()


def _watch_online(room_id):
    """在线的人名。"""
    cutoff = datetime.now() - timedelta(seconds=WATCH_ONLINE_WINDOW)
    rows = db.session.scalars(
        db.select(WatchPresence).where(
            WatchPresence.room_id == room_id, WatchPresence.last_seen >= cutoff
        ).order_by(WatchPresence.last_seen.desc())
    ).all()
    seen, out = set(), []
    for r in rows:
        if r.key in seen:
            continue
        seen.add(r.key)
        out.append(r.name or "游客")
    return out


def _watch_resolve_bvid(raw):
    """从用户贴的东西里扒出 BV 号。

    支持：完整链接、纯 BV 号、b23.tv 短链（手机 App 分享出来的都是短链，
    要跟一次 302 才能拿到真正的地址）。
    """
    if not raw:
        return None

    m = re.search(r"(BV[0-9A-Za-z]{10})", raw)
    if m:
        return m.group(1)

    m2 = re.search(r"https?://b23\.tv/[0-9A-Za-z]+", raw)
    if not m2:
        return None

    try:
        import urllib.request
        req = urllib.request.Request(
            m2.group(0),
            headers={
                "User-Agent": (
                    "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) "
                    "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1"
                ),
            },
        )
        with urllib.request.urlopen(req, timeout=6) as resp:
            final = resp.geturl()
        m3 = re.search(r"(BV[0-9A-Za-z]{10})", final or "")
        if m3:
            return m3.group(1)
    except Exception as exc:
        print("[watch] b23.tv 解析失败: %s" % exc)

    return None


@app.route("/watch")
def watch_list():
    """一起看：房间列表 + 开新屋。"""
    rows = db.session.scalars(
        db.select(WatchRoom).order_by(WatchRoom.id.desc()).limit(40)
    ).all()
    live = []
    for r in rows:
        live.append({"room": r, "online": len(_watch_online(r.id))})
    return render_template("watch.html", rooms=live, logged_in=g.user is not None)


@app.post("/watch/new")
def watch_new():
    """从 B 站链接或 BV 号开一间。"""
    raw = (request.form.get("link") or "").strip()
    bvid = _watch_resolve_bvid(raw)
    if not bvid:
        flash("没认出 BV 号。可以直接贴 BV1xx411c7mD，或者 b23.tv 短链、完整视频链接", "error")
        return redirect(url_for("watch_list"))
    title = (request.form.get("title") or "").strip()[:120] or None

    existed = db.session.scalar(
        db.select(WatchRoom).where(WatchRoom.bvid == bvid).order_by(WatchRoom.id.desc())
    )
    if existed is not None:
        return redirect(url_for("watch_room", code=existed.code))

    code = _watch_code()
    guard = 0
    while db.session.scalar(db.select(WatchRoom).where(WatchRoom.code == code)) is not None and guard < 20:
        code = _watch_code()
        guard += 1

    room = WatchRoom(
        code=code,
        bvid=bvid,
        title=title,
        owner_id=(g.user.id if g.user is not None else None),
    )
    db.session.add(room)
    db.session.commit()
    return redirect(url_for("watch_room", code=code))


@app.route("/watch/<code>")
def watch_room(code):
    """房间页。"""
    room = db.session.scalar(db.select(WatchRoom).where(WatchRoom.code == code))
    if room is None:
        abort(404)
    key, name = _watch_identity()
    _touch_presence(room.id, key, name)
    msgs = db.session.scalars(
        db.select(WatchMessage).where(WatchMessage.room_id == room.id)
        .order_by(WatchMessage.id.desc()).limit(80)
    ).all()
    msgs = list(reversed(msgs))
    last_id = msgs[-1].id if msgs else 0
    is_owner = bool(g.user is not None and room.owner_id == g.user.id)
    return render_template(
        "watch_room.html",
        room=room,
        msgs=msgs,
        last_id=last_id,
        online=_watch_online(room.id),
        is_owner=is_owner,
        my_key=key,
        my_name=name,
        logged_in=g.user is not None,
    )


@app.get("/watch/<code>/poll")
def watch_poll(code):
    """轮询：新评论 + 在线人数 + 播放状态。"""
    room = db.session.scalar(db.select(WatchRoom).where(WatchRoom.code == code))
    if room is None:
        return jsonify(ok=False, error="room-not-found"), 404

    key, name = _watch_identity()
    _touch_presence(room.id, key, name)

    try:
        since = int(request.args.get("since") or 0)
    except ValueError:
        since = 0

    rows = db.session.scalars(
        db.select(WatchMessage).where(
            WatchMessage.room_id == room.id, WatchMessage.id > since
        ).order_by(WatchMessage.id.asc()).limit(WATCH_POLL_LIMIT)
    ).all()

    msgs = [
        {
            "id": r.id,
            "name": r.name,
            "content": r.content,
            "ts": r.created_at.strftime("%H:%M:%S") if r.created_at else "",
            "mine": bool(r.user_id is not None and g.user is not None and r.user_id == g.user.id),
        }
        for r in rows
    ]

    return jsonify(
        ok=True,
        messages=msgs,
        last_id=(msgs[-1]["id"] if msgs else since),
        online=_watch_online(room.id),
        playing=bool(room.playing),
        position=room.position,
        bvid=room.bvid,
        code=room.code,
    )


@app.post("/watch/<code>/say")
def watch_say(code):
    """发一条评论。"""
    room = db.session.scalar(db.select(WatchRoom).where(WatchRoom.code == code))
    if room is None:
        abort(404)

    content = (request.form.get("content") or "").strip()
    if not content:
        return jsonify(ok=False, error="empty"), 400
    if len(content) > 300:
        content = content[:300]

    key, name = _watch_identity()
    row = WatchMessage(
        room_id=room.id,
        user_id=(g.user.id if g.user is not None else None),
        name=name,
        content=content,
    )
    db.session.add(row)
    db.session.commit()
    _touch_presence(room.id, key, name)

    return jsonify(
        ok=True,
        message={
            "id": row.id,
            "name": row.name,
            "content": row.content,
            "ts": row.created_at.strftime("%H:%M:%S") if row.created_at else "",
            "mine": True,
        },
    )


@app.post("/watch/<code>/control")
def watch_control(code):
    """房主控制：play / pause / seek / switch / reset。"""
    room = db.session.scalar(db.select(WatchRoom).where(WatchRoom.code == code))
    if room is None:
        return jsonify(ok=False, error="room-not-found"), 404

    if not (g.user is not None and (room.owner_id == g.user.id or g.user.is_developer or g.user.is_admin)):
        return jsonify(ok=False, error="not-owner"), 403

    action = (request.form.get("action") or "").strip()
    now = datetime.now()

    if action == "play":
        if not room.playing:
            room.base_seconds = room.position
            room.base_at = now
            room.playing = True
    elif action == "pause":
        room.base_seconds = room.position
        room.playing = False
        room.base_at = None
    elif action == "seek":
        try:
            pos = max(0, int(request.form.get("position") or 0))
        except ValueError:
            pos = 0
        room.base_seconds = pos
        room.base_at = (now if room.playing else None)
    elif action == "switch":
        nb = _watch_resolve_bvid((request.form.get("link") or "").strip())
        if not nb:
            return jsonify(ok=False, error="no-bvid"), 400
        room.bvid = nb
        room.base_seconds = 0
        room.base_at = (now if room.playing else None)
        t = (request.form.get("title") or "").strip()[:120]
        if t:
            room.title = t
    elif action == "reset":
        room.base_seconds = 0
        room.base_at = (now if room.playing else None)
    else:
        return jsonify(ok=False, error="unknown-action"), 400

    db.session.commit()
    return jsonify(ok=True, playing=bool(room.playing), position=room.position, bvid=room.bvid)


@app.post("/watch/<code>/nick")
def watch_nick(code):
    """改昵称（未登录的人用）。"""
    name = (request.form.get("name") or "").strip()[:20]
    if name:
        session["watch_nick"] = name
    return jsonify(ok=True, name=name or (session.get("watch_nick") or "游客"))


@app.route("/commissions")
def commission_list():
    """约稿列表：谁接稿、什么画风、多少钱。"""
    rows = db.session.scalars(
        db.select(Commission)
        .where(Commission.status == "visible")
        .order_by(Commission.pinned.desc(), Commission.id.desc())
    ).all()
    return render_template(
        "commissions.html",
        items=rows,
        logged_in=g.user is not None,
        is_admin=bool(g.user is not None and (g.user.is_admin or g.user.is_developer)),
    )


@app.route("/commissions/<int:cid>")
def commission_detail(cid):
    """约稿详情：样图墙 + 画师信息 + 价目。"""
    row = db.session.get(Commission, cid)
    if row is None:
        abort(404)
    if row.status != "visible":
        if not (g.user is not None and (g.user.is_admin or g.user.is_developer)):
            abort(404)
    return render_template("commission_detail.html", c=row)


@app.route("/manager/commission")
@admin_required
def commission_admin():
    """后台：约稿的增删改。"""
    rows = db.session.scalars(
        db.select(Commission).order_by(Commission.pinned.desc(), Commission.id.desc())
    ).all()
    return render_template("manager_commission.html", items=rows)


@app.post("/manager/commission/new")
@admin_required
def commission_new():
    """新增一条约稿。图可选。"""
    artist = (request.form.get("artist_name") or "").strip()
    if not artist:
        flash("画师名不能为空", "error")
        return redirect(url_for("commission_admin"))

    row = Commission(
        artist_name=artist[:60],
        style_desc=(request.form.get("style_desc") or "").strip()[:200] or None,
        contact=(request.form.get("contact") or "").strip()[:120] or None,
        qq_id=((request.form.get("qq_id") or "").strip()[:20] or None),
        prices=_parse_prices(request.form),
        user_id=g.user.id,
        status="visible",
    )

    f = request.files.get("img")
    if f is not None and f.filename:
        head = f.stream.read(64)
        f.stream.seek(0)
        sniffed = sniff_image(head)
        if sniffed is None:
            flash("图片格式不支持（jpg/png/gif/webp）", "error")
            return redirect(url_for("commission_admin"))
        mime, ext = sniffed
        stem = build_business_stem(row.artist_name, "约稿")
        tmp = ART_DIR / (".upload-%s.part" % uuid.uuid4().hex)
        try:
            f.save(tmp)
            name = unique_link(tmp, ART_DIR, stem, ext)
            row.img_path = name
            thumb = ART_DIR / ("thumb-" + name)
            if make_art_thumb(ART_DIR / name, thumb):
                row.thumb_path = thumb.name
        except Exception:
            tmp.unlink(missing_ok=True)
            app.logger.exception("约稿图保存失败")

    # 多张样图
    sample_names = []
    for sf in request.files.getlist("samples"):
        if sf is None or not sf.filename:
            continue
        head = sf.stream.read(64)
        sf.stream.seek(0)
        sniffed = sniff_image(head)
        if sniffed is None:
            continue
        mime, s_ext = sniffed
        s_stem = build_business_stem(row.artist_name, "样图")
        s_tmp = ART_DIR / (".upload-%s.part" % uuid.uuid4().hex)
        try:
            sf.save(s_tmp)
            s_name = unique_link(s_tmp, ART_DIR, s_stem, s_ext)
            sample_names.append(s_name)
        except Exception:
            s_tmp.unlink(missing_ok=True)
            app.logger.exception("样图保存失败")
    if sample_names:
        row.samples = json.dumps(sample_names, ensure_ascii=False)

    db.session.add(row)
    db.session.commit()
    flash("已添加约稿", "success")
    return redirect(url_for("commission_admin"))


@app.post("/manager/commission/<int:cid>/delete")
@admin_required
def commission_delete(cid):
    row = db.session.get(Commission, cid)
    if row is None:
        abort(404)
    for name in (row.img_path, row.thumb_path):
        if name:
            try:
                (ART_DIR / name).unlink(missing_ok=True)
            except Exception:
                pass
    db.session.delete(row)
    db.session.commit()
    flash("已删除", "success")
    return redirect(url_for("commission_admin"))


@app.post("/manager/commission/<int:cid>/pin")
@admin_required
def commission_pin(cid):
    row = db.session.get(Commission, cid)
    if row is None:
        return jsonify(ok=False), 404
    row.pinned = not bool(row.pinned)
    db.session.commit()
    return jsonify(ok=True, pinned=bool(row.pinned))


@app.route("/art")
def art_gallery():
    """画作画廊：网格 + 分页。"""
    try:
        page = max(1, int(request.args.get("page", 1)))
    except (TypeError, ValueError):
        page = 1

    q = (request.args.get("q") or "").strip()[:80]
    order = request.args.get("order", "all")
    if order not in {"new", "pinned", "featured"}:
        order = "all"
    visible = (Artwork.status == "visible", Artwork.kind == "art")
    base = db.select(Artwork).where(*visible)
    gallery_total = db.session.scalar(
        db.select(func.count()).select_from(Artwork).where(*visible)
    ) or 0
    if order == "pinned":
        base = base.where(Artwork.pinned.is_(True))
    elif order == "featured":
        base = base.where(Artwork.featured.is_(True))
    if q:
        # 只搜索公开显示名，设置昵称后不匹配登录账号。
        display = func.coalesce(func.nullif(User.nickname, ""), User.username)
        author_ids = db.select(User.id).where(func.lower(display).contains(q.lower(), autoescape=True))
        base = base.where(
            func.lower(Artwork.title).contains(q.lower(), autoescape=True)
            | func.lower(Artwork.tags).contains(q.lower(), autoescape=True)
            | Artwork.user_id.in_(author_ids)
        )
    total = gallery_total
    if q or order in {"pinned","featured"}:
        total = db.session.scalar(db.select(func.count()).select_from(base.subquery())) or 0
    ordering = (Artwork.id.desc(),) if order == "new" else (Artwork.pinned.desc(), Artwork.id.desc())
    pages = max(1, (total + ART_PER_PAGE - 1) // ART_PER_PAGE)
    if page > pages:
        page = pages

    rows = db.session.scalars(
        base.order_by(*ordering)
        .offset((page - 1) * ART_PER_PAGE)
        .limit(ART_PER_PAGE)
    ).all()

    # 作者信息
    author_ids = {a.user_id for a in rows}
    authors = {}
    if author_ids:
        for u in db.session.scalars(db.select(User).where(User.id.in_(author_ids))).all():
            authors[u.id] = u

    items = []
    for a in rows:
        u = authors.get(a.user_id)
        items.append({
            "id": a.id,
            "title": a.title,
            "image_url": a.image_url,
            "thumb_url": a.thumb_url,
            "tags": split_tags(a.tags),
            "description": a.description or "",
            "created_at": a.created_at,
            "author_id": a.user_id,
            "author_name": (u.display_name if u else "已注销"),
            "can_delete": _art_owner_or_admin(a),
            "pinned": bool(a.pinned), "featured": bool(a.featured), "kind": a.kind,
                "feature_rewarded": bool(a.feature_rewarded),
        })

    my_pending = 0
    if g.user is not None:
        my_pending = db.session.scalar(
            db.select(func.count()).select_from(Artwork)
            .where(Artwork.user_id == g.user.id, Artwork.status == "pending")
        ) or 0

    return render_template(
        "art.html", q=q, order=order, gallery_total=gallery_total,
        items=items,
        page=page,
        pages=pages,
        total=total,
        my_pending=my_pending,
        logged_in=g.user is not None,
    )


# ============ 二创专区 ============
# 完全独立的一套：自己的表、自己的上传、自己的审核、自己的评论。

_WALLPAPER_SCENES = {"sakura": "雾雪花信", "moon": "月落星湖"}
_WALLPAPER_SETTINGS = Path(os.environ.get("QIU_WALLPAPER_DIR") or (
    "/var/lib/qiu-fox/wallpapers" if Path("/var/lib/qiu-fox").is_dir()
    else str(Path(app.instance_path) / "wallpapers")
))


def _wallpaper_hidden(style):
    if style not in _WALLPAPER_SCENES:
        abort(404)
    return _WALLPAPER_SETTINGS / (style + ".hidden")


def _wallpaper_scenes():
    return [(key, label) for key, label in _WALLPAPER_SCENES.items()
            if not _wallpaper_hidden(key).exists()]


@app.post("/manager/fanwork/wallpapers/scene/<style>")
@admin_required
def manager_wallpaper_scene(style):
    marker = _wallpaper_hidden(style)
    state = request.form.get("state")
    if state not in ("visible", "hidden"):
        abort(400)
    if state == "hidden":
        marker.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        marker.touch(mode=0o600)
    else:
        marker.unlink(missing_ok=True)
    flash(_WALLPAPER_SCENES[style] + ("已下架" if state == "hidden" else "已恢复公开"), "success")
    return redirect(url_for("manager_wallpapers", status=request.form.get("status", "visible"),
                            p=request.form.get("p", 1, type=int), _anchor="builtins"))


@app.get("/fanwork/wallpapers")
def wallpaper_gallery():
    return fanwork_gallery(wallpapers=True)


@app.get("/fanwork/wallpapers/scene/<style>")
def wallpaper_scene(style):
    """独立网页壁纸，只渲染内置场景，不加载用户投稿的脚本。"""
    import base64
    if _wallpaper_hidden(style).exists():
        abort(404)
    download = request.args.get("download") == "1"
    background = ""
    if style == "sakura":
        if download:
            data = (Path(app.static_folder) / "img" / "qiu-sakura.webp").read_bytes()
            background = "data:image/webp;base64," + base64.b64encode(data).decode("ascii")
        else:
            background = url_for("static", filename="img/qiu-sakura.webp")
    response = make_response(render_template("wallpaper_scene.html", style=style, background=background))
    if download:
        response.headers["Content-Disposition"] = f'attachment; filename="qiu-{style}.html"'
    return response


@app.route("/fanwork")
def fanwork_gallery(wallpapers=False):
    """二创专区：游戏/外链卡片 + 图片网格。"""
    try:
        page = max(1, int(request.args.get("page", 1)))
    except (TypeError, ValueError):
        page = 1

    category = Fanwork.kind == "wallpaper" if wallpapers else Fanwork.kind != "wallpaper"
    base = db.select(Fanwork).where(Fanwork.status == "visible", category)
    total = db.session.scalar(
        db.select(func.count()).select_from(Fanwork).where(Fanwork.status == "visible", category)
    ) or 0
    pages = max(1, (total + ART_PER_PAGE - 1) // ART_PER_PAGE)
    if page > pages:
        page = pages

    rows = db.session.scalars(
        base.order_by(Fanwork.pinned.desc(), Fanwork.id.desc())
        .offset((page - 1) * ART_PER_PAGE)
        .limit(ART_PER_PAGE)
    ).all()

    # 外链作品（游戏等）单独一块，图片走网格
    links = [r for r in rows if r.kind in ("link", "wallpaper")]
    images = [r for r in rows if r.kind == "image"]

    author_ids = {r.user_id for r in rows}
    authors = {}
    if author_ids:
        for u in db.session.scalars(db.select(User).where(User.id.in_(author_ids))).all():
            authors[u.id] = u
    for r in rows:
        r.author = authors.get(r.user_id)

    my_pending = 0
    if g.user is not None:
        my_pending = db.session.scalar(
            db.select(func.count()).select_from(Fanwork).where(
                Fanwork.user_id == g.user.id, Fanwork.status == "pending", category
            )
        ) or 0

    return render_template(
        "fanwork.html",
        scenes=_wallpaper_scenes() if wallpapers else [],
        wallpapers=wallpapers,
        links=links,
        images=images,
        total=total,
        page=page,
        pages=pages,
        logged_in=g.user is not None,
        my_pending=my_pending,
    )


@app.route("/fanwork/<int:fid>")
def fanwork_detail(fid):
    """二创详情。"""
    row = db.session.get(Fanwork, fid)
    if row is None:
        abort(404)
    if row.status != "visible":
        can_see = (g.user is not None and
                   (row.user_id == g.user.id or g.user.is_admin or g.user.is_developer))
        if not can_see:
            abort(404)

    author = db.session.get(User, row.user_id)
    comments = db.session.scalars(
        db.select(FanworkComment).where(
            FanworkComment.fanwork_id == fid, FanworkComment.status == "visible"
        ).order_by(FanworkComment.id.asc())
    ).all()
    cusers = {}
    if comments:
        ids = {c.user_id for c in comments}
        for u in db.session.scalars(db.select(User).where(User.id.in_(ids))).all():
            cusers[u.id] = u

    return render_template(
        "fanwork_detail.html",
        f=row,
        author=author,
        comments=comments,
        cusers=cusers,
        logged_in=g.user is not None,
    )


@app.route("/fanwork/upload", methods=["GET", "POST"])
def fanwork_upload():
    return _submit_fanwork()


@app.route("/manager/fanwork/wallpaper", methods=["GET", "POST"])
@admin_required
def manager_wallpaper():
    return _submit_fanwork(admin_wallpaper=True)


def _submit_fanwork(admin_wallpaper=False):
    """投稿二创：图片（上传）或外链（游戏/视频）。"""
    if g.user is None:
        flash("请先登录再投稿", "error")
        return redirect(url_for("login", next=url_for("fanwork_upload")))

    form_url = url_for("manager_wallpaper" if admin_wallpaper else "fanwork_upload")
    if request.method == "GET":
        return render_template("fanwork_upload.html", admin_wallpaper=admin_wallpaper)

    kind = "wallpaper" if admin_wallpaper else (request.form.get("kind") or "image").strip()
    if kind not in ("image", "link", "wallpaper"):
        kind = "image"

    title = (request.form.get("title") or "").strip()
    desc = (request.form.get("description") or "").strip()
    tags = (request.form.get("tags") or "").strip()
    link_url = (request.form.get("link_url") or "").strip()

    if not title:
        flash("标题不能为空", "error")
        return redirect(form_url)

    if kind == "wallpaper" and (len(link_url) > 500 or not _fanwork_preview_url(link_url)
                                or not link_url.lower().startswith(("https://", "http://"))):
        flash("请填写有效的动态壁纸分享地址", "error")
        return redirect(form_url if admin_wallpaper else url_for("fanwork_upload", kind="wallpaper"))
    if kind == "link" and not link_url:
        flash("外链作品要填链接", "error")
        return redirect(form_url)

    row = Fanwork(
        user_id=g.user.id,
        title=title[:80],
        description=desc or None,
        kind=kind,
        link_url=(link_url[:500] or None),
        tags=tags[:120] or None,
        status="pending",
    )

    # 图片 / 封面
    def _save_pic(file_storage, stem_hint):
        """存一张图，返回 (原图名, 缩略图名)。"""
        if file_storage is None or not file_storage.filename:
            return None, None
        head = file_storage.stream.read(64)
        file_storage.stream.seek(0)
        sniffed = sniff_image(head)
        if sniffed is None:
            return None, None
        _mime, ext = sniffed
        stem = build_business_stem(stem_hint, "二创")
        tmp = ART_DIR / (".upload-%s.part" % uuid.uuid4().hex)
        try:
            file_storage.save(tmp)
            name = unique_link(tmp, ART_DIR, stem, ext)
            thumb = ART_DIR / ("thumb-" + name)
            if make_art_thumb(ART_DIR / name, thumb):
                return name, thumb.name
            return name, None
        except Exception:
            tmp.unlink(missing_ok=True)
            app.logger.exception("二创图片保存失败")
            return None, None

    # link 的封面 / image 的正文图
    pic = request.files.get("cover") or request.files.get("img")
    name, thumb_name = _save_pic(pic, title)

    if kind == "image":
        if not name:
            flash("图片作品要上传一张图", "error")
            return redirect(form_url)
        row.img_path = name
        row.thumb_path = thumb_name
    else:
        row.cover_path = name or thumb_name
        if thumb_name:
            row.thumb_path = thumb_name

    try:
        db.session.add(row)
        db.session.commit()
        if admin_wallpaper:
            flash("动态壁纸已提交，请在待审核列表中确认。", "success")
            return redirect(url_for("manager_wallpapers"))
        flash("二创已提交，等管理员审核通过后就会出现在专区里", "success")
        return redirect(url_for("fanwork_detail", fid=row.id))
    except Exception:
        db.session.rollback()
        if name:
            (ART_DIR / name).unlink(missing_ok=True)
        app.logger.exception("插入 Fanwork 失败")
        flash("保存失败，请稍后重试", "error")
        return redirect(form_url)


@app.post("/fanwork/<int:fid>/comment")
def fanwork_comment_add(fid):
    """给二创留一句。"""
    if g.user is None:
        flash("请先登录再评论", "error")
        return redirect(url_for("login", next=url_for("fanwork_detail", fid=fid)))

    row = db.session.get(Fanwork, fid)
    if row is None:
        abort(404)

    content = (request.form.get("content") or "").strip()
    if not content:
        flash("评论不能为空", "error")
        return redirect(url_for("fanwork_detail", fid=fid))

    db.session.add(FanworkComment(
        fanwork_id=fid,
        user_id=g.user.id,
        content=content[:1000],
    ))
    db.session.commit()
    return redirect(url_for("fanwork_detail", fid=fid) + "#comments")


@app.post("/fanwork/<int:fid>/comment/<int:cid>/delete")
def fanwork_comment_delete(fid, cid):
    """删评论：本人或管理员。"""
    if g.user is None:
        return redirect(url_for("login"))
    row = db.session.get(FanworkComment, cid)
    if row is None:
        abort(404)
    if not (row.user_id == g.user.id or g.user.is_admin or g.user.is_developer):
        abort(403)
    row.status = "hidden"
    db.session.commit()
    return redirect(url_for("fanwork_detail", fid=fid) + "#comments")


def _fanwork_preview_url(raw):
    """只允许 HTTP(S) 和本站绝对路径，不在服务器抓取投稿链接。"""
    from urllib.parse import urlsplit
    url = (raw or "").strip()
    if not url or "\\" in url or re.search(r"[\x00-\x1f\x7f]", url):
        return ""
    if url.startswith("/") and not url.startswith("//"):
        return url
    try:
        parts = urlsplit(url)
        if (parts.scheme in ("http", "https") and parts.hostname
                and not parts.username and not parts.password and not re.search(r"\s", parts.netloc)):
            return url
    except ValueError:
        pass
    return ""


@app.get("/manager/fanwork")
@admin_required
def manager_fanwork():
    return _fanwork_queue(False)


@app.get("/manager/fanwork/wallpapers")
@admin_required
def manager_wallpapers():
    return _fanwork_queue(True)


def _fanwork_queue(wallpapers):
    """二创审核，与画作审核分开。"""
    status = request.args.get("status", "pending")
    if status not in ("pending", "visible", "hidden"):
        status = "pending"
    category = Fanwork.kind == "wallpaper" if wallpapers else Fanwork.kind != "wallpaper"
    counts = dict(db.session.execute(
        db.select(Fanwork.status, func.count()).where(category).group_by(Fanwork.status)
    ).all())
    other = db.session.scalar(db.select(func.count()).select_from(Fanwork).where(
        ~category, Fanwork.status == "pending")) or 0
    per_page = 12
    pages = max(1, (counts.get(status, 0) + per_page - 1) // per_page)
    number = min(pages, max(1, request.args.get("p", 1, type=int)))
    query = db.select(Fanwork, User).outerjoin(User, Fanwork.user_id == User.id).where(
        category, Fanwork.status == status
    )
    if status == "visible":
        query = query.order_by(Fanwork.pinned.desc())
    rows = db.session.execute(
        query.order_by(Fanwork.id.asc() if status == "pending" else Fanwork.id.desc())
        .offset((number - 1) * per_page).limit(per_page)
    ).all()
    return render_template(
        "manager_fanwork.html", wallpapers=wallpapers, other=other,
        scenes=_WALLPAPER_SCENES, public_scenes=dict(_wallpaper_scenes()) if wallpapers else {},
        rows=rows, counts=counts, status=status,
        number=number, pages=pages, split_tags=split_tags, preview_url=_fanwork_preview_url,
    )


@app.post("/manager/fanwork/<int:fid>/<action>")
@admin_required
def manager_fanwork_action(fid, action):
    """后台：审核通过 / 下架 / 删除 / 置顶。"""
    row = db.session.scalar(db.select(Fanwork).where(Fanwork.id == fid).with_for_update())
    if row is None:
        abort(404)

    previous = request.form.get("status")
    back = url_for("manager_wallpapers" if row.kind == "wallpaper" else "manager_fanwork",
                   status=previous or row.status,
                   p=request.form.get("p", 1, type=int))
    if previous and previous != row.status:
        db.session.rollback()
        flash("这条投稿已被处理，请查看最新状态。", "warning")
        return redirect(back)

    if action == "approve":
        if row.kind in ("link", "wallpaper") and not _fanwork_preview_url(row.link_url):
            abort(400, "作品链接无效")
        row.status = "visible"
    elif action == "hide":
        row.status = "hidden"
        row.pinned = False
    elif action == "pin":
        if row.status != "visible":
            abort(400)
        row.pinned = request.form["pinned"] == "1" if "pinned" in request.form else not row.pinned
    elif action == "delete":
        for nm in (row.img_path, row.thumb_path, row.cover_path):
            if nm:
                try:
                    (ART_DIR / nm).unlink(missing_ok=True)
                except Exception:
                    pass
        db.session.delete(row)
    else:
        abort(400)

    db.session.commit()
    flash("已处理", "success")
    return redirect(back)


@app.route("/art/upload", methods=["GET", "POST"])
def art_upload():
    """上传画作（需登录）。"""
    if g.user is None:
        flash("请先登录再上传画作", "error")
        return redirect(url_for("login", next=url_for("art_upload")))

    # ?kind=fanwork 走二创专区，默认是画家专区
    kind = (request.args.get("kind") or request.form.get("kind") or "art").strip()
    if kind not in ("art", "fanwork"):
        kind = "art"

    if request.method == "GET":
        return render_template("art_upload.html", kind=kind)

    title = (request.form.get("title") or "").strip()
    desc = (request.form.get("description") or "").strip()
    tags = normalize_tags(request.form.get("tags") or "")

    if not title:
        flash("给画起个名字吧", "error")
        return redirect(url_for("art_upload"))
    if len(title) > 80:
        flash("标题最多 80 字", "error")
        return redirect(url_for("art_upload"))
    if len(desc) > 2000:
        flash("描述最多 2000 字", "error")
        return redirect(url_for("art_upload"))

    f = request.files.get("image")
    if f is None or not f.filename:
        flash("请选择要上传的画", "error")
        return redirect(url_for("art_upload"))

    head = f.stream.read(64)
    f.stream.seek(0)
    sniffed = sniff_image(head)
    if sniffed is None:
        flash("不是有效的图片（仅支持 jpg / png / gif / webp）", "error")
        return redirect(url_for("art_upload"))
    mime, ext = sniffed

    f.stream.seek(0, os.SEEK_END)
    size = f.stream.tell()
    f.stream.seek(0)
    if size <= 0:
        flash("图片是空文件", "error")
        return redirect(url_for("art_upload"))
    if size > ART_MAX_BYTES:
        flash("图片不能超过 %d MB" % (ART_MAX_BYTES // 1048576), "error")
        return redirect(url_for("art_upload"))

    # 落盘：art_<userid>_<title>
    safe_title = _SAFE_RE.sub("_", title).strip("_")[:40].strip("_") or "artwork"
    stem = "art%d_%s" % (g.user.id, safe_title)
    tmp = ART_DIR / (".upload-%s.part" % uuid.uuid4().hex)
    try:
        f.save(tmp)
        name = unique_link(tmp, ART_DIR, stem, ext)
    except Exception:
        tmp.unlink(missing_ok=True)
        app.logger.exception("保存画作失败")
        flash("图片保存失败，请稍后重试", "error")
        return redirect(url_for("art_upload"))

    # 生成缩略图（失败不影响上传，只是列表会退回原图）
    thumb_name = None
    thumb_tmp = ART_DIR / (".thumb-%s.part" % uuid.uuid4().hex)
    if make_art_thumb(ART_DIR / name, thumb_tmp):
        try:
            thumb_name = unique_link(thumb_tmp, ART_DIR, stem + "_thumb", ".jpg")
        except Exception:
            thumb_tmp.unlink(missing_ok=True)
            app.logger.exception("缩略图落盘失败")

    row = Artwork(
        user_id=g.user.id,
        title=title,
        description=desc or None,
        img_path=name,
        thumb_path=thumb_name,
        tags=tags or None,
        kind=kind,
        status="pending",   # 先审核再公开
    )
    try:
        db.session.add(row)
        db.session.commit()
        if kind == "fanwork":
            flash("二创已提交，等管理员审核通过后就会出现在二创专区里", "success")
        else:
            flash("画作已提交，等管理员审核通过后就会出现在画廊里", "success")
        return redirect(url_for("art_detail", aid=row.id))
    except Exception:
        db.session.rollback()
        (ART_DIR / name).unlink(missing_ok=True)
        app.logger.exception("插入 Artwork 失败")
        flash("保存失败，请稍后重试", "error")
        return redirect(url_for("art_upload"))


@app.route("/art/<int:aid>")
def art_detail(aid):
    art = db.session.get(Artwork, aid)
    if art is None:
        abort(404)
    if art.status != "visible":
        can_see = (g.user is not None and
                   (art.user_id == g.user.id or g.user.is_admin or g.user.is_developer))
        if not can_see:
            abort(404)

    author = db.session.get(User, art.user_id)

    # ---- 评论 ----
    cmt_rows = db.session.scalars(
        db.select(ArtComment)
        .where(ArtComment.art_id == aid, ArtComment.status == "visible")
        .order_by(ArtComment.id.asc())
    ).all()

    cmt_user_ids = {c.user_id for c in cmt_rows if c.user_id}
    cmt_users = {}
    if cmt_user_ids:
        for u in db.session.scalars(
            db.select(User).where(User.id.in_(cmt_user_ids))
        ).all():
            cmt_users[u.id] = u

    is_owner = (g.user is not None and art.user_id == g.user.id)
    is_admin = (g.user is not None and (g.user.is_admin or g.user.is_developer))

    comments = []
    for c in cmt_rows:
        cu = cmt_users.get(c.user_id) if c.user_id else None
        comments.append({
            "id": c.id,
            "content": c.content,
            "created_at": c.created_at,
            "user_id": c.user_id,
            "user_name": (cu.display_name if cu else "已注销"),
            "avatar_url": ("/avatar/%d?v=2" % cu.id) if cu else None,
            "can_delete": bool(
                g.user is not None and (
                    (c.user_id and c.user_id == g.user.id) or is_owner or is_admin
                )
            ),
        })

    return render_template(
        "art_detail.html",
        art=art,
        author=author,
        tags=split_tags(art.tags),
        can_delete=_art_owner_or_admin(art),
        logged_in=g.user is not None,
        comments=comments,
        comment_count=len(comments),
    )


@app.post("/art/<int:aid>/delete")
def art_delete(aid):
    art = db.session.get(Artwork, aid)
    if art is None:
        abort(404)
    if not _art_owner_or_admin(art):
        abort(403)

    try:
        (ART_DIR / art.img_path).unlink(missing_ok=True)
        if art.thumb_path:
            (ART_DIR / art.thumb_path).unlink(missing_ok=True)
    except Exception:
        app.logger.exception("删除画作文件失败")

    db.session.delete(art)
    db.session.commit()
    flash("画作已删除", "success")
    return redirect(url_for("art_gallery"))

@app.post("/art/<int:aid>/comment")
def art_comment_add(aid):
    """给画作发评论（需登录）。"""
    art = db.session.get(Artwork, aid)
    if art is None:
        abort(404)
    if g.user is None:
        flash("登录后才能评论", "warning")
        return redirect(url_for("login", next=request.path))

    content = (request.form.get("content") or "").strip()
    if not content:
        flash("评论不能为空", "error")
        return redirect(url_for("art_detail", aid=aid))
    if len(content) > 1000:
        flash("评论太长啦（最多 1000 字）", "error")
        return redirect(url_for("art_detail", aid=aid))

    db.session.add(ArtComment(
        art_id=aid,
        user_id=g.user.id,
        content=content,
        status="visible",
    ))
    db.session.commit()
    flash("评论成功", "success")
    return redirect(url_for("art_detail", aid=aid) + "#comments")


@app.post("/art/<int:aid>/comment/<int:cid>/delete")
def art_comment_delete(aid, cid):
    """删评论：评论作者本人 / 画作作者 / 管理员。"""
    if g.user is None:
        abort(403)

    c = db.session.get(ArtComment, cid)
    if c is None or c.art_id != aid:
        abort(404)

    art = db.session.get(Artwork, aid)
    allowed = (
        c.user_id == g.user.id
        or (art is not None and art.user_id == g.user.id)
        or g.user.is_admin
        or g.user.is_developer
    )
    if not allowed:
        abort(403)

    c.status = "deleted"
    db.session.commit()
    flash("评论已删除", "success")
    return redirect(url_for("art_detail", aid=aid) + "#comments")



# ---- 画作审核（管理员）----

@app.route("/admin")
@admin_required
def admin_home():
    """管理后台首页：把所有管理入口集中在这里。"""
    art_pending = db.session.scalar(
        db.select(func.count()).select_from(Artwork).where(Artwork.status == "pending")
    ) or 0
    fanwork_pending = db.session.scalar(
        db.select(func.count()).select_from(Fanwork).where(Fanwork.status == "pending", Fanwork.kind != "wallpaper")
    ) or 0
    wallpaper_pending = db.session.scalar(
        db.select(func.count()).select_from(Fanwork).where(Fanwork.status == "pending", Fanwork.kind == "wallpaper")
    ) or 0
    user_pending = db.session.scalar(
        db.select(func.count()).select_from(User).where(User.status == "pending")
    ) or 0

    return render_template(
        "admin.html",
        art_pending=art_pending,
        fanwork_pending=fanwork_pending,
        wallpaper_pending=wallpaper_pending,
        user_pending=user_pending,
    )


@app.route("/manager/art")
@admin_required
def manager_art():
    """画作审核台：待审 + 已通过，可批量处理。"""
    pending = db.session.scalars(
        db.select(Artwork).where(Artwork.status == "pending").order_by(Artwork.id.desc())
    ).all()
    visible = db.session.scalars(
        db.select(Artwork).where(Artwork.status == "visible")
        .order_by(Artwork.pinned.desc(), Artwork.id.desc()).limit(60)
    ).all()

    # 作者信息
    ids = {a.user_id for a in pending} | {a.user_id for a in visible}
    authors = {}
    if ids:
        for u in db.session.scalars(db.select(User).where(User.id.in_(ids))).all():
            authors[u.id] = u

    def pack(rows):
        out = []
        for a in rows:
            u = authors.get(a.user_id)
            out.append({
                "id": a.id,
                "title": a.title,
                "image_url": a.image_url,
                "thumb_url": a.thumb_url,
                "description": a.description or "",
                "tags": split_tags(a.tags),
                "created_at": a.created_at,
                "author_name": u.display_name if u else "已注销",
                "author_id": a.user_id,
                "status": a.status,
                "pinned": bool(a.pinned), "featured": bool(a.featured), "kind": a.kind,
                "feature_rewarded": bool(a.feature_rewarded),
            })
        return out

    return render_template(
        "manager_art.html",
        pending=pack(pending),
        visible=pack(visible),
    )


@app.route("/manager/art/<int:aid>/pin", methods=["GET", "POST"])
@admin_required
def manager_art_pin(aid):
    """切换画作置顶状态。置顶的画作在画廊里排最前面。

    正常走 AJAX（POST）拿 JSON；如果是直接在地址栏打开的（GET），
    就跳回后台，免得页面上只剩一串 JSON。
    """
    art = db.session.get(Artwork, aid)
    if art is None:
        if request.method == "GET":
            flash("画作不存在", "warning")
            return redirect(url_for("manager_art"))
        return jsonify(ok=False, error="画作不存在"), 404

    if request.method == "GET":
        return redirect(url_for("manager_art"))

    art.pinned = not bool(art.pinned)
    db.session.commit()
    return jsonify(ok=True, pinned=bool(art.pinned))


@app.post("/manager/art/<int:aid>/feature")
@admin_required
def manager_art_feature(aid):
    target = request.form.get("featured")
    if target not in ("0", "1"):
        abort(400)
    # Lock the artwork and author, then commit the reward and flags together.
    art = db.session.scalar(db.select(Artwork).where(Artwork.id == aid)
                            .with_for_update().execution_options(populate_existing=True))
    if art is None or art.kind != "art" or art.status != "visible":
        abort(404)
    message = "已取消精选，已发经验保留。" if target == "0" else "已精选，本作不重复发放经验。"
    if target == "1" and not art.feature_rewarded:
        author = db.session.scalar(db.select(User).where(User.id == art.user_id)
                                   .with_for_update().execution_options(populate_existing=True))
        if author is None or not author.is_active:
            flash("作者账号不可用，未设为精选。", "error")
            return redirect(url_for("manager_art"))
        gained = author.add_exp(200)
        art.feature_rewarded = True
        message = f"已精选，作者经验 +{gained}" + ("（已达等级上限）" if gained < 200 else "")
    art.featured = target == "1"
    db.session.commit()
    flash(message, "success")
    return redirect(url_for("manager_art"))




@app.post("/manager/art/<int:aid>/approve")
@admin_required
def manager_art_approve(aid):
    art = db.session.get(Artwork, aid)
    if art is None:
        abort(404)
    art.status = "visible"
    db.session.commit()
    flash("「%s」已通过审核" % art.title, "success")
    return redirect(url_for("manager_art"))


@app.post("/manager/art/<int:aid>/reject")
@admin_required
def manager_art_reject(aid):
    """驳回：直接删掉（图也一起删）。"""
    art = db.session.get(Artwork, aid)
    if art is None:
        abort(404)
    try:
        (ART_DIR / art.img_path).unlink(missing_ok=True)
        if art.thumb_path:
            (ART_DIR / art.thumb_path).unlink(missing_ok=True)
    except Exception:
        app.logger.exception("删除画作文件失败")
    title = art.title
    db.session.delete(art)
    db.session.commit()
    flash("「%s」已驳回并删除" % title, "success")
    return redirect(url_for("manager_art"))


@app.post("/manager/art/<int:aid>/hide")
@admin_required
def manager_art_hide(aid):
    """已公开的画作下架。"""
    art = db.session.get(Artwork, aid)
    if art is None:
        abort(404)
    art.status = "hidden"
    db.session.commit()
    flash("「%s」已下架" % art.title, "success")
    return redirect(url_for("manager_art"))


@app.route("/manager/recWorks/new")
@admin_required
def recworks_new():
    """新增作品推荐。"""
    # 群成员列表：填 QQ 号时自动带出昵称
    members = []
    for m in db.session.scalars(db.select(GroupMember).order_by(GroupMember.id)).all():
        members.append({
            "qq": m.qq_id or "",
            "name": m.card or m.nickname or "",
            "tag": m.group_tag or "",
        })

    return render_template("recworks_new.html", members=members,
                           link_kinds=LINK_KINDS)


@app.route("/sitemap.xml")
def sitemap_xml():
    """站点地图：静态页 + 作品详情 + 用户主页。"""
    urls = []

    # 静态 / 功能页
    for path, pr in (
        ("/index.html", "1.0"),
        ("/RecWorks.html", "0.9"),
        ("/ew.html", "0.8"),
        ("/devs.html", "0.6"),
        ("/sponsor.html", "0.6"),
        ("/checkin", "0.7"),
        ("/chat", "0.7"),
        ("/guestbook", "0.7"),
        ("/login", "0.4"),
        ("/register", "0.4"),
    ):
        urls.append((SITE_BASE + path, pr, None))

    # 作品详情页
    works = db.session.scalars(
        db.select(recWorks).order_by(recWorks.id.desc())
    ).all()
    for w in works:
        urls.append((SITE_BASE + "/works/%d" % w.id, "0.7", None))

    # 画作详情
    for a in db.session.scalars(
        db.select(Artwork).where(Artwork.status == "visible").order_by(Artwork.id.desc())
    ).all():
        urls.append((SITE_BASE + "/art/%d" % a.id, "0.6", None))

    # 已激活的用户主页
    users = db.session.scalars(
        db.select(User).where(User.status == "active", User.is_active == True)
    ).all()
    for u in users:
        urls.append((SITE_BASE + "/u/%d" % u.id, "0.5", None))

    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">',
    ]
    for loc, pr, _ in urls:
        lines.append("  <url>")
        lines.append("    <loc>%s</loc>" % loc)
        lines.append("    <priority>%s</priority>" % pr)
        lines.append("  </url>")
    lines.append("</urlset>")

    return Response("\n".join(lines), mimetype="application/xml")


@app.route("/robots.txt")
def robots_txt():
    body = "User-agent: *\nAllow: /\n\nSitemap: %s/sitemap.xml\n" % SITE_BASE
    return Response(body, mimetype="text/plain")


@app.route("/api/me")
def api_me():
    """给静态页顶栏用：告诉前端当前有没有登录、头像用哪个 QQ。"""
    if not g.user:
        return jsonify(logged_in=False)
    u = g.user
    return jsonify(
        logged_in=True,
        id=u.id,
        profile_url="/u/%d" % u.id,
        username=u.username,
        display_name=u.display_name,
        nickname=u.nickname or "",
        qq_id=u.qq_id or "",
        role=u.role,
        is_admin=u.is_admin,
        is_developer=u.is_developer,
        level=u.level,
        level_cap=u.level_cap,
        level_tier=u.level_tier,
        exp=int(u.exp or 0),
        level_percent=u.level_percent,
        tag_colors=u.tag_colors or "",
    )


@app.route("/manager/top_name" ,methods=["POST"])
@login_required
def manager_top_name():
    """保存本周榜单：有记录就改，没有就建（原来每次 INSERT，点几次就多几条）。"""
    row = db.session.scalars(db.select(Ranking).order_by(Ranking.id)).first()
    if row is None:
        row = Ranking()
        db.session.add(row)

    for i in (1, 2, 3):
        name = (request.form.get("top%d_name" % i) or "").strip()
        qq = (request.form.get("top%d_qqid" % i) or "").strip()
        setattr(row, "top%d_name" % i, name[:255] or None)
        setattr(row, "top%d_qqid" % i, qq[:255] or None)
        # 留了名字没填 QQ，说明是手填的，QQ 留空即可

    db.session.commit()
    flash("本周榜单已保存", "success")
    return redirect(url_for("manager"))


@app.post("/manager/top_name/clear")
@admin_required
def manager_top_name_clear():
    """清空榜单。"""
    db.session.execute(db.delete(Ranking))
    db.session.commit()
    flash("榜单已清空", "success")
    return redirect(url_for("manager"))


@app.route("/manager")
@app.route("/manager")
@admin_required
def manager():
    """本周乐色王：只负责榜单，作品推荐在 /manager/recWorks。"""
    rank = db.session.scalars(db.select(Ranking).order_by(Ranking.id)).first()

    # 群成员白名单，给输入框做自动补全
    members = []
    for m in db.session.scalars(db.select(GroupMember).order_by(GroupMember.id)).all():
        members.append({
            "qq": m.qq_id or "",
            "name": m.card or m.nickname or m.qq_id or "",
            "tag": m.group_tag or "",
        })

    return render_template("manager.html", rank=rank, members=members)
@app.route("/")
@app.route("/index.html")
def home():
    """站点首页：直接返回项目根目录的静态页面。"""
    return send_from_directory(app.root_path, "index.html")


@app.route("/background.png")
def background():
    """兼容旧的前端背景图地址。"""
    return send_from_directory(os.path.join(app.static_folder, "img"), "background.png")

def _style_github_chart(svg: bytes) -> bytes:
    """把 ghchart 出的绿色热力图换成站点的紫色，并补上 viewBox 好缩放。

    ghchart 的颜色是写死在每个 rect 的 style 里的（fill:#xxxxxx），
    所以直接做字节替换，比解析 XML 快也不会引入依赖。
    """
    for src, dst in GITHUB_CHART_PALETTE.items():
        svg = svg.replace(src, dst)

    # 没有 viewBox 的 SVG 一旦改变显示尺寸就会变形，补一个
    if b"viewBox" not in svg[:800]:
        m = re.search(rb'<svg[^>]*width="(\d+)"[^>]*height="(\d+)"', svg)
        if m:
            w, h = m.group(1).decode(), m.group(2).decode()
            svg = svg.replace(
                m.group(0),
                m.group(0) + b' viewBox="0 0 ' + w.encode() + b" " + h.encode() + b'"',
                1,
            )
    return svg


@app.get("/api/github-contributions.svg")
def github_contributions_svg():
    """GitHub 贡献图：服务端抓一次、缓存一段时间，抓不到就继续用上一份。

    页面里 <img src> 直接引这个地址。带 ?refresh=1 可以强制重新抓。
    缓存文件就是 static/img 下那张 SVG，所以就算这个路由以后挂了，
    直接访问静态文件也能看到上一次的图。
    """
    import urllib.request

    cache = GITHUB_CHART_PATH
    force = (request.args.get("refresh") or "").lower() in ("1", "true", "yes", "y")

    age = None
    if cache.exists():
        age = time.time() - cache.stat().st_mtime

    need_fetch = force or age is None or age > GITHUB_CHART_TTL

    if need_fetch:
        try:
            req = urllib.request.Request(
                GITHUB_CHART_URL % GITHUB_LOGIN,
                headers={"User-Agent": "qiu_web/1.0 (+%s)" % SITE_BASE},
            )
            with urllib.request.urlopen(req, timeout=20) as r:
                body = r.read()

            # 只接受真正的 SVG，防止把错误页写进缓存
            if b"<svg" in body[:600] and len(body) > 2000:
                body = _style_github_chart(body)
                cache.parent.mkdir(parents=True, exist_ok=True)
                tmp = cache.with_name(cache.name + ".tmp")
                tmp.write_bytes(body)
                tmp.replace(cache)
                app.logger.info("GitHub 贡献图已更新：%d 字节", len(body))
            else:
                app.logger.warning("GitHub 贡献图返回的不是 SVG，跳过")
        except Exception:
            # 抓不到就用旧图，不打断页面
            app.logger.warning("GitHub 贡献图抓取失败，继续用缓存", exc_info=True)

    if cache.exists():
        age = int(time.time() - cache.stat().st_mtime)
        resp = Response(cache.read_bytes(), mimetype="image/svg+xml")
        resp.headers["Cache-Control"] = "public, max-age=600"
        resp.headers["X-Chart-Age"] = str(age)
        return resp

    fallback = (
        '<svg xmlns="http://www.w3.org/2000/svg" width="828" height="128" '
        'viewBox="0 0 828 128"><text x="14" y="70" font-family="sans-serif" '
        'font-size="13" fill="#9aa4a0">贡献图暂时取不到，稍后再试</text></svg>'
    )
    return Response(fallback, mimetype="image/svg+xml")




@app.route("/login",methods=["GET","POST"])
def login():
    if request.method == "GET":
        if g.user:
            return redirect(url_for('manager'))
        return render_template("login.html")

    username = (request.form.get("username") or "").strip()
    password = request.form.get("password") or ""
    user = db.session.scalar(db.select(User).where(User.username == username))

    # 失败次数限流（先查锁）
    lock_key = (client_ip(), username)
    fails, last_at = _login_fails.get(lock_key, [0, None])
    if last_at is not None and fails >= LOGIN_MAX_FAILS:
        waited = (datetime.now() - last_at).total_seconds() / 60
        if waited < LOGIN_LOCK_MINUTES:
            flash("失败次数太多，请 %d 分钟后再试" % int(LOGIN_LOCK_MINUTES - waited), "error")
            return redirect(url_for('login'))
        _login_fails.pop(lock_key, None)

    if user is None or not user.check_password(password):
        fails, _ = _login_fails.get(lock_key, [0, None])
        _login_fails[lock_key] = [fails + 1, datetime.now()]
        app.logger.warning("[login] 失败 %s from %s", username, client_ip())
        flash("用户名或密码不对", "error")
        return redirect(url_for('login'))

    _login_fails.pop(lock_key, None)
    if user.is_pending:
        flash("这个账号还在等管理员审核，通过后就能登录", "warning")
        return redirect(url_for('login'))
    if not user.is_active:
        flash("这个账号已被停用，请联系管理员", "error")
        return redirect(url_for('login'))

    user.last_login = datetime.now()
    db.session.commit()

    issue_session(user)
    # 只有群主 / 群管理员进后台，普通成员回首页
    if user.is_admin:
        return redirect(url_for('manager'))
    return redirect(url_for('home'))


# SQLite 临时状态供同一台机器上的多个 uWSGI worker 共享，不写入用户资料。
_PRESENCE_TTL = 90
_PRESENCE_DIR = Path(os.environ.get("QIU_PRESENCE_DIR") or (
    "/var/lib/qiu-fox" if Path("/var/lib/qiu-fox").is_dir() else app.instance_path
))


def _presence(uid=None, *, remove=False, read=False):
    import sqlite3
    from contextlib import closing

    now = int(time.time())
    cutoff = now - _PRESENCE_TTL
    _PRESENCE_DIR.mkdir(mode=0o700, parents=True, exist_ok=True)
    with closing(sqlite3.connect(str(_PRESENCE_DIR / "presence.sqlite3"), timeout=1)) as conn, conn:
        conn.execute("CREATE TABLE IF NOT EXISTS live (uid INTEGER PRIMARY KEY, seen INTEGER NOT NULL)")
        if remove:
            conn.execute("DELETE FROM live WHERE uid=?", (uid,))
        elif uid is not None:
            conn.execute("DELETE FROM live WHERE seen<=?", (cutoff,))
            conn.execute("INSERT OR REPLACE INTO live(uid,seen) VALUES (?,?)", (uid, now))
        if read:
            return [r[0] for r in conn.execute("SELECT uid FROM live WHERE seen>?", (cutoff,))]
    return []


@app.post("/api/presence")
def site_presence():
    # 同源脚本请求；身份只取已校验的会话，不接受客户端指定的用户 ID。
    if request.headers.get("X-Qiu-Presence") != "1" or request.headers.get("Sec-Fetch-Site", "same-origin") != "same-origin":
        abort(403)
    u = g.user
    active = bool(u and u.is_active and u.status == "active")
    read = request.args.get("summary") == "1"
    ids = _presence(u.id if active else None, read=read) if active or read else []
    labels = {}
    if ids:
        members = db.session.execute(db.select(User.id, User.presence_text).where(
            User.id.in_(ids), User.status == "active", User.is_active.is_(True)
        )).all()
        ids = [uid for uid, _ in members]
        if active:
            labels = {uid: label for uid, label in members if label}
    response = jsonify(count=len(ids), ids=ids if active else None, labels=labels, logged_in=active,
                       unread=dm_unread(u.id) if active and request.args.get('inbox') else 0)
    response.headers["Cache-Control"] = "private, no-store"
    return response




@app.post("/logout")
def logout():
    if g.user is not None:
        try:
            _presence(g.user.id, remove=True)
        except Exception:
            app.logger.exception("在线状态清除失败")
    session.clear()
    return redirect(url_for('login'))


from direct_messages import register as register_dm
dm_unread = register_dm(app, db, User, _EMOJI_MAP)

from fox_ai import register as register_fox_ai
register_fox_ai(app)
from fox_profile import register as register_fox_profile
register_fox_profile(app, user_profile)

if __name__ == "__main__":
    # 仅本地调试用；线上由 uWSGI / Gunicorn 通过 app 对象启动
    app.run(host="127.0.0.1", port=int(os.environ.get("QIU_PORT", "5000")), debug=False)



    

