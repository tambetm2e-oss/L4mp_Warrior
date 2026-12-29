// L4mp garage logo 0.7.6: a fixed L4MP box in the game's own top bar, right after the Premium shop item and the same size as its bag icon.
// It is part of the top bar's own row, so the game places it at every resolution; it cannot be moved or hidden.
(function () {
    const FLAG = '__l4mpLogoPanel', ID = 'l4mp-logo-box';
    if (window[FLAG]) return;
    window[FLAG] = true;
    let data = null, lastText = '', logged = 0;
    function log(t) { try { console.error('[L4mp] Logo ' + t); } catch (e) {} }
    log('script loaded');
    function bridge() {
        try {
            const ids = window.subViews.ids();
            let found = null;
            ids.forEach(id => {
                const sv = window.subViews.get(id);
                if (!found && sv && sv.model && sv.model.L4mpLogoModel) found = sv.model.L4mpLogoModel;
            });
            return found;
        } catch (e) { return null; }
    }
    function read() {
        const b = bridge();
        if (!b) return;
        let t = '';
        try { t = String(b.payload); } catch (e) { return; }
        if (t === lastText) return;
        lastText = t;
        try { data = JSON.parse(t); } catch (e) { data = null; }
    }
    let mounted = false;
    function tick() {
        try {
            const w = window.innerWidth, h = window.innerHeight;
            if (w < 400 || h > 600) return;   // only the header view
            read();
            // the L4 logo sits in the free space on the left of the game's own LAHINGUSSE! button, as high as the button, and follows it
            const bb = document.querySelector('[class*="BattleButton"]');
            if (!bb) return;
            const br = bb.getBoundingClientRect();
            if (br.width < 40 || br.height < 20) return;
            let box = document.getElementById(ID);
            if (!box) {
                box = document.createElement('div');
                box.id = ID;
                box.style.cssText = 'position:fixed;display:block;pointer-events:none;box-sizing:border-box;z-index:50;';
                box.innerHTML = '<img id="l4mp-lamp-img" style="display:block;width:100%;height:100%">';
                document.body.appendChild(box);
                log('box added');
                if (!mounted) { const b = bridge(); if (b) { mounted = true; try { b.onAction({ action: 'mounted' }); } catch (e) {} } }
            }
            const side = Math.max(58, Math.min(64, Math.round(br.height)));   // same crisp size at every resolution
            const gap = Math.max(10, Math.round(side * 0.3));
            const im = box.firstChild; const src = 'img://gui/maps/icons/l4mp/garage_lamp_' + Math.max(58, Math.min(64, side)) + '.png'; if (im && im.getAttribute('src') !== src) im.setAttribute('src', src);
            box.style.width = side + 'px'; box.style.height = side + 'px';
            box.style.left = Math.round(br.left - gap - side) + 'px';
            box.style.top = Math.max(0, Math.round(br.top + (br.height - side) / 2)) + 'px';
            box.style.display = (data && data.visible) ? 'block' : 'none';
            const key = w + ':' + side + ':' + Math.round(br.left) + ':' + Math.round(br.top);
            if (key !== box.getAttribute('data-k')) { box.setAttribute('data-k', key); if (logged++ < 8) log('box ' + w + 'x' + h + ' size ' + side + ' at ' + Math.round(br.left - gap - side) + ',' + Math.round(br.top + (br.height - side) / 2) + ' button ' + Math.round(br.left) + ',' + Math.round(br.top) + ' ' + Math.round(br.width) + 'x' + Math.round(br.height)); }
        } catch (e) { log('error ' + e); }
    }
    const timer = setInterval(tick, 400);
    window.addEventListener('unload', () => { clearInterval(timer); const el = document.getElementById(ID); if (el) el.remove(); });
})();
