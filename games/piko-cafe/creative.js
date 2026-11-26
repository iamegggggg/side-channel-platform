/* Midnight Signal Cafe: scene, narrative and optional investigations. */
const extra={lens:'normal',bonus:new Set(),flashUntil:0};
const LENSES={normal:{label:'一般觀察',description:'點選場景裡可能洩漏資訊的物件。'},sound:{label:'聲音視角',description:'示意路徑：鍵盤聲音可能被附近的錄音裝置收錄。'},reflection:{label:'反射視角',description:'示意路徑：畫面的光，可能出現在玻璃反射裡。'},resource:{label:'資源視角',description:'示意訊號：網站活動會留下不同的資源使用模式。'}};
const sideCases=[
 {id:'glass',name:'玻璃裡的第二個螢幕',icon:'◇',story:'雨停了一會兒，窗外變得很暗。咖啡師發現，你的螢幕內容正映在玻璃上。你會怎麼調整？',choices:['把螢幕轉開，避開反光面','改開無痕視窗，位置不變','把文字放大，讓自己更容易看'],answer:0,why:'線索是光的反射。調整螢幕方向，才是對應這個洩漏途徑的做法。'},
 {id:'phone',name:'桌邊那隻看不見的耳朵',icon:'♪',story:'桌邊的手機出現了錄音指示。皮可提醒：這個指示只能代表裝置可能在收音，不能直接證明有人惡意竊聽。接下來呢？',choices:['關掉筆電喇叭就好','先確認收音用途與權限，避免輸入敏感資料','只換瀏覽器，繼續輸入密碼'],answer:1,why:'先確認裝置和麥克風權限，再降低敏感輸入暴露的機會；不憑一個指示就判定誰是小偷。'},
 {id:'power',name:'最後一個空插座',icon:'ϟ',story:'你的電量剩下不多，桌邊剛好有一條來源不明的充電線。這個咖啡廳任務要你降低充電設備帶來的風險。你選哪一個？',choices:['接上去，反正沒有開螢幕','先把 Wi-Fi 關掉再接','改用自己的可信充電器與線材'],answer:2,why:'充電器與線材也在原本的探索線索裡。使用可信設備，是這個情境裡更合適的選擇。'}
];
function canvasArt(art='night',cls='',label='像素場景'){
 return `<div class="pixel-surface ${cls}"><canvas width="256" height="144" data-art="${art}" role="img" aria-label="${label}"></canvas></div>`;
}
function dialog(title,body){
 sheetReturn=null;
 sheetWrap.innerHTML=`<section class="sheet story-sheet" role="dialog" aria-modal="true" aria-labelledby="story-title"><div class="dialog-top"><span class="eyebrow">PIKO / FIELD NOTES</span><button type="button" class="dialog-close" aria-label="關閉">×</button></div><h3 id="story-title">${title}</h3>${body}<div class="row"><button type="button" class="btn ghost dialog-close">回到咖啡廳</button></div></section>`;
 sheetWrap.hidden=false;
 sheetWrap.querySelectorAll('.dialog-close').forEach(b=>b.onclick=()=>closeSheet());
 sheetWrap.onkeydown=e=>{if(e.key!=='Tab')return;const els=[...sheetWrap.querySelectorAll('button:not(:disabled)')];const i=els.indexOf(document.activeElement);e.preventDefault();els[(i+(e.shiftKey?-1:1)+els.length)%els.length].focus();};
 sheetWrap.querySelector('.dialog-close').focus();
}
function journal(){
 const entries=SPOTS.filter(s=>state.found.has(s.id));
 dialog('皮可的線索筆記',`<p class="muted">${entries.length}/7 個線索已記錄。四把鑰匙來自原本的兩章挑戰；委託印章是額外收集。</p><div class="journal-list">${entries.length?entries.map(s=>`<article><span class="entry-mark">${s.ours?'◆':'◇'}</span><div><h4>${s.title}</h4><p>${s.what}</p><small>${s.fix}</small></div></article>`).join(''):'<p class="journal-empty">筆記還是空白的。先看看桌上、窗邊和地板。</p>'}</div><div class="stamp-row">${sideCases.map((c,i)=>`<span class="stamp ${extra.bonus.has(c.id)?'collected':''}">${extra.bonus.has(c.id)?'✓':'·'} 委託 ${i+1}</span>`).join('')}</div>`);
}
function commission(index=sideCases.findIndex(c=>!extra.bonus.has(c.id))){
 if(index<0){dialog('咖啡師的謝禮',`<div class="coffee-reward"><span class="cup-pixel"></span><b>隱私特調，完成。</b></div><p>三個委託都完成了。你學會了看出風險，也學會不在證據不足時急著判斷。</p><p class="muted">三枚咖啡印章已收進筆記；可以繼續原本的四把鑰匙任務。</p>`);return;}
 const c=sideCases[index];
 dialog('咖啡師委託 · '+c.name,`<div class="commission-intro"><span class="commission-icon">${c.icon}</span><p>${c.story}</p></div><div class="case-choices">${c.choices.map((t,i)=>`<button type="button" class="case-choice" data-answer="${i}"><span>${String.fromCharCode(65+i)}</span>${t}</button>`).join('')}</div><p class="case-feedback" role="status"></p><div class="case-next"></div>`);
 sheetWrap.querySelectorAll('[data-answer]').forEach(b=>b.onclick=()=>{
  const correct=Number(b.dataset.answer)===c.answer;
  sheetWrap.querySelectorAll('[data-answer]').forEach(x=>x.classList.remove('wrong'));
  if(!correct){b.classList.add('wrong');sheetWrap.querySelector('.case-feedback').textContent='再想想：你選的做法，有沒有對應這個情境真正洩漏的訊號？';return;}
  extra.bonus.add(c.id);b.classList.add('right');click(1700,.06,.2);
  sheetWrap.querySelectorAll('[data-answer]').forEach(x=>x.disabled=true);
  sheetWrap.querySelector('.case-feedback').innerHTML=`<b>咖啡印章已收集。</b><br>${c.why}`;
  const next=sideCases.findIndex(x=>!extra.bonus.has(x.id));
  sheetWrap.querySelector('.case-next').innerHTML=`<button class="btn" id="next-case" type="button">${next<0?'領取咖啡師謝禮':'下一個委託'}</button>`;
  sheetWrap.querySelector('#next-case').onclick=()=>commission(next);
 });
}
function updateLens(value){
 extra.lens=value;
 const scene=app.querySelector('.cafe-scene');if(!scene)return;
 scene.dataset.lens=value;
 app.querySelectorAll('[data-lens-choice]').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.lensChoice===value)));
 const layer=scene.querySelector('.lens-layer');
 const layers={
  normal:'',
  sound:'<path d="M690 580 Q655 490 555 630" class="signal-path"/><path d="M610 525q50-42 98 0M596 503q65-55 130 0M583 480q80-64 160 0" class="sound-arcs"/><rect x="500" y="600" width="110" height="75" class="focus-box"/>',
  reflection:'<path d="M1000 345L345 188 265 324Z" class="reflection-beam"/><path d="M1000 345L335 252" class="signal-path"/><rect x="230" y="205" width="150" height="115" class="focus-box"/>',
  resource:'<path d="M346 365h25v-18h17v38h23v-64h21v44h20v-26h21v28h30" class="resource-line"/><rect x="300" y="420" width="250" height="205" class="focus-box"/>'
 };
 layer.innerHTML=layers[value]||'';
 const msg=app.querySelector('#lens-note');if(msg)msg.textContent=LENSES[value].description;
}
const priorSceneSVG=sceneSVG;
sceneSVG=function(){
 const svg=priorSceneSVG().match(/<svg[\s\S]*?<\/svg>/)[0].replace(/<image[^>]*\/>/,'');
 const extraHotspots=`<g class="npc-hotspot" tabindex="0" role="button" aria-label="查看咖啡師留下的委託便條" data-npc="barista"><title>咖啡師的夜班委託</title><rect x="523" y="475" width="112" height="72"/><g class="npc-mark"><path d="M575 454v-22h14v22h-4v8h-6v-8z"/></g></g><g class="piko-hotspot" tabindex="0" role="button" aria-label="請皮可提示一個線索" data-npc="piko"><rect x="1295" y="480" width="236" height="272"/></g><g class="lens-layer" aria-hidden="true"></g>`;
 return `<div class="cafe-scene" data-lens="${extra.lens}">${canvasArt('night','main-art','雨夜像素咖啡廳，主角正在打字')}<div class="scene-vignette" aria-hidden="true"></div>${svg.replace('</svg>',extraHotspots+'</svg>')}<span class="scene-location"><i></i>雨夜咖啡廳 / 21:17</span><span class="pixel-grain" aria-hidden="true"></span></div>`;
};
const priorStart=start;
start=function(){
 app.dataset.screen='start';
 app.innerHTML=`<section class="title-world">${canvasArt('night','title-art','雨夜的像素咖啡廳')}<div class="title-shade"></div><div class="title-copy"><span class="edition">SCA MONITOR / PIXEL ADVENTURE</span><p class="title-prologue">打烊前，還有一些祕密正在流出去。</p><h1>午夜訊號<br><span>咖啡</span></h1><p class="title-summary">和皮可一起，找到聲音、光線與訊號裡的線索。<br>一杯咖啡的時間，學會守住你的祕密。</p><button class="btn title-go" id="go" type="button"><span class="play-triangle"></span>推門進店</button><div class="title-facts"><span>7 個洩漏點</span><span>4 把鑰匙</span><span>3 個夜班委託</span></div></div><div class="title-chapter"><span>EPISODE 01</span><b>鍵盤小偷大作戰</b></div><span class="window-rain" aria-hidden="true"></span></section><div class="title-bottom"><span class="pixel-line"></span><p>不必闖入電腦，也可能聽見你的祕密。</p><span>建議開啟音效 · 約 5–8 分鐘</span></div>`;
 app.querySelector('#go').onclick=()=>{ac();go(office);};
};
const priorOffice=office;
office=function(){
 priorOffice();
 app.querySelector('h2').innerHTML='<span class="room-kicker">NIGHT SHIFT / 現場調查</span>每張桌子，都藏著線索。';
 const counter=app.querySelector('.counter');
 counter.querySelector('p').textContent='點選物件調查；咖啡杯旁，還留著咖啡師的委託。';
 const toolbar=document.createElement('div');toolbar.className='lens-toolbar';
 toolbar.innerHTML=`<div class="lens-tabs" role="group" aria-label="觀察視角">${Object.entries(LENSES).map(([id,l])=>`<button type="button" data-lens-choice="${id}" aria-pressed="${extra.lens===id}"><span>${{normal:'◇',sound:'♪',reflection:'▱',resource:'▥'}[id]}</span>${l.label}</button>`).join('')}</div><p id="lens-note" role="status">${LENSES[extra.lens].description}</p>`;
 app.insertBefore(toolbar,app.querySelector('.scene-box'));
 toolbar.querySelectorAll('button').forEach(b=>b.onclick=()=>updateLens(b.dataset.lensChoice));
 const board=document.createElement('aside');board.className='quest-board';board.setAttribute('aria-label','任務與筆記');
 board.innerHTML=`<div class="board-head"><span>CASE FILE / 01</span><h3>打烊前的任務</h3></div><div class="field-progress"><span>現場線索</span><b>${state.found.size}<small>/7</small></b><div class="pixel-meter"><i style="width:${state.found.size/7*100}%"></i></div></div>`;
 board.appendChild(app.querySelector('.chips'));
 board.insertAdjacentHTML('beforeend',`<div class="board-extra"><button type="button" id="journal"><span>▤</span>線索筆記<b>${state.found.size}</b></button><button type="button" id="commission"><span>♧</span>咖啡師委託<b>${extra.bonus.size}/3</b></button></div><div class="board-hint"><b>皮可的小提醒</b><p>找到鍵盤與筆電，就能開啟兩章挑戰。其他線索與委託，可以慢慢探索。</p></div>`);
 app.appendChild(board);
 board.querySelector('#journal').onclick=journal;
 board.querySelector('#commission').onclick=()=>commission();
 app.querySelectorAll('[data-npc]').forEach(g=>{
  const action=()=>{if(g.dataset.npc==='barista'){commission();return;}const next=SPOTS.find(s=>!state.found.has(s.id));if(next){app.querySelectorAll('.hs.hint').forEach(x=>x.classList.remove('hint'));app.querySelector(`.hs[data-s="${next.id}"]`).classList.add('hint');setPico('我幫你找了一個方向：看看'+next.hint+'。');}else setPico('七個線索都找到了！接著完成四個挑戰，拿齊鑰匙吧。');};
  g.onclick=action;g.onkeydown=e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();action();}};
 });
 updateLens(extra.lens);
};
const originalPico=pico;
pico=function(text){return originalPico(text).replace('class="bubble"','class="bubble dialogue-box"');};
const originalOpenSpot=openSpot;
openSpot=function(id){
 const fresh=!state.found.has(id);originalOpenSpot(id);
 if(fresh){extra.flashUntil=performance.now()+500;toast('線索已記錄 · '+SPOTS.find(s=>s.id===id).name);}
 sheetWrap.querySelector('.sheet').classList.add('evidence-sheet');
 const title=sheetWrap.querySelector('h3');title.insertAdjacentHTML('beforebegin','<div class="evidence-banner"><span>NEW EVIDENCE</span><span>'+state.found.size+' / 7</span></div>');
};
function toast(text){
 document.querySelector('.collect-toast')?.remove();const el=document.createElement('div');el.className='collect-toast';el.setAttribute('role','status');el.textContent=text;document.body.appendChild(el);setTimeout(()=>el.remove(),2500);
}
function enhanceRoom(kind){
 app.dataset.room=kind;
 const titles={kbMap:['CHAPTER 01','鍵盤小偷 · 吧台工作站'],l1:['SOUND LAB','先當一次聽聲音的小偷'],l2:['DECODING','耳機裡，藏著你輸入的字'],l3:['DEFENSE','安靜，也能成為一種防護'],webRoom:['CHAPTER 02','螢幕暗房 · 訊號閣樓']};
 const [k,t]=titles[kind];
 app.insertAdjacentHTML('afterbegin',`<div class="room-ribbon">${canvasArt(kind==='webRoom'?'lab':'night','ribbon-art')}<div><span>${k}</span><b>${t}</b></div></div>`);
}
const oldKbMap=kbMap;kbMap=function(){oldKbMap();enhanceRoom('kbMap');};
const oldL1=l1;l1=function(){oldL1();enhanceRoom('l1');};
const oldL2=l2;l2=function(){oldL2();enhanceRoom('l2');};
const oldL3=l3;l3=function(){oldL3();enhanceRoom('l3');};
const oldWebRoom=webRoom;webRoom=function(){oldWebRoom();enhanceRoom('webRoom');};
const originalEnding=ending;
ending=function(){
 originalEnding();
 app.insertAdjacentHTML('afterbegin',`<div class="vault-reveal">${canvasArt('lab','vault-art','咖啡廳閣樓，四把鑰匙打開保險箱')}<div class="vault-story"><span>THE LAST LOCK</span><h2>閣樓的燈，為你亮起。</h2><p>四把鑰匙，一個不再輕易洩漏的夜晚。</p><div class="vault-keys">${[0,1,2,3].map(i=>`<i style="--n:${i}">${KEY_SVG}</i>`).join('')}</div></div></div>`);
 app.querySelector('.learn').insertAdjacentHTML('beforeend',`<li>額外完成 ${extra.bonus.size}/3 個咖啡師委託，收集情境判斷的咖啡印章。</li>`);
 const originalReset=app.querySelector('#re').onclick;
 app.querySelector('#re').onclick=()=>{extra.lens='normal';extra.bonus.clear();originalReset();};
 app.querySelector('#re').insertAdjacentHTML('beforebegin','<button class="btn ghost" id="wander" type="button">再逛一下咖啡廳</button>');
 app.querySelector('#wander').onclick=()=>go(office);
};
let renderToken=0;
function mountCanvases(){
 const token=++renderToken;
 if(window.__PIKO_TEST__)return;
 const entries=[...app.querySelectorAll('canvas[data-art]')];
 entries.forEach((canvas,index)=>{
  const context=canvas.getContext('2d');if(!context)return;
  const art=canvas.dataset.art,image=new Image();let baseTime=0;
  image.onload=()=>{
   const render=now=>{
    if(!canvas.isConnected||token!==renderToken)return;
    if(!reduce&&now-baseTime<110){requestAnimationFrame(render);return;}
    baseTime=now;context.imageSmoothingEnabled=false;context.clearRect(0,0,256,144);context.drawImage(image,0,0,256,144);
    if(art==='night'){
     const time=reduce?0:Math.floor(now/120);
     context.fillStyle='#6d9fac';context.globalAlpha=.55;
     for(let i=0;i<22;i++){const x=(i*17)%67,y=(i*19+time*3)%68;context.fillRect(x,y,1,3);}
     context.globalAlpha=.23;context.fillStyle='#ffe0a4';
     for(let i=0;i<3;i++){const step=(time+i*4)%15;context.fillRect(86+i*2+(step%3),70-step,1,3);}
     context.globalAlpha=1;
    }
    if(!reduce)requestAnimationFrame(render);
   };render(performance.now()+index);
  };
  image.src=window.CAFE_ART[art]||window.CAFE_ART.night;
 });
}
let drawQueued=false;
new MutationObserver(records=>{
 if(!records.some(r=>[...r.addedNodes].some(n=>n.nodeType===1&&(n.matches?.('canvas[data-art]')||n.querySelector?.('canvas[data-art]')))))return;
 if(drawQueued)return;drawQueued=true;queueMicrotask(()=>{drawQueued=false;mountCanvases();});
}).observe(app,{childList:true,subtree:true});
if(window.__PIKO_TEST__)window.__PIKO_EXTRA__={extra,sideCases,commission,journal,updateLens,mountCanvases};
