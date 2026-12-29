// This standalone layout owns window.model. Never bind the footer's subViews.
export function bindHitsModel({engine,viewEnv,getModel,mount}) {
    let disposed=false,last=null,lastFrame=null,stateRevision=null,lastAck='';
    const timers=new Set();
    const send=action=>{if(!disposed)getModel().onAction(action);};
    const panel=mount(action=>{send(action);if(!['orbit','zoom','interactionStatus','inspectArmor'].includes(action.action))checkSoon();});
    function update(){
        const model=getModel();
        if(disposed)return;
        try{
            let changed=false;
            if(typeof model.payload==='string'&&model.payload!==last){
                const packet=JSON.parse(model.payload||'{}');
                // Camera frames have their own native property: Gameface may
                // coalesce changes before emitting its single observer event.
                // A transient frame can never overwrite authoritative state.
                if(!packet.projectionOnly){
                    last=model.payload;stateRevision=packet.stateRevision||0;changed=true;
                    panel.update(packet);
                    const ack=JSON.stringify([packet.file,packet.relation,packet.eventIndex,packet.pointIndex,packet.fileCount,packet.eventCount,packet.pointCount]);
                    if(typeof packet.fileCount==='number'&&ack!==lastAck){lastAck=ack;send({action:'dataRendered',revision:packet.revision||0,
                        fileCount:packet.fileCount,eventCount:packet.eventCount,pointCount:packet.pointCount,eventIndex:packet.eventIndex,tank:packet.tank});}
                }
            }
            if(typeof model.frame==='string'&&(changed||model.frame!==lastFrame)){
                const frame=JSON.parse(model.frame||'{}');
                // Do not mark an early frame consumed until its selection
                // arrives; reject delayed frames from older selections.
                if(frame.hoverOnly&&frame.stateRevision===stateRevision){panel.update(frame);lastFrame=model.frame;}
                else if(!frame.hoverOnly&&frame.projectionOnly&&frame.stateRevision===stateRevision){panel.update(frame);lastFrame=model.frame;}
                else if(!frame.projectionOnly&&!frame.hoverOnly)lastFrame=model.frame;
            }
        }
        catch(error){send({action:'interactionStatus',phase:'uiError:'+String(error&&error.message||error).slice(0,180)});}
    }
    // Observe the native root recursively, matching the game's model observer
    // contract. The reported run kept the constructor's empty state visible;
    // prime data, subscribe at the root and explicitly request current state.
    const callback=viewEnv.addDataChangedCallback('model',0,true);
    function checkSoon(){
        for(const timer of timers)window.clearTimeout(timer);timers.clear();
        for(const delay of [0,50,200,700]){
            const timer=window.setTimeout(()=>{timers.delete(timer);update();},delay);timers.add(timer);
        }
    }
    let announced=false;
    function ready(){
        if(!announced){announced=true;send({action:'reviewReady',version:'0.6.1'});}
        if(!lastAck){send({action:'requestState'});checkSoon();}
    }
    engine.on('viewEnv.onDataChanged',update);engine.on('self.onLoaded',ready);
    update();ready();
    return {dispose(){
        if(disposed)return;disposed=true;
        engine.off('viewEnv.onDataChanged',update);
        engine.off('self.onLoaded',ready);
        for(const timer of timers)window.clearTimeout(timer);timers.clear();
        viewEnv.removeDataChangedCallback(callback,0);panel.dispose();
    }};
}
