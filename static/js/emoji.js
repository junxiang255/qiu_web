/* 表情选择器：分页加载 + 中文搜索，点一下把 [名称] 插到光标处 */
(function () {
    'use strict';

    var STYLE_ID = 'emoji-picker-style';
    var cache = null;          // 全量清单
    var PAGE_SIZE = 48;

    /* ── 样式（只注入一次）── */
    function injectStyle() {
        if (document.getElementById(STYLE_ID)) return;
        var css = ''
            + '.emoji-panel{position:absolute;z-index:2000;width:min(420px,calc(100vw - 24px));'
            + '  background:rgba(255,255,255,.97);backdrop-filter:blur(20px);-webkit-backdrop-filter:blur(20px);'
            + '  border:1px solid rgba(0,0,0,.08);border-radius:16px;box-shadow:0 16px 48px rgb(0 0 0 / .22);'
            + '  padding:10px;display:none;flex-direction:column;gap:8px;}'
            + '.emoji-panel.on{display:flex;}'
            + '.emoji-search{display:flex;gap:6px;align-items:center;}'
            + '.emoji-search input{flex:1 1 auto;min-width:0;padding:7px 11px;font-family:inherit;font-size:.8rem;'
            + '  border-radius:9px;border:1px solid rgba(0,0,0,.1);background:#fdfcfe;outline:none;}'
            + '.emoji-search input:focus{border-color:rgba(150,130,210,.55);box-shadow:0 0 0 3px rgba(200,180,240,.2);}'
            + '.emoji-count{font-size:.7rem;color:#9a94a6;white-space:nowrap;}'
            + '.emoji-grid{display:grid;grid-template-columns:repeat(6,1fr);gap:6px;'
            + '  max-height:230px;overflow-y:auto;padding:2px;}'
            + '.emoji-grid::-webkit-scrollbar{width:6px;}'
            + '.emoji-grid::-webkit-scrollbar-thumb{background:rgba(150,130,210,.3);border-radius:3px;}'
            + '.emoji-cell{position:relative;aspect-ratio:1;border:1px solid rgba(0,0,0,.05);border-radius:9px;'
            + '  background:#faf8fc;cursor:pointer;padding:0;overflow:hidden;transition:all .15s ease;}'
            + '.emoji-cell img{width:100%;height:100%;object-fit:contain;display:block;}'
            + '.emoji-cell:hover{border-color:rgba(150,130,210,.6);background:#f2ecf8;transform:scale(1.06);}'
            + '.emoji-cell:active{transform:scale(.96);}'
            + '.emoji-more{display:flex;justify-content:center;}'
            + '.emoji-more button{padding:6px 18px;font-family:inherit;font-size:.76rem;font-weight:600;'
            + '  color:#5b4a7a;background:rgba(232,216,255,.75);border:1px solid rgba(150,130,210,.3);'
            + '  border-radius:9px;cursor:pointer;}'
            + '.emoji-more button:hover{background:rgba(224,204,255,.95);}'
            + '.emoji-empty{grid-column:1/-1;padding:22px 10px;text-align:center;font-size:.78rem;color:#b3aec0;}'
            + '.emoji-btn{display:inline-flex;align-items:center;justify-content:center;'
            + '  width:38px;height:38px;flex:0 0 auto;font-size:1.15rem;line-height:1;'
            + '  border-radius:10px;border:1px solid rgba(0,0,0,.08);background:rgba(255,255,255,.9);'
            + '  cursor:pointer;transition:all .2s ease;padding:0;}'
            + '.emoji-btn:hover{background:rgba(232,224,255,.95);border-color:rgba(150,130,210,.45);}'
            + '.emoji{width:3em;height:3em;vertical-align:-.78em;'
            + '  margin:0 2px;display:inline-block;object-fit:contain;}'
            + '@media(max-width:560px){'
            + '  .emoji-panel{width:calc(100vw - 16px);}'
            + '  .emoji-grid{grid-template-columns:repeat(5,1fr);max-height:200px;}'
            + '  .emoji{width:2.6em;height:2.6em;vertical-align:-.68em;}'
            + '}';
        var st = document.createElement('style');
        st.id = STYLE_ID;
        st.textContent = css;
        document.head.appendChild(st);
    }

    /* ── 数据 ── */
    function loadList() {
        if (cache) return Promise.resolve(cache);
        return fetch('/api/emoji', { credentials: 'same-origin' })
            .then(function (r) { return r.json(); })
            .then(function (d) {
                cache = (d && d.items) || [];
                return cache;
            })
            .catch(function () { cache = []; return cache; });
    }

    /* ── 插到光标处 ── */
    function insertAtCaret(el, text) {
        var start = el.selectionStart || 0;
        var end = el.selectionEnd || 0;
        var v = el.value || '';
        el.value = v.slice(0, start) + text + v.slice(end);
        var pos = start + text.length;
        try { el.setSelectionRange(pos, pos); } catch (e) { /* 忽略 */ }
        el.focus();
        el.dispatchEvent(new Event('input', { bubbles: true }));
    }

    /* ── 挂载 ── */
    window.mountEmojiPicker = function (input, btn) {
        if (!input || !btn || btn.dataset.emojiMounted === '1') return;
        btn.dataset.emojiMounted = '1';
        injectStyle();

        var panel = document.createElement('div');
        panel.className = 'emoji-panel';
        panel.innerHTML = ''
            + '<div class="emoji-search">'
            + '  <input type="text" placeholder="搜表情…（支持中文）" autocomplete="off">'
            + '  <span class="emoji-count"></span>'
            + '</div>'
            + '<div class="emoji-grid"></div>'
            + '<div class="emoji-more"></div>';
        document.body.appendChild(panel);

        var searchEl = panel.querySelector('.emoji-search input');
        var countEl = panel.querySelector('.emoji-count');
        var gridEl = panel.querySelector('.emoji-grid');
        var moreEl = panel.querySelector('.emoji-more');

        var all = [];
        var shown = 0;
        var filtered = [];

        function place() {
            var r = btn.getBoundingClientRect();
            var pw = Math.min(420, window.innerWidth - 24);
            var left = Math.min(r.left, window.innerWidth - pw - 12);
            panel.style.left = Math.max(8, left) + 'px';
            var panelH = 330;
            var top = r.top - panelH - 8;
            if (top < 8) top = r.bottom + 8;
            panel.style.top = (top + window.scrollY) + 'px';
        }

        function render(reset) {
            if (reset) { gridEl.innerHTML = ''; shown = 0; }
            var end = Math.min(shown + PAGE_SIZE, filtered.length);
            for (var i = shown; i < end; i++) {
                var it = filtered[i];
                var cell = document.createElement('button');
                cell.type = 'button';
                cell.className = 'emoji-cell';
                cell.title = it.name;
                var img = document.createElement('img');
                img.src = it.url;
                img.alt = it.name;
                img.loading = 'lazy';
                img.decoding = 'async';
                cell.appendChild(img);
                cell.addEventListener('click', function (e) {
                    e.preventDefault();
                    e.stopPropagation();
                    insertAtCaret(input, '[' + this.title + ']');
                });
                gridEl.appendChild(cell);
            }
            shown = end;

            if (!filtered.length) {
                gridEl.innerHTML = '<div class="emoji-empty">没找到，换个词试试</div>';
            }

            countEl.textContent = filtered.length + ' 个';

            moreEl.innerHTML = '';
            if (shown < filtered.length) {
                var b = document.createElement('button');
                b.type = 'button';
                b.textContent = '再看 ' + Math.min(PAGE_SIZE, filtered.length - shown) + ' 个';
                b.addEventListener('click', function (e) {
                    e.preventDefault();
                    render(false);
                });
                moreEl.appendChild(b);
            }
        }

        function applyFilter(q) {
            q = (q || '').trim().toLowerCase();
            filtered = !q ? all.slice() : all.filter(function (it) {
                return it.name.toLowerCase().indexOf(q) >= 0;
            });
            render(true);
        }

        function open() {
            place();
            panel.classList.add('on');
            btn.classList.add('on');
            loadList().then(function (list) {
                if (!all.length) {
                    all = list;
                    applyFilter(searchEl.value);
                }
            });
            setTimeout(function () { searchEl.focus(); }, 60);
        }

        function close() {
            panel.classList.remove('on');
            btn.classList.remove('on');
        }

        btn.addEventListener('click', function (e) {
            e.preventDefault();
            e.stopPropagation();
            if (panel.classList.contains('on')) close(); else open();
        });

        searchEl.addEventListener('input', function () { applyFilter(this.value); });
        searchEl.addEventListener('keydown', function (e) {
            if (e.key === 'Escape') { close(); input.focus(); }
        });

        panel.addEventListener('click', function (e) { e.stopPropagation(); });
        document.addEventListener('click', function () { close(); });
        window.addEventListener('resize', function () {
            if (panel.classList.contains('on')) place();
        });
        window.addEventListener('scroll', function () {
            if (panel.classList.contains('on')) place();
        }, { passive: true });

        // 预加载清单，点开就不用等
        loadList();
    };


    /* ── 给 JS 渲染的消息用：把 [名称] 转成 <img>（先转义再替换） ── */
    window.emojiToHTML = function (text) {
        var src = String(text == null ? '' : text);
        if (!src) return '';

        // 先转义，避免消息里的 HTML 被当标签
        var escaped = src
            .replace(/&/g, '&amp;')
            .replace(/</g, '&lt;')
            .replace(/>/g, '&gt;')
            .replace(/"/g, '&quot;')
            .replace(/'/g, '&#39;');

        // 换行保留
        escaped = escaped.replace(/\n/g, '<br>');

        if (!cache || !cache.length) return escaped;

        var map = {};
        for (var i = 0; i < cache.length; i++) {
            map[cache[i].name] = cache[i].url;
        }

        return escaped.replace(/\[([^\[\]]{1,40})\]/g, function (whole, name) {
            var url = map[name];
            if (!url) return whole;
            return '<img class="emoji" src="' + url + '" alt="[' + name
                + ']" loading="lazy" decoding="async">';
        });
    };

    /* ── 自动挂载：任何 [data-emoji-input] 配 [data-emoji-btn] ── */
    document.addEventListener('DOMContentLoaded', function () {
        document.querySelectorAll('[data-emoji-btn]').forEach(function (btn) {
            var sel = btn.getAttribute('data-emoji-btn');
            var input = sel ? document.querySelector(sel) : null;
            if (input) window.mountEmojiPicker(input, btn);
        });
    });
})();
