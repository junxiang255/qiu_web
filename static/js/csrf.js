/* 后台表单自动带 CSRF token：给所有 method=post 的表单塞一个 hidden */
(function () {
    'use strict';
    var meta = document.querySelector('meta[name="csrf-token"]');
    if (!meta) return;
    var token = meta.getAttribute('content') || '';
    if (!token) return;

    function fill(root) {
        (root || document).querySelectorAll('form').forEach(function (f) {
            var m = (f.getAttribute('method') || 'get').toLowerCase();
            if (m !== 'post') return;
            if (f.querySelector('input[name="_csrf"]')) return;
            var i = document.createElement('input');
            i.type = 'hidden';
            i.name = '_csrf';
            i.value = token;
            f.appendChild(i);
        });
    }

    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', function () { fill(); });
    } else {
        fill();
    }

    // 动态插入的表单也补上
    var mo = new MutationObserver(function (muts) {
        for (var i = 0; i < muts.length; i++) {
            var added = muts[i].addedNodes;
            for (var j = 0; j < added.length; j++) {
                if (added[j].nodeType === 1) {
                    if (added[j].tagName === 'FORM') fill(added[j].parentNode);
                    else if (added[j].querySelector && added[j].querySelector('form')) fill(added[j]);
                }
            }
        }
    });
    mo.observe(document.body, { childList: true, subtree: true });
})();
