/* Follow a person's activity through a complete leak story. */
const journey={step:0,caseIndex:0,protected:false,helpOpen:false};
const PROGRESS_KEY='piko-cafe-progress-v3';
let progressReady=false;
const JOURNEYS={
 sound:{verb:'打字時，誰可能聽見？',short:'打字與收音',icon:'♪',cases:[
  {name:'在咖啡廳回覆訊息',opening:'你正在回覆一則訊息。你沒有把文字傳給旁人，但按鍵的聲音仍會離開你的座位。',steps:[['你正在做什麼','回覆訊息','你按下鍵盤，準備把一句話傳給朋友。'],['什麼訊號流出去','按鍵的聲音','按鍵聲可能帶有可供辨識的差異。這一刻流出去的是聲音。'],['誰能取得線索','取得錄音的一方','附近的手機或其他麥克風，若正在收音，就可能錄到這段聲音。'],['可能推測到什麼','部分輸入內容','取得可用錄音、並具備適當辨識條件後，分析者可能推測你打了哪些字。']],condition:'需要可用的錄音及適當辨識條件；場景裡的手機不代表已經有人惡意竊聽。',action:'試著停止不必要的收音',after:'你先確認收音用途，並停止不需要的錄音。若分析者無法取得錄音，這條路徑就缺少了資料來源。',source:'keyboard',related:['keyboard','phone'],points:[[690,580],[690,410],[555,635],[1390,310]],labels:['你在打字','按鍵聲傳出','可能被收音','分析者示意'],path:'M690 580L690 410L555 635L1390 310'},
  {name:'一邊開會，一邊打字',opening:'這次，你正在進行線上會議。人不在隔壁，聲音仍可能經過會議的麥克風傳到另一端。',steps:[['你正在做什麼','會議中輸入文字','你一邊開著會議麥克風，一邊在另一個視窗打字。'],['什麼訊號流出去','收音裡的按鍵聲','麥克風可能把鍵盤聲和人聲一起收進會議音訊。'],['誰能取得線索','能取得會議音訊的一方','分析者必須先能取得相關音訊，才有資料可供後續辨識。'],['可能推測到什麼','部分輸入內容','具備相應訓練與辨識條件時，遠端取得的按鍵聲也可能提供線索。']],condition:'需要麥克風確實收進按鍵聲，且分析者能取得可用音訊；不是任何會議都能還原文字。',action:'試著關閉不需要的會議收音',after:'你在不需要發言時關閉麥克風。示範中的這條收音路徑中斷了；仍要留意其他可能的錄音來源。',source:'keyboard',related:['keyboard','laptop'],points:[[690,580],[690,410],[410,500],[1390,310]],labels:['會議中打字','按鍵聲混入','會議收音','遠端分析示意'],path:'M690 580L690 410L410 500L1390 310'}],research:'https://arxiv.org/abs/2308.01074'},
 reflection:{verb:'你在看畫面，誰可能看見反光？',short:'看畫面與反光',icon:'◇',cases:[
  {name:'雨夜裡查看文件',opening:'你以為螢幕背對旁人就足夠了。天色變暗時，玻璃上的反光卻可能多出另一份畫面。',steps:[['你正在做什麼','查看螢幕文件','你在座位上打開一份文件，螢幕持續發出光。'],['什麼訊號流出去','形成反射的光','在合適角度與亮度下，畫面的光可能映在玻璃等反光面上。'],['誰能取得線索','能拍到清晰反射的一方','觀察者需要合適的視線、角度與設備，才可能拍到可用的反射影像。'],['可能推測到什麼','部分可見畫面','若影像條件足夠，反射中的文字或畫面內容可能被讀取。']],condition:'需要能形成可用影像的反光面、角度、亮度與觀測設備。此處是反射路徑示意。',action:'試著調整螢幕角度',after:'你把螢幕轉離這個反光方向。示範中的反射路徑被切開；調整後仍應確認其他表面是否映出畫面。',source:'monitor',related:['monitor','window'],points:[[1000,360],[335,260],[170,95],[1390,310]],labels:['你在看文件','光映在玻璃','可能被拍到','讀取影像示意'],path:'M1000 360L335 260L170 95L1390 310'},
  {name:'桌邊的亮面物品',opening:'把目光從窗戶移回桌面。若桌上的亮面物品形成清晰反射，也可能成為另一個觀測角度。',steps:[['你正在做什麼','繼續查看文件','螢幕上的內容仍然相同，變的是光線經過的路徑。'],['什麼訊號流出去','亮面上的反射影像','亮面杯具等物品，在合適條件下可能映出畫面。桌邊標記是情境示意。'],['誰能取得線索','能拍到反射的一方','觀察者仍需要適當角度與設備；不是看到任意一個杯子就能讀出文字。'],['可能推測到什麼','部分可見畫面','反射清晰度足夠時，畫面上的資訊才可能被辨讀。']],condition:'物品必須能形成可用的反射影像；這個情境不代表圖中的咖啡杯一定能被用來讀取文字。',action:'試著移開反光物品',after:'你把示範中的反光物移離螢幕前方。這條光線路徑消失了；接著可以再看看窗戶和其他反光面。',source:'monitor',related:['monitor','window'],points:[[1000,360],[570,515],[775,280],[1390,310]],labels:['你在看文件','亮面反射示意','拍攝角度示意','讀取影像示意'],path:'M1000 360L570 515L775 280L1390 310'}],research:'https://kodu.ut.ee/~unruh/publications/backes08compromising.html'},
 resource:{verb:'網站換了，什麼節奏跟著變？',short:'瀏覽與活動節奏',icon:'▥',cases:[
  {name:'從搜尋切到影音',opening:'你先查資料，再打開影片。畫面未必被看見，但裝置忙碌與等待的節奏，可能跟著改變。',steps:[['你正在做什麼','切換使用的網站','你從查資料切換到觀看影片，裝置執行的工作也變了。'],['什麼訊號流出去','資源使用的變化','CPU、記憶體等資源的變化，可能呈現不同活動的模式。'],['誰能取得線索','能取得相關測量的一方','分析者必須有方法在裝置或瀏覽器環境取得相關訊號，例如可執行的測量程式。'],['可能推測到什麼','正在進行的活動類型','比對訊號模式後，可能推測你正在搜尋、看影片或使用某類網站。']],condition:'需要先有取得相關測量的途徑。僅僅坐在你旁邊，並不能直接讀取你的 CPU 或記憶體訊號。',action:'模擬加入資源掩護',after:'示範中加入了不規律的活動，原本的節奏比較不清楚。實際效果要靠前後測試比較，不保證完全無法辨識。',source:'laptop',related:['laptop'],points:[[410,505],[655,310],[1015,140],[1390,310]],labels:['你切換網站','資源節奏變化','取得測量示意','比對活動示意'],path:'M410 505L655 310L1015 140L1390 310'},
  {name:'從聊天切到視訊會議',opening:'你打開會議，下午的活動節奏就變了。這一次想保護的，是別人可能推測到的使用行為。',steps:[['你正在做什麼','從聊天切換到會議','你開始使用不同的功能，裝置要處理的工作也跟著改變。'],['什麼訊號流出去','一段活動的節奏','持續忙碌或間歇工作的模式，可能讓不同活動呈現可供比對的差異。'],['誰能取得線索','能取得相關測量的一方','仍須先能測量這些訊號；這不是從咖啡廳遠處無線讀取硬體的能力。'],['可能推測到什麼','活動類型與時間','在適當條件下，分析者可能推測你何時切換活動。這類線索不等於會議的談話內容。']],condition:'這裡示範的是活動模式推測；需要取得可用測量，並有適當的比對資料。',action:'模擬打亂可辨識的節奏',after:'示範加入掩護活動，讓模式較難直接比對。是否有效，仍需要使用相同條件進行前後測試。',source:'laptop',related:['laptop'],points:[[410,505],[655,310],[1015,140],[1390,310]],labels:['你開始開會','活動節奏變化','取得測量示意','推測時間示意'],path:'M410 505L655 310L1015 140L1390 310'}],research:'https://www.usenix.org/conference/usenixsecurity19/presentation/shusterman'}
};
Object.assign(LENSES.sound,{description:'跟著一次打字行為，看聲音如何被收錄、又可能洩漏什麼。'});
Object.assign(LENSES.reflection,{description:'跟著畫面的光，看看反射如何把內容帶到另一個觀測角度。'});
Object.assign(LENSES.resource,{description:'從使用行為追蹤資源節奏，分清楚誰先取得了什麼訊號。'});
const EVIDENCE={
 keyboard:{title:'你在打字，聲音會去哪裡？',scene:'你在回覆訊息。文字還在自己的螢幕上，按鍵聲卻已經傳出去了。',signal:'按鍵聲的差異',inference:'在取得可用錄音與適當辨識條件後，可能推測部分輸入內容。',action:'先確認附近或會議中是否有不必要的收音，再體驗第一章的防護比較。',lens:'sound'},
 phone:{title:'這隻手機，正在替誰收音？',scene:'你注意到桌邊的裝置。先確認它的用途和收音權限，不急著判定誰是小偷。',signal:'可能收錄的環境聲與按鍵聲',inference:'分析者必須先取得可用的錄音，才有資料可供辨識。',action:'確認不需要的麥克風權限與錄音已關閉，避免把敏感輸入暴露在收音範圍。',lens:'sound'},
 laptop:{title:'你換了網站，節奏也跟著換了。',scene:'你剛從搜尋資料切到影片。裝置的工作變了，資源使用的節奏也可能不同。',signal:'資源使用隨時間的變化',inference:'能取得相關測量的一方，可能推測活動類型；不是坐在旁邊就能讀取硬體訊號。',action:'先看資源視角的完整路徑，再到第二章比對網站的訊號。',lens:'resource'},
 window:{title:'玻璃上，會不會多了一份畫面？',scene:'你看著文件時，也看看玻璃。重點是螢幕方向、反射角度，以及外面可能看見的內容。',signal:'畫面形成的反射影像',inference:'若反射與觀測條件足夠，可能辨讀出部分可見資訊。',action:'調整螢幕方向，並從其他角度確認反光面有沒有映出內容。',lens:'reflection'},
 monitor:{title:'顯示畫面時，還會留下什麼訊號？',scene:'你在外接螢幕上查看文件。除了可見的光，螢幕和線材運作也涉及電磁訊號。',signal:'螢幕與線材運作的電磁輻射',inference:'需要專門設備與合適條件，才可能嘗試還原畫面；與拍攝反光是不同途徑。',action:'機密場所可依需求採用電磁屏蔽設備與線材；也可以另外檢查畫面的光學反射。',lens:'reflection'},
 keypad:{title:'你離開之後，按鍵還記得什麼？',scene:'你剛按完門禁。手離開了，按鍵上仍可能短暫留下溫度差。',signal:'觸碰後的熱殘留',inference:'需要適當的熱像設備、時機和條件，才可能推測曾觸碰的按鍵。',action:'依場域條件考慮卡片或其他驗證方式；不要把熱殘留當成完整密碼必然外洩。'},
 charger:{title:'充電時，裝置忙碌的節奏會洩漏嗎？',scene:'你替筆電接上電源。充電設備是否可信，也是這個座位需要留意的一部分。',signal:'裝置耗電隨活動產生的變化',inference:'能量測可用電流訊號、且具備適當分析條件的一方，才可能推測部分活動。',action:'優先使用可信的充電器與線材，再繼續你的工作。'}
};
function saveProgress(){
 if(!progressReady)return;
 try{localStorage.setItem(PROGRESS_KEY,JSON.stringify({v:3,done:state.done,found:[...state.found],beforeHits:state.beforeHits,gear:state.gear,bonus:[...extra.bonus]}));}catch{}
}
function readProgress(){
 try{const p=JSON.parse(localStorage.getItem(PROGRESS_KEY)||'null');if(!p||p.v!==3)return null;
 const found=Array.isArray(p.found)?p.found.filter(id=>SPOTS.some(s=>s.id===id)):[];
 const done=Object.fromEntries(['l1','l2','l3','w1'].map(k=>[k,p.done?.[k]===true]));
 if(!done.l1)done.l2=done.l3=false;if(!done.l2)done.l3=false;
 if(!found.includes('keyboard'))done.l1=done.l2=done.l3=false;if(!found.includes('laptop'))done.w1=false;
 const bonus=Array.isArray(p.bonus)?p.bonus.filter(id=>sideCases.some(c=>c.id===id)):[];
 if(!found.length&&!Object.values(done).some(Boolean)&&!bonus.length)return null;
 return{found:[...new Set(found)],done,bonus:[...new Set(bonus)],beforeHits:Number.isInteger(p.beforeHits)&&p.beforeHits>=0&&p.beforeHits<=10?p.beforeHits:null,gear:['A 誘餌音','B 資訊掩護','C App 防護'].includes(p.gear)?p.gear:null};
 }catch{return null;}
}
function restoreProgress(p){state.done={...p.done};state.found=new Set(p.found);state.beforeHits=p.beforeHits;state.gear=p.gear;extra.bonus=new Set(p.bonus);lastKeyCount=Object.values(state.done).filter(Boolean).length;}
function clearProgress(){state.done={l1:false,l2:false,l3:false,w1:false};state.found=new Set();state.beforeHits=null;state.gear=null;state.lastFind=0;extra.bonus.clear();extra.lens='normal';journey.step=0;journey.caseIndex=0;journey.protected=false;try{localStorage.removeItem(PROGRESS_KEY);}catch{}}
let lastKeyCount=Object.values(state.done).filter(Boolean).length;
const previousRenderKeys=renderKeys;
renderKeys=function(){previousRenderKeys();const n=Object.values(state.done).filter(Boolean).length;if(n>lastKeyCount)toast(`第 ${n} 把鑰匙拿到了！已完成的進度會保留。`);lastKeyCount=n;saveProgress();};
const previousStart=start;
start=function(){previousStart();const saved=readProgress();progressReady=true;const originalGo=app.querySelector('#go').onclick;
 app.querySelector('#go').onclick=()=>{clearProgress();originalGo();};
 app.querySelector('.title-summary').innerHTML='第一次玩也沒關係。皮可會陪你追蹤資訊怎麼流出去，<br>再一起試著保護它。可以慢慢探索，沒有倒數計時。';
 if(saved){const b=document.createElement('button');b.id='resume';b.className='btn title-go resume-go';b.type='button';b.textContent='繼續上次的探索';b.onclick=()=>{restoreProgress(saved);ac();go(office);};app.querySelector('#go').before(b);app.querySelector('#go').textContent='從頭再玩';app.querySelector('#go').classList.add('restart-go');}
};
function flowDescription(){return JOURNEYS[extra.lens]?.cases[journey.caseIndex]||null;}
function pinHtml(point,i,text){return `<span class="flow-pin ${i===journey.step?'current':''} ${journey.protected?'protected-pin':''}" style="left:${Math.max(7,Math.min(88,point[0]/1672*100))}%;top:${Math.max(9,Math.min(79,point[1]/941*100))}%"><b>${i+1}</b><span>${text}</span></span>`;}
const earlierUpdateLens=updateLens;
updateLens=function(value,keep=false){
 if(!LENSES[value])return;
 const active=document.activeElement;
 const previousFocus=active?.closest?.('.journey-panel')?(active.id?'#'+active.id:active.dataset.step!==undefined?'[data-step="'+active.dataset.step+'"]':active.dataset.context!==undefined?'[data-context="'+active.dataset.context+'"]':null):null;
 if(value!==extra.lens&&!keep){journey.step=0;journey.caseIndex=0;journey.protected=false;}
 const scene=app.querySelector('.cafe-scene');if(!scene)return;
 earlierUpdateLens(value);
 app.querySelector('.journey-panel')?.remove();scene.querySelector('.flow-pins')?.remove();scene.classList.remove('route-protected');
 const c=flowDescription();
 const section=document.createElement('section');section.className='journey-panel';section.setAttribute('aria-label','情境引導');
 if(!c){section.innerHTML=`<div class="journey-welcome"><span class="journey-mascot">${PICO}</span><div><h3>先從你正在做的事開始看。</h3><p>選一個視角，跟著「行為、訊號、取得方式、可能洩漏的資訊」看完一條路徑。場景中的物件都可以慢慢調查。</p><div class="welcome-actions"><button type="button" class="btn" id="guided-lens">皮可帶我看一次</button><button type="button" class="btn ghost" id="free-hint">給我一個探索方向</button></div></div></div>`;}
 else{
  const steps=c.steps,step=steps[journey.step];
  section.innerHTML=`<div class="journey-head"><div><span class="eyebrow">${JOURNEYS[value].icon} ${JOURNEYS[value].verb}</span><h3>${c.name}</h3></div><span class="journey-mode">${journey.protected?'保護後的情境':'觀察中的情境'}</span></div><div class="context-options" role="group" aria-label="切換情境">${JOURNEYS[value].cases.map((x,i)=>`<button type="button" data-context="${i}" aria-pressed="${i===journey.caseIndex}">${x.name}</button>`).join('')}</div><p class="journey-opening">${c.opening}</p><ol class="journey-steps">${steps.map((x,i)=>`<li><button type="button" data-step="${i}" ${i===journey.step?'aria-current="step"':''}><b>${i+1}</b><span>${x[0]}<strong>${x[1]}</strong></span></button></li>`).join('')}</ol><div class="journey-detail" role="status" aria-live="polite"><span class="step-count">${journey.step+1} / 4</span><div><h4>${journey.protected?'改變情境之後':step[1]}</h4><p>${journey.protected?c.after:step[2]}</p></div></div><div class="journey-controls"><button type="button" class="btn ghost" id="journey-back" ${journey.step===0?'disabled':''}>上一步</button><button type="button" class="btn" id="journey-next">${journey.step===3?'回到第一步':'下一步'}</button><button type="button" class="btn protect-action ${journey.protected?'is-protected':''}" id="journey-protect" aria-pressed="${journey.protected}">${journey.protected?'看原本的情境':c.action}</button></div><details class="conditions"><summary>什麼條件下，這條路徑才可能成立？</summary><p>${c.condition}</p><a href="${JOURNEYS[value].research}" target="_blank" rel="noopener noreferrer">查看相關研究</a></details>`;
  const layer=scene.querySelector('.lens-layer');
  layer.innerHTML=`<defs><marker id="flow-arrow" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" markerHeight="7" orient="auto"><path d="M0 0L10 5L0 10Z" fill="${journey.protected?'#b1e1c0':'#ffdb93'}"/></marker></defs><path class="journey-path ${journey.protected?'interrupted':''}" d="${c.path}" marker-mid="url(#flow-arrow)" marker-end="url(#flow-arrow)"/>${c.points.map((p,i)=>`<g class="path-node ${i===journey.step?'active':''}"><rect x="${p[0]-17}" y="${p[1]-17}" width="34" height="34"/><text x="${p[0]}" y="${p[1]+8}" text-anchor="middle">${i+1}</text></g>`).join('')}${journey.protected?`<g class="path-shield" transform="translate(${c.points[2][0]-27},${c.points[2][1]-32})"><path d="M0 0H54V30L27 58 0 30Z"/><path d="M12 25l10 10 22-22"/></g>`:''}`;
  const pins=document.createElement('div');pins.className='flow-pins';pins.setAttribute('aria-hidden','true');pins.innerHTML=c.points.map((p,i)=>pinHtml(p,i,c.labels[i])).join('');scene.appendChild(pins);
  scene.classList.toggle('route-protected',journey.protected);
 }
 app.querySelector('.scene-box').after(section);
 section.querySelectorAll('[data-context]').forEach(b=>b.onclick=()=>{journey.caseIndex=Number(b.dataset.context);journey.step=0;journey.protected=false;updateLens(value,true);});
 section.querySelectorAll('[data-step]').forEach(b=>b.onclick=()=>{journey.step=Number(b.dataset.step);updateLens(value,true);});
 const back=section.querySelector('#journey-back'),next=section.querySelector('#journey-next'),protect=section.querySelector('#journey-protect');
 if(back)back.onclick=()=>{journey.step=Math.max(0,journey.step-1);updateLens(value,true);};
 if(next)next.onclick=()=>{journey.step=(journey.step+1)%4;updateLens(value,true);};
 if(protect)protect.onclick=()=>{journey.protected=!journey.protected;journey.step=3;updateLens(value,true);};
 section.querySelector('#guided-lens')?.addEventListener('click',()=>{journey.caseIndex=0;journey.step=0;journey.protected=false;updateLens('sound');setPico('先看你正在做什麼，再按「下一步」，一起追蹤聲音怎麼離開座位。');});
 section.querySelector('#free-hint')?.addEventListener('click',hintDirection);
 if(previousFocus){const target=section.querySelector(previousFocus);if(target&&!target.disabled)target.focus();else section.querySelector('#journey-next')?.focus();}
};
function hintDirection(){const next=SPOTS.find(s=>!state.found.has(s.id));if(!next){setPico('七個線索已經齊了。右邊的「接下來可以做」會帶你繼續主線。');return;}app.querySelectorAll('.hs.hint').forEach(n=>n.classList.remove('hint'));app.querySelector(`.hs[data-s="${next.id}"]`)?.classList.add('hint');setPico(next.id==='keyboard'?'想像你現在正在回覆訊息。試著找找：除了文字，還有什麼會離開這個座位？':'這次可以觀察'+next.hint+'。想想它參與了哪一段行為或洩漏路徑。');}
function nextAction(){
 if(!state.found.has('keyboard'))return{label:'帶我找第一條路徑',note:'從回覆訊息這件小事開始。不必先找齊七個物件。',run:()=>{updateLens('sound');hintDirection();}};
 if(!state.done.l1)return{label:'先聽一題按鍵聲',note:'可以重播，也有聲音描述。不計時，答錯可以再試。',run:()=>go(l1)};
 if(!state.done.l2)return{label:'看看聲音怎麼還原文字',note:'只用 hello pico 這段測試文字，也可以自動輸入。',run:()=>go(l2)};
 if(!state.done.l3)return{label:'試一次安靜的防護',note:'比較相同文字的防護前後。干擾限制仍是兩格。',run:()=>go(l3)};
 if(!state.found.has('laptop'))return{label:'觀察切換網站的節奏',note:'接著看活動行為可能留下什麼線索。',run:()=>{updateLens('resource');setPico('看看左邊的筆電。這次要找的是網站活動的節奏，不是別人在遠處直接讀取硬體。');}};
 if(!state.done.w1)return{label:'比對三段網站訊號',note:'猜錯也能繼續，重點是看懂不同活動的模式。',run:()=>go(webRoom)};
 return{label:'打開閣樓保險箱',note:'四把鑰匙都到手了。其他線索和委託隨時能回來逛。',run:()=>go(ending)};
}
const previousOffice=office;
office=function(){previousOffice();
 const toolbar=app.querySelector('.lens-toolbar');
 toolbar.querySelectorAll('[data-lens-choice]').forEach(b=>{const id=b.dataset.lensChoice;if(id==='normal'){b.setAttribute('aria-label','一般觀察，返回自由探索');return;}b.innerHTML=`<span>${JOURNEYS[id].icon}</span><span class="lens-title">${LENSES[id].label}<small>${JOURNEYS[id].short}</small></span>`;});
 const board=app.querySelector('.quest-board'),a=nextAction();
 const recommend=document.createElement('div');recommend.className='next-recommendation';recommend.innerHTML=`<span>接下來可以做</span><button class="btn" id="continue-main" type="button">${a.label}</button><p>${a.note}</p><small>已拿到的鑰匙和線索會自動保存。</small>`;board.querySelector('.board-head').after(recommend);recommend.querySelector('button').onclick=a.run;
 const chips=board.querySelector('.chips');chips.insertAdjacentHTML('beforebegin','<p class="optional-heading">或自己選擇探索順序</p>');
 board.querySelector('.board-hint').innerHTML='<b>可以慢慢來。</b><p>三個委託是自由探索，不影響四把鑰匙。回到現場或重新開啟，都能繼續已保存的進度。</p>';
 toolbar.insertAdjacentHTML('afterbegin','<div class="lens-intro"><span>選擇你想觀察的情境</span><button type="button" id="how-to-play">怎麼玩</button></div>');
 toolbar.querySelector('#how-to-play').onclick=()=>{dialog('讓皮可陪你走一遍',`<ol class="help-steps"><li><b>先選一個視角</b><p>從打字、看文件或切換網站的行為開始。</p></li><li><b>跟著訊號看完整路徑</b><p>畫面上的標記對應下方四步。按「下一步」就能慢慢看。</p></li><li><b>改變一次情境</b><p>試試保護按鈕，看看訊號流向和可能外洩的資訊有什麼變化。</p></li></ol><p class="muted">主線不用等七個物件全找齊。右側「接下來可以做」會帶你繼續。</p>`);};
 saveProgress();
};
const previousOpenSpot=openSpot;
openSpot=function(id){const fresh=!state.found.has(id);previousOpenSpot(id);const sp=SPOTS.find(s=>s.id===id),e=EVIDENCE[id],sheet=sheetWrap.querySelector('.sheet');if(!e)return;
 sheet.querySelector('h3').textContent=e.title;
 sheet.querySelector('.evidence-banner').innerHTML=`<span>${fresh?'線索已收進筆記':'回顧已發現的線索'}</span><span>${state.found.size} / 7</span>`;
 sheet.querySelector('dl').outerHTML=`<div class="evidence-story"><p class="evidence-context">${e.scene}</p><div class="evidence-flow"><span><small>這次流出去的是</small><b>${e.signal}</b></span><span><small>可能洩漏的是</small><b>${e.inference}</b></span></div><div class="practical-action"><b>你可以先做什麼？</b><p>${e.action}</p></div><details class="conditions"><summary>想再了解這個原理</summary><p>${sp.what}</p><p>${sp.how}</p><p>${sp.fix}</p>${id==='monitor'?'<p>光學反射與電磁輻射是不同攻擊途徑；反射視角只示範光線的流向。</p>':''}</details></div>`;
 const close=sheet.querySelector('#close');close.textContent='回到現場繼續觀察';
 if(e.lens){const b=document.createElement('button');b.type='button';b.className='btn ghost';b.textContent=id==='monitor'?'另外看看光的反射路徑':'追蹤完整的洩漏路徑';b.onclick=()=>{closeSheet(true);if(hintTimer){clearInterval(hintTimer);hintTimer=null;}office();journey.caseIndex=0;journey.step=0;journey.protected=false;updateLens(e.lens);renderKeys();app.querySelector('#journey-next')?.focus();};sheet.querySelector('.row').prepend(b);}
 saveProgress();
};
const previousJournal=journal;
journal=function(){previousJournal();sheetWrap.querySelector('.journal-list').innerHTML=SPOTS.filter(s=>state.found.has(s.id)).map(s=>{const e=EVIDENCE[s.id];return `<article><span class="entry-mark">◇</span><div><h4>${e.title}</h4><p>${e.scene}</p><small>訊號：${e.signal}</small><p>${e.inference}</p><small>可以先做：${e.action}</small></div></article>`;}).join('')||'<p class="journal-empty">還沒有記錄。先從你正在做的事，找出一條可能的洩漏路徑。</p>';};
sheetWrap.addEventListener('click',()=>saveProgress());
const previousEnhanceRoom=enhanceRoom;
enhanceRoom=function(kind){previousEnhanceRoom(kind);
 const nav=document.createElement('div');nav.className='room-navigation';nav.innerHTML='<button class="btn ghost" type="button" id="return-cafe">回到現場</button><span>已拿到的鑰匙會保留；本輪題目可重新開始。</span>';app.querySelector('.room-ribbon').after(nav);nav.querySelector('button').onclick=()=>go(office);
 if(kind==='l1'){
  const learn=app.querySelector('#learn');learn.insertAdjacentHTML('beforebegin','<div class="sound-access"><button type="button" class="btn ghost" id="visual-sound" aria-pressed="false">改看聲音描述</button><span>聽不清楚、或不方便開聲音，都可以用描述比對。</span></div><p id="sound-caption" class="sound-caption" role="status">先點範例按鍵熟悉聲音，再播放題目的聲音。</p>');
  const b=app.querySelector('#visual-sound');b.setAttribute('aria-pressed',String(!!window.__PIKO_VISUAL_AUDIO__));b.textContent=window.__PIKO_VISUAL_AUDIO__?'聲音描述：開':'改看聲音描述';b.onclick=()=>{window.__PIKO_VISUAL_AUDIO__=!window.__PIKO_VISUAL_AUDIO__;b.setAttribute('aria-pressed',String(window.__PIKO_VISUAL_AUDIO__));b.textContent=window.__PIKO_VISUAL_AUDIO__?'聲音描述：開':'改看聲音描述';};
 }
 if(kind==='l2'){const tb=app.querySelector('#tb');const auto=app.querySelector('#auto');auto.textContent='不方便打字？幫我自動輸入';tb.setAttribute('placeholder','請輸入 hello pico');}
 if(kind==='l3'){setPico('這裡要顧到旁邊的客人：干擾最多兩格。選到太吵的裝備也沒關係，可以換一個再試。');}
};
const previousSoundToggle=document.getElementById('sound-toggle').onclick;
document.getElementById('sound-toggle').onclick=function(){previousSoundToggle.call(this);const caption=app.querySelector('#sound-caption');if(caption)caption.textContent=muted?'音效目前關閉。你可以重新開啟音效，或按「改看聲音描述」。':'音效已開啟。可以重播，或搭配聲音描述比對。';};
const beforeHumanReset=ending;
ending=function(){beforeHumanReset();const reset=app.querySelector('#re').onclick;app.querySelector('#re').onclick=()=>{clearProgress();lastKeyCount=0;reset();};saveProgress();};
if(window.__PIKO_TEST__)window.__PIKO_HUMAN__={journey,JOURNEYS,EVIDENCE,readProgress,restoreProgress,saveProgress,clearProgress,PROGRESS_KEY};
