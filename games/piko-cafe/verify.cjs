const fs=require('node:fs');
const assert=require('node:assert/strict');
const {JSDOM,VirtualConsole}=require('jsdom');
const errors=[];
const vc=new VirtualConsole();vc.on('jsdomError',e=>errors.push(e.message));
const html=fs.readFileSync(__dirname+'/../../static/games/piko-cafe/index.html','utf8');
const dom=new JSDOM(html,{url:'https://example.test/',runScripts:'dangerously',pretendToBeVisual:true,virtualConsole:vc,beforeParse(w){
 w.__PIKO_TEST__=true;w.scrollTo=()=>{};w.matchMedia=()=>({matches:true});
 w.Element.prototype.scrollIntoView=()=>{};
 w.addEventListener('error',e=>errors.push(e.message));
 const parameter=(capture=false)=>{let v=0;return {get value(){return v},set value(x){v=x;if(capture)w.__frequency=x},setValueAtTime(){},exponentialRampToValueAtTime(){}}};
 w.AudioContext=class{constructor(){this.sampleRate=8000;this.state='running';this.currentTime=0;this.destination={}}createBuffer(c,n){return{getChannelData:()=>new Float32Array(n)}}createBufferSource(){return{connect(){},start(){}}}createBiquadFilter(){return{frequency:parameter(true),Q:parameter(),connect(){}}}createGain(){return{gain:parameter(),connect(){}}}createOscillator(){return{frequency:parameter(),connect(){},start(){},stop(){}}}};
}});
const w=dom.window,d=w.document,wait=ms=>new Promise(r=>setTimeout(r,ms));
const until=async fn=>{const end=Date.now()+6000;while(!fn()){if(Date.now()>end)throw Error('Timed out waiting for game state');await wait(30)}};
const $=s=>{const e=d.querySelector(s);assert(e,'Missing '+s);return e};
const click=s=>{const e=$(s);if(typeof e.click==='function')e.click();else e.dispatchEvent(new w.MouseEvent('click',{bubbles:true}));};
const api=w.__PIKO_TEST_API__;
async function main(){
 assert(api);assert.equal(api.SPOTS.length,7);assert.equal(api.PHRASE,'hello pico');
 const extraApi=w.__PIKO_EXTRA__;assert(extraApi);
 assert.equal($('#g-root').dataset.screen,'prologue');
 $('#desktop-input').value='測試訊息 hello pico';click('#desktop-submit');
 await until(()=>!!d.querySelector('#investigate-incident'));
 assert.equal($('#recovered-input').textContent,'測試訊息 hello pico');click('#investigate-incident');
 assert.equal($('canvas[data-art]').width,256);assert.equal($('canvas[data-art]').height,144);
 const context={imageSmoothingEnabled:true,clearRect(){},drawImage(...args){this.draw=args},fillRect(){}};
 w.HTMLCanvasElement.prototype.getContext=()=>context;
 w.Image=class{set src(v){this.source=v;this.onload()}};
 w.__PIKO_TEST__=false;extraApi.mountCanvases();w.__PIKO_TEST__=true;
 assert.equal(context.imageSmoothingEnabled,false);assert.equal(context.draw[3],256);assert.equal(context.draw[4],144);
 assert(!html.includes('圖書館'));assert(!html.includes('辦公室'));
 assert.equal($('#g-root').dataset.screen,'start');
 click('#sound-toggle');assert.equal($('#sound-toggle').getAttribute('aria-pressed'),'true');click('#sound-toggle');
 click('#go');assert.equal($('#g-root').dataset.screen,'office');
 assert.equal(d.querySelectorAll('.npc-hotspot,.piko-hotspot').length,2);
 assert.equal(d.querySelectorAll('.scene image').length,0);
 for(const lens of ['sound','reflection','resource','normal']){click('[data-lens-choice='+lens+']');assert.equal($('.cafe-scene').dataset.lens,lens);assert.equal($('[data-lens-choice='+lens+']').getAttribute('aria-pressed'),'true')}
 assert($('#ch1').disabled&&$('#ch2').disabled&&$('#vault').disabled);
 click('.hs[data-s=keyboard]');assert.equal($('.sheet h3').textContent,'你在打字，聲音會去哪裡？');assert($('.evidence-flow').textContent.includes('可能洩漏的是'));
 d.dispatchEvent(new w.KeyboardEvent('keydown',{key:'Escape',bubbles:true}));
 assert.equal(api.state.found.size,1);assert.equal($('#ch1').disabled,false);assert($('.counter b').textContent.includes('1/7'));
 for(const id of ['laptop','phone','monitor','window','keypad','charger']){click('.hs[data-s='+id+']');click('#close')}
 assert.equal(api.state.found.size,7);assert($('.counter b').textContent.includes('7/7'));
 assert.equal(d.querySelectorAll('.hs.found').length,7);assert(!$('#ch2').disabled);assert($('#vault').disabled);
 click('#journal');assert.equal(d.querySelectorAll('.journal-list article').length,7);click('.dialog-close.btn');
 click('#commission');
 for(let i=0;i<3;i++){
  const wrong=(extraApi.sideCases[i].answer+1)%3;click('[data-answer="'+wrong+'"]');assert($('[data-answer="'+wrong+'"]').classList.contains('wrong'));
  click('[data-answer="'+extraApi.sideCases[i].answer+'"]');assert.equal(extraApi.extra.bonus.size,i+1);click('#next-case');
 }
 assert($('.coffee-reward'));click('.dialog-close.btn');assert($('#commission').textContent.includes('3/3'));
 assert.equal(Object.values(api.state.done).filter(Boolean).length,0);
 click('#ch1');assert(!$('.node[data-i="0"]').disabled);assert($('.node[data-i="1"]').disabled);assert($('.node[data-i="2"]').disabled);
 click('.node[data-i="0"]');
 const frequency={420:'space',950:'enter',2100:'a',3400:'p'};
 for(let i=0;i<3;i++){
  click('#play');const correct=frequency[w.__frequency];assert(correct);
  const wrong=[...d.querySelectorAll('#answers .cap')].find(b=>b.dataset.k!==correct);wrong.click();assert(wrong.classList.contains('wrong'));
  click('#answers .cap[data-k='+correct+']');
  if(i<2){wrong.click();await until(()=>$('#rnd').textContent===`神秘按鍵 ${i+2}/3`)}
 }
 assert(api.state.done.l1);assert.equal(Object.values(api.state.done).filter(Boolean).length,1);
 click('#back');assert(!$('.node[data-i="1"]').disabled);assert($('.node[data-i="2"]').disabled);
 click('.node[data-i="1"]');
 $('#tb').value='wrong text';$('#tb').dispatchEvent(new w.Event('input'));assert($('#dec').disabled);
 click('#auto');await until(()=>$('#tb').value==='hello pico');assert(!$('#dec').disabled);
 click('#dec');await until(()=>api.state.done.l2);assert.equal(api.state.beforeHits,8);assert($('#score').textContent.includes('8/10'));
 click('#back');assert(!$('.node[data-i="2"]').disabled);click('.node[data-i="2"]');
 assert($('.scenario').textContent.includes('咖啡廳'));assert($('.scenario').textContent.includes('2 格'));
 click('[data-g=A]');assert($('[data-g=A]').classList.contains('bad'));assert(!api.state.done.l3);assert($('#out').hidden);
 click('[data-g=B]');await until(()=>api.state.done.l3);assert($('#bv').textContent.includes('8/10'));assert($('#av').textContent.includes('4/10'));
 click('#again');click('[data-g=C]');await until(()=>!!d.querySelector('#again'));assert($('#av').textContent.includes('2/10'));assert.equal(Object.values(api.state.done).filter(Boolean).length,3);
 click('#back');assert($('#vault').disabled);click('#ch2');
 const signals=['google','netflix','teams'];
 for(let i=0;i<3;i++){
  click('#answers .cap[data-s='+signals[i]+']');assert([...d.querySelectorAll('#answers .cap')].every(b=>b.disabled));assert(!$('#ai').hidden);
  const probs=[...d.querySelectorAll('#aibars .lbl span:last-child')].map(e=>Number(e.textContent.replace('%','')));
  assert(Math.abs(probs.reduce((a,b)=>a+b,0)-100)<=1);click('#next');
 }
 assert(api.state.done.w1);assert.equal(Object.values(api.state.done).filter(Boolean).length,4);
 click('#back');assert(!$('#vault').disabled);click('#vault');assert($('h1').textContent.includes('守護者徽章'));
 assert($('.vault-art canvas[data-art=lab]'));assert.equal(d.querySelectorAll('.vault-keys i').length,4);
 click('#wander');assert.equal($('#g-root').dataset.screen,'office');assert.equal(Object.values(api.state.done).filter(Boolean).length,4);click('#vault');
 click('#re');assert.equal($('#g-root').dataset.screen,'prologue');assert.equal(api.state.found.size,0);assert.equal(Object.values(api.state.done).filter(Boolean).length,0);assert.equal(api.state.beforeHits,null);
 assert.equal(extraApi.extra.bonus.size,0);assert.equal(extraApi.extra.lens,'normal');
 assert.equal(errors.length,0,errors.join('\n'));
 const standalone=fs.readFileSync(__dirname+'/piko-cafe-demo.html','utf8');
 assert(standalone.includes('data:image/png;base64,'));assert(!/<script[^>]+src=/.test(standalone));assert(!/<link[^>]+href=/.test(standalone));
 console.log('PASS: complete playthrough, seven hotspots, modal Escape, chapter locks, wrong-answer retry, anti-double-click, auto typing, 8/10 baseline, A noise rejection, B=4/10, C=2/10, three signal rounds, four keys, ending and reset.');
 console.log('PASS: standalone HTML embeds its artwork and has no external scripts, styles or fonts.');
 console.log('PASS: 256x144 pixel renderer, observation lenses, evidence journal, three optional commissions without extra keys, attic ending, post-ending exploration and expanded reset.');
 dom.window.close();
}
main().catch(e=>{console.error(e);dom.window.close();process.exitCode=1});
