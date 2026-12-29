// L4mp Settings footer button (own code). Put into the game's footer row by OpenWG's resource injection.
// Shows the L4 mark (blue metallic L, green metallic 4); a click tells Python to open/close the Settings window.
(function () {
    'use strict';
    const ID = 'l4mp-settings-footer', STYLE_ID = 'l4mp-settings-footer-style';
    let button = null, mountedSent = false, missSent = false;

    function bridge() {
        try {
            let found = null;
            window.subViews.ids().forEach(id => {
                const sv = window.subViews.get(id);
                if (!found && sv && sv.model && sv.model.L4mpSettingsFooterModel) found = sv.model.L4mpSettingsFooterModel;
            });
            return found;
        } catch (e) { return null; }
    }
    function send(action) {
        const b = bridge();
        if (b) { try { b.onAction(action); } catch (e) {} }
    }
    function build() {
        const NS = 'http://www.w3.org/2000/svg';
        const style = document.createElement('style');
        style.id = STYLE_ID;
        style.textContent = '#' + ID + '{flex:none;align-self:center;display:block;box-sizing:border-box;width:55rem;height:26rem;margin:0 6rem;padding:0;cursor:pointer;position:relative}'
            + '#' + ID + ' svg{position:absolute;left:0;top:0;width:100%;height:100%}'
            + '#' + ID + ' .m{stroke:#08121f;stroke-opacity:.55;stroke-width:.8}';
        document.head.appendChild(style);
        const el = document.createElement('div');
        el.id = ID; el.setAttribute('role', 'button'); el.setAttribute('aria-label', 'L4MP Settings'); el.title = 'L4MP Settings';
        const svg = document.createElementNS(NS, 'svg');
        svg.setAttribute('viewBox', '0 0 125 60'); svg.setAttribute('preserveAspectRatio', 'xMidYMid meet');
        const defs = document.createElementNS(NS, 'defs');
        const grad = (id, stops) => {
            const g = document.createElementNS(NS, 'linearGradient');
            g.setAttribute('id', id); g.setAttribute('x1', '0'); g.setAttribute('y1', '0'); g.setAttribute('x2', '0'); g.setAttribute('y2', '1');
            stops.forEach(s => { const st = document.createElementNS(NS, 'stop'); st.setAttribute('offset', s[0]); st.setAttribute('stop-color', s[1]); g.appendChild(st); });
            defs.appendChild(g);
        };
        grad('l4sb', [[0, '#b5dcff'], [0.42, '#4f8fe0'], [0.5, '#2a5fb4'], [1, '#86b8f4']]);
        grad('l4sbh', [[0, '#e0f1ff'], [0.42, '#7fb4f5'], [0.5, '#4f86d4'], [1, '#b5d6fb']]);
        grad('l4sg', [[0, '#c6f59a'], [0.42, '#58c03e'], [0.5, '#30922b'], [1, '#98e270']]);
        grad('l4sgh', [[0, '#e6ffc9'], [0.42, '#86dc66'], [0.5, '#52b04a'], [1, '#c0f4a0']]);
        svg.appendChild(defs);
        const blue = [], green = [];
        const poly = points => { const p = document.createElementNS(NS, 'polygon'); p.setAttribute('points', points); p.setAttribute('class', 'm'); p.setAttribute('fill', 'url(#l4sb)'); blue.push(p); svg.appendChild(p); };
        poly('16,6 30,6 23,44 53,44 51,54 8,54');
        for (let i = 0; i < 3; i++) poly((60 + i * 8) + ',6 ' + (65 + i * 8) + ',6 ' + (58 + i * 8) + ',24 ' + (53 + i * 8) + ',24');
        const four = document.createElementNS(NS, 'path');
        four.setAttribute('d', 'M102,6 L113,6 L110,38 L120,38 L118,46 L108,46 L104,54 L93,54 L96,46 L66,46 L68,38 Z M99,19 L93,38 L80,38 Z');
        four.setAttribute('fill-rule', 'evenodd'); four.setAttribute('class', 'm'); four.setAttribute('fill', 'url(#l4sg)'); green.push(four); svg.appendChild(four);
        const shade = on => {
            blue.forEach(p => p.setAttribute('fill', on ? 'url(#l4sbh)' : 'url(#l4sb)'));
            green.forEach(p => p.setAttribute('fill', on ? 'url(#l4sgh)' : 'url(#l4sg)'));
        };
        el.addEventListener('mouseenter', () => shade(true));
        el.addEventListener('mouseleave', () => shade(false));
        el.appendChild(svg);
        el.addEventListener('click', e => { e.stopPropagation(); send({ action: 'open' }); });
        el.addEventListener('mousedown', e => e.stopPropagation());
        return el;
    }
    function mount() {
        const menu = document.querySelector('[data-test-id="menu"]');
        const row = menu && menu.parentElement;
        if (!row) {
            if (!missSent && bridge()) { missSent = true; send({ action: 'nofooter' }); }
            return;
        }
        if (!button) button = build();
        // Place: right after the Battle Hits button when it is there, else at the start of the row.
        const hits = row.querySelector('.l4mp-hits-footer');
        const want = hits ? hits.nextSibling : row.firstChild;
        if (button.parentElement !== row || (hits ? button.previousSibling !== hits : row.firstChild !== button)) {
            row.insertBefore(button, want === button ? button.nextSibling : want);
        }
        const b = bridge();
        let vis = true;
        try { if (b) vis = !!b.visible; } catch (e) {}
        button.style.display = vis ? 'block' : 'none';
        if (!mountedSent && b) { mountedSent = true; send({ action: 'mounted', where: hits ? 'after Battle Hits' : 'row start' }); }
    }
    const observer = new MutationObserver(() => { try { mount(); } catch (e) { console.error('[L4mp] settings footer', e); } });
    observer.observe(document.documentElement, { childList: true, subtree: true });
    setInterval(() => { try { mount(); } catch (e) {} }, 700);
    try { console.error('[L4mp] Settings footer JS running; bridge=' + (bridge() ? 'yes' : 'no') + ' row=' + (document.querySelector('[data-test-id="menu"]') ? 'yes' : 'no')); } catch (e) {}
    mount();
    window.addEventListener('unload', () => { observer.disconnect(); if (button) button.remove(); const s = document.getElementById(STYLE_ID); if (s) s.remove(); });
})();
