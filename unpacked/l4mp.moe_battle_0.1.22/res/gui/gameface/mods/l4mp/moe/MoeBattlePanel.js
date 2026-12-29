import { mountMoePanel } from './MoeBattlePanelCore.js';
import { bindMoeModel } from './MoePanelBinding.js';

engine.whenReady.then(()=>{
    const binding=bindMoeModel({engine,viewEnv,subViews:window.subViews,
        feature:'l4mp_moe_battle',mount:sendDrop=>mountMoePanel({document,window,sendDrop})});
    window.addEventListener('unload',()=>binding.dispose());
});
