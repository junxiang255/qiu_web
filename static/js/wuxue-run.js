(() => {
    const hero = document.querySelector('.hero');
    const pet = hero.querySelector('.little-fox');
    const reduced = matchMedia('(prefers-reduced-motion: reduce)');
    let run, last = -Infinity;
    function dodge(e) {
        if (reduced.matches || hero.matches('.still,.resting') || performance.now()-last < 200) return;
        const box = pet.getBoundingClientRect();
        const dx = box.left + box.width/2 - e.clientX;
        const dy = box.top + box.height/2 - e.clientY;
        if (Math.hypot(dx,dy) > box.width * .84) return;
        const x = box.left - hero.getBoundingClientRect().left;
        const limit = hero.clientWidth - box.width - (hero.clientWidth <= 700 ? 60 : 76);
        let dir = dx < 0 ? -1 : 1;
        const stride = Math.min(box.width*2, limit*.42);
        if (dir > 0 ? limit-x < stride : x-12 < stride) dir *= -1;
        const distance = Math.min(limit*.71, box.width*(2.8+Math.random()*1.45));
        const dest = Math.max(12, Math.min(limit, x+dir*distance));
        last = performance.now();
        if (run) run.cancel();
        pet.style.setProperty('--fox-x', (dest/hero.clientWidth*100)+'%');
        pet.style.setProperty('--face',dir);
        const offset = x-pet.offsetLeft;
        const hops = Math.max(2, Math.round(Math.abs(offset)/box.width));
        const frames = [];
        for (let i=0;i<=hops*4;i++) {
            const p = i/(hops*4);
            const lift = Math.abs(Math.sin(Math.PI*i/4));
            const y = -box.height*lift*(.12+.15*(1-p));
            frames.push({transform:'translate('+offset*(1-p)+'px,'+y+'px) rotate('+dir*lift*7+'deg)'});
        }
        run = pet.animate(frames,{duration:hops*157,easing:'cubic-bezier(.2,.38,.56,1)'});
    }
    hero.addEventListener('pointermove',dodge,{passive:true});
    hero.addEventListener('pointerdown',dodge,{passive:true});
    function stop(){ if (run) run.cancel(); }
    reduced.addEventListener('change',stop);
    window.addEventListener('resize',stop);
    new MutationObserver(stop).observe(hero,{attributeFilter:['class']});
})();
