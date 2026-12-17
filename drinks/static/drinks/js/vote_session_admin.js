// VoteSession admin: is_active 체크 해제 후 저장 시 AI 스크립트 생성 중임을 표시
document.addEventListener('DOMContentLoaded', function () {
  var activeInput = document.querySelector('input[name="is_active"]');
  if (!activeInput) return;

  var form = activeInput.form;
  if (!form) return;

  form.addEventListener('submit', function () {
    if (activeInput.checked) return;  // 활성화 유지/재활성화는 AI 생성 없음

    var overlay = document.createElement('div');
    overlay.style.cssText =
      'position:fixed;top:0;left:0;right:0;bottom:0;background:rgba(0,0,0,.45);' +
      'z-index:99999;display:flex;flex-direction:column;align-items:center;' +
      'justify-content:center;color:#fff;font-size:18px;';

    var spinner = document.createElement('div');
    spinner.style.cssText =
      'width:48px;height:48px;border:4px solid rgba(255,255,255,.3);' +
      'border-top-color:#fff;border-radius:50%;margin-bottom:16px;' +
      'animation:tt-spin 0.8s linear infinite;';

    var msg = document.createElement('div');
    msg.textContent = '저장중입니다. AI로 전화주문 스크립트 생성중입니다...';

    var style = document.createElement('style');
    style.textContent = '@keyframes tt-spin{to{transform:rotate(360deg)}}';

    overlay.appendChild(spinner);
    overlay.appendChild(msg);
    document.head.appendChild(style);
    document.body.appendChild(overlay);

    form.querySelectorAll('input[type="submit"], button[type="submit"]').forEach(function (b) {
      b.disabled = true;
    });
  });
});
