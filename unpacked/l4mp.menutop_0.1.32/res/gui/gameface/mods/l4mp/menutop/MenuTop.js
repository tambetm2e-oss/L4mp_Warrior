// L4mp Menu Top 0.1.31 (test): puts the garage's own menu items into one row at the top, centred. Layout only.
(function () {
    const FLAG = '__l4mpMenuTop';
    if (window[FLAG]) return;
    window[FLAG] = true;
    const TOP = 92, SCALE = 0.864, MODE_EDGE = 287, MODE_TOP = 27;   // measured at 2560x1440; MODE_EDGE = right edge of the mode selector from the page centre
    function uiScale() { return window.innerWidth >= 1900 ? 1 : 0.8; }   // the game's own step: button 55 px high from 1920 wide up, 44 px below
    // px table per width (measured from the game's own top bar at 2560x1440, 1920x1080, 1600x900, 1366x768, 1280x768).
    // The money block sits closer to the battle button on small screens, so there the mode selector goes to the LEFT of the button.
    function lerp(pts, x) {
        if (x <= pts[0][0]) return pts[0][1];
        for (let i = 1; i < pts.length; i++) if (x <= pts[i][0]) return pts[i - 1][1] + (pts[i][1] - pts[i - 1][1]) * (x - pts[i - 1][0]) / (pts[i][0] - pts[i - 1][0]);
        return pts[pts.length - 1][1];
    }
    function modeLayout() {
        // Anchored to the battle button's edge (half of its width: 84 px from 1920 wide, 61 px below). The reserves follow through the game's own layout.
        const w = window.innerWidth, cx = w / 2;
        const top = Math.round(lerp([[1280, 5], [1366, 5], [1600, 7], [1920, 13], [2560, 17]], w)) + 10 + Math.round(lerp([[1280, -9], [1366, -8], [1600, -6], [1920, -2], [2560, 0]], w));   // button top + 10, then centred on the button's middle
        // Measured natural widths of the game's own selector: 269 px from 1920 wide (shown at 0.624), about 190 px at 1600 and 170 px below.
        // Below 1800 the game has already made its text smaller, so it is left at its own size (shrinking it again made it unreadable).
        const hb = w >= 1800 ? 84 : 61, scale = w >= 1800 ? 0.624 : (w >= 1500 ? 0.8 : (w >= 1320 ? 0.9 : 0.77)), wsel = w >= 1800 ? 168 : (w >= 1500 ? 152 : (w >= 1320 ? 153 : 131));
        if (w >= 1800) {
            // 1920 and wider only: the game draws the selector about OFF px further right than its anchor; the visible left edge is put 12 px after the button
            const OFF = lerp([[1920, 32], [2560, 34]], w);
            return { right: cx + hb + 12 + wsel - OFF, scale: scale, top: top };
        }
        if (w >= 1500) { const left = cx + hb + 24; return { right: left + wsel, scale: scale, top: top }; }
        // small screens: the button is moved left by SH px (Reserves pack), the selector follows it on the right. The game draws the selector's icon about 42 px further right than the anchor says, so the anchor is moved back by that.
        const SH = Math.round(lerp([[1280, 65], [1366, 55], [1500, 45]], w)), sw = Math.round(222 * scale), left = cx - SH + hb + 8;
        return { right: left + sw - 42, scale: scale, top: top };
    }
    let probed = 0, lastKey = '', centred = '', modeEl = null, modeLogged = 0;

    function log(t) { try { console.error('[L4mp] MenuTop ' + t); } catch (e) {} }
    // Only the garage's own main menu is laid out: a box with at least 8 children that holds the menu titles.
    // Other game views (for example the vehicle management view) also have MenuItem titles; they are left alone.
    const MIN_CHILDREN = 8;
    let mainBox = null, skipLogged = 0;
    function findMain() {
        if (mainBox && document.body.contains(mainBox)) {
            const it = mainBox.querySelectorAll('[class*="MenuItem_title"]');
            return it.length >= 5 && mainBox.children.length >= MIN_CHILDREN ? { box: mainBox, items: it } : null;
        }
        mainBox = null;
        const t = document.querySelectorAll('[class*="MenuItem_title"]');
        if (t.length < 5) return null;
        for (let k = 0; k < t.length && k < 40; k++) {
            let el = t[k].parentElement;
            while (el && el !== document.body) {
                if (el.children.length >= MIN_CHILDREN) {
                    const it = el.querySelectorAll('[class*="MenuItem_title"]');
                    if (it.length >= 5) { mainBox = el; return { box: el, items: it }; }
                }
                el = el.parentElement;
            }
        }
        if (skipLogged++ < 3) log('skipped: no main menu box (titles=' + t.length + ')');
        return null;
    }
    // Lay out the row. The page size can change while the game starts, so this is redone whenever the size changes.
    function layout(box, items, f) {
        const S = SCALE, ML = modeLayout();
        const st = box.style;
        st.position = 'fixed'; st.top = Math.round(lerp([[1280, 66], [1366, 66], [1600, 60], [1920, 76], [2560, 92]], window.innerWidth)) + 'px';   // row top per width: the gap under the battle button is kept to about 10-15 px st.left = '0px';
        st.right = 'auto'; st.bottom = 'auto'; st.width = 'auto'; st.height = 'auto';
        st.display = 'flex'; st.flexDirection = 'row'; st.flexWrap = 'nowrap'; st.alignItems = 'center';
        st.transform = 'none'; st.zIndex = '50';
        const ch = box.children;
        for (let i = 0; i < ch.length; i++) {
            const c = ch[i].style;
            if (String(ch[i].innerHTML).indexOf('MenuItem_modeSelector') >= 0) {
                // the game mode selector goes to the upper right
                c.position = 'fixed'; c.margin = '0'; c.left = 'auto'; c.top = ML.top + 'px';
                c.right = Math.max(0, Math.round(window.innerWidth - ML.right)) + 'px'; c.bottom = 'auto'; c.transform = 'scale(' + ML.scale.toFixed(3) + ')'; c.transformOrigin = 'right top'; c.width = 'auto'; c.height = 'auto'; c.padding = '0'; c.display = 'flex'; c.pointerEvents = 'auto'; c.zIndex = '60'; modeEl = ch[i];
                continue;
            }
            c.position = 'relative'; c.left = 'auto'; c.top = 'auto'; c.right = 'auto'; c.bottom = 'auto';
            c.margin = '0 ' + Math.round(28 * S) + 'px'; c.width = 'auto'; c.flex = '0 0 auto'; c.whiteSpace = 'nowrap';
        }
        // smaller text so the whole row fits (the game's own font and colours stay)
        for (let i = 0; i < items.length; i++) {
            const el = items[i];
            if (el.closest && el.closest('[class*="MenuItem_modeSelector"]')) continue;
            el.style.fontSize = '';
            let fs = 0;
            try { fs = parseFloat(window.getComputedStyle(el).fontSize); } catch (e) {}
            if (fs > 4) el.style.fontSize = (fs * S).toFixed(1) + 'px';
        }
    }
    function centre(box) {
        // done on a later tick: the true width is only known after the browser has laid the row out
        const w = box.getBoundingClientRect().width;
        if (w < 50) return;
        if (w > window.innerWidth * 0.95) { if (skipLogged++ < 3) log('skipped centring: width ' + Math.round(w) + ' is wider than the screen'); return; }
        const L = Math.max(0, Math.round((window.innerWidth - w) / 2));
        if (box.style.left !== L + 'px') box.style.left = L + 'px';
        const k = window.innerWidth + 'x' + window.innerHeight + ':' + Math.round(w);
        if (k !== centred) { centred = k; log('centred ' + k + ' left=' + L); }
    }

    // Diagnostic (read only): what sits at the reserves icons of the top bar? Logged twice, a few seconds apart.
    let probedTop = 0, probeAt = 0;
    function probeReserves() {
        const now = Date.now();
        if (probedTop >= 2 || now - probeAt < 6000) return;
        probeAt = now; probedTop++;
        try {
            const pts = [[1405, 45], [1445, 45], [1430, 28]];
            pts.forEach(p => {
                const x = Math.round(p[0] / 2560 * window.innerWidth), y = Math.round(p[1] / 1440 * window.innerHeight);
                const el = document.elementFromPoint(x, y);
                const chain = []; let e = el;
                for (let i = 0; i < 8 && e; i++) { chain.push(e.tagName + '.' + String(e.className).slice(0, 60)); e = e.parentElement; }
                log('reserves-probe (' + x + ',' + y + ') ' + chain.join(' < '));
            });
            const kids = []; for (let i = 0; i < document.body.children.length && i < 20; i++) kids.push(document.body.children[i].tagName + '.' + String(document.body.children[i].className).slice(0, 40));
            log('body ' + kids.join(' | '));
        } catch (e) { log('probe error ' + e); }
    }

    // Diagnostic (read only): do mouse clicks reach the page, and what is under the mouse?
    let clicks = 0;
    window.addEventListener('mousedown', function (e) {
        if (clicks++ > 12) return;
        try {
            const t = e.target; const chain = []; let x = t;
            for (let i = 0; i < 6 && x && x !== document.body; i++) { chain.push(x.tagName + '.' + String(x.className).slice(0, 40)); x = x.parentElement; }
            log('mousedown ' + e.clientX + ',' + e.clientY + ' ' + chain.join(' < '));
        } catch (er) {}
    }, true);
    function tick() {
        probeReserves();
        try {
            const main = findMain();
            if (!main) return;
            const items = main.items, box = main.box;
            const f = uiScale();
            const key = window.innerWidth + 'x' + window.innerHeight + ':' + items.length;
            if (key !== lastKey || box.getAttribute('data-l4mp-top') !== '1') {
                lastKey = key;
                box.setAttribute('data-l4mp-top', '1');
                layout(box, items, f);
                if (probed < 3) { probed++; log('layout ' + key + ' children=' + box.children.length + ' ui=' + f + ' title-font=' + (items[1] ? window.getComputedStyle(items[1]).fontSize : '')); }
                return;   // centre on the next tick
            }
            centre(box);
            if (modeEl && modeLogged < 3) { modeLogged++; const r = modeEl.getBoundingClientRect(); log('mode box ' + Math.round(r.left) + ',' + Math.round(r.top) + ' ' + Math.round(r.width) + 'x' + Math.round(r.height) + ' (unscaled box; shown ' + Math.round(r.width * 0.624) + ' wide)'); }
        } catch (e) { log('error ' + e); }
    }
    const timer = setInterval(tick, 250);
    window.addEventListener('unload', () => clearInterval(timer));
})();
