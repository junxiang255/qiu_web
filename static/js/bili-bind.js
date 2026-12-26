// The QR only pairs two browsers on the group site. OAuth stays on the server.
(() => {
    const el = id => document.getElementById(id);
    const endpoint = '/account/bilibili/qr';
    const form = el('ticket').form;
    const direct = form.querySelector('.direct');
    const pin = form.querySelector('.pin');
    const steps = form.querySelectorAll('ol li');
    let poll, clock, deadline, request, phase, canRenewAt = 0;

    function reset() {
        clearTimeout(poll);
        clearInterval(clock);
        request?.abort();
        request = null;
        el('qr').hidden = pin.hidden = el('finish').hidden = true;
        el('hint').hidden = direct.hidden = false;
        el('ticket').value = el('clock').textContent = el('number').textContent = '';
        el('qr').removeAttribute('src');
        el('square').classList.remove('accepted');
        steps.forEach(item => item.className = '');
        phase = '';
    }

    function stop(reason, advice = '请刷新二维码后重试') {
        reset();
        el('hint').textContent = reason;
        el('status').textContent = advice;
        el('renew').hidden = false;
    }

    function show(state, nickname) {
        phase = state;
        const index = ['waiting', 'scanned', 'ready'].indexOf(state);
        steps.forEach((item, i) => item.className = i < index ? 'done' : i === index ? 'active' : '');
        el('qr').hidden = pin.hidden = state !== 'waiting';
        el('hint').hidden = state === 'waiting';
        el('square').classList.toggle('accepted', state !== 'waiting');
        el('hint').textContent = state === 'ready' ? '手机授权成功' : '核对码已确认';
        el('status').textContent = state === 'ready' ? '待绑定：' + nickname :
            state === 'scanned' ? '等待手机授权' : '等待扫码';
        el('finish').hidden = state !== 'ready';
        direct.hidden = state !== 'waiting';
    }

    function tick() {
        const seconds = Math.ceil((deadline - Date.now()) / 1000);
        if (seconds <= 0) return stop('本次绑定已超时');
        el('clock').textContent = Math.floor(seconds / 60) + ':' + String(seconds % 60).padStart(2, '0');
        el('clock').classList.toggle('urgent', seconds <= 30);
    }

    async function load(url, options = {}) {
        const controller = request = new AbortController();
        const timeout = setTimeout(() => controller.abort(), 10000);
        try {
            const res = await fetch(url, {...options, signal: controller.signal, cache: 'no-store', redirect: 'error'});
            if (controller !== request || controller.signal.aborted) return;
            if ([400, 401, 403, 404, 409].includes(res.status)) {
                stop('绑定状态已变更', '请重新打开个人设置，检查登录和绑定状态');
                direct.hidden = el('renew').hidden = true;
                return;
            }
            if (res.status === 429) return stop('刷新太快了', '请稍等 2 秒再试');
            if (!res.ok) throw Error();
            const info = await res.json();
            if (controller === request && !controller.signal.aborted) return info;
        } catch {
            if (controller !== request) return;
            if (options.method === 'POST') return stop('暂时无法生成二维码');
            el('status').textContent = '网络异常，正在重试';
            poll = setTimeout(check, 3500);
        } finally {
            clearTimeout(timeout);
        }
    }

    async function check() {
        if (document.hidden) return;
        const info = await load(endpoint + '?ticket=' + encodeURIComponent(el('ticket').value));
        if (!info) return;
        if (info.status === 'expired') return stop('二维码已失效');
        if (!['waiting', 'scanned', 'ready'].includes(info.status) ||
            (info.status === 'ready' && (typeof info.nickname !== 'string' || !info.nickname.trim()))) {
            return stop('无法核对账号');
        }
        show(info.status, info.nickname);
        if (phase !== 'ready') poll = setTimeout(check, 2400);
    }

    async function start() {
        reset();
        el('renew').hidden = true;
        el('hint').textContent = '正在生成二维码…';
        el('status').textContent = '准备扫码';
        deadline = Date.now() + 300000;
        const info = await load(endpoint, {method:'POST', headers:{'X-CSRF-Token':form.elements._csrf.value}});
        if (!info) return;
        if (!/^data:image\/png;base64,[a-zA-Z0-9+/]+=*$/.test(info.image) ||
            !/^[a-f0-9]{48}$/.test(info.ticket) || !/^[0-9]{4}$/.test(info.pin)) {
            return stop('二维码数据无效');
        }
        canRenewAt = Date.now() + 2100;
        el('qr').src = info.image;
        el('ticket').value = info.ticket;
        el('number').textContent = info.pin;
        show('waiting');
        el('renew').hidden = false;
        clock = setInterval(tick, 1000);
        tick();
        poll = setTimeout(check, 2400);
    }

    document.addEventListener('visibilitychange', () => {
        if (!phase || document.hidden) return;
        tick();
        if (phase && phase !== 'ready') {
            clearTimeout(poll);
            request?.abort();
            check();
        }
    });
    el('renew').onclick = () => {
        if (Date.now() < canRenewAt) {
            el('status').textContent = '二维码刚刚生成，请稍候再刷新';
            return;
        }
        start();
    };
    start();
})();
