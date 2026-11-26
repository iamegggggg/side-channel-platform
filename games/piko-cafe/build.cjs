const fs=require('node:fs');
const path=require('node:path');
const base=__dirname;
// 讀來源檔一律先把 CRLF 轉成 LF（Windows 工作區是 CRLF；下面用含 \n 的字串定位，不轉會全部對不上）
const text=name=>fs.readFileSync(path.join(base,name),'utf8').replace(/\r\n/g,'\n');
// 取代時找不到定位點就直接丟錯誤，讓 build 失敗，不要靜靜產出少了功能的壞檔
function rep(src,find,to){
 const ok=typeof find==='string'?src.includes(find):new RegExp(find.source,find.flags.replace('g','')).test(src);
 if(!ok) throw Error('build.cjs 找不到要取代的定位點：'+String(find).slice(0,80));
 return src.replace(find,to);
}
function repAll(src,find,to){
 if(!src.includes(find)) throw Error('build.cjs 找不到要取代的文字：'+find);
 return src.replaceAll(find,to);
}
let game=text('original-game.js');
game=repAll(game,'辦公室','咖啡廳');
game=repAll(game,'圖書館','咖啡廳');
const pixelPiko=`<svg viewBox="0 0 64 72" aria-hidden="true" shape-rendering="crispEdges"><path fill="#193738" d="M28 0h8v8h-8zM30 8h4v6h-4zM12 14h40v4h6v8h4v18h-4v8H6v-8H2V26h4v-8h6zM16 52h32v4h6v12h-6v4H16v-4h-6V56h6z"/><path fill="#65cdb8" d="M30 2h4v4h-4zM12 18h40v4h6v22h-6v4H12v-4H6V26h6zM18 52h28v4h6v8h-6v6H18v-6h-6v-8h6z"/><path fill="#f2f1dd" d="M14 18h36v4h4v22h-4v4H14v-4h-4V26h4z"/><path fill="#162b30" d="M18 24h28v4h4v12h-4v4H18v-4h-4V28h4z"/><path fill="#d9b35b" d="M2 30h6v10H2zM56 30h6v10h-6z"/><path fill="#8be2cc" d="M21 30h6v3h3v3h-3v-3h-6v3h-3v-3h3zM37 30h6v3h3v3h-3v-3h-6v3h-3v-3h3z"/><path fill="#ef8f9e" d="M17 38h6v4h-6zM41 38h6v4h-6z"/><path fill="#f1f1dc" d="M25 55h14v8h-3v4h-8v-4h-3z"/></svg>`;
game=rep(game,/const PICO = `[\s\S]*?`;/,'const PICO = `'+pixelPiko+'`;');
game=rep(game,'let ctx = null;',`let ctx = null; let muted=false;
document.getElementById('sound-toggle').onclick=function(){muted=!muted;this.setAttribute('aria-pressed',String(muted));this.textContent=muted?'音效：關':'音效：開';};`);
game=rep(game,'function ac(){','function ac(){\n  if(muted) return null;');
game=rep(game,"sheetWrap.hidden = true; sheetWrap.innerHTML='';", "sheetWrap.hidden = true; sheetWrap.innerHTML='';\n  if(!silent){ if(hintTimer){clearInterval(hintTimer);hintTimer=null;} office();renderKeys(); }");
for(const screen of ['start','office','kbMap','l1','l2','l3','webRoom','ending']){
 game=rep(game,'function '+screen+'(){',`function ${screen}(){\n  app.dataset.screen='${screen}';`);
}
const boxes={keyboard:[565,535,235,115],laptop:[300,420,250,205],phone:[500,600,110,75],monitor:[870,277,275,270],window:[8,8,430,390],keypad:[1290,177,65,108],charger:[234,791,220,70]};
for(const [id,box] of Object.entries(boxes)){
 const re=new RegExp("(\\{id:'"+id+"'[\\s\\S]*?box:)\\[[^\\]]+\\]");
 if(!re.test(game)) throw Error('Missing spot '+id);
 game=rep(game,re,'$1'+JSON.stringify(box));
}
game=rep(game,"hint:'左邊那台正在上網的電腦'","hint:'桌上左邊那台正在上網的電腦'");
game=rep(game,"hint:'牆上有東西在反光'","hint:'左側整片玻璃，有東西正在反光'");
game=rep(game,"hint:'牆上右邊的小面板'","hint:'右側門邊的小面板'");
const a=game.indexOf('function sceneSVG(){'),b=game.indexOf('\nfunction office(){',a);
if(a<0||b<a) throw Error('Missing scene');
const scene=`function sceneSVG(){
 const spots=SPOTS.map(sp=>{
  const [x,y,w,h]=sp.box,f=state.found.has(sp.id);
  return \`<g class="hs \${f?'found':''}" data-s="\${sp.id}" tabindex="0" role="button" aria-label="可疑的地方：\${sp.name}\${f?'（已找到）':''}">
  <title>\${sp.name}\${f?'（已找到）':''}</title>
  <rect class="hit" x="\${x}" y="\${y}" width="\${w}" height="\${h}"/>
  <rect class="tap" x="\${x}" y="\${y}" width="\${w}" height="\${h}" fill="none" stroke="transparent" stroke-width="18" vector-effect="non-scaling-stroke" pointer-events="stroke"/>
  <rect class="ring" x="\${x-5}" y="\${y-5}" width="\${w+10}" height="\${h+10}"/>
  \${f?\`<g aria-hidden="true"><rect x="\${x+w-21}" y="\${y-12}" width="34" height="34" fill="#173c37" stroke="#8fe3bd" stroke-width="3"/><path d="M\${x+w-13} \${y+3}l7 7 12-14" fill="none" stroke="#d6ffd5" stroke-width="4"/></g>\`:''}</g>\`;
 }).join('');
 return \`<div class="cafe-scene"><svg class="scene" viewBox="0 0 1672 941" role="group" aria-label="咖啡廳場景，點選七個可能洩漏資訊的物件"><image href="\${window.CAFE_SCENE}" width="1672" height="941" preserveAspectRatio="none"/>\${spots}</svg><span class="scene-location">COFFEE / 15:00</span></div>\`;
}`;
game=game.slice(0,a)+scene+game.slice(b);
game=rep(game,'<div class="gs-hero">','<div class="gs-hero"><div class="start-art" role="img" aria-label="主角在咖啡廳打字，皮可在旁陪伴"><span class="art-label">一杯咖啡的時間，找出看不見的威脅。</span></div>');
game=rep(game,'<h1>鍵盤小偷大作戰</h1>','<p class="eyebrow">PIKO · COFFEE & SECRETS</p><h1>鍵盤小偷<br>大作戰</h1>');
game=rep(game,'先在咖啡廳裡找出洩漏點，再一一破解小偷的手法。','先在咖啡廳裡找出洩漏點，再一一破解小偷的手法。');
game=rep(game,"let round = 0, firstTry = 0, missed = false;","let round = 0, firstTry = 0, missed = false, answerBusy=false;");
game=rep(game,'if(round>=3) return;','if(round>=3 || answerBusy) return;');
game=rep(game,"if(b.dataset.k === order[round]){","if(b.dataset.k === order[round]){\n      answerBusy=true;");
game=rep(game,"await sleep(700);\n        app.querySelectorAll", "await sleep(700);\n        answerBusy=false;\n        app.querySelectorAll");
// Leaving a room cancels callbacks from that unfinished round.
game=rep(game,'let hintTimer = null;','let hintTimer = null; let navigationEpoch=0;');
game=rep(game,'function go(fn){','function go(fn){ navigationEpoch++;');
game=rep(game,"app.querySelectorAll('#answers .cap').forEach(b=> b.onclick = async ()=>{", "app.querySelectorAll('#answers .cap').forEach(b=> b.onclick = async ()=>{\n    const epoch=navigationEpoch;");
game=rep(game,'await sleep(700);','await sleep(700);\n        if(epoch!==navigationEpoch)return;');
game=rep(game,"app.querySelector('#auto').onclick = async ()=>{", "app.querySelector('#auto').onclick = async ()=>{\n    const epoch=navigationEpoch;");
game=rep(game,"for(const ch of PHRASE){ tb.value += ch;", "for(const ch of PHRASE){ if(epoch!==navigationEpoch)return; tb.value += ch;");
game=rep(game,'dec.onclick = async ()=>{','dec.onclick = async ()=>{\n    const epoch=navigationEpoch;');
game=rep(game,"const hits = await reveal(app.querySelector('#slots'), guessFor([3,8]));", "const hits = await reveal(app.querySelector('#slots'), guessFor([3,8]));\n    if(epoch!==navigationEpoch)return;");
game=rep(game,"app.querySelectorAll('.card').forEach(b=> b.onclick = async ()=>{", "app.querySelectorAll('.card').forEach(b=> b.onclick = async ()=>{\n    const epoch=navigationEpoch;");
game=rep(game,"const hits = await reveal(app.querySelector('#slots'), guessFor(g.wrong));", "const hits = await reveal(app.querySelector('#slots'), guessFor(g.wrong));\n    if(epoch!==navigationEpoch)return;");
game=rep(game,'const settle = ()=>{','const settle = ()=>{\n      if(!container.isConnected){res();return;}');
game=rep(game,'const ring = k => click(k.f, k.d);', `const ring = k => {click(k.f,k.d);if(window.__PIKO_VISUAL_AUDIO__){const descriptions={space:'低沉、延續比較長',enter:'中低音，延續時間適中',a:'偏高、短促的聲音',p:'更尖、更短促的聲音'};const caption=app.querySelector('#sound-caption');if(caption)caption.textContent='這次聽起來：'+descriptions[k.id];}};`);
game=rep(game,'不太對，再按一次播放鍵比較看看。','沒關係，不會扣鑰匙。先重播，再和上面的範例按鍵比一比；不方便聽聲音，也可以開啟聲音描述。');
game=rep(game,'防護很強，但整間咖啡廳都在瞪你了。干擾超過限制，換一個試試。','這個方法的干擾是三格，超過咖啡廳的兩格限制了。你的進度沒有損失，換一個比較安靜的方法試試。');
// Modal focus returns to the selected scene item; Tab stays within the open dialog.
game=rep(game,"const c = sheetWrap.querySelector('#close'); c.focus();",`const c = sheetWrap.querySelector('#close');
  sheetWrap.onkeydown=e=>{if(e.key!=='Tab')return;const els=[...sheetWrap.querySelectorAll('button')];const i=els.indexOf(document.activeElement);e.preventDefault();els[(i+(e.shiftKey?-1:1)+els.length)%els.length].focus();};
  c.focus();`);
