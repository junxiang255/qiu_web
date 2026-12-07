# -*- coding: utf-8 -*-
"""站点配置模板。

用法：复制为 config.py 后填入真实值，config.py 不会提交到仓库。

    cp config.example.py config.py

所有值都可以用环境变量覆盖，环境变量优先。
"""
import os

# ---- 数据库 ----
HOSTNAME = os.environ.get("QIU_DB_HOST", "127.0.0.1")
PORT = int(os.environ.get("QIU_DB_PORT", "3306"))
USERNAME = os.environ.get("QIU_DB_USER", "qiu_web")
# ---------------------------------------------------------------
# 凭据取值：环境变量优先，其次同目录的 uwsgi.ini
#
# 为什么要有第二来源：cron 跑的运维脚本（导出推荐、同步群成员）
# 不是 uwsgi 启动的，拿不到 uwsgi.ini 里 env= 注入的变量。
# 早前把 config.py 改成只能读环境变量后，导出脚本每次 cron 都崩，
# 推荐页停了三天。这里兜一层，两类进程共用同一个来源。
# ---------------------------------------------------------------


def _read_uwsgi_env(key):
    """从同目录的 uwsgi.ini 里读 env=KEY=value。"""
    try:
        here = os.path.dirname(os.path.abspath(__file__))
        with open(os.path.join(here, "uwsgi.ini"), encoding="utf-8", errors="ignore") as f:
            prefix = "env=" + key + "="
            for line in f:
                line = line.strip()
                if line.startswith(prefix):
                    return line[len(prefix):]
    except OSError:
        pass
    return None


def _secret_or_raise(key):
    """环境变量 > uwsgi.ini，都没有就报错（不静默给默认值）。"""
    val = os.environ.get(key) or _read_uwsgi_env(key)
    if not val:
        raise RuntimeError(
            "%s 缺失：环境变量和 uwsgi.ini 的 env= 行里都没有。"
            "部署时在 uwsgi.ini 加一行 env=%s=你的密码" % (key, key)
        )
    return val


PASSWORD = _secret_or_raise("QIU_DB_PASSWORD")
DATABASE = os.environ.get("QIU_DB_NAME", "qiu_web")
CHARSET = "utf8mb4"

# pymysql 直连用（/api/top_name、/api/top_qqid）
DB_CONFIG = {
    "host": HOSTNAME,
    "user": USERNAME,
    "password": PASSWORD,
    "database": DATABASE,
    "ssl_disabled": True,
    "charset": CHARSET,
}

# SQLAlchemy / Flask-Migrate 用
SQLALCHEMY_DATABASE_URI = (
    f"mysql+pymysql://{USERNAME}:{PASSWORD}@{HOSTNAME}:{PORT}/{DATABASE}?charset={CHARSET}"
)

# ---- 会话密钥 ----
# 生成一个随机值：python -c "import secrets;print(secrets.token_urlsafe(32))"
SECRET_KEY = _secret_or_raise("QIU_SECRET_KEY")
