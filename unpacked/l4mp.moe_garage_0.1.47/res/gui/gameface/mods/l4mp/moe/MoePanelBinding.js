// Own nested-payload observer. Rebind when native garage subviews change.
export function bindMoeModel({engine,viewEnv,subViews,mount,feature='l4mp_moe_garage',report=console.error}) {
    let root=null,callbackId=null,panel=null,last=null,disposed=false;
    function model(){
        try{
            const view=root===null?null:subViews.get(root);
            return view && view.model && view.model.l4mpMoe;
        }catch(error){return null;}
    }
    function detach(){
        if(callbackId!==null){viewEnv.removeDataChangedCallback(callbackId,root);callbackId=null;}
        root=null;last=null;
        if(panel)panel.update(null);
    }
    function sync(){
        const current=model();
        if(!current){if(panel)panel.update(null);return;}
        const value=current.payload;
        if(value===last)return;
        last=value;
        try{
            const packet=JSON.parse(value);
            if(!panel)panel=mount(args=>{
                const latest=model();
                if(latest && typeof latest.onDrop==='function')latest.onDrop(args);
                else report('[L4mp] MoE position command unavailable');
            });
            panel.update(packet);
        }catch(error){if(panel)panel.update(null);report('[L4mp] Invalid MoE payload',error);}
    }
    function rebind(){
        if(disposed)return;
        let next=null;
        for(const id of subViews.ids()){
            const view=subViews.get(id),inject=view && view.model && view.model.ModInjectModel;
            if(inject && inject.name===feature)next=id;
        }
        if(next!==root){
            detach();root=next;
            if(root!==null)callbackId=viewEnv.addDataChangedCallback('model.l4mpMoe.payload',root,false);
        }
        sync();
    }
    function changed(){
        if(disposed)return;
        // Parent/child notifications can be batched. Only a changed payload
        // string causes JSON parsing or a redraw. No periodic polling.
        if(root===null || !model())rebind();else sync();
    }
    engine.on('viewEnv.onDataChanged',changed);
    engine.on('subViews.onAdded',rebind);
    engine.on('subViews.onRemoved',rebind);
    const poll=window.setInterval(()=>{if(!disposed)changed();},700);
    rebind();
    return {dispose(){
        window.clearInterval(poll);
        if(disposed)return;
        disposed=true;
        engine.off('viewEnv.onDataChanged',changed);
        engine.off('subViews.onAdded',rebind);
        engine.off('subViews.onRemoved',rebind);
        detach();if(panel)panel.dispose();panel=null;
    }};
}
