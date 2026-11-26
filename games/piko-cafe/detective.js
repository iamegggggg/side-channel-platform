/* A local, fictional incident opens the investigation. No typed text is persisted. */
const incident={app:'message',drafts:{message:'',video:'',web:''},record:null,pending:false,timer:null};
const DESKTOP_APPS={message:{name:'訊息',window:'訊息 · 和小安的對話',verb:'傳送訊息',placeholder:'例如：明天下午一起喝咖啡嗎？',activity:'打字傳訊息',icon:'message'},video:{name:'影片',window:'映像 · 影片搜尋',verb:'搜尋影片',placeholder:'例如：雨天咖啡廳音樂',activity:'搜尋並開啟影片',icon:'video'},web:{name:'網頁',window:'查詢 · 網頁搜尋',verb:'搜尋資料',placeholder:'例如：咖啡豆怎麼保存',activity:'在網頁搜尋資料',icon:'web'}};
function escapeText(s){return String(s).replace(/[&<>"']/g,ch=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[ch]));}
function desktopIcon(type){const paths={message:'M4 4h24v18H16l-8 6v-6H4z',video:'M3 5h26v22H3zM13 10v12l9-6z',web:'M3 4h26v24H3zM3 10h26M7 7h1M12 7h1M7 15h18M7 20h12',keyboard:'M2 9h28v15H2zM6 13h2M11 13h2M16 13h2M21 13h3M7 19h18',phone:'M10 2h13v28H10zM12 6h9M14 26h5',mirror:'M7 3h18v23H7zM11 26v4h10v-4M10 19L22 7M10 24L23 11',wave:'M1 16h4V9h4v14h4V4h4v24h4V10h4v12h4v-6h2',chart:'M3 3v26h27M7 23v-5h4v5M15 23V8h4v15M23 23V13h4v10',code:'M3 5h26v22H3zM11 12l-5 4 5 4M21 12l5 4-5 4M18 10l-4 12',file:'M6 2h15l6 6v22H6zM21 2v7h6M11 14h12M11 19h12M11 24h8',shield:'M4 3h24v13L16 30 4 16zM9 15l5 5 10-11',camera:'M3 9h26v18H3zM9 9V5h12v4M12 13h8v9h-8z'};
 return `<svg viewBox="0 0 32 32" aria-hidden="true" shape-rendering="crispEdges"><path d="${paths[type]||paths.file}" fill="none" stroke="currentColor" stroke-width="2" stroke-linejoin="miter"/></svg>`;
}
const cafeEntrance=start;
start=function(){
 if(incident.timer){clearTimeout(incident.timer);incident.timer=null;}
 incident.pending=false;incident.record=null;incident.drafts={message:'',video:'',web:''};incident.app='message';
 cafeEntrance();
 const resume=app.querySelector('#resume')?.onclick||null;
 renderDesktop(resume);
};
function renderDesktop(resume){
 app.dataset.screen='prologue';app.dataset.room='desktop';
 const conf=DESKTOP_APPS[incident.app];
 app.innerHTML=`<section class="prologue-intro"><div><span class="room-kicker">PROLOGUE / 案發之前</span><h1>只是平常的一次操作。</h1><p>選一件你平常會做的事，在這台電腦上試試。</p></div>${resume?'<button type="button" class="btn ghost" id="resume">繼續上次的調查</button>':''}</section><section class="computer-shell" aria-label="可操作的像素電腦桌面"><div class="desktop-top"><span class="desktop-brand">PIKO OS</span><span>21:16</span><span class="desktop-local">遊戲電腦 · 本頁模擬</span></div><div class="desktop-workspace"><nav class="desktop-launcher" aria-label="選擇電腦應用程式">${Object.entries(DESKTOP_APPS).map(([id,c])=>`<button type="button" data-desktop-app="${id}" aria-pressed="${id===incident.app}">${desktopIcon(c.icon)}<span>${c.name}</span></button>`).join('')}</nav><div class="os-window"><div class="os-titlebar"><span>${desktopIcon(conf.icon)}${conf.window}</span><div aria-hidden="true">— &nbsp; □ &nbsp; ×</div></div><div class="desktop-application" id="desktop-application">${desktopAppBody(incident.app)}</div><div class="desktop-status"><span>就緒</span><span>示範環境，請使用虛構文字</span></div></div></div><div class="os-taskbar"><span class="os-start">▦ &nbsp;開始</span><div class="taskbar-apps">${Object.entries(DESKTOP_APPS).map(([id,c])=>`<button type="button" data-taskbar-app="${id}" aria-label="開啟${c.name}" aria-pressed="${id===incident.app}">${desktopIcon(c.icon)}</button>`).join('')}</div><span>◈ &nbsp; 21:16</span></div><div class="desktop-overlay" hidden></div></section><p class="prologue-note">這是遊戲內的模擬電腦。請勿輸入真實帳密；輸入內容只在此頁面用於劇情，不會上傳或存檔。</p>`;
 if(resume)app.querySelector('#resume').onclick=resume;
 const select=id=>{if(incident.pending)return;const field=app.querySelector('#desktop-input');if(field)incident.drafts[incident.app]=field.value;incident.app=id;renderDesktop(resume);app.querySelector('#desktop-input')?.focus();};
 app.querySelectorAll('[data-desktop-app]').forEach(b=>b.onclick=()=>select(b.dataset.desktopApp));
 app.querySelectorAll('[data-taskbar-app]').forEach(b=>b.onclick=()=>select(b.dataset.taskbarApp));
 const field=app.querySelector('#desktop-input');field.value=incident.drafts[incident.app];
 field.addEventListener('input',()=>{incident.drafts[incident.app]=field.value;app.querySelector('#desktop-error').textContent='';});
 app.querySelector('#desktop-form').onsubmit=e=>{e.preventDefault();submitDesktop();};
 if(incident.app==='message')field.addEventListener('keydown',e=>{if(e.key==='Enter'&&!e.shiftKey&&!e.isComposing){e.preventDefault();submitDesktop();}});
}
function desktopAppBody(mode){
 const c=DESKTOP_APPS[mode];
 if(mode==='message')return `<div class="messenger"><aside class="contacts"><h2>聊天</h2><div class="contact active"><span class="contact-avatar">安</span><span><b>小安</b><small>有空聊聊嗎？</small></span></div><div class="contact"><span class="contact-avatar second">群</span><span><b>專題小組</b><small>明天一起討論</small></span></div></aside><div class="chat-main"><div class="chat-heading"><span class="contact-avatar">安</span><span><b>小安</b><small>遊戲角色</small></span></div><div class="chat-transcript" id="desktop-result" aria-live="polite"><span class="chat-time">今天 21:16</span><p class="friend-message">嘿，你在忙什麼？</p><span class="chat-empty">輸入一則訊息，按「傳送」。</span></div><form id="desktop-form" class="chat-composer"><label class="sr-only" for="desktop-input">輸入要傳送的虛構訊息</label><textarea id="desktop-input" rows="2" maxlength="120" autocomplete="off" spellcheck="false" placeholder="${c.placeholder}"></textarea><button type="submit" id="desktop-submit">傳送</button><p id="desktop-error" role="status"></p></form></div></div>`;
 return `<div class="browser-chrome"><span aria-hidden="true">‹ &nbsp; › &nbsp; ↻</span><span class="address-bar">${mode==='video'?'video.piko.local':'search.piko.local'} / 遊戲頁面</span></div><div class="search-app ${mode==='video'?'video-app':'web-app'}"><div class="search-brand">${desktopIcon(c.icon)}<h2>${mode==='video'?'映像 VIDEO':'查詢 WEB'}</h2></div><form id="desktop-form" class="desktop-search"><label class="sr-only" for="desktop-input">${mode==='video'?'想搜尋的影片':'想搜尋的資料'}</label><input id="desktop-input" type="text" maxlength="120" autocomplete="off" spellcheck="false" placeholder="${c.placeholder}"><button type="submit" id="desktop-submit">搜尋</button><p id="desktop-error" role="status"></p></form><div id="desktop-result" class="search-results" aria-live="polite">${mode==='video'?'<div class="suggested-video"><span class="pixel-video-picture">▸</span><div><b>想看什麼影片？</b><p>輸入一個主題，開啟遊戲內的影片預覽。</p></div></div>':'<p class="search-instruction">輸入想查的內容，看看這台電腦會顯示什麼。</p>'}</div></div>`;
}
function submitDesktop(){
 if(incident.pending)return;
 const field=app.querySelector('#desktop-input');if(!field)return;
 const value=field.value;
 if(!value.trim()){app.querySelector('#desktop-error').textContent='先輸入一段虛構文字，再按送出。';field.focus();return;}
 clearProgress();incident.pending=true;incident.record={mode:incident.app,text:value,activity:DESKTOP_APPS[incident.app].activity};
 app.querySelectorAll('[data-desktop-app],[data-taskbar-app],#desktop-submit,#desktop-input,#resume').forEach(e=>e.disabled=true);
 const output=app.querySelector('#desktop-result');
 if(incident.app==='message'){output.querySelector('.chat-empty')?.remove();const line=document.createElement('p');line.className='my-message';line.textContent=value;output.appendChild(line);output.insertAdjacentHTML('beforeend','<small class="chat-delivered">已傳送</small>');}
 else if(incident.app==='video')output.innerHTML=`<div class="video-playing"><div class="pixel-player"><div class="player-landscape"><i></i><i></i><i></i></div><span class="player-symbol">Ⅱ</span><div class="player-progress"><i></i></div><span class="player-clock">00:01 / 03:20</span></div><div><span class="video-label">已開啟 · 遊戲內影片預覽</span><h3>${escapeText(value)}</h3><p>你的搜尋主題，變成了下一個畫面。</p></div></div>`;
 else output.innerHTML=`<p class="result-summary">搜尋「${escapeText(value)}」</p><article class="web-result"><small>資料筆記 · 遊戲內搜尋結果</small><h3>${escapeText(value)}：重點整理</h3><p>這是根據你的輸入顯示的情境結果。接著，看看還有誰可能知道你在找什麼。</p></article><article class="web-result"><small>延伸閱讀 · 示範頁面</small><h3>進一步了解 ${escapeText(value)}</h3><p>你看見的是搜尋結果；別人可能看見的，會是什麼？</p></article>`;
 app.querySelector('.desktop-status span').textContent=incident.app==='video'?'正在播放遊戲影片預覽':'操作完成';
 const epoch=navigationEpoch;
 incident.timer=setTimeout(()=>{incident.timer=null;if(epoch!==navigationEpoch||app.dataset.screen!=='prologue')return;showIncident();},window.__PIKO_TEST__?20:1500);
}
function showIncident(){
 const r=incident.record;if(!r)return;
 const overlay=app.querySelector('.desktop-overlay');overlay.hidden=false;
 overlay.innerHTML=`<section class="incident-dialog" role="alertdialog" aria-modal="true" aria-labelledby="incident-title" aria-describedby="incident-explainer"><div class="incident-top"><span>劇情模擬警告 · 非真實入侵</span><span>CASE 001</span></div><div class="incident-body"><div class="incident-symbol" aria-hidden="true">!</div><h2 id="incident-title">你的電腦資料<br>已被駭客讀取。</h2><p class="incident-lead">剛才的輸入與行為，出現在另一端的紀錄裡。</p><div class="recovered-data"><span>被重現的鍵盤輸入</span><blockquote id="recovered-input"></blockquote><span>被辨識的行為</span><b id="recovered-action"></b></div><p id="incident-explainer">這是遊戲演出。內容來自你剛才在本頁的輸入，沒有讀取其他視窗，也沒有傳送到伺服器。</p></div><div class="incident-foot"><button type="button" class="btn" id="investigate-incident">追查洩漏來源</button></div></section>`;
 overlay.querySelector('#recovered-input').textContent=r.text;overlay.querySelector('#recovered-action').textContent=r.activity;
 const button=overlay.querySelector('#investigate-incident');button.onclick=showEntrance;button.focus();
 overlay.onkeydown=e=>{if(e.key==='Tab'){e.preventDefault();button.focus();}if(e.key==='Escape')e.preventDefault();};
}
function showEntrance(){
 incident.pending=false;const r=incident.record;cafeEntrance();
 app.querySelector('.title-prologue').textContent='剛才那一幕，是案子的開始。';
 app.querySelector('.title-summary').innerHTML='你只做了一次普通的操作，輸入卻被重現了。<br>回到咖啡廳，找出資訊究竟從哪裡流出去。';
 if(r){const note=document.createElement('div');note.className='entrance-case';note.innerHTML='<span>CASE 001 / 已知線索</span><b></b>';note.querySelector('b').textContent=r.activity+'：'+r.text;app.querySelector('.title-summary').after(note);}
 app.querySelector('#go').textContent='推門進店，開始調查';app.querySelector('#go').focus();
}
function diagramSvg(type){
 const sources={sound:'keyboard',reflection:'web',resource:'web'};
 const middles={sound:journey.caseIndex?'video':'phone',reflection:'mirror',resource:'code'};
 const c=flowDescription();
 const action=incident.record?.text||'hello pico';
 const labels=journey.protected?['你的操作','路徑已改變','可取得的線索減少']:({sound:['你在打字',journey.caseIndex?'會議收音':'附近裝置收音','可能推測輸入內容'],reflection:['你在看畫面','形成清晰反射','可能辨讀畫面'],resource:['你切換活動','取得資源訊號','可能推測活動類型']}[type]);
 const signal={sound:'按鍵聲',reflection:'畫面的光',resource:'活動節奏'}[type];
 const middleDetail=journey.protected?'保護後的情境':({sound:'需要先取得可用錄音',reflection:'需要角度、亮度與拍攝條件',resource:'需要先有取得測量的途徑'}[type]);
 return `<div class="focus-diagram ${journey.protected?'is-protected':''}" role="img" aria-label="${labels.join('，')}。${journey.protected?c.after:c.steps[3][2]}"><div class="diagram-station station-source"><span class="diagram-icon">${desktopIcon(sources[type])}</span><b>${labels[0]}</b><span class="diagram-example">${type==='sound'?escapeText(action.slice(0,32)):type==='reflection'?'文件畫面':'搜尋 · 影片 · 會議'}</span></div><div class="diagram-connector"><span>${signal}</span><i></i></div><div class="diagram-station station-signal"><span class="diagram-icon">${desktopIcon(journey.protected?'shield':middles[type])}</span><b>${labels[1]}</b><span class="diagram-example">${middleDetail}</span></div><div class="diagram-connector second"><span>${journey.protected?'受阻':'分析'}</span><i></i></div><div class="diagram-station station-result"><span class="diagram-icon">${desktopIcon(journey.protected?'shield':'file')}</span><b>${labels[2]}</b><span class="diagram-example">${journey.protected?'結果仍依實際條件而定':'有條件的推測，並非必然成功'}</span></div></div>`;
}
const detailedLens=updateLens;
updateLens=function(value,keep=false){
 const active=document.activeElement?.id;detailedLens(value,keep);
 const scene=app.querySelector('.cafe-scene');if(!scene)return;
 app.querySelector('.journey-panel')?.remove();scene.querySelector('.case-diagram')?.remove();scene.querySelector('.flow-pins')?.remove();
 scene.querySelector('.lens-layer').innerHTML='';
 if(value==='normal')return;
 const c=flowDescription();
 const diagram=document.createElement('section');diagram.className='case-diagram';diagram.innerHTML=`<div class="diagram-topline"><span>${LENSES[value].label} · 只看訊號流向</span><button type="button" id="diagram-home">回到現場</button></div>${diagramSvg(value)}`;scene.appendChild(diagram);
 diagram.querySelector('#diagram-home').onclick=()=>{updateLens('normal');app.querySelector('[data-lens-choice=normal]')?.focus();};
 const caption=document.createElement('section');caption.className='journey-panel focus-summary';caption.setAttribute('aria-label','精簡情境說明');
 caption.innerHTML=`<div class="focus-context"><label for="case-context">情境</label><select id="case-context">${JOURNEYS[value].cases.map((x,i)=>`<option value="${i}" ${journey.caseIndex===i?'selected':''}>${x.name}</option>`).join('')}</select><button type="button" class="btn protect-action" id="journey-protect" aria-pressed="${journey.protected}">${journey.protected?'看原本的情境':c.action}</button></div><p class="focus-explanation" role="status">${journey.protected?c.after:c.steps[3][2]}</p><details class="conditions"><summary>看成立條件與原理</summary><p>${c.condition}</p><a href="${JOURNEYS[value].research}" target="_blank" rel="noopener noreferrer">相關研究</a></details>`;
 app.querySelector('.scene-box').after(caption);
 caption.querySelector('#case-context').onchange=e=>{journey.caseIndex=Number(e.target.value);journey.protected=false;updateLens(value,true);};
 caption.querySelector('#journey-protect').onclick=()=>{journey.protected=!journey.protected;updateLens(value,true);};
 if(active==='journey-protect'||active==='case-context')caption.querySelector('#'+active).focus();
};
const fullOffice=office;
office=function(){
 fullOffice();
 const board=app.querySelector('.quest-board');
 const journalButton=board.querySelector('#journal'),commissionButton=board.querySelector('#commission'),next=board.querySelector('#continue-main'),chips=board.querySelector('.chips');
 const dock=document.createElement('nav');dock.className='investigation-dock';dock.setAttribute('aria-label','調查行動');
 chips.className='case-shortcuts';
 chips.querySelectorAll('.chip .d').forEach(e=>e.remove());
 chips.querySelector('#ch1 .t').textContent='聽聲音與防護';chips.querySelector('#ch2 .t').textContent='網站訊號';chips.querySelector('#vault .t').textContent='閣樓保險箱';
 dock.appendChild(chips);
 const extras=document.createElement('div');extras.className='case-extras';journalButton.innerHTML='線索筆記 <b>'+state.found.size+'/7</b>';commissionButton.innerHTML='咖啡師委託 <b>'+extra.bonus.size+'/3</b>';extras.append(journalButton,commissionButton);dock.appendChild(extras);board.remove();app.appendChild(dock);
 const nudge=document.createElement('div');nudge.className='case-nudge';const goal=nextAction();nudge.innerHTML='<span class="case-goal"></span>';nudge.querySelector('span').textContent=Object.values(state.done).every(Boolean)?'四把鑰匙齊了，可以查看案情結果。':incident.record?'追查剛才的洩漏，先從可能留下的訊號找起。':'調查資訊可能從哪裡流出去。';next.textContent=goal.label;next.className='quiet-next';nudge.appendChild(next);app.querySelector('.counter').after(nudge);
 app.querySelector('h2').innerHTML='<span class="room-kicker">CASE 001 / 現場調查</span>剛才的資訊，是從哪裡流出去的？';
 app.querySelector('.counter p').textContent='點選可疑位置調查，或切換視角，只看關鍵的洩漏路徑。';
 app.querySelector('.lens-intro>span').textContent='調查視角';
 app.querySelector('#how-to-play').onclick=()=>dialog('皮可的調查提示','<ol class="help-steps"><li><b>在現場找線索</b><p>點選咖啡廳裡可疑的位置，收進筆記。</p></li><li><b>只看重點路徑</b><p>切換聲音、反射或資源視角，看看操作、訊號與可能被推測的資訊。</p></li><li><b>比較保護前後</b><p>選擇一個情境，試著改變洩漏路徑。想繼續找線索，就按「回到現場」。</p></li></ol>');
 app.querySelectorAll('[data-lens-choice]').forEach(b=>{const id=b.dataset.lensChoice;b.innerHTML='<span>'+({normal:'現場',sound:'聲音視角',reflection:'反射視角',resource:'資源視角'}[id])+'</span>';});
 app.querySelector('#lens-note').remove();
 if(extra.lens==='normal')setPico(incident.record?'剛才顯示的是遊戲模擬的還原紀錄。我們來查清楚：輸入以外，還有哪些訊號可能離開你的座位？':'先觀察你會在這裡做什麼，再找找可能流出去的訊號。');
};
const openEvidence=openSpot;
openSpot=function(id){openEvidence(id);const route=[...sheetWrap.querySelectorAll('.row button')].find(b=>b.textContent==='追蹤完整的洩漏路徑'||b.textContent==='另外看看光的反射路徑');if(route){const handler=route.onclick;route.onclick=()=>{handler();app.querySelector('#journey-protect')?.focus();};}};
if(window.__PIKO_TEST__)window.__PIKO_DETECTIVE__={incident,renderDesktop,submitDesktop,showIncident,showEntrance,escapeText};
