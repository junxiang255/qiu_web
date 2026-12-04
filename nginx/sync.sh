#!/bin/bash
# 把服务器上的 nginx 配置拉到项目里，方便版本管理和 review
#
# 用法：  bash sync.sh          # 从服务器拉
#         bash sync.sh --push   # 反向：把本地的推到服务器（谨慎）
set -eu

SSH_HOST="${QIU_SSH:-ecs-root}"
REMOTE_PANEL=/www/server/panel/vhost/nginx
LOCAL_DIR="$(cd "$(dirname "$0")" && pwd)"
MODE="${1:-pull}"

if [ "$MODE" = "--push" ]; then
    echo "!! 反向同步：本地 → 服务器"
    read -p "确认把本地配置覆盖到服务器？(yes) " ok
    [ "$ok" = "yes" ] || exit 1

    ssh "$SSH_HOST" "cp -a $REMOTE_PANEL/python_qiu_web.conf /www/backup/qiu_web/deploy/python_qiu_web.conf.bak.\$(date +%H%M%S)" 2>/dev/null || true
    scp -q "$LOCAL_DIR/qiu_web.conf" "$SSH_HOST:$REMOTE_PANEL/python_qiu_web.conf"
    scp -q "$LOCAL_DIR/folia.conf" "$SSH_HOST:$REMOTE_PANEL/folia.conf"
    scp -q "$LOCAL_DIR/0.ratelimit.conf" "$SSH_HOST:$REMOTE_PANEL/0.ratelimit.conf"
    for f in "$LOCAL_DIR"/extension/*.conf; do
        [ -f "$f" ] || continue
        scp -q "$f" "$SSH_HOST:$REMOTE_PANEL/extension/qiu_web/$(basename "$f")"
    done
    ssh "$SSH_HOST" "/www/server/nginx/sbin/nginx -t && /www/server/nginx/sbin/nginx -s reload"
    echo "已推送并重载"
    exit 0
fi

echo "=== 从 $SSH_HOST 拉配置 ==="
mkdir -p "$LOCAL_DIR/extension"

echo "  主站 python_qiu_web.conf"
scp -q "$SSH_HOST:$REMOTE_PANEL/python_qiu_web.conf" "$LOCAL_DIR/qiu_web.conf"

echo "  Folia folia.conf"
scp -q "$SSH_HOST:$REMOTE_PANEL/folia.conf" "$LOCAL_DIR/folia.conf"

echo "  限流区 0.ratelimit.conf"
scp -q "$SSH_HOST:$REMOTE_PANEL/0.ratelimit.conf" "$LOCAL_DIR/0.ratelimit.conf" 2>/dev/null || echo "    （远程没有，跳过）"

echo "  主站扩展 extension/qiu_web/*.conf"
ssh "$SSH_HOST" "ls $REMOTE_PANEL/extension/qiu_web/*.conf 2>/dev/null" | while read -r remote; do
    [ -n "$remote" ] || continue
    name=$(basename "$remote")
    scp -q "$SSH_HOST:$remote" "$LOCAL_DIR/extension/$name"
    echo "    $name"
done

echo
echo "=== 拉完 ==="
echo "  文件数: $(find "$LOCAL_DIR" -name '*.conf' | wc -l)"
echo "  改动:"
cd "$LOCAL_DIR/.." && git status --porcelain nginx/ 2>/dev/null | sed 's/^/    /' || true
