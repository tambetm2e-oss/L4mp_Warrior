// L4mp Reserves 0.3.0: moves the game's own reserves (economic bonus) icons in the top bar to the right of the battle mode selector.
// Layout only: the icons stay the game's own, so tooltips and clicks work as before.
(function () {
    if (window.__l4mpReserves) return;
    window.__l4mpReserves = true;
    const LEFT = 470, TOP_DY = 0;   // measured at 2560 wide: left edge from the page centre, in the game's own UI px
    function log(t) { try { console.error('[L4mp] Reserves ' + t); } catch (e) {} }
    function uiScale() { return window.innerWidth >= 1900 ? 1 : 0.8; }
    let last = '', dx = 0, logged = 0;
    // Clicks: the empty part of the top bar must let clicks through to the garage below (the battle mode selector sits there).
    // Only the empty boxes become click-through; the game's own buttons and icons keep working as before.
    let styled = false;
    function passThrough() {
        if (styled || window.innerWidth < 400 || window.innerHeight > 600) return;
        styled = true;
        try {
            const st = document.createElement('style');
            st.textContent =
                '[class*="App_base__battleButtonVisible"]{pointer-events:none}' +
                '[class*="App_base__battleButtonVisible"] > *{pointer-events:auto}' +
                '[class*="App_rightSide"]{pointer-events:none}' +
                '[class*="RightSide_base__align"]{pointer-events:none}' +
                '[class*="RightSide_base__align"] > *{pointer-events:auto}';
            document.head.appendChild(st);
            log('click-through set');
        } catch (e) { log('click-through error ' + e); }
    }


    // same px table as the menu module (measured per width); on small screens the reserves stay in the game's own place
    function lerp(pts, x) {
        if (x <= pts[0][0]) return pts[0][1];
        for (let i = 1; i < pts.length; i++) if (x <= pts[i][0]) return pts[i - 1][1] + (pts[i][1] - pts[i - 1][1]) * (x - pts[i - 1][0]) / (pts[i][0] - pts[i - 1][0]);
        return pts[pts.length - 1][1];
    }
    function modeLayout() {
        // Anchored to the battle button's edge (half of its width: 84 px from 1920 wide, 61 px below), not to fixed screen px.
        const w = window.innerWidth, cx = w / 2;
        const top = Math.round(lerp([[1280, 5], [1366, 5], [1600, 7], [1920, 13], [2560, 17]], w)) + 10 + Math.round(lerp([[1280, -9], [1366, -8], [1600, -6], [1920, -2], [2560, 0]], w));   // button top + 10, then centred on the button's middle
        const hb = w >= 1800 ? 84 : 61, scale = w >= 1800 ? 0.624 : (w >= 1500 ? 0.8 : (w >= 1320 ? 0.9 : 0.77)), wsel = w >= 1800 ? 168 : (w >= 1500 ? 152 : (w >= 1320 ? 153 : 131));
        if (w >= 1800) { const old = cx + hb + (w >= 2400 ? 68 : 24); return { left: cx + hb + 12, right: old + wsel, wsel: wsel, scale: scale, top: top, flow: true }; }   // 1920 and wider: the pad sits on the selector, the reserves keep their old place
        if (w >= 1500) { const left = cx + hb + 24; return { left: left, right: left + wsel, wsel: wsel, scale: scale, top: top, flow: true }; }
        const SH = Math.round(lerp([[1280, 65], [1366, 55], [1500, 45]], w)), sw = Math.round(222 * scale), left = cx - SH + hb + 8;
        return { left: left, right: left + sw, wsel: sw, scale: scale, top: top, flow: true, shift: SH };   // small screens: button moved left, selector and reserves follow on its right
    }

    let probes = 0;
    function holes() {
        // Make everything that covers the battle-mode selector area transparent to the mouse.
        const f = uiScale(), cx = window.innerWidth / 2;
        const pts = [[cx + 125 * f, 43 * f], [cx + 150 * f, 30 * f], [cx + 165 * f, 43 * f], [cx + 190 * f, 43 * f]];
        for (const pt of pts) {
            let el = document.elementFromPoint(pt[0], pt[1]);
            const chain = [];
            let n = 0;
            while (el && el !== document.body && n++ < 14) {
                const r = el.getBoundingClientRect();
                const cls = String(el.className || '').slice(0, 40);
                chain.push(el.tagName + '.' + cls + '[' + Math.round(r.left) + ',' + Math.round(r.top) + ' ' + Math.round(r.width) + 'x' + Math.round(r.height) + ']');
                if (r.width > 150 || r.height > 100) { el.style.pointerEvents = 'none'; }
                el = el.parentElement;
            }
            if (probes < 6) log('hole ' + Math.round(pt[0]) + ',' + Math.round(pt[1]) + ' ' + chain.join(' < '));
        }
        probes++;
    }


    let pad = null, padClicks = 0;
    function clickPad() {
        // Test: does the header view receive mouse clicks over the battle-mode selector?
        if (!pad) {
            pad = document.createElement('div');
            pad.style.cssText = 'position:fixed;z-index:99999;background:rgba(0,0,0,0.01);cursor:pointer;pointer-events:auto;';
            pad.addEventListener('click', () => {
                if (padClicks++ < 12) log('mode button click #' + padClicks);
                try {
                    const ids = window.subViews.ids();
                    let b = null;
                    ids.forEach(id => { const sv = window.subViews.get(id); if (!b && sv && sv.model && sv.model.L4mpModeButtonModel) b = sv.model.L4mpModeButtonModel; });
                    if (b) b.onAction({ action: 'mode' }); else log('mode bridge missing');
                } catch (e) { log('mode bridge error ' + e); }
            }, true);
            document.body.appendChild(pad);
            log('PAD created');
        }
        const L = modeLayout(), sw = L.wsel;
        pad.style.left = Math.round(L.left - 4) + 'px';
        pad.style.top = Math.round(L.top - 11) + 'px';
        pad.style.width = (sw + 8) + 'px';
        pad.style.height = '50px';
    }


    let flowDumped = 0;
    function dumpFlow() {
        // read-only: how the game's own top-bar container lays out its children (for a layout that follows the game)
        if (flowDumped >= 2) return;
        const el = document.querySelector('[class*="RightSide_base__align"]');
        if (!el) return;
        const r = el.getBoundingClientRect();
        if (r.width < 100) return;
        flowDumped++;
        const out = [];
        let p = el, n = 0;
        while (p && p !== document.body && n++ < 5) {
            const cs = window.getComputedStyle(p), q = p.getBoundingClientRect();
            out.push(String(p.className).slice(0, 34) + '[' + Math.round(q.left) + ',' + Math.round(q.top) + ' ' + Math.round(q.width) + 'x' + Math.round(q.height) + ' disp=' + cs.display + ' dir=' + cs.flexDirection + ' jc=' + cs.justifyContent + ' ai=' + cs.alignItems + ' pos=' + cs.position + ']');
            p = p.parentElement;
        }
        log('flow parents ' + out.join(' < '));
        const kids = [];
        for (let i = 0; i < el.children.length; i++) {
            const c = el.children[i], cs = window.getComputedStyle(c), q = c.getBoundingClientRect();
            kids.push(String(c.className).slice(0, 34) + '[' + Math.round(q.left) + ' w' + Math.round(q.width) + ' mL=' + cs.marginLeft + ' mR=' + cs.marginRight + ' flex=' + cs.flexGrow + ' pos=' + cs.position + ']');
        }
        log('flow children(' + el.children.length + ') ' + kids.join(' | '));
    }


    let topDumped = 0;
    function dumpTop() {
        // read-only: children of the game's top bar (where the battle button sits), to place things in the game's own flow on small screens
        if (topDumped >= 2) return;
        const el = document.querySelector('[class*="App_base__battleButtonVisible"]');
        if (!el || el.getBoundingClientRect().width < 300) return;
        topDumped++;
        const kids = [];
        function desc(c, depth) {
            const cs = window.getComputedStyle(c), q = c.getBoundingClientRect();
            kids.push(new Array(depth + 1).join('>') + String(c.className).slice(0, 36) + '[' + Math.round(q.left) + '..' + Math.round(q.right) + ',' + Math.round(q.top) + ' ' + Math.round(q.width) + 'x' + Math.round(q.height) + ' ' + cs.display + '/' + cs.position + ' jc=' + cs.justifyContent + ' ml=' + cs.marginLeft + ' mr=' + cs.marginRight + ' fl=' + cs.flexGrow + ']');
        }
        for (let i = 0; i < el.children.length && i < 8; i++) {
            const c = el.children[i];
            desc(c, 0);
            for (let j = 0; j < c.children.length && j < 6; j++) desc(c.children[j], 1);
        }
        log('top bar ' + window.innerWidth + ': ' + kids.join(' | '));
    }

    function tick() {
        try {
            const w = window.innerWidth, h = window.innerHeight;
            if (w < 400 || h > 600) return;   // only the header view
            passThrough();
            { const bb = document.querySelector('[class*="BattleButton"]'); if (bb) { const sh = modeLayout().shift || 0; bb.style.position = sh ? 'relative' : ''; bb.style.left = sh ? (-sh) + 'px' : ''; } }   // visual shift only, the game's own layout is not changed
            if (modeLayout().pad !== false) clickPad(); else if (pad) pad.style.display = 'none';
            const el = document.querySelector('[class*="RightSide_economicBonusWidget"]');
            if (!el || !el.parentElement) return;
            const box = el.parentElement, L = modeLayout();
            let sp = box.querySelector('[data-l4mp-spacer]');
            if (!sp) {
                sp = document.createElement('div');
                sp.setAttribute('data-l4mp-spacer', '1');
                sp.style.cssText = 'flex:none;height:1px;width:0px;pointer-events:none;';
                box.insertBefore(sp, box.firstChild);
                log('spacer added');
            }
            // the game's own layout (flex, space-between) moves the reserves; the spacer only reserves the room for the mode selector
            const rb = box.getBoundingClientRect();
            const spWidth = L.flow ? Math.max(0, Math.round(L.right + 12 - rb.left)) : 0;
            if (sp.style.width !== spWidth + 'px') { sp.style.width = spWidth + 'px'; if (logged++ < 6) log('spacer ' + window.innerWidth + 'x' + window.innerHeight + ' width=' + spWidth + ' box=' + Math.round(rb.left) + '..' + Math.round(rb.right)); }
            const er = el.getBoundingClientRect();
            if (logged < 8 && er.width > 10) { logged++; log('reserves at ' + Math.round(er.left) + '..' + Math.round(er.right)); }
        } catch (e) { log('error ' + e); }
    }
    const timer = setInterval(tick, 400);
    window.addEventListener('unload', () => clearInterval(timer));
})();
