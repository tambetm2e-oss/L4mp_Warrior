engine.whenReady.then(()=>{
 let tries=0;
 function mount(){
 const root=document.querySelector('.App_base_cb80c'),box=root&&root.querySelector('.App_platoon_ee8e8');
 if(!box){if(++tries<40)setTimeout(mount,125);return;}
 if(document.getElementById('l4bar'))return;
 const bar=document.createElement('div');bar.id='l4bar';
 const title=document.createElement('span');bar.appendChild(title);
 const buttons={};let mode='';
 function show(next){
 mode=next; box.style.display=(mode==='l4chat'||mode==='l4fold')?'none':'';
 ['l4chat','l4tools','l4fold'].forEach(k=>{
 if(mode===k)root.classList.add(k);else root.classList.remove(k);
 buttons[k].style.color=mode===k?'#acdd96':'#ffbe69';
 });
 title.textContent=mode==='l4chat'?'CHAT':mode==='l4tools'?'OPTIONS':'PLATOON';
 buttons.l4fold.textContent=mode==='l4fold'?'+':'-';
 buttons.l4chat.textContent=mode==='l4chat'?'Back':'Chat';
 buttons.l4tools.textContent=mode==='l4tools'?'Back':'Options';
 }
 function add(k){
 const b=document.createElement('div');buttons[k]=b;
 b.addEventListener('mousedown',e=>e.stopPropagation());
 b.addEventListener('click',e=>{e.stopPropagation();show(mode===k?'':k)});
 bar.appendChild(b);
 }
 add('l4tools');add('l4chat');add('l4fold');
 root.insertBefore(bar,root.firstChild);root.classList.add('l4card');show('');
 }
 mount();
});
