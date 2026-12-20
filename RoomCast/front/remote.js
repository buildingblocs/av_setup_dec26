'use strict';
const $ = id => document.getElementById(id);
const icons = [
  '<rect x="9" y="2" width="6" height="13" rx="3"/><path d="M5.5 11a6.5 6.5 0 0 0 13 0M12 18v4m-4 0h8"/>',
  '<path d="M4 4v7m5-9v12m6-12v12m5-10v7m-13 5 5 5 5-5"/>',
  '<path d="M4 13v7m5-10v12m6-12v12m5-9v7M7 8l5-5 5 5"/>',
  '<rect x="4" y="7" width="16" height="13" rx="4"/><path d="M12 3v4m-2-4h4M8.5 12v2m7-2v2m-6 3h5M1.5 12v3m21-3v3"/>',
  '<path d="M3 10a9 8 0 0 1 18 0q0 6-9 12Q3 16 3 10ZM7 11l3 3m7-3-3 3"/>',
  '<rect x="5" y="7" width="14" height="15" rx="2"/><path d="M8 2v5m7-2h2M9 11h6m-6 4h6m-6 3h3"/>',
  '<path d="M2 12v2m4-7v10m4-14v18m4-16v14m4-9v4m4-5v6"/>',
  '<path d="M2 9v6m4-10v14m4-11v8m4-6v4m4-8v12m4-8v4"/>',
  '<path d="M2 10v4m4-7v10m4-8v6m4-11v16m4-17v18m4-12v6"/>',
  '<path d="M2 12q4-11 8 0t8 0l4-7M2 17q4-11 8 0t8 0l4-7"/>',
  '<path d="M12 2l9 4v6q-1 6-9 10-8-4-9-10V6zM7 8v4m3-4v8m4-8v8m3-8v4"/>',
  '<path d="M3 9h5l11-5v16L8 15H3zm2 6 2 6h4l-2-6M22 10v4"/>',
  '<path d="M20 3C18 7 5 3 5 14q0 5 5 5C21 19 22 9 20 3zM2 22l13-11"/>'
];
const setup = {
  launch:['Launch OBS and go live', 'Start the projector, room audio and LAN video on the Dell.'],
  start:['Start server', 'Start the video relay in standby.'],
  stop:['Stop server', 'Disconnect the receivers and stop the relay.'],
  soundcheck:['Start SonoBus', 'Start a silent connection check with video on standby.']
};
let state, busy=false, received=0, editing=null, warningUntil=0, version=0, lastRooms='', lastSetup='';
$('address').textContent=location.host;
$('copyLink').setAttribute('aria-label','Copy receiver link');
function warn(message) {
  $('warning').textContent=message;
  $('warning').hidden=false;
  warningUntil=Date.now()+5000;
}
function text(parent,tag,label,cls=''){
  const node=document.createElement(tag);
  node.textContent=label;node.className=cls;parent.appendChild(node);
  return node;
}
function drawRooms(s){
  const id=JSON.stringify([s.rooms,s.known]);
  if(id===lastRooms)return;
  lastRooms=id;
  const rooms=$('rooms');
  rooms.replaceChildren();
  if(!s.rooms.length)text(rooms,'span',s.known?'Waiting for receivers':'Receiver status unavailable');
  for(const room of s.rooms){
    const row=text(rooms,'div','','room');
    text(row,'b',room.name);
    text(row,'small',room.ip);
    for(const key of ['video','audio']){
      const label=key==='video'?'Video':'SonoBus', ok=room[key];
      text(row,'span',label+(ok?'':ok===null?' ?':' off'),
        'signal '+(ok?'good':ok===null?'unknown':''));
    }
  }
}
function show(s){
  state=s;
  const stale=Date.now()-received>4800;
  const locked=stale||busy;
  $('status').textContent=stale?'Reconnecting':s.state;
  $('status').className=!stale&&s.state==='Live'?'ok':'';
  $('rec').hidden=stale||!s.recording;
  if(Date.now()>warningUntil)$('warning').hidden=true;
  $('pictureState').textContent=!s.obs?'OBS closed':!s.titles?'Waiting for overlay':
    (s.showing?(s.slide==='half'?'Halfslide':'Full slide'):'HDMI input');
  for(const b of $('slides').children){
    b.disabled=locked||!s.obs||!s.online||(!s.titles&&['on','half'].includes(b.dataset.mode));
    b.setAttribute('aria-pressed',s.slide===b.dataset.mode);
  }
  const v=s.voice;
  $('micState').textContent=!v?'Mic filter offline':!v.receiving?'No mic input':v.pending?'Switching…':'USB mic · All rooms';
  if(!$('voices').children.length){
    s.names.forEach((name,i)=>{
      const b=document.createElement('button');
      b.innerHTML='<svg viewBox="0 0 24 24" aria-hidden="true">'+icons[i]+'</svg>';
      text(b,'span',name);
      b.onclick=()=>{if(state.voice&&i!==state.voice.mode)send('voice',[i,state.voice.strength],pair());};
      $('voices').appendChild(b);
    });
  }
  Array.from($('voices').children).forEach((b,i)=>{
    b.hidden=!!v&&i>=v.effect_count;
    b.disabled=locked||!v||i>=v.effect_count||(!v.receiving&&i!==0);
    b.setAttribute('aria-pressed',v?.mode===i);
  });
  const slider=$('amount');
  slider.disabled=locked||!v?.receiving;
  if(slider.disabled)editing=null;
  if(!editing){
    slider.value=v?.strength??65;
    $('percent').textContent=slider.value+'%';
  }
  $('audio').textContent='SonoBus · '+(s.linked?(s.receiving?'Receive only':'Linked'):'Idle');
  drawRooms(s);
  if($('receiver').value!==s.receiver)$('receiver').value=s.receiver;
  $('copyLink').disabled=!s.receiver;
  $('setup').hidden=!s.setup.length;
  const actions=s.setup.join(',');
  if(lastSetup!==actions){
    lastSetup=actions;
    $('actions').replaceChildren();
    for(const action of s.setup){
      const btn=text($('actions'),'button',setup[action][0]);
      btn.onclick=()=>ask(action);
    }
  }
  for(const b of $('actions').children)b.disabled=locked;
}
function pair(){return state?.voice?[state.voice.mode,state.voice.strength]:null}
function ask(action){
  const before=state.state;
  const dialog=$('confirm');
  [$('question').textContent,$('explain').textContent]=setup[action];
  dialog.returnValue='cancel';
  dialog.onclose=()=>{if(dialog.returnValue==='yes')send('setup',action,before);};
  dialog.showModal();
}
async function send(action,value,before){
  if(busy||!state||Date.now()-received>4800)return;
  version++;
  busy=true;show(state);
  try{
    const res=await fetch('/command',{method:'POST',headers:{'Content-Type':'application/json','X-RoomCast':'1'},
      body:JSON.stringify({action,value,before}),signal:AbortSignal.timeout(22000)});
    const reply=await res.json();
    if(!res.ok){warn(reply.error||'Control unavailable');return;}
    state=reply;received=Date.now();
  }catch{warn('Command status unknown. Check the current setting before trying again.');received=0}
  finally{busy=false;show(state);poll();}
}
let timer;
async function poll(){
  clearTimeout(timer);
  if(busy)return;
  const id=++version;
  try{
    const res=await fetch('/state',{cache:'no-store',signal:AbortSignal.timeout(2700)});
    if(!res.ok)throw Error();
    const value=await res.json();
    if(id!==version)return;
    received=Date.now();show(value);
  }catch{
    if(id!==version)return;
    if(state)show(state);else $('status').textContent='Reconnecting';
  }finally{
    if(id===version)timer=setTimeout(poll,document.hidden?5000:1200);
  }
}
for(const b of $('slides').children)b.onclick=()=>{
  if(b.dataset.mode!==state.slide)send('slide',b.dataset.mode,state.slide);
};
$('amount').oninput=e=>{editing??=pair();$('percent').textContent=e.target.value+'%'};
$('amount').onchange=e=>{
  const before=editing||pair();
  editing=null;
  if(before&&+e.target.value!==before[1])send('voice',[before[0],+e.target.value],before);
  else if(state)show(state);
};
$('amount').onpointercancel=()=>{editing=null;if(state)show(state)};
$('copyLink').onclick=async()=>{
  const input=$('receiver');
  let copied=false;
  try{await navigator.clipboard.writeText(input.value);copied=true;}
  catch{input.focus();input.select();try{copied=document.execCommand('copy')}catch{}}
  if(!copied)warn('Select and copy the receiver link.');
  else{
    const label=$('copyLink').querySelector('span');
    label.textContent='Copied';setTimeout(()=>label.textContent='Copy',1700);
  }
};
document.addEventListener('visibilitychange',()=>{if(!document.hidden){if(state)show(state);poll();}});
window.addEventListener('pageshow',()=>{if(state)show(state);poll();});
poll();
