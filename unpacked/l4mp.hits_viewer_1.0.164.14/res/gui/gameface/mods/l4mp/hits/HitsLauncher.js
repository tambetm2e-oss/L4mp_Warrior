import {connectWindow} from './L4mpWindow.js';

connectWindow({size:[170,40],mount:({send,consume})=>{
    const style=document.createElement('style');
    style.textContent=`#l4mp-hits-launcher{box-sizing:border-box;width:170rem;height:40rem;padding:0;border:1rem solid #507c9b;border-radius:4rem;background:#102536;color:#edf7ff;font:bold 18rem Arial,sans-serif;cursor:pointer;pointer-events:auto}#l4mp-hits-launcher:hover{background:#254963}#l4mp-hits-launcher span{color:#8ddb45;margin-right:10rem}`;
    const button=document.createElement('button');button.id='l4mp-hits-launcher';button.type='button';
    button.innerHTML='<span>◢</span>L4mp Hits';
    function open(event){send({action:'open'});consume(event);}
    function down(event){event.stopPropagation();}
    button.addEventListener('click',open);button.addEventListener('mousedown',down);button.addEventListener('mouseup',down);
    document.head.appendChild(style);document.body.appendChild(button);
    return {dispose(){
        button.removeEventListener('click',open);button.removeEventListener('mousedown',down);button.removeEventListener('mouseup',down);
        button.remove();style.remove();
    }};
}});