// Test hooks are opt-in; the production game does not expose answers or bypass locks.
game=rep(game,'renderKeys();\nstart();',text('creative.js')+'\nrenderKeys();\nstart();');
game=rep(game,'renderKeys();\nstart();',text('human.js')+'\nrenderKeys();\nstart();');
game=rep(game,'renderKeys();\nstart();',text('detective.js')+'\nrenderKeys();\nstart();');
game=rep(game,'renderKeys();\nstart();',`if(window.__PIKO_TEST__) window.__PIKO_TEST_API__={state,SPOTS,KEYS:null,PHRASE,guessFor,genSignal,start,office,kbMap,l1,l2,l3,webRoom,ending,go,openSpot};
renderKeys();
start();`);
const basic=text('original-game.css');
const theme=text('theme.css');
function html(assets){
 const css=basic+'\n'+theme.replaceAll("url('__CAFE_URL__')",'none')+'\n'+text('creative.css')+'\n'+text('human.css')+'\n'+text('detective.css')+'\n'+text('light-theme.css');
 return `<!doctype html><html lang="zh-Hant"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="theme-color" content="#ffffff"><meta name="description" content="午夜訊號咖啡：和皮可調查七個洩漏點，完成四把鑰匙挑戰、夜班委託，揭開閣樓的祕密。"><title>午夜訊號咖啡｜皮可像素冒險</title><style>${css}</style></head><body><header class="topbar"><div class="brand"><span class="brand-piko">${pixelPiko}</span><span><b>午夜訊號咖啡</b><small>PIKO / AFTER HOURS</small></span></div><div class="hud"><div id="g-keys" class="g-keys" role="status" aria-label="已收集鑰匙"></div><button id="sound-toggle" class="sound" type="button" aria-pressed="false">音效：開</button></div></header><main id="g-root"></main><footer>旁通道像素冒險 · SCA Monitor <span>示範聲音與辨識結果，非真實收音或模型分析</span></footer><script>window.CAFE_ART=${JSON.stringify(assets)};window.CAFE_SCENE=window.CAFE_ART.night;</script><script>${game}</script></body></html>`;
}
const OUT=path.resolve(__dirname,'../../static/games/piko-cafe');   // 建置產物放在 Flask 的 static 底下，網站直接載入
fs.mkdirSync(OUT,{recursive:true});
// 最後再確認各來源檔真的接進來了（只靠上面的定位點不夠保險）
for(const marker of ['sideCases','showIncident','__PIKO_TEST_API__','renderKeys();']) if(!game.includes(marker)) throw Error('build.cjs 產出的遊戲缺少：'+marker);
fs.writeFileSync(path.join(base,'game.js'),game);
fs.writeFileSync(path.join(OUT,'index.html'),html({night:'night.png',lab:'lab.png'}));
const assets=Object.fromEntries(['night','lab'].map(key=>[key,'data:image/png;base64,'+fs.readFileSync(path.join(OUT,key+'.png')).toString('base64')]));
fs.writeFileSync(path.join(base,'piko-cafe-demo.html'),html(assets));
console.log('Built hosted game and standalone HTML.');
