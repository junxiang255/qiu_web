// 哔哩哔哩扫码登录页：二维码和轮询走 /api/bili/*（bili_login.py）。
// 凭据在 HttpOnly cookie bili_auth 里，这里不碰任何 cookie 值。
(() => {
    const el = (id) => document.getElementById(id);
    const loginView = el('login-view');
    const meView = el('me-view');
    const qr = el('qr');
    const hint = el('hint');
    const statusEl = el('status');
    const clockEl = el('clock');
    const renew = el('renew');

    const POLL_MS = 2000;
    const MAX_MS = 180000;   // 二维码 3 分钟后前端不再等

    let poll = null, tickTimer = null, key = null, started = 0, canRenewAt = 0;

    function setStatus(text) { statusEl.textContent = text || ''; }

    function stop() {
        clearTimeout(poll); poll = null;
        clearInterval(tickTimer); tickTimer = null;
        key = null;
    }

    function tick() {
        if (!started) return;
        const left = Math.max(0, Math.ceil((MAX_MS - (Date.now() - started)) / 1000));
        clockEl.textContent = Math.floor(left / 60) + ':' + String(left % 60).padStart(2, '0');
        clockEl.classList.toggle('urgent', left <= 30);
        if (left <= 0) {
            stop();
            hint.hidden = false;
            hint.textContent = '已过期';
            setStatus('二维码已过期，请刷新');
        }
    }

    function showMe(me) {
        loginView.hidden = true;
        meView.hidden = false;
        el('me-name').textContent = me.uname || 'B 站用户';
        const bits = ['UID ' + (me.mid || '-')];
        if (me.level) bits.push('LV' + me.level);
        if (me.vip) bits.push('大会员');
        el('me-meta').textContent = bits.join(' · ');
        const av = el('me-avatar');
        if (me.face) {
            av.src = me.face.startsWith('//') ? 'https:' + me.face : me.face;
            av.hidden = false;
        } else {
            av.hidden = true;
        }
    }

    function showLogin() {
        meView.hidden = true;
        loginView.hidden = false;
        refresh();
    }

    function refresh() {
        stop();
        started = Date.now();
        qr.innerHTML = '';
        hint.hidden = false;
        hint.textContent = '正在生成二维码…';
        renew.hidden = true;
        setStatus('准备扫码');

        fetch('/api/bili/qrcode', { method: 'POST', cache: 'no-store' })
            .then((r) => r.json())
            .then((d) => {
                if (!d.ok) {
                    hint.textContent = '生成失败';
                    setStatus(d.msg || '出错了，请稍后再试');
                    renew.hidden = false;
                    return;
                }
                key = d.qrcode_key;
                qr.innerHTML = d.svg || '';
                hint.hidden = true;
                setStatus('请用 B 站 App 扫码');
                canRenewAt = Date.now() + 2000;
                renew.hidden = false;
                tickTimer = setInterval(tick, 1000);
                tick();
                poll = setTimeout(check, POLL_MS);
            })
            .catch(() => {
                hint.textContent = '生成失败';
                setStatus('网络错误，请稍后再试');
                renew.hidden = false;
            });
    }

    function check() {
        if (!key) return;
        if (document.hidden) { poll = setTimeout(check, 1000); return; }
        fetch('/api/bili/qrcode/poll?qrcode_key=' + encodeURIComponent(key), { cache: 'no-store' })
            .then((r) => r.json())
            .then((d) => {
                if (d.status === 'success') {
                    stop();
                    setStatus('登录成功，正在读取账号…');
                    loadMe();
                    return;
                }
                if (d.status === 'expired') {
                    stop();
                    setStatus('二维码已过期，请刷新');
                    return;
                }
                if (d.status === 'scanned') {
                    setStatus('已扫码，请在手机上确认');
                } else if (d.ok) {
                    setStatus('请用 B 站 App 扫码');
                } else {
                    setStatus(d.msg || '出错了，请刷新后重试');
                    return;
                }
                poll = setTimeout(check, POLL_MS);
            })
            .catch(() => { poll = setTimeout(check, 3000); });
    }

    function loadMe() {
        fetch('/api/bili/me', { cache: 'no-store' })
            .then((r) => r.json())
            .then((d) => { if (d.logged_in) showMe(d); else showLogin(); })
            .catch(() => showLogin());
    }

    renew.addEventListener('click', () => {
        if (Date.now() < canRenewAt) return;
        refresh();
    });

    document.addEventListener('visibilitychange', () => {
        if (!document.hidden && key) { clearTimeout(poll); check(); }
    });

    loadMe();
})();
