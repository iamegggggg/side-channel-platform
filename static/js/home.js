// 首頁：新聞篩選，與「攻擊者錄到的你」示範動畫（設計稿 docs/design/redesign-demo.html 的首頁段落）。
// 這裡全部是示意：波形與網站猜測是前端模擬，畫面上有標「示範」；按鍵只在瀏覽器裡畫圖，不會送出。
(function () {
"use strict";
var $ = function (s, r) { return (r || document).querySelector(s); };
var esc = function (t) { return String(t).replace(/[&<>]/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;" }[c]; }); };

/* ======================================================= HOME：新聞篩選 */
(function(){
  [].forEach.call(document.querySelectorAll(".nf button"),function(btn){
    btn.addEventListener("click",function(){
      [].forEach.call(document.querySelectorAll(".nf button"),function(x){ x.classList.toggle("on",x===btn); });
      var f=btn.getAttribute("data-f");
      [].forEach.call(document.querySelectorAll("#nf-list .paper"),function(c){ c.hidden=!(f==="all"||c.getAttribute("data-k")===f); });
    });
  });
})();

/* HOME：即時訊號（攻擊者錄到的你）— 左：鍵盤聲波形；右：網頁辨識 */
(function(){
  var RM=!!(window.matchMedia&&window.matchMedia("(prefers-reduced-motion: reduce)").matches);
  function vis(){ var p=document.getElementById("panel-home"); return !!(p && p.classList.contains("active")); }
  /* ---------- 鍵盤聲：每一下按鍵是一段衰減的聲波（按下＋放開兩段） ---------- */
  var svg=$("#sig-svg"), wave=$("#sig-wave"), g=$("#sig-g"), W=600, H=170, MID=72, B=[], n=0, guess="", scroll=0;
  function size(){ W=Math.max(280,Math.round(svg.clientWidth||600)); H=Math.max(170,Math.round(svg.clientHeight||170)); MID=Math.round((H-24)/2); svg.setAttribute("viewBox","0 0 "+W+" "+H);
    var w2=Math.max(280,Math.round($("#ws-svg").clientWidth||600)); WS.W=w2; $("#ws-svg").setAttribute("viewBox","0 0 "+w2+" 120"); }
  /* burst 存「世界座標」wx（= 當時的累積捲動量 + 螢幕 x），不是螢幕座標。x 每 2px 取一點，但震盪的一個波只有 7–11px，
     如果 burst 每格移動非整數像素，取樣點每格落在不同相位，形狀會一直變（混疊，看起來在抖）。
     取樣點固定在世界座標的格線上，burst 相對取樣點的位置每格都一樣，畫面只有平移、沒有變形。 */
  function add(ch){ B.push({wx:scroll+W+4,a:30+Math.random()*26,ph:Math.random()*6.28,f:.55+Math.random()*.30,ch:ch||""}); }
  var lastKey=-1e9, demo=false, WORDS=["password","hello world","login","secret"], wi=0;
  document.addEventListener("keydown",function(e){
    if(!vis()||e.repeat||e.metaKey||e.ctrlKey||e.altKey) return;
    var t=e.target; if(t&&(/^(INPUT|TEXTAREA|SELECT|BUTTON|A)$/.test(t.tagName)||t.isContentEditable)) return;
    var k=e.key.length===1?e.key.toLowerCase():(e.key==="Backspace"?"⌫":"");
    if(!k) return;
    lastKey=performance.now();
    if(k===" "){ e.preventDefault(); k="␣"; }
    add(k); n++;
    if(k==="⌫") guess=guess.slice(0,-1); else guess=(guess+(k==="␣"?" ":k)).slice(-24);
    $("#sig-n").textContent="已錄到 "+n+" 下按鍵";
    $("#sig-guess").textContent=guess.trim()?"・攻擊者聽到的：「"+guess+"」":"";
  });
  setInterval(function(){
    if(!vis()||demo||performance.now()-lastKey<6000) return;
    demo=true; var w=WORDS[wi++%WORDS.length], i=0, g2="";
    var iv=setInterval(function(){
      if(performance.now()-lastKey<400){ clearInterval(iv); demo=false; return; }
      var c=w[i]; add(c===" "?"␣":c); g2+=c; $("#sig-guess").textContent="・示範：攻擊者聽到的「"+g2+"」";
      if(++i>=w.length){ clearInterval(iv); setTimeout(function(){ demo=false; },3000); }
    },RM?400:210);
  },1000);

  /* ---------- 網頁辨識：四種網站的資源使用規律 ---------- */
  var WS={W:600,site:"chat",pick:-1e9,C:[],G:[],N:[],t:0,P:{chat:25,search:25,video:25,game:25}};
  var NAMES={chat:["聊天","Chat"],search:["搜尋","Search"],video:["影音","Video"],game:["遊戲","Game"]};
  var ORDER=["chat","search","video","game"];
  function rnd(a){ return (Math.random()*2-1)*a; }
  function sample(s,t){
    if(s==="chat")   return [12+(t%14<2?28:0)+rnd(3), 8+rnd(2), 6+(t%9===0?38:0)+rnd(2)];
    if(s==="search") return [10+(t%22<4?55-(t%22)*9:0)+rnd(4), 14+(t%22<5?18:0)+rnd(3), 5+(t%22<3?60:0)+rnd(3)];
    if(s==="video")  return [26+4*Math.sin(t/3)+rnd(3), 42+6*Math.sin(t/2)+rnd(3), 20+((t%16)<5?55:0)+rnd(4)];
    return [70+8*Math.sin(t/4)+rnd(6), 86+rnd(6), 18+rnd(4)];
  }
  var TGT={chat:{chat:84,search:9,video:5,game:2},search:{chat:10,search:79,video:8,game:3},video:{chat:5,search:7,video:83,game:5},game:{chat:2,search:3,video:6,game:89}};
  function bars(){
    var top=ORDER.slice().sort(function(a,b){ return WS.P[b]-WS.P[a]; })[0];
    $("#ws-bars").innerHTML=ORDER.map(function(k){ var p=WS.P[k];
      return '<div class="ws-row"><span>'+(window.SCA_LANG==="en"?NAMES[k][1]:NAMES[k][0]+' <small>'+NAMES[k][1]+'</small>')+'</span><div class="bar '+(k===top?'t':'s')+'"><i style="width:'+p.toFixed(1)+'%"></i></div><b>'+p.toFixed(0)+'%</b></div>'; }).join("");
    var conf=WS.P[top];
    $("#ws-guess").innerHTML= conf<45?"攻擊者正在累積資料…":'攻擊者猜：你在用<b>'+NAMES[top][0]+'</b>網站（信心 '+conf.toFixed(0)+'%）'+(top===WS.site?'':'・還在修正');
  }
  function pts(arr){ var step=WS.W/80; return arr.map(function(v,i){ return (i*step).toFixed(1)+","+(116-Math.max(0,Math.min(100,v))*1.08).toFixed(1); }).join(" "); }
  function wsTick(){
    if(!vis()) return;
    WS.t++; var v=sample(WS.site,WS.t); WS.C.push(v[0]); WS.G.push(v[1]); WS.N.push(v[2]);
    if(WS.C.length>81){ WS.C.shift(); WS.G.shift(); WS.N.shift(); }
    $("#ws-cpu").setAttribute("points",pts(WS.C)); $("#ws-gpu").setAttribute("points",pts(WS.G)); $("#ws-net").setAttribute("points",pts(WS.N));
    var T=TGT[WS.site], sum=0; ORDER.forEach(function(k){ WS.P[k]+=(T[k]+rnd(2)-WS.P[k])*0.06; WS.P[k]=Math.max(0.5,WS.P[k]); sum+=WS.P[k]; });
    ORDER.forEach(function(k){ WS.P[k]=WS.P[k]/sum*100; });
    if(WS.t%3===0) bars();
  }
  function pick(s,user){ WS.site=s; if(user) WS.pick=performance.now();
    [].forEach.call(document.querySelectorAll(".ws-pick button"),function(b){ b.setAttribute("aria-pressed",String(b.getAttribute("data-s")===s)); }); }
  [].forEach.call(document.querySelectorAll(".ws-pick button"),function(b){ b.addEventListener("click",function(){ pick(b.getAttribute("data-s"),true); }); });
  setInterval(function(){ if(vis()&&performance.now()-WS.pick>15000){ pick(ORDER[(ORDER.indexOf(WS.site)+1)%4],false); } },9000);
  for(var _i=0;_i<81;_i++){ WS.t++; var v0=sample("chat",WS.t); WS.C.push(v0[0]); WS.G.push(v0[1]); WS.N.push(v0[2]); }
  setInterval(wsTick,RM?500:150);

  window.addEventListener("resize",size); window.addEventListener("hashchange",function(){ setTimeout(size,60); }); size(); bars();
  var last=performance.now();
  function frame(t){
    var dt=Math.min(.1,(t-last)/1000); last=t;
    if(vis()){
      scroll+=(RM?40:110)*dt;   // 累積捲動量
      for(var i=B.length-1;i>=0;i--){ if(B[i].wx-scroll<-130) B.splice(i,1); }
      var p=[], base=scroll-(scroll%2);   // 世界座標格線的起點（偶數，精確）
      /* 沒打字時中線是一條靜止的平線：沒有背景雜訊，也不逐格重新亂數 */
      for(var k=0;;k++){
        var w=base+2*k, x=w-scroll;   // x = 2k − (scroll % 2)：整條線隨捲動量平滑平移
        if(x>W+2) break;
        var y=MID;
        for(var j=0;j<B.length;j++){ var b=B[j], d=w-b.wx;
          /* 按下段與放開段開頭用 (1 − e^(−d/3)) 淡入，避免 d=0、d=76 垂直跳躍 */
          if(d>=0&&d<64) y+=b.a*Math.exp(-d/13)*Math.sin(d*b.f+b.ph)*(1-Math.exp(-d/3));
          else if(d>=76&&d<120){ var e=d-76; y+=b.a*.45*Math.exp(-e/9)*Math.sin(e*b.f*1.25+b.ph)*(1-Math.exp(-e/3)); } }
        p.push(x.toFixed(2)+","+Math.max(MID-62,Math.min(MID+62,y)).toFixed(1));
      }
      wave.setAttribute("points",p.join(" "));
      g.innerHTML=B.filter(function(b){ return b.ch; }).map(function(b){ return '<text x="'+(b.wx-scroll+12).toFixed(1)+'" y="'+(MID+84)+'" text-anchor="middle">'+esc(b.ch)+'</text>'; }).join("");
    }
    requestAnimationFrame(frame);
  }
  requestAnimationFrame(frame);
})();

})();
