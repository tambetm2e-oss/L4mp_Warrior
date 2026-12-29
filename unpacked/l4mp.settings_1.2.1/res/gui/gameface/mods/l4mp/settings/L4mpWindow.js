// L4mp's own sized-launcher/full-page bridge. No external mod helper libraries.
export function connectWindow({size,mount}) {
    engine.whenReady.then(()=>{
        let disposed=false,timer=0,retries=0,lastStatus='',failed=false;
        const send=action=>{if(!disposed)window.model.onAction(action);};
        function consume(event){
            if(event&&typeof event.preventDefault==='function')event.preventDefault();
            if(event&&typeof event.stopPropagation==='function')event.stopPropagation();
            if(typeof viewEnv.setEventHandled==='function')viewEnv.setEventHandled();
        }
        function scaleValue(){
            const value=typeof viewEnv.remToPx==='function'?viewEnv.remToPx(1):viewEnv.getScale();
            return typeof value==='number'&&Number.isFinite(value)&&value>0?value:1;
        }
        function scale(){document.documentElement.style.fontSize=scaleValue()+'px';}
        const full=size==='full';
        // size may also be a function returning [width,height] in rem (adaptive window)
        function requested(){
            if(typeof size==='function')return size();
            if(!full)return size;
            const client=read('getClientSizeRem');
            return client?[client.width,client.height]:[window.innerWidth/scaleValue(),window.innerHeight/scaleValue()];
        }
        function resize(){const target=requested();viewEnv.resizeViewRem(target[0],target[1]);}
        scale();resize();
        viewEnv.setHitAreaPaddingsRem(0,0,0,0,15);
        // The standalone WG bridge has no setHitTestEnabled. Native window
        // input is enabled by default; invoking that optional helper stopped
        // the entire launcher before its DOM was mounted in0.4.0.
        const capabilities=['setContentReady','setEventHandled','getViewSizeRem','getClientSizeRem',
             'getViewGlobalPositionRem','getMouseGlobalPositionRem','setTrackMouseOnStage','isFocused']
            .map(name=>name+':'+typeof viewEnv[name]).join(', ');
        const content=mount({send,consume});
        function dimensions(value){
            if(!value)return null;
            let width=value.width,height=value.height;
            if(!Number.isFinite(width)||!Number.isFinite(height)){
                width=value.x===undefined?value[0]:value.x;height=value.y===undefined?value[1]:value.y;
            }
            return Number.isFinite(width)&&width>0&&Number.isFinite(height)&&height>0?{width,height}:null;
        }
        function read(method){return typeof viewEnv[method]==='function'?dimensions(viewEnv[method]()):null;}
        function ready(){
            timer=0;if(disposed||failed)return;
            const target=requested();
            const view=read('getViewSizeRem')||dimensions({width:window.innerWidth/scaleValue(),height:window.innerHeight/scaleValue()});
            let client=read('getClientSizeRem');
            if(!client){const px=read('getClientSizePx');if(px)client={width:px.width/scaleValue(),height:px.height/scaleValue()};}
            const info={action:'bridgeStatus',phase:'mounted',capabilities,
                width:client?client.width:0,height:client?client.height:0,
                viewWidth:view?view.width:0,viewHeight:view?view.height:0};
            const key=JSON.stringify(info);if(key!==lastStatus){lastStatus=key;send(info);}
            if(view&&client&&Math.abs(view.width-target[0])<=2&&Math.abs(view.height-target[1])<=2){
                send({action:'uiReady',width:client.width,height:client.height,viewWidth:view.width,viewHeight:view.height});
            }else if(++retries<(full?36:12)){
                // The first resize may be overwritten by native window creation
                // (actual trace: 1x1 -> full client). Request again once loaded.
                resize();
                timer=window.setTimeout(ready,full?16:50);
            }else{
                failed=true;
                send({action:'surfaceUnavailable'});
            }
        }
        function resized(){
            if(disposed||failed||timer)return;
            if(full)resize();
            timer=window.setTimeout(ready,0);
        }
        function loaded(){
            if(disposed||failed)return;
            retries=0;
            if(timer)window.clearTimeout(timer);
            resize();
            timer=window.setTimeout(ready,0);
        }
        function shown(status){if(status===1)loaded();}
        function rescaled(){scale();loaded();}
        engine.on('clientResized',resized);engine.on('self.onScaleUpdated',rescaled);
        engine.on('self.onLoaded',loaded);engine.on('self.onShowingStatusChanged',shown);
        window.addEventListener('resize',resized);
        if(typeof viewEnv.setContentReady==='function')viewEnv.setContentReady(true);
        ready();
        function dispose(){
            if(disposed)return;
            content.dispose();disposed=true;
            if(timer)window.clearTimeout(timer);
            engine.off('clientResized',resized);engine.off('self.onScaleUpdated',rescaled);
            engine.off('self.onLoaded',loaded);engine.off('self.onShowingStatusChanged',shown);
            window.removeEventListener('resize',resized);window.removeEventListener('unload',dispose);
        }
        window.addEventListener('unload',dispose);
    });
}
