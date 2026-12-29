import { mountMoePanel } from './MoePanelCore.js';
import { bindMoeModel } from './MoePanelBinding.js';

engine.whenReady.then(()=>{
    const binding=bindMoeModel({engine,viewEnv,subViews:window.subViews,
        mount:sendDrop=>mountMoePanel({document,window,sendDrop})});
    window.addEventListener('unload',()=>binding.dispose());
});
