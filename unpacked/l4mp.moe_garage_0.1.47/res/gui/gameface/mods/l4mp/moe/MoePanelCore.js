// The battle panel reports its bounds and lets the input route that received the press finish the drag.
export function mountMoePanel({ document, window, sendDrop }) {
    const previous = document.getElementById('l4mp-own-moe');
    if (previous) previous.remove();
    const style = document.createElement('style');
    const cssBase = `#l4mp-own-moe{position:fixed;z-index:10000;width:296rem;padding:12rem 14rem;background:rgba(12,19,27,.92);border:1rem solid #445b70;border-radius:6rem;font:18rem Arial,sans-serif;color:#edf2f7;cursor:move;user-select:none;pointer-events:auto;box-sizing:border-box;text-shadow:0 1rem 2rem #000}
      #l4mp-own-moe.moe-drag-ready{border-color:#81e845}
      #l4mp-own-moe .moe-head{font-size:22rem;font-weight:bold;display:flex;justify-content:space-between;margin-bottom:9rem}
      #l4mp-own-moe .moe-row{display:flex;align-items:center;justify-content:space-between;line-height:29rem}#l4mp-own-moe .moe-row>span:first-child{display:flex;align-items:center}#l4mp-own-moe .moe-stars{display:flex;align-items:center;width:70rem}
      #l4mp-own-moe .moe-star{display:block;width:17rem;height:17rem;fill:currentColor;margin-right:-1rem}
      #l4mp-own-moe .moe-mastery{border-top:1rem solid #364b5d;margin-top:8rem;padding-top:8rem}#l4mp-own-moe .moe-xp{color:#c4d0dc;font-size:16rem}#l4mp-own-moe .moe-val{flex:none;width:62rem;text-align:center;font-size:19rem;font-weight:bold}#l4mp-own-moe .moe-miss{flex:none;width:66rem;text-align:center;color:#ffd166;font-size:18rem}#l4mp-own-moe .moe-mrow>span:first-child,#l4mp-own-moe .moe-cols>span:first-child{flex:none;width:124rem}#l4mp-own-moe .moe-cols .moe-val,#l4mp-own-moe .moe-cols .moe-miss{font-size:14rem;font-weight:normal}#l4mp-own-moe .moe-cols{color:#8fa3b5;font-size:14rem;line-height:20rem}#l4mp-own-moe .moe-note{color:#8fa3b5;font-size:13rem;margin-top:6rem;line-height:17rem}#l4mp-own-moe .moe-mrow{cursor:pointer;border:1rem solid transparent;border-radius:3rem;padding:0 4rem}#l4mp-own-moe .moe-mrow.moe-t{border-color:#f2802a;background:rgba(242,128,42,.14)}#l4mp-own-moe .moe-tag{display:none}#l4mp-own-moe .moe-thint{display:none;font-size:12rem;line-height:15rem;color:#9fb0c0;margin:0 0 6rem 0}#l4mp-own-moe .moe-tsel{margin-bottom:4rem;font-size:16rem;color:#e8eef4}#l4mp-own-moe .moe-tbs{display:flex}#l4mp-own-moe .moe-tb{min-width:30rem;height:26rem;line-height:24rem;margin-left:6rem;text-align:center;border:1rem solid #5b6b7a;border-radius:3rem;color:#c4d0dc;font-weight:bold;cursor:pointer}#l4mp-own-moe .moe-tb.on{background:#f2802a;border-color:#f2802a;color:#1d1b15}#l4mp-own-moe .moe-tb.auto{border-color:#f2802a;color:#f2802a}#l4mp-own-moe .moe-done{font-size:13rem}`;
    // Real pixel sizes follow the screen height (1440 px high = the original size); text stays crisp.
    let viewScale = 1, isGarage = false, expanded = false;
    try { expanded = window.localStorage.getItem('l4mp_moe_exp') === '1'; } catch (e) {}
    // Garage compact panel: up to 900 px page height the small sizes are used (text never below 13 px), above that it follows the screen height.
    function garageCss() {
        const H = window.innerHeight, f2 = (H <= 900 ? 0.92 : Math.max(0.85, H / 1440)) * viewScale;
        const p = n => Math.max(1, Math.round(n * f2)) + 'px', t = n => Math.max(13, Math.round(n * f2)) + 'px';
        return `#l4mp-own-moe.moe-g{text-shadow:0 1px 1px rgba(0,0,0,.75);cursor:default}
      #l4mp-own-moe .moe-comp{display:none}#l4mp-own-moe.moe-c .moe-comp{display:block}#l4mp-own-moe.moe-c .moe-full{display:none}
      #l4mp-own-moe.moe-c{width:${p(232)};padding:${p(7)} ${p(10)} ${p(8)} ${p(10)};background:rgba(8,11,24,.88)}
      #l4mp-own-moe.moe-c .moe-head{font-size:${t(18)};line-height:${p(24)};margin-bottom:${p(3)}}
      #l4mp-own-moe .moe-hr{display:flex;align-items:center}
      #l4mp-own-moe .moe-arr{display:flex;align-items:center;justify-content:center;width:${p(26)};height:${p(24)};margin-left:${p(6)};cursor:pointer}
      #l4mp-own-moe .moe-arr i{display:block;width:0;height:0;border-style:solid;border-color:transparent transparent transparent #e8e1d3;border-width:${p(5)} 0 ${p(5)} ${p(8)}}
      #l4mp-own-moe.moe-x .moe-arr i{border-color:#ffb04f transparent transparent transparent;border-width:${p(8)} ${p(5)} 0 ${p(5)}}
      #l4mp-own-moe .moe-crow{display:flex;align-items:center;font-size:${t(15)};line-height:${p(22)};font-weight:bold}
      #l4mp-own-moe .moe-crow .moe-stars{width:auto;margin-right:${p(8)}}
      #l4mp-own-moe .moe-crow .moe-star{width:${p(15)};height:${p(15)}}
      #l4mp-own-moe .moe-cpct{flex:1 1 0;min-width:0}
      #l4mp-own-moe .moe-cmiss{flex:none;color:#ffd166}`;
    }
    function applyScale() {
        const f = Math.max(0.75, window.innerHeight / 1440) * viewScale; // lower limit keeps the text readable on small screens
        if (!(f > 0.2 && f < 8)) return;
        let css;
        if (isGarage) {
            css = cssBase.replace(/(font-size:|font:)(\d+)rem/g, (m, a, n) => a + Math.max(12, Math.round(parseFloat(n) * f)) + 'px')
                .replace(/(\d*\.?\d+)rem/g, (m, n) => Math.max(1, Math.round(parseFloat(n) * f)) + 'px') + garageCss();
        } else css = Math.abs(f - 1) < 0.02 ? cssBase : cssBase.replace(/(\d*\.?\d+)rem/g, (m, n) => (parseFloat(n) * f).toFixed(2) + 'px');
        if (style.textContent !== css) style.textContent = css;
    }
    applyScale();
    document.head.appendChild(style);
    const panel = document.createElement('section');
    panel.id = 'l4mp-own-moe'; panel.style.display = 'none';
    panel.title = 'Drag to move. Position is saved on release. MoE change is the last confirmed change.';
    const head = '<div class="moe-head"><span data-rating>MoE —</span><span data-delta>—</span></div>';
    const headG = '<div class="moe-head"><span data-rating>MoE —</span><span class="moe-hr"><span data-delta>—</span><span class="moe-arr" data-arr title="Show or hide the details"><i></i></span></span></div>' +
        '<div class="moe-comp"><div class="moe-crow"><span class="moe-stars" data-cst></span><span class="moe-cpct" data-cpct></span><span class="moe-cmiss" data-cmiss></span></div></div>';
    const garageRows = '<div class="moe-full">' +
        '<div class="moe-row moe-tsel"><span data-tlab>Your target</span><span class="moe-tbs">'+[1,2,3,4].map(n=>'<span class="moe-tb" data-tb="'+n+'">'+n+'</span>').join('')+'</span></div><div class="moe-thint" data-thint></div>' +
        '<div class="moe-row moe-cols"><span>Mark</span><span class="moe-val">Damage</span><span class="moe-miss" style="color:#8fa3b5">To go</span></div><div data-marks>' + [0,1,2,3].map((i) => '<div class="moe-row moe-mrow" data-row="'+i+'"><span><span class="moe-stars" style="color:' + ['#81e845','#55aaff','#b266ff','#ffd24a'][i] + '" aria-label="'+(i+1)+' stars">' +
            Array.from({length:i+1},()=>'<svg class="moe-star" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" aria-hidden="true"><path d="M12 1.5 L15.2 8.1 L22.5 9.2 L17.2 14.3 L18.5 21.5 L12 18.1 L5.5 21.5 L6.8 14.3 L1.5 9.2 L8.8 8.1 Z"/></svg>').join('') + '</span>' +
            [65,85,95,100][i] + '%</span><span class="moe-val" data-mark="'+i+'">'+(i===3?'':'—')+'</span><span class="moe-miss" data-miss="'+i+'">'+(i===3?'':'—')+'</span><span class="moe-tag" data-tag="'+i+'"></span></div>').join('') + '</div>' +
        '<div class="moe-mastery" data-mastery>' + ['Ace Tanker','Class I','Class II'].map((label,i) =>
            '<div class="moe-row moe-xp"><span>'+label+'</span><span data-xp="'+i+'">— XP</span></div>').join('') + '</div>' +
        '<div class="moe-note" data-note></div></div>';
    document.body.appendChild(panel);
    let hintTimer = 0, lastTank = null, targetSet = 0, clickX = 0, clickY = 0, packet = null, drag = null, contentMode = null, visible = false, ctrlDown = false, lastBounds = '';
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
        const p=packet.drag_preview || positions[packet.mode] || (packet.mode==='battle'?[.58,.70]:[.72,.20]);
        position(p[0]*Math.max(0,window.innerWidth-rect.width),p[1]*Math.max(0,window.innerHeight-rect.height));
        if(packet.mode==='battle' && packet.native_drag && !packet.drag_preview){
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
        {const vv=(next&&next.view)||{};const vs=Math.max(0.8,Math.min(1.4,(vv.scale>=80&&vv.scale<=140?vv.scale:100)/100));if(vs!==viewScale){viewScale=vs;applyScale();lastBounds='';}}
        visible=Boolean(next && next.active && next.snapshot);
        panel.style.display=visible?'block':'none';
        if(!visible){drag=null;ctrlDown=false;lastBounds='';return;}
        const snapshot=next.snapshot, confirmed=snapshot.confirmed || {}, garage=next.mode==='garage';
        // Gameface does not implement HTMLElement.hidden like Chromium does.
        // Build the actual two-line battle DOM instead of hiding garage rows.
        if(contentMode!==next.mode){
            drag=null;lastBounds='';contentMode=next.mode;
            isGarage=garage;applyScale();
            panel.innerHTML=(garage?headG:head)+(garage?garageRows:
                '<div class="moe-row moe-xp" data-combined></div>');
        }
        panel.classList.toggle('moe-g',garage);panel.classList.toggle('moe-c',garage&&!expanded);panel.classList.toggle('moe-x',garage&&expanded);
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
            {const d4=panel.querySelector('[data-mark="3"]');if(d4)d4.textContent=finite(next.mark100)?format(next.mark100):'';}
            // Estimated current damage: the MoE % placed between the known 65/85/95 % damage thresholds.
            const m=next.marks||[], r=rating;
            let est=null,fromGame=false;
            if(finite(r)&&finite(m[0])&&finite(m[1])&&finite(m[2])){
                if(r>=100&&finite(next.mark100))est=next.mark100;
                else if(r>=95&&r<100&&finite(next.mark100))est=m[2]+(r-95)/5*(next.mark100-m[2]);
                else if(r>=95)est=m[2];
                else if(r>=85)est=m[1]+(r-85)/10*(m[2]-m[1]);
                else if(r>=65)est=m[0]+(r-65)/20*(m[1]-m[0]);
            }
            try{
                const g=next.snapshot&&Number(next.snapshot.average);
                if(g>0&&isFinite(g)){
                    if(est!==null&&Math.abs(est-g)>Math.max(60,g*0.08))console.error('[L4mp] MoE avg check: game='+g+' interp='+Math.round(est)+' rating='+r);
                    est=g;fromGame=true;
                }else console.error('[L4mp] MoE avg: game value missing, rating='+r);
            }catch(e){}
            for(let i=0;i<3;i++){
                const cell=panel.querySelector('[data-miss="'+i+'"]');
                cell.className='moe-miss';
                if(est===null||!finite(m[i])){cell.textContent='—';cell.style.color='';}
                else if(est>=m[i]){cell.textContent='Completed';cell.className='moe-miss moe-done';cell.style.color='#81e845';}
                else{cell.textContent=(fromGame?'':'~')+format(m[i]-est);cell.style.color='';}
            }
            {
                const c4=panel.querySelector('[data-miss="3"]');
                if(c4){c4.className='moe-miss';if(finite(r)&&r>=100){c4.textContent='Completed';c4.className='moe-miss moe-done';c4.style.color='#81e845';}else if(finite(next.peak)&&next.peak>=100){c4.textContent='Reached';c4.className='moe-miss moe-done';c4.style.color='#ffd24a';c4.title='You have reached 100% on this tank before.';}else if(est!==null&&finite(next.mark100)){c4.textContent=(fromGame?'':'~')+format(Math.max(0,next.mark100-est));c4.style.color='';}else{c4.textContent='';c4.style.color='';}}
            }
            {
                let tn=next.target_set|0,isAuto=false;
                if(!(tn>=1&&tn<=4)||(tn===4&&!finite(next.mark100))){isAuto=true;const held=!finite(r)?0:(r>=100?4:(r>=95?3:(r>=85?2:(r>=65?1:0))));tn=Math.min(finite(next.mark100)?4:3,held+1);}
                targetSet=(next.target_set|0)||0;
                const tl=panel.querySelector('[data-tlab]');
                if(tl)tl.textContent=isAuto?'Your target (auto)':'Your target';
                const th=panel.querySelector('[data-thint]');
                const tankNow=next.snapshot&&next.snapshot.tank_id;
                if(tankNow!==undefined&&tankNow!==lastTank){lastTank=tankNow;showHint();}
                if(th)th.textContent=(isAuto?'Auto: the next mark you do not hold yet. ':'Chosen for this tank. Click it again for Auto. ')+'1 = 65%, 2 = 85%, 3 = 95%'+(finite(next.mark100)?', 4 = 100%':'')+' MoE. The battle panel shows how far over or under it you are.';
                const tbs=panel.querySelectorAll('[data-tb]');
                for(let k=0;k<tbs.length;k++){const n=tbs[k].getAttribute('data-tb')|0;if(n===4)tbs[k].style.display=finite(next.mark100)?'':'none';tbs[k].className='moe-tb'+(!isAuto&&tn===n?' on':(isAuto&&tn===n?' auto':''));tbs[k].title='Click: set the target for this tank. Click the chosen number again: Auto (next mark).';}
                for(let i=0;i<4;i++){
                    const row=panel.querySelector('[data-row="'+i+'"]'),tag=panel.querySelector('[data-tag="'+i+'"]');
                    if(!row)continue;
                    row.className='moe-row moe-mrow'+(tn===i+1?' moe-t':'');
                    tag.textContent=isAuto?'AUTO':'TARGET';
                    row.title='Click: set this mark as the target for this tank. Click the target again: Auto (next mark).';
                }
                try{
                    const src=panel.querySelector('[data-row="'+(tn-1)+'"]'),cs=panel.querySelector('[data-cst]'),cp=panel.querySelector('[data-cpct]'),cm=panel.querySelector('[data-cmiss]');
                    if(src&&cs&&cp&&cm){
                        const st0=src.querySelector('.moe-stars'),mv=panel.querySelector('[data-miss="'+(tn-1)+'"]');
                        cs.innerHTML=st0?st0.innerHTML:'';cs.style.color=st0?st0.style.color:'';
                        cp.textContent=[65,85,95,100][tn-1]+'%';
                        const mt=mv?mv.textContent:'';
                        cm.textContent=mt&&mt!=='—'?((mt==='Completed'||mt==='Reached')?mt:mt+' to go'):'';
                        cm.style.color=mv&&mv.style.color?mv.style.color:'';
                    }
                }catch(e){}
            }
            panel.querySelector('[data-note]').textContent=est===null?'To go: shown from 65% MoE up.':(fromGame?'Your current average damage: '+format(est)+' (from the game).':'Estimated current damage ~'+format(est)+' (from MoE %). To go is an estimate.');

        }else{
            const combined=panel.querySelector('[data-combined]');
            combined.textContent='Combined: '+format(next.combined)+' / ~'+target(next.hold);
            combined.title='Combined damage dealt / estimated combined damage to maintain your current mark. Damage + the largest assistance channel.';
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
    function showHint(){
        const th=panel.querySelector('[data-thint]');
        if(!th)return;
        th.style.display='block';
        if(hintTimer)window.clearTimeout(hintTimer);
        hintTimer=window.setTimeout(()=>{hintTimer=0;th.style.display='none';lastBounds='';},10000);
        lastBounds='';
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
        const bounds=geometry(), {x,y,sw,sh,pw,ph}=bounds;
        const p=[sw>pw?x/(sw-pw):0,sh>ph?y/(sh-ph):0];
        packet.positions=packet.positions||{};packet.positions[packet.mode]=p;
        sendDrop(battle?{...bounds,kind:'drag-end'}:bounds);
        event.preventDefault();event.stopPropagation();
    }
    function key(event){
        if(event.key==='Control' || event.keyCode===17)ctrlDown=event.type==='keydown';
    }
    function cancel(){
        ctrlDown=false;
        const battle=drag && drag.battle;
        drag=null;
        if(battle)sendDrop({kind:'drag-cancel'});
        restore();
    }
    panel.addEventListener('mousedown',event=>{clickX=event.clientX;clickY=event.clientY;},true);
    function toggleExpanded(){
        expanded=!expanded;
        try{window.localStorage.setItem('l4mp_moe_exp',expanded?'1':'0');}catch(e){}
        panel.classList.toggle('moe-c',!expanded);panel.classList.toggle('moe-x',expanded);
        const rect=panel.getBoundingClientRect();
        position(rect.left,rect.top);
        const bounds=geometry(),{x,y,sw,sh,pw,ph}=bounds;
        if(packet){packet.positions=packet.positions||{};packet.positions[packet.mode]=[sw>pw?x/(sw-pw):0,sh>ph?y/(sh-ph):0];}
        lastBounds='';sendDrop(bounds);
    }
    panel.addEventListener('click',event=>{
        if(!packet||packet.mode==='battle'||Math.abs(event.clientX-clickX)>4||Math.abs(event.clientY-clickY)>4)return;
        {let a=event.target;while(a&&a!==panel){if(a.getAttribute&&a.getAttribute('data-arr')!==null){toggleExpanded();event.stopPropagation();return;}a=a.parentNode;}}
        let el=event.target;
        while(el&&el!==panel&&!(el.getAttribute&&(el.getAttribute('data-row')!==null||el.getAttribute('data-tb')!==null)))el=el.parentNode;
        if(!el||el===panel)return;
        const n=el.getAttribute('data-tb')!==null?(el.getAttribute('data-tb')|0):(el.getAttribute('data-row')|0)+1;
        if(n<1||n>4||(n===4&&!finite(packet.mark100)))return;
        sendDrop({kind:'target',n:(targetSet===n?0:n)});showHint();
    },true);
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
