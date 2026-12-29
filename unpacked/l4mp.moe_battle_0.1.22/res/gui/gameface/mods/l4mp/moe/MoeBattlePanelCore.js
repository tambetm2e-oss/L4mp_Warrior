// The battle panel reports its bounds and lets the input route that received the press finish the drag.
export function mountMoePanel({ document, window, sendDrop }) {
    const previous = document.getElementById('l4mp-own-moe');
    if (previous) previous.remove();
    const style = document.createElement('style');
    const cssBase = `#l4mp-own-moe{position:fixed;z-index:10000;width:196rem;padding:8rem 10rem;background:rgba(12,19,27,.55);border:1rem solid #445b70;border-radius:6rem;font:15rem Arial,sans-serif;color:#edf2f7;cursor:move;user-select:none;pointer-events:auto;box-sizing:border-box;text-shadow:0 1rem 2rem #000}
      #l4mp-own-moe.moe-drag-ready{border-color:#81e845}
      #l4mp-own-moe .moe-head{font-size:18rem;font-weight:bold;display:flex;justify-content:space-between;margin-bottom:5rem}
      #l4mp-own-moe .moe-row{display:flex;align-items:center;justify-content:space-between;line-height:22rem}#l4mp-own-moe .moe-row>span:first-child{display:flex;align-items:center}#l4mp-own-moe .moe-stars{display:flex;align-items:center;width:66rem}
      #l4mp-own-moe .moe-star{display:block;width:17rem;height:17rem;fill:currentColor;margin-right:-1rem}
      #l4mp-own-moe .moe-mastery{border-top:1rem solid #364b5d;margin-top:8rem;padding-top:8rem}#l4mp-own-moe .moe-xp{color:#c4d0dc;font-size:14rem}#l4mp-own-moe .moe-ext{display:none}#l4mp-own-moe .moe-tgt{display:none}#l4mp-own-moe .moe-tgtag{color:#f2802a;font-size:11rem;margin-left:4rem}#l4mp-own-moe .moe-ext.moe-sep{border-top:1rem solid #364b5d;margin-top:5rem;padding-top:5rem}#l4mp-own-moe .moe-ext .moe-ok{color:#81e845;margin-left:6rem}`;
    let viewScale = 1;
    function applyScale() {
        // The battle panel is 30 % bigger than before; text is never below 13 px and sizes are whole pixels (sharp).
        const f = Math.max(0.87, Math.max(0.75, window.innerHeight / 1440) * viewScale * 1.3);
        if (!(f > 0.2 && f < 8)) return;
        const css = cssBase.replace('text-shadow:0 1rem 2rem #000', 'text-shadow:0 1px 1px rgba(0,0,0,.8)').replace(/(font-size:|font:)(\d+)rem/g, (m, a, n) => a + (parseFloat(n) <= 11 ? 11 : Math.max(13, Math.round(parseFloat(n) * f))) + 'px')
            .replace(/(\d*\.?\d+)rem/g, (m, n) => Math.max(1, Math.round(parseFloat(n) * f)) + 'px');
        if (style.textContent !== css) style.textContent = css;
    }
    applyScale();
    document.head.appendChild(style);
    const panel = document.createElement('section');
    panel.id = 'l4mp-own-moe'; panel.style.display = 'none';
    panel.title = 'Drag to move. Position is saved on release. MoE change is the last confirmed change.';
    const head = '<div class="moe-head"><span data-rating>MoE —</span><span data-delta>—</span></div>';
    const garageRows =
        '<div data-marks>' + [0,1,2].map((i) => '<div class="moe-row"><span><span class="moe-stars" style="color:' +
            ['#81e845','#55aaff','#edc35b'][i] + '" aria-label="'+(i+1)+' stars">' +
            Array.from({length:i+1},()=>'<svg class="moe-star" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" aria-hidden="true"><path d="M12 1.5 L15.2 8.1 L22.5 9.2 L17.2 14.3 L18.5 21.5 L12 18.1 L5.5 21.5 L6.8 14.3 L1.5 9.2 L8.8 8.1 Z"/></svg>').join('') + '</span>' +
            [65,85,95][i] + '%</span><span data-mark="'+i+'">—</span></div>').join('') + '</div>' +
        '<div class="moe-mastery" data-mastery>' + ['Ace Tanker','Class I','Class II'].map((label,i) =>
            '<div class="moe-row moe-xp"><span>'+label+'</span><span data-xp="'+i+'">— XP</span></div>').join('') + '</div>' +
        '';
    document.body.appendChild(panel);
    let packet = null, drag = null, contentMode = null, visible = false, ctrlDown = false, shiftDown = false, lastBounds = '';
    const finite = value => typeof value === 'number' && Number.isFinite(value);
    const format = value => finite(value) ? Math.round(value).toString().replace(/\B(?=(\d{3})+(?!\d))/g, ',') : '—';
    const target = value => finite(value) ? Math.ceil(value).toString().replace(/\B(?=(\d{3})+(?!\d))/g, ',') : '—';
    function position(x,y) {
        const rect = panel.getBoundingClientRect();
        x = Math.max(0, Math.min(x, Math.max(0,window.innerWidth-rect.width)));
        y = Math.max(0, Math.min(y, Math.max(0,window.innerHeight-rect.height)));
        panel.style.left=x+'px'; panel.style.top=y+'px';
    }
    function restore() {
        if (!packet || !visible || drag) return;
        applyScale();
        const rect = panel.getBoundingClientRect(), positions=packet.positions || {};
        const anchor=packet.drag_preview || packet.battle_anchor;
        const p=positions[packet.mode] || [.58,.70];
        if(anchor){
            position(anchor[0]*window.innerWidth,anchor[1]*window.innerHeight);
        }else{
            position(p[0]*Math.max(0,window.innerWidth-rect.width),p[1]*Math.max(0,window.innerHeight-rect.height));
        }
        if(packet.mode==='battle' && !packet.drag_preview){
            const bounds=geometry();
            const key=JSON.stringify(bounds);
            if(bounds.sw>0 && bounds.sh>0 && bounds.pw>0 && bounds.ph>0 && key!==lastBounds){
                lastBounds=key;
                sendDrop({...bounds,kind:'bounds'});
            }
        }
    }
    function geometry() {
        const rect=panel.getBoundingClientRect();
        return {x:rect.left,y:rect.top,sw:window.innerWidth,sh:window.innerHeight,pw:rect.width,ph:rect.height};
    }
    function update(next) {
        try{console.error('[L4mp] MoE update active='+(next&&next.active)+' mode='+(next&&next.mode)+' style='+JSON.stringify(next&&next.style));}catch(e){}
        if(next && next.drag_allowed && (!packet || !packet.drag_allowed))lastBounds='';
        packet=next;
        const view=(next&&next.view)||{};
        const vs=Math.max(0.8,Math.min(1.4,(view.scale>=80&&view.scale<=140?view.scale:100)/100));
        if(vs!==viewScale){viewScale=vs;applyScale();lastBounds='';}
        visible=Boolean(next && next.active && next.snapshot);
        panel.style.display=visible?'block':'none';
        if(!visible){drag=null;ctrlDown=false;lastBounds='';return;}
        const snapshot=next.snapshot, confirmed=snapshot.confirmed || {}, garage=next.mode==='garage';
        // Gameface does not implement HTMLElement.hidden like Chromium does.
        // Build the actual two-line battle DOM instead of hiding garage rows.
        if(contentMode!==next.mode){
            drag=null;lastBounds='';contentMode=next.mode;
            panel.innerHTML=head+(garage?garageRows:
                '<div class="moe-row moe-xp moe-ext" data-grp="ch" data-ch="damage"></div><div class="moe-row moe-xp moe-ext" data-grp="ch" data-ch="spotting"></div><div class="moe-row moe-xp moe-ext" data-grp="ch" data-ch="tracking"></div>'+
                '<div class="moe-row moe-xp" data-combined></div>'+
                '<div class="moe-row moe-xp moe-tgt" data-tgt></div><div class="moe-row moe-xp moe-tgt" data-tgtd></div>'+
                '<div class="moe-row moe-xp moe-ext" data-grp="hold" data-hold></div><div class="moe-row moe-xp moe-ext" data-grp="hold" data-togo></div>');
        }
        const projected=!garage&&finite(next.projected_rating);
        panel.classList.toggle('moe-drag-ready',!garage&&Boolean(next.drag_allowed));
        const rating=projected?next.projected_rating:snapshot.rating;
        const delta=garage?confirmed.delta:projected?next.projected_delta:null;
        panel.querySelector('[data-rating]').textContent='MoE '+(projected?'~':'')+(finite(rating)?rating.toFixed(2)+'%':'—');
        panel.querySelector('[data-rating]').style.color=finite(rating)&&rating>=100?'#ffd24a':(finite(rating)&&rating>=95?'#b266ff':'');
        panel.title=garage?'Drag to move. Position is saved on release. MoE change is the last confirmed change.':
            'Hold Ctrl and drag to move. '+(next.counts_for_marks?'~ is an approximate live projection, not a confirmed server result.':'Training: this battle does not change your marks.');
        const change=panel.querySelector('[data-delta]');
        change.textContent=finite(delta)?(delta>0?'+':'')+delta.toFixed(2):'—';
        change.style.color=delta>0?'#81e845':delta<0?'#ff655f':'#c4d0dc';
        if(garage){
            const origin=next.source?'Statistical thresholds: '+next.source+'. Awards may differ.':'Threshold data unavailable';
            panel.querySelector('[data-marks]').title=origin;
            panel.querySelector('[data-mastery]').title=origin;
            for(let i=0;i<3;i++){
                panel.querySelector('[data-mark="'+i+'"]').textContent=format((next.marks||[])[i]);
                panel.querySelector('[data-xp="'+i+'"]').textContent=format((next.mastery||[])[i])+' XP';
            }
        }else{
            const combined=panel.querySelector('[data-combined]');
            combined.textContent='Combined: '+format(next.combined)+' / ~'+target(next.hold);
            combined.title='Combined damage dealt / estimated combined damage to maintain your current mark. Damage + the largest assistance channel.';
            combined.style.display=view.comb===false?'none':'flex';
            // Target mark chosen in settings: fixed colours (green over, red under), not affected by the colour choice.
            const mk=(next.marks||[]).slice(0,3).concat(finite(next.mark100)?[next.mark100]:[]);
            let tn=next.target_set|0,isAuto=false;
            if(!(tn>=1&&tn<=mk.length)){isAuto=true;tn=Math.min(3,mk.length);for(let i=0;i<mk.length;i++){if(finite(mk[i])&&finite(next.combined)&&next.combined<mk[i]){tn=i+1;break;}}}
            const tv=mk[tn-1];
            const trow=panel.querySelector('[data-tgt]'), drow=panel.querySelector('[data-tgtd]');
            if(trow&&drow){
                if(view.tgt!==false&&finite(tv)&&finite(next.combined)){
                    const diff=next.combined-tv;
                    trow.style.display='flex';drow.style.display='flex';
                    trow.innerHTML='<span>Target '+tn+' <span class="moe-tgtag">'+(isAuto?'auto':'this tank')+'</span></span><span>'+format(tv)+'</span>';
                    drow.innerHTML='<span>'+(diff>=0?'Over target':'Under target')+'</span><span style="color:'+(diff>=0?'#81e845':'#ff655f')+'">'+(diff>=0?'+':'-')+format(Math.abs(diff))+'</span>';
                }else{trow.style.display='none';drow.style.display='none';}
            }
            // Expanded rows (hold Shift or Ctrl): damage channels, hold estimate and what is still missing.
            const ch=next.channels||null;
            const names={damage:'Damage',spotting:'Spotting',tracking:'Tracking'};
            let best=null;
            if(ch){['spotting','tracking','stun'].forEach(k=>{if(finite(ch[k])&&ch[k]>0&&(best===null||ch[k]>ch[best]))best=k;});}
            Object.keys(names).forEach(k=>{
                const row=panel.querySelector('[data-ch="'+k+'"]');
                if(!row)return;
                row.innerHTML='<span>'+names[k]+(k===best?'<span class="moe-ok">&#10003;</span>':'')+'</span><span>'+(ch&&finite(ch[k])?format(ch[k]):'—')+'</span>';
            });
            const holdRow=panel.querySelector('[data-hold]'), togo=panel.querySelector('[data-togo]');
            if(holdRow){
                holdRow.className='moe-row moe-xp moe-ext moe-sep';
                holdRow.innerHTML='<span>Hold (est.)</span><span>'+(finite(next.hold)?'~'+target(next.hold):'—')+'</span>';
                const left=finite(next.hold)&&finite(next.combined)?next.hold-next.combined:null;
                if(left===null){togo.innerHTML='<span>To go</span><span>—</span>';}
                else if(left<=0){togo.innerHTML='<span>To go</span><span style="color:#81e845">mark held</span>';}
                else{togo.innerHTML='<span>To go</span><span style="color:#ffd166">~'+target(left)+'</span>';}
                togo.title='Estimate: estimated damage needed to keep your current mark minus combined damage so far.';
            }
            showExpanded();
        }
        try{
            const st=next.style;
            if(st&&JSON.stringify(st)!==window.__l4mpStyle){window.__l4mpStyle=JSON.stringify(st);console.error('[L4mp] MoE style applied '+window.__l4mpStyle+' mode='+next.mode);}
            if(st){
                if(/^#[0-9a-fA-F]{6}$/.test(st.bg)&&isFinite(st.alpha)){const c=st.bg;panel.style.backgroundColor='rgba('+parseInt(c.substr(1,2),16)+','+parseInt(c.substr(3,2),16)+','+parseInt(c.substr(5,2),16)+','+(Math.max(0,Math.min(100,st.alpha))/100)+')';}
                if(/^#[0-9a-fA-F]{6}$/.test(st.text)){panel.style.color=st.text;const xp=panel.querySelectorAll('.moe-xp');for(let i=0;i<xp.length;i++)xp[i].style.color=st.text;}
            }
        }catch(error){console.error('[L4mp] MoE style',error);}
        restore();
    }
    function down(event){
        if(event.button!==0 || !visible || drag)return;
        const battle=packet.mode==='battle';
        if(battle && !(event.ctrlKey||ctrlDown||packet.drag_allowed))return;
        const rect=panel.getBoundingClientRect();
        drag={x:event.clientX-rect.left,y:event.clientY-rect.top,battle};
        if(battle)sendDrop({kind:'drag-start'});
        event.preventDefault();event.stopPropagation();
    }
    function move(event){if(drag){position(event.clientX-drag.x,event.clientY-drag.y);event.preventDefault();event.stopPropagation();}}
    function up(event){
        if(!drag || event.button!==0)return;
        position(event.clientX-drag.x,event.clientY-drag.y);
        const battle=drag.battle;
        drag=null;
        const bounds=geometry(), {x,y,sw,sh}=bounds;
        if(battle && sw>0 && sh>0)packet.battle_anchor=[x/sw,y/sh];
        sendDrop(battle?{...bounds,kind:'drag-end'}:bounds);
        event.preventDefault();event.stopPropagation();
    }
    function key(event){
        if(event.key==='Control' || event.keyCode===17)ctrlDown=event.type==='keydown';
        if(event.key==='Shift' || event.keyCode===16)shiftDown=event.type==='keydown';
        showExpanded();
    }
    function showExpanded(){
        const on=Boolean(shiftDown||ctrlDown||drag||(packet&&packet.drag_allowed));
        const rows=panel.querySelectorAll('.moe-ext');
        const vw=(packet&&packet.view)||{};
        for(let i=0;i<rows.length;i++){const g=rows[i].getAttribute('data-grp');rows[i].style.display=(on&&!(g&&vw[g]===false))?'flex':'none';}
    }
    function cancel(){
        ctrlDown=false;shiftDown=false;
        const battle=drag && drag.battle;
        drag=null;
        if(battle)sendDrop({kind:'drag-cancel'});
        restore();
    }
    panel.addEventListener('mousedown',down,true);
    document.addEventListener('mousemove',move,true);document.addEventListener('mouseup',up,true);
    document.addEventListener('keydown',key,true);document.addEventListener('keyup',key,true);
    window.addEventListener('resize',cancel);window.addEventListener('blur',cancel);
    return {update,dispose(){
        panel.removeEventListener('mousedown',down,true);
        document.removeEventListener('mousemove',move,true);document.removeEventListener('mouseup',up,true);
        document.removeEventListener('keydown',key,true);document.removeEventListener('keyup',key,true);
        window.removeEventListener('resize',cancel);window.removeEventListener('blur',cancel);
        panel.remove();style.remove();
    }};
}
