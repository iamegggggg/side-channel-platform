// 小測驗：「鍵盤小偷大作戰」（設計稿 docs/design/redesign-demo.html 的遊戲段落）。
// 遊戲內容與判定都寫在這支檔案裡（前端），不呼叫任何 API，也沒有辨識結果。
// 和設計稿的差別：與舊樣式同名的類別（card、panel、bars…）改名為 v2-xxx；皮可一律用 static/img/pico/ 的 PNG（網址讀 #g-root 的 data-pico）；三個關卡共用標題列、任務卡、編號步驟、結果卡（#36）；
// 底部彈出頁放進 .v2；第一次進到小測驗頁才啟動。

(function(){
const app = document.getElementById('g-root');
const keysEl = document.getElementById('g-keys');
const PICO_BASE = app.dataset.pico || '';   // 皮可表情圖的資料夾網址（templates/index.html 的 data-pico）
const picoSrc = m => PICO_BASE + m + '.png';
const reduce = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
const state = { done:{l1:false,l2:false,l3:false,w1:false}, beforeHits:null, gear:null, found:new Set(), lastFind:0 };
let hintTimer = null;
const PHRASE = 'hello pico';

/* ---------- sound ---------- */
let ctx = null;
function ac(){
  try{
    if(!ctx){ const AC = window.AudioContext || window.webkitAudioContext; if(!AC) return null; ctx = new AC(); }
    if(ctx.state === 'suspended') ctx.resume();
    return ctx;
  }catch(e){ return null; }
}
function click(freq, dur, vol){
  dur = dur || 0.05; vol = vol || 0.7;
  const c = ac(); if(!c) return;
  const len = Math.max(1, Math.floor(c.sampleRate*dur));
  const buf = c.createBuffer(1, len, c.sampleRate);
  const d = buf.getChannelData(0);
  for(let i=0;i<len;i++){ d[i] = (Math.random()*2-1)*Math.pow(1-i/len,3); }
  const src = c.createBufferSource(); src.buffer = buf;
  const bp = c.createBiquadFilter(); bp.type='bandpass'; bp.frequency.value=freq; bp.Q.value=3;
  const g = c.createGain(); g.gain.value = vol*4;
  src.connect(bp); bp.connect(g); g.connect(c.destination); src.start();
  const o = c.createOscillator(); o.type='triangle'; o.frequency.value = freq/5;
  const og = c.createGain(); const t=c.currentTime;
  og.gain.setValueAtTime(vol*0.25,t); og.gain.exponentialRampToValueAtTime(0.001,t+dur*1.4);
  o.connect(og); og.connect(c.destination); o.start(t); o.stop(t+dur*1.5);
}
const ROWS = ['1234567890','qwertyuiop','asdfghjkl','zxcvbnm'];
function charSound(ch){
  if(ch===' ') return {f:420,d:0.11};
  ch = ch.toLowerCase();
  for(let r=0;r<ROWS.length;r++){ const col = ROWS[r].indexOf(ch); if(col>=0) return {f:1100+col*170+r*260, d:0.045-r*0.004}; }
  return {f:1800,d:0.04};
}
function playChar(ch){ const s = charSound(ch); click(s.f, s.d); }

/* ---------- shared bits ---------- */
// 皮可一律用 PNG（static/img/pico/）：mood 是檔名（wave、think、warn、celebrate…）
const picoImg = (m, cls, size) => `<img class="${cls}" src="${picoSrc(m)}" alt="" width="${size}" height="${size}" decoding="async">`;
function pico(text, mood){ return `<div class="pico">${picoImg(mood || 'wave', 'pico-img', 56)}<div class="bubble" role="status"><b>皮可</b>${text}</div></div>`; }
// 關卡標題列：第 N/3 關
const LV_LABEL = {1:'第 1 關', 2:'第 2 關', 3:'第 3 關'};
function lvHead(n, title, sub){
  return `<header class="lv-head"><span class="lv-no">${LV_LABEL[n]}<small>/3</small></span><div><h2>${title}</h2><p class="muted">${sub}</p></div></header>`;
}
// 任務卡：左邊皮可大圖，右邊標籤＋說明（extra 放在說明下面，例如限制條件）
function missionCard(mood, label, text, extra){
  return `<section class="mi-card">${picoImg(mood, 'mi-pico', 96)}<div class="mi-body"><span class="mi-label">${label}</span><p>${text}</p>${extra || ''}</div></section>`;
}
// 結果卡：kind = ok（過關）、warn（擋下／沒有明顯下降）
function resultCard(kind, mood, title, inner){
  return `<section class="rs-card ${kind}" role="status">${picoImg(mood, 'rs-pico', 96)}<div class="rs-body"><h3>${title}</h3>${inner || ''}</div></section>`;
}
const KEY_SVG = `<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="8" cy="12" r="4.5" fill="none" stroke="currentColor" stroke-width="2.5"/><path d="M12.5 12H22M18 12v4M21 12v3" stroke="currentColor" stroke-width="2.5" stroke-linecap="round"/></svg>`;
function renderKeys(){
  const n = Object.values(state.done).filter(Boolean).length;
  keysEl.innerHTML = [0,1,2,3].map(i=>`<span class="${i<n?'on':'off'}">${KEY_SVG}</span>`).join('') + `<span>${n}/4</span>`;
}
function setPico(html, mood){
  const p = app.querySelector('.pico'); if(!p) return;
  const b = p.querySelector('.bubble'); if(b) b.innerHTML = '<b>皮可</b>'+html;
  const im = p.querySelector('img'); if(im && mood) im.src = picoSrc(mood);
}
function go(fn){ if(hintTimer){clearInterval(hintTimer);hintTimer=null;} closeSheet(true); fn(); renderKeys(); window.scrollTo(0,0); const h = app.querySelector('h1,h2'); if(h){h.setAttribute('tabindex','-1'); h.focus({preventScroll:true});} }
function sleep(ms){ return new Promise(r=>setTimeout(r,ms)); }

/* ---------- start ---------- */
function start(){
  const IC={
    find:'<svg viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><circle cx="10.5" cy="10.5" r="6.5"/><path d="m15.5 15.5 5 5"/></svg>',
    kb:'<svg viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="2.5" y="6" width="19" height="12" rx="2.5"/><path d="M6 10h.01M10 10h.01M14 10h.01M18 10h.01M7 14h10"/></svg>',
    mon:'<svg viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="4" width="18" height="12" rx="2"/><path d="M8 20h8M12 16v4"/></svg>'
  };
  app.innerHTML = `
    <div class="gs">
      <div class="gs-hero">
        <div class="gs-text">
          <h1>鍵盤小偷大作戰</h1>
          <p class="lead">你的鍵盤聲音，可能正在偷偷洩漏資訊。先在辦公室裡找出洩漏點，再一一破解小偷的手法。</p>
          <ul class="gs-facts">
            <li><b>約 3 分鐘</b><span>建議開啟聲音</span></li>
            <li><b>2 個章節</b><span>鍵盤與螢幕</span></li>
            <li><b>4 把鑰匙</b><span>集滿打開保險箱</span></li>
          </ul>
          <div class="row"><button class="btn gs-go" id="go">開始冒險</button></div>
        </div>
      </div>
      <h2 class="gs-h">冒險路線</h2>
      <ol class="gs-map">
        <li><span class="gs-ic">${IC.find}</span><b>找出辦公室的洩漏點</b><p>七個可疑的地方，點開看看它們怎麼洩密。</p></li>
        <li><span class="gs-ic">${IC.kb}</span><b>第一章：鍵盤小偷</b><p>聽聲辨鍵、聲音解碼、保險箱攻防戰，拿到三把鑰匙。</p></li>
        <li><span class="gs-ic">${IC.mon}</span><b>第二章：螢幕暗房</b><p>看不到螢幕，也猜得出你在做什麼，拿到第四把鑰匙。</p></li>
        <li class="vault"><span class="gs-ic">${KEY_SVG}</span><b>打開保險箱</b><p>集滿四把鑰匙，拿到守護者徽章。</p></li>
      </ol>
    </div>`;
  app.querySelector('#go').onclick = ()=>{ ac(); go(office); };
}

/* ---------- chapter 1 map ---------- */
function kbMap(){
  const levels = [
    {id:'l1', t:'異常監測室', d:'先當一次小偷：聽聲音猜按鍵', fn:l1},
    {id:'l2', t:'聲音解碼室', d:'打一段測試文字，看小偷能猜中多少', fn:l2},
    {id:'l3', t:'保險箱攻防戰', d:'選防禦裝備，同條件再測一次', fn:l3},
  ];
  const allDone = levels.every(l=>state.done[l.id]);
  let html = `<h2>第一章：鍵盤小偷</h2><p class="muted">依序完成三個房間，每間都能拿到一把鑰匙。</p><ol class="route">`;
  levels.forEach((l,i)=>{
    const unlocked = i===0 || state.done[levels[i-1].id];
    const done = state.done[l.id];
    const cls = done ? 'done' : (unlocked ? 'open' : '');
    const st = done ? '已完成' : (unlocked ? '可進入' : '上鎖');
    html += `<li><button class="node ${cls}" data-i="${i}" ${unlocked?'':'disabled'}>
      <span class="num">${done?'✓':i+1}</span><span><span class="t">${l.t}</span><br><span class="d">${l.d}</span></span>
      <span class="st">${st}</span></button></li>`;
  });
  html += `</ol>`;
  const next = levels.find(l=>!state.done[l.id]);
  html += pico(allDone ? '第一章完成！回辦公室看看還有什麼洩漏點。' : `下一站：${next.t}。`, allDone ? 'celebrate' : 'wave');
  html += `<div class="row"><button class="btn ${allDone?'':'ghost'}" id="office">回到辦公室</button></div>`;
  app.innerHTML = html;
  app.querySelectorAll('.node[data-i]').forEach(b=> b.onclick = ()=> go(levels[+b.dataset.i].fn));
  app.querySelector('#office').onclick = ()=> go(office);
}

/* ---------- office hunt (hub) ---------- */
const SPOTS = [
  {id:'keyboard', name:'鍵盤', title:'鍵盤：聲學旁通道', ours:true, chapter:'kb',
    what:'每個按鍵敲下去的聲音都有細微差異。',
    how:'用附近的麥克風錄下打字聲，再交給 AI 模型推測你打了什麼。',
    fix:'誘餌音、資訊掩護、App 防護，第一章會實際體驗。',
    hint:'桌上打字的地方', box:[166,156,148,32]},
  {id:'laptop', name:'筆電', title:'筆電：網頁行為旁通道', ours:true, chapter:'web',
    what:'開不同網站時，裝置留下的訊號模式不一樣。',
    how:'小偷不用看到螢幕，只分析訊號就能猜出你在用 Google、Netflix 還是 Teams。',
    fix:'第二章揭曉小偷怎麼辨識。',
    hint:'左邊那台正在上網的電腦', box:[24,72,122,88]},
  {id:'phone', name:'手機', title:'手機：隨身的麥克風', ours:false,
    what:'麥克風本身不是旁通道，但它可能就是錄下按鍵聲的那隻耳朵。',
    how:'裝了惡意 App 的手機，放在鍵盤旁邊就能錄音。',
    fix:'檢查 App 的麥克風權限，輸入重要資料時把手機拿遠一點。',
    hint:'鍵盤旁邊的小東西', box:[314,158,42,28]},
  {id:'monitor', name:'螢幕', title:'螢幕：電磁輻射', ours:false,
    what:'螢幕和訊號線運作時會散發微弱的電磁波。',
    how:'用專門的接收設備，有機會從電磁波還原出畫面內容。',
    fix:'機密場所使用電磁屏蔽設備與線材。',
    hint:'桌上最大的那個畫面', box:[192,26,132,90]},
  {id:'window', name:'窗戶', title:'窗戶：光學反射', ours:false,
    what:'螢幕的光會反射在窗戶、眼鏡甚至茶杯上。',
    how:'從遠處用長焦鏡頭拍下反射影像，就能看出螢幕內容。',
    fix:'螢幕不要正對反光面，加裝防窺片。',
    hint:'牆上有東西在反光', box:[12,12,132,82]},
  {id:'keypad', name:'門禁鍵盤', title:'門禁鍵盤：熱殘留', ours:false,
    what:'手指按過的按鍵會留下一點溫度。',
    how:'你離開後用熱像儀拍一張，就能看出按過哪些鍵，越熱的越晚按。',
    fix:'輸入後在其他鍵上多摸幾下，或改用卡片、生物辨識。',
    hint:'牆上右邊的小面板', box:[322,34,36,52]},
  {id:'charger', name:'充電器', title:'充電器：耗電分析', ours:false,
    what:'裝置做不同事情時，耗電的變化也不一樣。',
    how:'在充電線或公共充電站量測電流，就能推測裝置正在做什麼。',
    fix:'避免使用來路不明的充電站和充電線。',
    hint:'桌子底下的地板', box:[18,204,48,34]},
];
function sceneSVG(){
  const keys=[]; for(let r=0;r<3;r++) for(let c=0;c<12;c++) keys.push(`<rect x="${175+c*11}" y="${164+r*6.5}" width="9" height="5" rx="1" fill="var(--keyedge)"/>`);
  const pad=[]; for(let r=0;r<4;r++) for(let c=0;c<3;c++) pad.push(`<circle cx="${333+c*8}" cy="${48+r*8}" r="2.4" fill="var(--keycap)"/>`);
  const art = `
  <rect width="360" height="200" fill="var(--wall)"/>
  <rect y="200" width="360" height="60" fill="var(--floor)"/>
  <rect x="18" y="18" width="120" height="70" rx="4" fill="var(--glass)" stroke="var(--frame)" stroke-width="4"/>
  <line x1="78" y1="18" x2="78" y2="88" stroke="var(--frame)" stroke-width="3"/>
  <rect x="92" y="36" width="36" height="24" rx="2" fill="var(--accent)" opacity=".3"/>
  <rect x="96" y="40" width="20" height="3" rx="1" fill="var(--accent)" opacity=".45"/>
  <rect x="326" y="38" width="28" height="44" rx="3" fill="var(--device)"/>
  ${pad.join('')}
  <rect x="0" y="150" width="360" height="40" fill="var(--desk)"/>
  <rect x="0" y="190" width="360" height="10" fill="var(--desk-edge)"/>
  <rect x="12" y="200" width="10" height="60" fill="var(--desk-edge)"/>
  <rect x="338" y="200" width="10" height="60" fill="var(--desk-edge)"/>
  <rect x="196" y="30" width="124" height="82" rx="5" fill="var(--device)"/>
  <rect x="202" y="36" width="112" height="70" rx="2" fill="var(--screen)"/>
  <rect x="210" y="44" width="60" height="5" rx="2" fill="var(--accent)" opacity=".6"/>
  <rect x="210" y="54" width="90" height="4" rx="2" fill="var(--muted)" opacity=".4"/>
  <rect x="210" y="62" width="76" height="4" rx="2" fill="var(--muted)" opacity=".4"/>
  <rect x="252" y="112" width="12" height="32" fill="var(--device)"/>
  <rect x="236" y="142" width="44" height="7" rx="2" fill="var(--device)"/>
  <rect x="30" y="78" width="110" height="70" rx="4" fill="var(--device)"/>
  <rect x="35" y="83" width="100" height="60" rx="2" fill="var(--screen)"/>
  <rect x="35" y="83" width="100" height="9" fill="var(--accent)" opacity=".35"/>
  <rect x="42" y="98" width="50" height="16" rx="2" fill="var(--thief)" opacity=".5"/>
  <rect x="42" y="119" width="80" height="4" rx="2" fill="var(--muted)" opacity=".4"/>
  <polygon points="24,148 146,148 152,158 18,158" fill="var(--device)"/>
  <path d="M22 156 C8 175 10 200 30 216" fill="none" stroke="var(--device)" stroke-width="3"/>
  <rect x="24" y="214" width="34" height="18" rx="3" fill="var(--device)"/>
  <rect x="170" y="160" width="140" height="24" rx="4" fill="var(--keycap)" stroke="var(--keyedge)"/>
  ${keys.join('')}
  <rect x="318" y="164" width="32" height="18" rx="3" fill="var(--device)"/>
  <circle cx="344" cy="173" r="2" fill="var(--screen)"/>`;
  const spots = SPOTS.map(sp=>{
    const [x,y,w,h]=sp.box; const f=state.found.has(sp.id);
    const cx=x+w/2, cy=y+h/2;
    return `<g class="hs" data-s="${sp.id}" tabindex="0" role="button" aria-label="可疑的地方：${sp.name}${f?'（已找到）':''}">
      <rect class="hit" x="${x}" y="${y}" width="${w}" height="${h}" rx="6"/>
      <circle class="ring" cx="${cx}" cy="${cy}" r="${Math.min(w,h)/2+4}"/>
      ${f?`<g><circle cx="${x+w-4}" cy="${y+4}" r="8" fill="var(--accent)"/><path d="M${x+w-8} ${y+4} l3 3 l5 -6" stroke="var(--accent-ink)" stroke-width="2" fill="none" stroke-linecap="round"/></g>`:''}
    </g>`;
  }).join('');
  return `<svg class="scene" viewBox="0 0 360 260" role="group" aria-label="辦公室場景，點選可疑的地方">${art}${spots}</svg>`;
}
function office(){
  const n = state.found.size, N = SPOTS.length;
  const kbDone = ['l1','l2','l3'].filter(k=>state.done[k]).length;
  const all = state.done.l1 && state.done.l2 && state.done.l3 && state.done.w1;
  const kbOpen = state.found.has('keyboard'), webOpen = state.found.has('laptop');
  app.innerHTML = `
    <h2>找出辦公室的洩漏點</h2>
    <div class="counter"><p class="muted" style="margin:0">點你覺得可能洩漏資訊的地方。</p><b>已找到 ${n}/${N}</b></div>
    <div class="scene-box">${sceneSVG()}</div>
    ${pico(n===0 ? '小偷不一定要偷看螢幕。看看桌上、牆上、地上，哪些東西可能洩漏資訊？' : (n===N ? '全部找到了，觀察力滿分！' : `找到 ${n} 個了，還剩 ${N-n} 個。`), n===N ? 'celebrate' : (n===0 ? 'think' : 'wave'))}
    <div class="chips">
      <button class="chip ${kbOpen?'open':''}" id="ch1" ${kbOpen?'':'disabled'}>
        <span><span class="t">第一章：鍵盤小偷</span><br><span class="d">${kbOpen?'聽聲辨鍵、解碼、攻防戰':'先在場景中找到這個洩漏點'}</span></span>
        <span class="small muted">${kbOpen?kbDone+'/3':'上鎖'}</span></button>
      <button class="chip ${webOpen?'open':''}" id="ch2" ${webOpen?'':'disabled'}>
        <span><span class="t">第二章：螢幕暗房</span><br><span class="d">${webOpen?'看不到螢幕，也猜得出你在做什麼':'先在場景中找到這個洩漏點'}</span></span>
        <span class="small muted">${webOpen?(state.done.w1?'已完成':'0/1'):'上鎖'}</span></button>
      <button class="chip ${all?'open':''}" id="vault" ${all?'':'disabled'}>
        <span><span class="t">打開保險箱</span><br><span class="d">${all?'四把鑰匙都到手了':'完成兩章、集滿四把鑰匙'}</span></span>
        <span class="small muted">${Object.values(state.done).filter(Boolean).length}/4</span></button>
    </div>`;
  app.querySelectorAll('.hs').forEach(g=>{
    const open = ()=> openSpot(g.dataset.s);
    g.addEventListener('click', open);
    g.addEventListener('keydown', e=>{ if(e.key==='Enter'||e.key===' '){ e.preventDefault(); open(); } });
  });
  app.querySelector('#ch1').onclick = ()=> go(kbMap);
  app.querySelector('#ch2').onclick = ()=> go(webRoom);
  app.querySelector('#vault').onclick = ()=> go(ending);
  if(!state.lastFind) state.lastFind = Date.now();
  hintTimer = setInterval(()=>{
    if(state.found.size>=SPOTS.length){ clearInterval(hintTimer); hintTimer=null; return; }
    if(Date.now()-state.lastFind < 20000) return;
    if(app.querySelector('.hs.v2-hint')) return;
    const sp = SPOTS.find(x=>!state.found.has(x.id));
    const g = app.querySelector(`.hs[data-s="${sp.id}"]`); if(g) g.classList.add('hint');
    setPico(`提示：看看${sp.hint}。`, 'think');
  }, 2000);
}
const sheetWrap = document.createElement('div');
sheetWrap.className='sheet-wrap'; sheetWrap.hidden=true;
(app.closest('.v2') || document.body).appendChild(sheetWrap);
let sheetReturn = null;
function closeSheet(silent){
  if(sheetWrap.hidden) return;
  sheetWrap.hidden = true; sheetWrap.innerHTML='';
  if(!silent && sheetReturn){ const el = app.querySelector(`.hs[data-s="${sheetReturn}"]`); if(el) el.focus(); }
}
sheetWrap.addEventListener('click', e=>{ if(e.target===sheetWrap) closeSheet(); });
document.addEventListener('keydown', e=>{ if(e.key==='Escape') closeSheet(); });
function openSpot(id){
  const sp = SPOTS.find(x=>x.id===id);
  const isNew = !state.found.has(id);
  if(isNew){ state.found.add(id); state.lastFind = Date.now(); click(1600,0.03,0.4); }
  sheetReturn = id;
  const chapterBtn = sp.chapter==='kb' ? '<button class="btn" id="enter">進入第一章：鍵盤小偷</button>'
    : sp.chapter==='web' ? '<button class="btn" id="enter">進入第二章：螢幕暗房</button>' : '';
  sheetWrap.innerHTML = `<div class="sheet" role="dialog" aria-modal="true" aria-labelledby="sh-t">
    <span class="tag ${sp.ours?'ours':'extra'}">${sp.ours?'我們的研究':'延伸知識'}</span>
    <h3 id="sh-t">${sp.title}</h3>
    <dl><dt>這是什麼</dt><dd>${sp.what}</dd><dt>小偷怎麼利用</dt><dd>${sp.how}</dd><dt>怎麼防</dt><dd>${sp.fix}</dd></dl>
    <div class="row">${chapterBtn}<button class="btn ${chapterBtn?'ghost':''}" id="close">繼續找</button></div></div>`;
  sheetWrap.hidden = false;
  const c = sheetWrap.querySelector('#close'); c.focus();
  c.onclick = ()=>{ closeSheet(); go(office); };
  const en = sheetWrap.querySelector('#enter');
  if(en) en.onclick = ()=> go(sp.chapter==='kb' ? kbMap : webRoom);
}

/* ---------- chapter 2: web behavior ---------- */
const SITES = [{id:'google',name:'Google 搜尋'},{id:'netflix',name:'Netflix'},{id:'teams',name:'Teams'}];
function rng(seed){ let x = seed % 2147483647; if(x<=0) x += 2147483646; return ()=>{ x = x*16807 % 2147483647; return (x-1)/2147483646; }; }
function genSignal(type, seed, noise){
  const r = rng(seed), n = 90, out = [];
  const b1 = 8+Math.floor(r()*18), b2 = 46+Math.floor(r()*20), off = Math.floor(r()*22);
  for(let i=0;i<n;i++){
    let v;
    if(type==='google'){ v = 0.12; [b1,b2].forEach(b=>{ if(i>=b && i<b+8) v = 0.8-(i-b)*0.07; }); }
    else if(type==='netflix'){ v = ((i+off)%22) < 7 ? 0.82 : 0.18; }
    else { v = 0.45 + 0.12*Math.sin((i+off)*0.9) + (((i+off)%30)<2 ? 0.3 : 0); }
    v += (r()-0.5)*noise;
    out.push(Math.max(0.03, Math.min(0.97, v)));
  }
  return out;
}
function waveSVG(arr, cls){
  const w=300, h=60;
  const pts = arr.map((v,i)=>`${(i/(arr.length-1)*w).toFixed(1)},${(h-v*h).toFixed(1)}`).join(' ');
  return `<svg class="sig ${cls||''}" viewBox="0 0 ${w} ${h}" preserveAspectRatio="none" aria-hidden="true"><polyline points="${pts}" fill="none" stroke="currentColor" stroke-width="2" vector-effect="non-scaling-stroke" stroke-linejoin="round"/></svg>`;
}
function webRoom(){
  const order = shuffle(SITES.map(s=>s.id));
  let round = 0, right = 0;
  app.innerHTML = `
    <h2>第二章：螢幕暗房</h2>
    <p class="muted">小偷看不到你的螢幕，只拿到一段訊號。他猜得出你在做什麼嗎？</p>
    <div class="v2-panel">
      <p><b>先認識三種網站的訊號</b>　<span class="tag">示範訊號</span></p>
      ${SITES.map((s,i)=>`<div class="refrow"><span>${s.name}</span>${waveSVG(genSignal(s.id, 101+i*37, 0.05))}</div>`).join('')}
    </div>
    <div class="v2-panel" id="q">
      <p><b id="rnd">神秘訊號 1/3</b>　這是哪個網站？</p>
      <div id="mys"></div>
      <div class="keyboard" id="answers" style="margin-top:12px">${SITES.map(s=>`<button class="cap" data-s="${s.id}">${s.name}</button>`).join('')}</div>
      <div id="ai" hidden style="margin-top:16px">
        <p><b>AI 判斷結果</b>　<span class="tag">示範資料</span></p>
        <div class="v2-bars" id="aibars"></div>
        <p id="verdict" style="font-weight:700"></p>
        <button class="btn" id="next">下一題</button>
      </div>
    </div>
    ${pico('先當一次小偷：比對波形的節奏，猜猜看是哪個網站。', 'think')}`;
  const mys = app.querySelector('#mys'), ai = app.querySelector('#ai'), answers = app.querySelector('#answers');
  function showRound(){
    mys.innerHTML = waveSVG(genSignal(order[round], 900+round*53+Math.floor(Math.random()*500), 0.16), 'mystery');
    ai.hidden = true;
    answers.querySelectorAll('.cap').forEach(b=>{ b.disabled=false; b.classList.remove('right','wrong'); });
    app.querySelector('#rnd').textContent = `神秘訊號 ${round+1}/3`;
  }
  showRound();
  answers.querySelectorAll('.cap').forEach(b=> b.onclick = ()=>{
    const truth = order[round], guess = b.dataset.s;
    if(guess===truth) right++;
    answers.querySelectorAll('.cap').forEach(x=>{ x.disabled=true; if(x.dataset.s===truth) x.classList.add('right'); else if(x===b) x.classList.add('wrong'); });
    const r = Math.random;
    const top = 0.86 + r()*0.1, rest = 1-top, a = rest*(0.3+r()*0.4);
    const others = SITES.filter(s=>s.id!==truth);
    const probs = {[truth]:top, [others[0].id]:a, [others[1].id]:rest-a};
    const bars = app.querySelector('#aibars');
    bars.innerHTML = SITES.map(s=>`<div class="bar"><div class="lbl"><span>${s.name}</span><span>${Math.round(probs[s.id]*100)}%</span></div><div class="track"><div class="fill" data-w="${probs[s.id]*100}"></div></div></div>`).join('');
    ai.hidden = false;
    requestAnimationFrame(()=> requestAnimationFrame(()=> bars.querySelectorAll('.fill').forEach(f=> f.style.width = f.dataset.w+'%')));
    const tname = SITES.find(s=>s.id===truth).name;
    app.querySelector('#verdict').textContent = guess===truth ? `你和 AI 都猜是 ${tname}。` : `你猜錯了，AI 判斷是 ${tname}（信心度 ${Math.round(top*100)}%）。`;
    const next = app.querySelector('#next');
    next.textContent = round<2 ? '下一題' : '看結果';
    next.focus();
    next.onclick = ()=>{
      round++;
      if(round<3){ showRound(); setPico('再來一題。', 'think'); return; }
      state.done.w1 = true; renderKeys();
      app.querySelector('#q').innerHTML = `<p class="score">你猜中 <em>${right}/3</em>，AI 三題都答對了</p><p class="small muted">正式版這裡改用你們的網站辨識模組和真實測試資料，並標示「實測」。</p>`;
      setPico(`就算看不到螢幕，小偷也能知道你下午 3 點開始開 Teams 會議、會議中沒在打字。行為本身就是隱私。拿到第四把鑰匙！<div class="row" style="margin-top:10px"><button class="btn" id="back">回到辦公室</button></div>`, 'celebrate');
      app.querySelector('#back').onclick = ()=> go(office);
    };
  });
}

/* ---------- level 1: be the thief ---------- */
function l1(){
  const KEYS = [
    {id:'space', label:'空白鍵', f:420, d:0.11, wide:true},
    {id:'enter', label:'Enter', f:950, d:0.07},
    {id:'a', label:'A', f:2100, d:0.04},
    {id:'p', label:'P', f:3400, d:0.03},
  ];
  const order = shuffle(KEYS.map(k=>k.id)).slice(0,3);
  let round = 0, firstTry = 0, missed = false;
  app.innerHTML = `
    ${lvHead(1, '異常監測室', '小偷是怎麼做到的？你先當一次小偷就知道了。')}
    ${missionCard('question', '任務', '聽三個神秘按鍵的聲音，猜猜每一個是哪個鍵。')}
    <div class="v2-panel">
      <p class="st-h"><span class="st-no">1</span><b>先熟悉聲音</b>　點按鍵聽聽看，每個鍵的聲音都不一樣。</p>
      <div class="keyboard" id="learn">${KEYS.map(k=>`<button class="cap ${k.wide?'wide':''}" data-k="${k.id}">${k.label}</button>`).join('')}</div>
    </div>
    <div class="v2-panel" id="quiz">
      <p class="st-h"><span class="st-no">2</span><b id="rnd">神秘按鍵 1/3</b>　播放聲音，猜猜是哪個鍵。<span class="dots" id="dots" aria-hidden="true"><i></i><i></i><i></i></span></p>
      <div class="mystery">
        <button class="play" id="play" aria-label="播放神秘按鍵">
          <svg viewBox="0 0 24 24"><path d="M7 4l13 8-13 8z" fill="currentColor"/></svg></button>
        <span class="muted small">可以重播</span>
      </div>
      <div class="keyboard" id="answers">${KEYS.map(k=>`<button class="cap ${k.wide?'wide':''}" data-k="${k.id}">${k.label}</button>`).join('')}</div>
    </div>
    ${pico('小提示：空白鍵比較大、比較低沉；位置越靠邊的字母，聲音也會有差。', 'think')}`;
  const byId = id => KEYS.find(k=>k.id===id);
  const ring = k => click(k.f, k.d);
  const dots = [...app.querySelectorAll('#dots i')];
  app.querySelectorAll('#learn .cap').forEach(b=> b.onclick = ()=> ring(byId(b.dataset.k)));
  app.querySelector('#play').onclick = ()=> ring(byId(order[round]));
  app.querySelectorAll('#answers .cap').forEach(b=> b.onclick = async ()=>{
    if(round>=3) return;
    if(b.dataset.k === order[round]){
      if(!missed) firstTry++;
      b.classList.add('right'); ring(byId(b.dataset.k));
      dots[round].classList.add('on');
      round++; missed = false;
      if(round<3){
        setPico('答對了！聲音真的藏著線索。下一題。', 'celebrate');
        await sleep(700);
        app.querySelectorAll('#answers .cap').forEach(x=>x.classList.remove('right','wrong'));
        app.querySelector('#rnd').textContent = `神秘按鍵 ${round+1}/3`;
      } else {
        state.done.l1 = true; renderKeys();
        app.querySelector('#rnd').textContent = '完成！';
        setPico('做得好！', 'wave');
        app.querySelector('#quiz').insertAdjacentHTML('afterend', resultCard('ok', 'celebrate', '任務完成',
          `<div class="big-n"><b>${firstTry}</b><small>/3</small><span>第一次就猜中</span></div>
           <p>你第一次就猜中 ${firstTry}/3 題。人耳都聽得出差別，AI 模型能聽得更細。拿到一把鑰匙了！</p>
           <div class="row"><button class="btn" id="back">回到第一章</button></div>`));
        const card = app.querySelector('.rs-card');
        card.scrollIntoView({behavior: reduce?'auto':'smooth', block:'nearest'});
        app.querySelector('#back').onclick = ()=> go(kbMap);
      }
    } else {
      missed = true; b.classList.add('wrong');
      setPico('不太對，再按一次播放鍵比較看看。', 'warn');
    }
  });
}

/* ---------- decode reveal (shared) ---------- */
function wrongChar(ch,i){
  const pool='qwertyuiopasdfghjklzxcvbnm';
  if(ch===' ') return 'n';
  let c = pool[(pool.indexOf(ch)+5+i)%pool.length];
  return c===ch ? 'x' : c;
}
function guessFor(wrongIdx){ return [...PHRASE].map((ch,i)=> wrongIdx.includes(i) ? wrongChar(ch,i) : ch); }
const show = c => c===' ' ? '␣' : c;
async function reveal(container, guess){
  container.innerHTML = guess.map(()=>`<span class="slot spin">?</span>`).join('');
  const slots = [...container.children];
  const pool = 'abcdefghijklmnopqrstuvwxyz';
  let hits = 0;
  const jobs = slots.map((s,i)=> new Promise(res=>{
    const settle = ()=>{
      const g = guess[i], hit = g===PHRASE[i];
      if(hit) hits++;
      s.textContent = show(g); s.className = 'slot ' + (hit?'hit':'miss');
      playChar(g); res();
    };
    if(reduce){ setTimeout(settle, 60*i); return; }
    const stopAt = 500 + i*220;
    const t0 = performance.now();
    const iv = setInterval(()=>{
      if(performance.now()-t0 >= stopAt){ clearInterval(iv); settle(); return; }
      s.textContent = pool[Math.floor(Math.random()*pool.length)];
    }, 55);
  }));
  await Promise.all(jobs);
  return hits;
}
function targetRow(){ return `<div class="target" aria-hidden="true">${[...PHRASE].map(c=>`<span>${show(c)}</span>`).join('')}</div>`; }

/* ---------- level 2: decode ---------- */
function l2(){
  app.innerHTML = `
    ${lvHead(2, '聲音解碼室', '輸入下面的測試文字。小偷會「聽」你打字，然後試著還原。')}
    ${missionCard('detect', '任務', '輸入測試文字，看小偷能還原幾個字。')}
    <div class="v2-panel">
      <p class="st-h"><span class="st-no">1</span><b>打字給小偷聽</b></p>
      <p>測試文字：<b style="font-size:20px;letter-spacing:.08em">${PHRASE}</b></p>
      <input class="typebox" id="tb" autocomplete="off" autocapitalize="off" autocorrect="off" spellcheck="false" aria-label="輸入測試文字" placeholder="在這裡打字">
      <div class="wave" id="wave" aria-hidden="true"></div>
      <div class="row">
        <button class="btn" id="dec" disabled>讓小偷解碼</button>
        <button class="btn ghost" id="auto">展場模式：自動輸入</button>
      </div>
    </div>
    <div class="v2-panel" id="out" hidden>
      <p class="st-h"><span class="st-no">2</span><b>小偷的解碼結果</b>　<span class="tag">示範資料</span></p>
      <div class="decode" id="slots"></div>
      ${targetRow()}
      <div id="rscard"></div>
      <p class="small muted">正式版這裡接上你們的辨識模組，顯示實測結果並改用實線「實測」標籤。</p>
    </div>
    ${pico('只用指定的測試文字就好，不要輸入真的密碼喔。', 'think')}`;
  const tb = app.querySelector('#tb'), wave = app.querySelector('#wave'), dec = app.querySelector('#dec');
  let prev = '';
  function onType(){
    const v = tb.value;
    if(v.length > prev.length){
      for(const ch of v.slice(prev.length)){
        playChar(ch);
        const bar = document.createElement('i');
        bar.style.height = (ch===' ' ? 54 : 16 + (charSound(ch).f % 30)) + 'px';
        wave.appendChild(bar);
      }
    }
    prev = v;
    const ok = v.toLowerCase() === PHRASE;
    dec.disabled = !ok;
    if(ok) setPico('打好了！按「讓小偷解碼」看看會發生什麼事。', 'wave');
    else if(v.length >= PHRASE.length) setPico(`跟測試文字不一樣喔，請輸入 ${PHRASE}。`, 'warn');
  }
  tb.addEventListener('input', onType);
  app.querySelector('#auto').onclick = async ()=>{
    tb.value=''; prev=''; wave.innerHTML='';
    for(const ch of PHRASE){ tb.value += ch; onType(); await sleep(reduce?20:140); }
  };
  dec.onclick = async ()=>{
    dec.disabled = true; tb.disabled = true;
    const out = app.querySelector('#out'); out.hidden = false;
    out.scrollIntoView({behavior: reduce?'auto':'smooth', block:'start'});
    setPico('小偷正在比對聲音……', 'detect');
    const hits = await reveal(app.querySelector('#slots'), guessFor([3,8]));
    const N = PHRASE.length;
    state.beforeHits = hits; state.done.l2 = true; renderKeys();
    setPico('解碼完成！', 'wave');
    const rs = app.querySelector('#rscard');
    rs.innerHTML = resultCard('ok', 'celebrate', '解碼完成',
      `<div class="big-n"><b>${hits}</b><small>/${N}</small><span>小偷猜中的字</span></div>
       <div class="bar"><div class="track"><div class="fill" data-w="${hits/N*100}"></div></div></div>
       <p>只靠聲音就還原了大半。這是本次測試的結果，不代表所有情境都會一樣。再拿到一把鑰匙！</p>
       <div class="row"><button class="btn" id="back">回到第一章</button></div>`);
    requestAnimationFrame(()=> requestAnimationFrame(()=> rs.querySelectorAll('.fill').forEach(f=> f.style.width = f.dataset.w+'%')));
    app.querySelector('#back').onclick = ()=> go(kbMap);
  };
}

/* ---------- level 3: defense ---------- */
const GEAR_IC = {
  A:'<svg viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M4 9v6h4l5 4V5L8 9H4z"/><path d="M16.5 8.5a5 5 0 0 1 0 7M19 6a8.5 8.5 0 0 1 0 12"/></svg>',
  B:'<svg viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M16 3h5v5M4 20 21 3M21 16v5h-5M15 15l6 6M4 4l5 5"/></svg>',
  C:'<svg viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3 4 6v6c0 5 3.5 8 8 9 4.5-1 8-4 8-9V6l-8-3z"/><path d="m9 12 2 2 4-4"/></svg>',
};
const WARN_IC = '<svg viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3 2.5 20h19L12 3z"/><path d="M12 10v4M12 17.3h.01"/></svg>';
function l3(){
  if(state.beforeHits === null) state.beforeHits = 8;
  const LIMIT = 2;   // 圖書館情境：干擾程度上限（格）
  const GEAR = [
    {id:'A', t:'A 誘餌音', d:'打字時播放干擾聲，蓋過真實按鍵聲。', p:3, n:3, wrong:[0,1,2,3,4,6,7,8,9]},
    {id:'B', t:'B 資訊掩護', d:'打亂小偷可推測的輸入資訊。', p:2, n:1, wrong:[0,2,3,5,7,8]},
    {id:'C', t:'C App 防護', d:'在應用程式端加入防護，需要事先安裝。', p:3, n:1, wrong:[0,1,3,4,6,7,8,9]},
  ];
  // 格數條；limit＝在第幾格後畫出「上限」記號
  const pips = (v,max=3,limit)=> Array.from({length:max},(_,i)=>`<i class="${i<v?'f':''}"></i>${limit && i===limit-1 ? '<u class="lim-mark"></u>' : ''}`).join('');
  const limitStrip = `<div class="lim" role="note">
      <span class="lim-ic">${WARN_IC}</span>
      <div class="lim-t"><b>限制條件</b><span>干擾程度不能超過 2 格，不然會吵到別人。</span></div>
      <span class="lim-side"><span class="lim-meter" aria-hidden="true"><i class="f"></i><i class="f"></i><i></i></span><small>上限 2 格</small></span>
    </div>`;
  app.innerHTML = `
    ${lvHead(3, '保險箱攻防戰', '選一個防禦裝備，用同樣的測試文字再測一次。')}
    ${missionCard('question', '情境', '你在圖書館登入公司系統。', limitStrip)}
    <p class="st-h st-plain"><span class="st-no">1</span><b>選擇裝備</b></p>
    <div class="gear" id="gear">${GEAR.map(g=>`
      <button type="button" class="gear-card" data-g="${g.id}" aria-pressed="false">
        <span class="g-ic">${GEAR_IC[g.id]}</span>
        <span class="g-main">
          <span class="gt">${g.t}</span>
          <span class="g-d">${g.d}</span>
          <span class="meter"><span>防護</span><span class="pips" aria-hidden="true">${pips(g.p)}</span></span>
          <span class="meter noise"><span>干擾</span><span class="pips" aria-hidden="true">${pips(g.n, 3, LIMIT)}</span></span>
        </span>
        <span class="g-flag ok" hidden>已裝備</span><span class="g-flag no" hidden>超過限制</span>
      </button>`).join('')}</div>
    <section id="out" hidden>
      <div class="v2-panel" id="dpanel">
        <p class="st-h"><span class="st-no">2</span><b>防禦後再測一次</b>　<span class="tag">示範資料</span></p>
        <div class="decode" id="slots"></div>
        ${targetRow()}
        <p class="small muted">同一段文字、同一種測試方式，前後才能比較。正式版請附上資料來源與評估指標。</p>
      </div>
      <div id="rscard"></div>
    </section>
    ${pico('選擇防護裝備，再用同樣的方式測試，才能比較差異！', 'shield')}`;
  let busy = false;
  const out = app.querySelector('#out'), dpanel = app.querySelector('#dpanel'), rscard = app.querySelector('#rscard');
  const cards = [...app.querySelectorAll('.gear-card')];
  const mark = (b, st)=>{   // st: 'bad'｜'picked'｜null
    cards.forEach(x=>{ x.classList.remove('bad','picked'); x.setAttribute('aria-pressed','false'); x.querySelector('.g-flag.ok').hidden = true; x.querySelector('.g-flag.no').hidden = true; });
    if(!st) return;
    void b.offsetWidth;
    b.classList.add(st);
    if(st==='picked'){ b.setAttribute('aria-pressed','true'); b.querySelector('.g-flag.ok').hidden = false; }
    else b.querySelector('.g-flag.no').hidden = false;
  };
  const side = (label, n, N, cls)=> `<div class="vs-col ${cls}"><span class="vs-l">${label}</span>
      <div class="vs-n"><span class="vs-k">猜中字數</span><b>${n}</b><small>/${N}</small></div>
      <div class="bar"><div class="track"><div class="fill" data-w="${n/N*100}"></div></div></div></div>`;
  cards.forEach(b=> b.onclick = async ()=>{
    if(busy) return;
    const g = GEAR.find(x=>x.id===b.dataset.g);
    if(g.n > LIMIT){
      // 被限制擋下：留在同一頁，直接改選別的裝備；沒有前後數字、不給鑰匙
      mark(b, 'bad');
      for(let i=0;i<6;i++){ setTimeout(()=>click(600+Math.random()*2500,0.04,0.5), i*70); }
      out.hidden = false; dpanel.hidden = true;
      rscard.innerHTML = resultCard('warn', 'warn', '被限制擋下了',
        `<p>${g.t}的干擾是 ${g.n} 格，超過上限 ${LIMIT} 格，所以不能用。</p>
         <p class="small muted">換一個裝備試試，直接點上面的別張卡片。</p>`);
      setPico('防護很強，但整間圖書館都在瞪你了。干擾超過限制，換一個試試。', 'warn');
      rscard.scrollIntoView({behavior: reduce?'auto':'smooth', block:'nearest'});
      return;
    }
    busy = true; mark(b, 'picked'); state.gear = g.t;
    out.hidden = false; dpanel.hidden = false; rscard.innerHTML = '';
    out.scrollIntoView({behavior: reduce?'auto':'smooth', block:'start'});
    setPico(`裝上 ${g.t}，小偷再聽一次……`, 'detect');
    const hits = await reveal(app.querySelector('#slots'), guessFor(g.wrong));
    const N = PHRASE.length, before = state.beforeHits, drop = before - hits;
    state.done.l3 = true; renderKeys();
    const good = drop > 0;   // 照實顯示：沒有下降就不慶祝
    rscard.innerHTML = resultCard(good ? 'ok' : 'warn', good ? 'celebrate' : 'warn', good ? '過關！小偷猜中的字變少了' : '這次沒有明顯下降',
      `<span class="tag">示範資料</span>
       <div class="vs">${side('防禦前', before, N, 'before')}<span class="vs-ar" aria-hidden="true">→</span>${side(`防禦後（${g.t}）`, hits, N, 'after')}</div>
       ${good ? `<p class="delta">少猜中 ${drop} 個字</p>` : ''}
       <div class="row"><button class="btn" id="back">回到辦公室</button><button class="btn ghost" id="again">換個裝備</button></div>`);
    requestAnimationFrame(()=> requestAnimationFrame(()=> rscard.querySelectorAll('.fill').forEach(f=> f.style.width = f.dataset.w+'%')));
    setPico(good ? `小偷從 ${before} 個字降到 ${hits} 個字。如果效果不明顯，也要照實顯示喔。第一章完成！` : '這次的示範沒有明顯下降，照實告訴你。第一章完成！', good ? 'wave' : 'think');
    app.querySelector('#back').onclick = ()=> go(office);
    app.querySelector('#again').onclick = ()=> go(l3);
  });
}

/* ---------- ending ---------- */
function ending(){
  app.innerHTML = `
    <div class="badge"><img src="${picoSrc("celebrate")}" alt=""></div>
    <h1 style="text-align:center">守護者徽章</h1>
    <p class="lead" style="text-align:center">保險箱守住了。</p>
    <div class="v2-panel">
      <p><b>你剛剛學到</b></p>
      <ul class="learn">
        <li>不同按鍵的聲音不一樣，連人耳都分得出來。</li>
        <li>小偷只靠聲音，就能還原你打的大部分內容（示範：${state.beforeHits ?? 8}/${PHRASE.length}）。</li>
        <li>你選了 ${state.gear ?? '防禦裝備'}，並在相同條件下比較了防禦前後的差異。</li>
        <li>防護要配合情境：太吵的方法，在圖書館就不能用。</li>
        <li>看不到螢幕，也看得出你在做什麼：網頁行為本身就是隱私。</li>
        <li>你在辦公室找到了 ${state.found.size}/${SPOTS.length} 個洩漏點。</li>
      </ul>
    </div>
    ${pico('看不見的威脅，不代表不存在。你已經學會怎麼發現並降低風險了！', 'shield')}
    <div class="row"><button class="btn" id="re">重新挑戰</button></div>`;
  app.querySelector('#re').onclick = ()=>{ state.done={l1:false,l2:false,l3:false,w1:false}; state.beforeHits=null; state.gear=null; state.found=new Set(); state.lastFind=0; go(start); };
}

function shuffle(a){ for(let i=a.length-1;i>0;i--){ const j=Math.floor(Math.random()*(i+1)); [a[i],a[j]]=[a[j],a[i]]; } return a; }

let booted = false;
function maybeBoot(){
  const panel = document.getElementById('panel-game');
  if(booted || !panel || !panel.classList.contains('active')) return;
  booted = true; renderKeys(); start();
}
window.addEventListener('hashchange', maybeBoot);
maybeBoot();
})();
