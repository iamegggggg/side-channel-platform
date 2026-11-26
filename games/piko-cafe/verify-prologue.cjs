const fs=require('node:fs'),assert=require('node:assert/strict');
const {JSDOM,VirtualConsole}=require('jsdom');
const html=fs.readFileSync(__dirname+'/../../static/games/piko-cafe/index.html','utf8');
const delay=ms=>new Promise(r=>setTimeout(r,ms));
async function until(fn){const end=Date.now()+3000;while(!fn()){if(Date.now()>end)throw Error('Prologue state timeout');await delay(20)}}
function setup(seed){
 const errors=[],writes=[],network=[];const vc=new VirtualConsole();vc.on('jsdomError',e=>errors.push(e.message));
 const dom=new JSDOM(html,{url:'https://example.test/',runScripts:'dangerously',pretendToBeVisual:true,virtualConsole:vc,beforeParse(w){
  w.__PIKO_TEST__=true;w.matchMedia=()=>({matches:true});w.scrollTo=()=>{};w.Element.prototype.scrollIntoView=()=>{};
  w.addEventListener('error',e=>errors.push(e.message));
  if(seed)w.localStorage.setItem('piko-cafe-progress-v3',JSON.stringify(seed));
  const setItem=w.Storage.prototype.setItem;w.Storage.prototype.setItem=function(k,v){writes.push([k,v]);return setItem.call(this,k,v)};
  w.fetch=(...a)=>{network.push(['fetch',...a]);throw Error('Unexpected network request')};
  w.XMLHttpRequest=class{constructor(){network.push(['xhr']);throw Error('Unexpected XMLHttpRequest')}};
  w.WebSocket=class{constructor(){network.push(['socket']);throw Error('Unexpected WebSocket')}};
  w.navigator.sendBeacon=()=>{network.push(['beacon']);return false};
 }});
 const w=dom.window,d=w.document,$=s=>{const e=d.querySelector(s);assert(e,'Missing '+s);return e};
 const click=s=>$(s).click();
 return{dom,w,d,$,click,errors,writes,network,opening:w.__PIKO_DETECTIVE__,api:w.__PIKO_TEST_API__};
}
async function main(){
 for(const mode of ['message','video','web']){
  const t=setup();try{
   assert.equal(t.$('#g-root').dataset.screen,'prologue');assert(!t.d.querySelector('.title-world'));
   t.click('[data-desktop-app='+mode+']');assert.equal(t.$('#desktop-input').maxLength,120);
   t.$('#desktop-input').value='   ';t.click('#desktop-submit');assert(t.$('#desktop-error').textContent);assert(!t.opening.incident.pending);
   const payload='  '+mode+' <img src=x onerror="window.hacked=1"> 咖啡🎵 & tea  ';
   t.$('#desktop-input').value=payload;t.$('#desktop-input').dispatchEvent(new t.w.Event('input'));
   t.click('#desktop-submit');assert(t.opening.incident.pending);assert(t.$('#desktop-input').disabled);assert(t.$('#desktop-submit').disabled);
   if(mode==='message')assert.equal(t.$('.my-message').textContent,payload);
   if(mode==='video'){assert(t.$('.pixel-player'));assert.equal(t.$('.video-playing h3').textContent,payload)}
   if(mode==='web')assert(t.$('.web-result h3').textContent.includes(payload));
   t.click('[data-taskbar-app='+(mode==='message'?'web':'message')+']');assert.equal(t.opening.incident.app,mode);
   await until(()=>!!t.d.querySelector('#investigate-incident'));
   assert.equal(t.$('#recovered-input').textContent,payload);assert.equal(t.$('#recovered-action').textContent,t.opening.incident.record.activity);
   assert(t.$('[role=alertdialog]').textContent.includes('非真實入侵'));assert(t.$('#incident-explainer').textContent.includes('沒有傳送到伺服器'));
   assert.equal(t.w.hacked,undefined);assert(!t.d.querySelector('img'));assert.equal(t.d.activeElement.id,'investigate-incident');
   t.$('#investigate-incident').dispatchEvent(new t.w.KeyboardEvent('keydown',{key:'Tab',bubbles:true,cancelable:true}));assert.equal(t.d.activeElement.id,'investigate-incident');
   t.$('#investigate-incident').dispatchEvent(new t.w.KeyboardEvent('keydown',{key:'Escape',bubbles:true,cancelable:true}));assert(!t.$('.desktop-overlay').hidden);
   t.click('#investigate-incident');assert.equal(t.$('#g-root').dataset.screen,'start');assert(t.$('.entrance-case').textContent.includes(payload));
   t.click('#go');assert.equal(t.$('#g-root').dataset.screen,'office');assert(!t.d.querySelector('.quest-board'));assert(!t.d.querySelector('.next-recommendation'));assert(!t.d.querySelector('.journey-steps'));
   for(const lens of ['sound','reflection','resource']){t.click('[data-lens-choice='+lens+']');assert.equal(t.d.querySelectorAll('.diagram-station').length,3);assert(t.$('.case-diagram'));assert(!t.d.querySelector('.flow-pins'));assert(!t.d.querySelector('.journey-steps'));t.click('#journey-protect');assert(t.$('.focus-diagram.is-protected'));t.click('#diagram-home');assert.equal(t.$('.cafe-scene').dataset.lens,'normal');assert.equal(t.d.activeElement.dataset.lensChoice,'normal')}
   assert.equal(t.api.state.found.size,0);assert.deepEqual(t.network,[]);assert(!JSON.stringify(t.writes).includes('onerror'));assert(!t.w.localStorage.getItem('piko-cafe-progress-v3').includes('onerror'));
   assert.deepEqual(t.errors,[]);
  }finally{t.dom.window.close()}
 }
 let t=setup();try{
  t.$('#desktop-input').value='尚未送出的訊息';t.click('[data-desktop-app=web]');t.$('#desktop-input').value='尚未搜尋的資料';t.click('[data-desktop-app=message]');assert.equal(t.$('#desktop-input').value,'尚未送出的訊息');assert(!t.opening.incident.record);assert(!t.opening.incident.pending);
  t.$('#desktop-input').dispatchEvent(new t.w.KeyboardEvent('keydown',{key:'Enter',isComposing:true,bubbles:true,cancelable:true}));assert(!t.opening.incident.pending);
  t.$('#desktop-input').dispatchEvent(new t.w.KeyboardEvent('keydown',{key:'Enter',shiftKey:true,bubbles:true,cancelable:true}));assert(!t.opening.incident.pending);
  t.$('#desktop-input').dispatchEvent(new t.w.KeyboardEvent('keydown',{key:'Enter',bubbles:true,cancelable:true}));assert(t.opening.incident.pending);await until(()=>!!t.d.querySelector('#investigate-incident'));assert.equal(t.$('#recovered-input').textContent,'尚未送出的訊息');assert.deepEqual(t.errors,[]);
 }finally{t.dom.window.close()}
 const seed={v:3,done:{l1:true,l2:false,l3:false,w1:false},found:['keyboard'],beforeHits:null,gear:null,bonus:[]};
 t=setup(seed);try{assert(t.$('#resume'));t.click('#resume');assert.equal(t.$('#g-root').dataset.screen,'office');assert(t.api.state.done.l1);assert(!t.opening.incident.record);assert.deepEqual(t.errors,[]);}finally{t.dom.window.close()}
 t=setup(seed);try{t.$('#desktop-input').value='新的案件';t.click('#desktop-submit');assert(t.$('#resume').disabled);await until(()=>!!t.d.querySelector('#investigate-incident'));assert.equal(t.api.state.found.size,0);assert(!t.api.state.done.l1);assert.deepEqual(t.errors,[]);}finally{t.dom.window.close()}
 console.log('PASS: all three desktop actions force a fictional warning, exact Unicode/whitespace input recovery, action recovery, incident-to-cafe transition, empty input validation, IME/Enter, app drafts, resume and new case.');
 console.log('PASS: typed text stays in memory, no fetch/XHR/socket/beacon calls, no text in progress storage, HTML injection rendered as text, simplified diagrams and removal of the large quest/step panels.');
}
main().catch(e=>{console.error(e);process.exitCode=1});
