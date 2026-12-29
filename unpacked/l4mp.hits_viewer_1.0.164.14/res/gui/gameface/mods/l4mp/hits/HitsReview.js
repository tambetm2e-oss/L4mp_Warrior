import {connectWindow} from './L4mpWindow.js';
import {bindHitsModel} from './HitsPanelBinding.js';
import {mountReview} from './HitsReviewCore.js';

connectWindow({size:'full',mount:({send,consume})=>bindHitsModel({engine,viewEnv,getModel:()=>window.model,
    mount:sendAction=>mountReview({document,window,engine,viewEnv,send:sendAction,consume})})});
