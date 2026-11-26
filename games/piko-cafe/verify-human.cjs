const fs=require('node:fs');const assert=require('node:assert/strict');
const {JSDOM,VirtualConsole}=require('jsdom');
const html=fs.readFileSync(__dirname+'/../../static/games/piko-cafe/index.html','utf8');
const wait=ms=>new Promise(r=>setTimeout(r,ms));
function session(seed,blocked=false){
 const errors=[],vc=new VirtualConsole();vc.on('jsdomError',e=>errors.push(e.message));
 const dom=new JSDOM(html,{url:'https://example.test/',runScripts:'dangerously',pretendToBeVisual:true,virtualConsole:vc,beforeParse(w){
  w.__PIKO_TEST__=true;w.matchMedia=()=>({matches:true});w.scrollTo=()=>{};w.Element.prototype.scrollIntoView=()=>{};
  w.addEventListener('error',e=>errors.push(e.message));w.addEventListener('unhandledrejection',e=>errors.push(String(e.reason)));
  if(seed!==undefined)w.localStorage.setItem('piko-cafe-progress-v3',typeof seed==='string'?seed:JSON.stringify(seed));
  if(blocked)Object.defineProperty(w,'localStorage',{get(){throw Error('Storage blocked')}});
 }});
 const w=dom.window,d=w.document;
 const $=s=>{const e=d.querySelector(s);assert(e,'Missing '+s);return e;};
 const click=s=>{const e=$(s);if(typeof e.click==='function')e.click();else e.dispatchEvent(new w.MouseEvent('click',{bubbles:true}));};
 return{dom,w,d,$,click,errors,api:w.__PIKO_TEST_API__,human:w.__PIKO_HUMAN__,extra:w.__PIKO_EXTRA__};
}
function enterCafe(t){t.w.__PIKO_DETECTIVE__.showEntrance();t.click('#go');}
async function main(){
 let t=session();
 try{
  assert(t.human);assert(!t.d.querySelector('#resume'));enterCafe(t);assert(t.$('#continue-main'));
  t.click('[data-lens-choice=sound]');assert.equal(t.$('.cafe-scene').dataset.lens,'sound');assert.equal(t.d.querySelectorAll('.diagram-station').length,3);
  assert(!t.d.querySelector('.quest-board'));assert(!t.d.querySelector('.journey-steps'));assert(!t.d.querySelector('.next-recommendation'));
  const count=t.api.state.found.size;
  for(const lens of ['sound','reflection','resource']){
   t.click('[data-lens-choice='+lens+']');
   for(let c=0;c<2;c++){
    t.$('#case-context').value=String(c);t.$('#case-context').dispatchEvent(new t.w.Event('change'));assert.equal(t.human.journey.protected,false);
    assert.equal(t.d.querySelectorAll('.diagram-station').length,3);assert.equal(t.d.querySelectorAll('.flow-pin').length,0);
    t.$('#journey-protect').focus();t.click('#journey-protect');assert.equal(t.d.activeElement.id,'journey-protect');assert.equal(t.human.journey.protected,true);assert(t.$('.route-protected'));assert(t.$('.focus-diagram.is-protected'));assert(t.$('.focus-explanation').textContent.includes(t.human.JOURNEYS[lens].cases[c].after));
    t.click('#journey-protect');assert.equal(t.human.journey.protected,false);assert(!t.d.querySelector('.route-protected'));
   }
  }
  assert.equal(t.api.state.found.size,count,'Viewing routes must not award clue discoveries');
  assert(t.$('.conditions').textContent.includes('需要取得可用測量'));
  t.click('#how-to-play');assert.equal(t.d.querySelectorAll('.help-steps li').length,3);t.click('.dialog-close.btn');
  t.click('.hs[data-s=keyboard]');assert(t.$('.evidence-flow').textContent.includes('可能洩漏的是'));assert(t.$('.practical-action'));
  const route=[...t.d.querySelectorAll('.evidence-sheet button')].find(b=>b.textContent==='追蹤完整的洩漏路徑');assert(route);route.click();assert.equal(t.$('.cafe-scene').dataset.lens,'sound');assert.equal(t.d.activeElement.id,'journey-protect');
  assert.equal(t.api.state.found.size,1);assert.equal(t.human.readProgress().found[0],'keyboard');
  t.click('#continue-main');assert.equal(t.$('#g-root').dataset.screen,'l1');
  t.click('#visual-sound');t.click('#learn [data-k=space]');assert(t.$('#sound-caption').textContent.includes('低沉'));
  t.click('#sound-toggle');assert(t.$('#sound-caption').textContent.includes('關閉'));
  t.click('#return-cafe');assert.equal(t.$('#g-root').dataset.screen,'office');assert.equal(t.api.state.found.size,1);
  assert.deepEqual(t.errors,[]);
 }finally{t.dom.window.close();}
 const saved={v:3,done:{l1:true,l2:false,l3:false,w1:false},found:['keyboard','phone'],beforeHits:null,gear:null,bonus:['glass']};
 t=session(saved);
 try{
  assert(t.$('#resume'));assert.equal(t.human.readProgress().done.l1,true,'Initial key render must not overwrite saved progress');
  t.click('#resume');assert(t.api.state.done.l1);assert.equal(t.api.state.found.size,2);assert.equal(t.extra.extra.bonus.size,1);assert.equal(t.$('#continue-main').textContent,'看看聲音怎麼還原文字');assert(!t.d.querySelector('.collect-toast'));
  assert.equal(t.$('#g-root').dataset.screen,'office');assert.deepEqual(t.errors,[]);
 }finally{t.dom.window.close();}
 t=session(saved);try{enterCafe(t);assert.equal(t.api.state.found.size,0);assert(!t.api.state.done.l1);assert.equal(t.extra.extra.bonus.size,0);assert.equal(t.human.readProgress(),null);assert.deepEqual(t.errors,[]);}finally{t.dom.window.close();}
 for(const [seed,blocked]of [['not-json',false],[undefined,true],[{v:3,done:{l1:true,l2:true,l3:true,w1:true},found:['<bad>'],bonus:[]},false]]){
  t=session(seed,blocked);try{assert(!t.d.querySelector('#resume'));enterCafe(t);assert.equal(t.$('#g-root').dataset.screen,'office');assert.deepEqual(t.errors,[]);}finally{t.dom.window.close();}
 }
 t=session();
 try{
  enterCafe(t);t.api.state.found.add('keyboard');t.api.go(t.api.l1);
  for(const b of [...t.d.querySelectorAll('#answers .cap')])b.click();t.click('#return-cafe');await wait(850);assert(!t.api.state.done.l1);assert.equal(t.$('#g-root').dataset.screen,'office');
  t.api.state.done.l1=true;t.api.go(t.api.l2);t.click('#auto');t.click('#return-cafe');await wait(350);assert(!t.api.state.done.l2);
  t.api.go(t.api.l2);t.$('#tb').value='hello pico';t.$('#tb').dispatchEvent(new t.w.Event('input'));t.click('#dec');await wait(90);t.click('#return-cafe');await wait(750);assert(!t.api.state.done.l2);assert.equal(t.api.state.beforeHits,null);
  t.api.state.done.l2=true;t.api.state.beforeHits=8;t.api.go(t.api.l3);t.click('[data-g=B]');await wait(90);t.click('#return-cafe');await wait(750);assert(!t.api.state.done.l3);assert.equal(t.$('#g-root').dataset.screen,'office');assert.deepEqual(t.errors,[]);
 }finally{t.dom.window.close();}
 console.log('PASS: six context journeys, minimal three-part diagrams, no large quest board or step cards, keyboard focus, protection comparisons, no free clue rewards, contextual evidence and help.');
 console.log('PASS: visual sound descriptions, consistent return navigation, persisted progress, resume, explicit restart, corrupt/blocked storage, and cancellation while listening/typing/decoding/defending.');
}
main().catch(e=>{console.error(e);process.exitCode=1});
