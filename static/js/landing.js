const video = document.getElementById('introVideo');
const heroContent = document.getElementById('heroContent');
const muteBtn = document.getElementById('muteBtn');
const iconMuted = document.getElementById('iconMuted');
const iconUnmuted = document.getElementById('iconUnmuted');
const hero = document.querySelector('.hero');
const skipHint = document.getElementById('skipHint');

let revealed = false;
function reveal(){
  if (revealed) return;
  revealed = true;
  heroContent.classList.add('revealed');
  if (skipHint) skipHint.classList.add('hidden');
  if (hero) hero.style.cursor = 'default';
}

// 點一下開場影片區域 → 跳過動畫、直接跳到影片最終畫面並顯示內容
function skipIntro(){
  if (revealed) return;
  reveal();
  try {
    const goEnd = () => {
      try {
        if (isFinite(video.duration) && video.duration > 0) {
          // 跳到接近結尾（留一點點避免直接觸發 ended 重播/黑畫面），停在最終畫面
          video.currentTime = Math.max(0, video.duration - 0.05);
        }
        video.pause();
      } catch (_) {}
    };
    // duration 已知就直接跳，否則等 metadata 載入後再跳
    if (isFinite(video.duration) && video.duration > 0) {
      goEnd();
    } else {
      video.addEventListener('loadedmetadata', goEnd, { once: true });
      video.pause();
    }
  } catch (_) {}
}
hero.addEventListener('click', (e) => {
  // 別攔截靜音鈕與「進入網站」按鈕的點擊
  if (e.target.closest('#muteBtn') || e.target.closest('.enter-btn')) return;
  skipIntro();
});

// 影片播完後才顯示「進入網站」按鈕與標題
video.addEventListener('ended', reveal);

// 保險：若影片載入失敗或無法自動播放，3.5 秒後仍顯示內容
setTimeout(reveal, 3500);

muteBtn.addEventListener('click', () => {
  video.muted = !video.muted;
  iconMuted.style.display = video.muted ? 'block' : 'none';
  iconUnmuted.style.display = video.muted ? 'none' : 'block';
});
