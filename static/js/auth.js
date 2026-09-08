(() => {
  'use strict';
  const mode = document.body.dataset.authMode;
  const form = document.querySelector('#account-form');
  form.noValidate = true;
  const status = document.querySelector('#account-status');
  let language = 'en';
  try { language = localStorage.getItem('oecn-language') === 'zh' ? 'zh' : 'en'; } catch (_) {}
  let invitation = mode === 'join' ? location.hash.slice(1) : '';
  if (mode === 'join' && location.hash) history.replaceState(null, '', location.pathname);
  const messages = {
    invalid_credentials: ['Email or password is incorrect.', '邮箱或密码不正确。'],
    invitation_invalid: ['This invitation is invalid, expired or already used. Ask your administrator for a new one.', '邀请无效、已过期或已使用，请向管理员获取新邀请。'],
    too_many_attempts: ['Too many attempts. Please try again in 15 minutes.', '尝试次数过多，请 15 分钟后再试。'],
    password_too_short: ['Use at least 12 characters.', '密码至少需要 12 位。'],
    password_too_common: ['Choose a less common password.', '请勿使用常见密码。'],
    password_too_similar: ['Avoid personal information in your password.', '请勿在密码中使用个人信息。'],
    password_entirely_numeric: ['Your password cannot consist only of numbers.', '密码不能仅包含数字。'],
    password_current_invalid: ['Your current password is incorrect.', '当前密码不正确。'],
    mismatch: ['The new passwords do not match.', '两次输入的新密码不一致。'],
    pending: ['Please wait…', '正在处理…'],
    saved: ['Password saved. Please sign in with your new password.', '密码已保存，请使用新密码登录。'],
    network: ['Unable to complete the request. Check the local server and try again.', '请求未完成，请检查本地服务后重试。'],
    forbidden: ['This operation is not permitted. Refresh the page and try again.', '当前操作不被允许，请刷新页面后重试。'],
    authentication_required: ['Please sign in again.', '请重新登录。'],
    generic: ['Please check your entries and try again.', '请检查填写内容后重试。'],
  };
  let lastCode = '', busy = false, completed = false;
  const t = key => (messages[key] || messages.generic)[language === 'zh' ? 1 : 0];
  function translate() {
    document.documentElement.lang = language === 'zh' ? 'zh-CN' : 'en';
    document.querySelectorAll('[data-en]').forEach(node => { node.textContent = node.dataset[language]; });
    document.querySelectorAll('[data-lang]').forEach(button => button.setAttribute('aria-pressed', String(button.dataset.lang === language)));
    if (lastCode) status.textContent = t(lastCode);
  }
  function show(code, success = false) {
    lastCode = code;
    status.textContent = t(code);
    status.classList.toggle('success', success);
    if (code !== 'pending') status.focus();
  }
  document.querySelectorAll('[data-lang]').forEach(button => button.addEventListener('click', () => {
    language = button.dataset.lang;
    try { localStorage.setItem('oecn-language', language); } catch (_) {}
    translate();
  }));
  form.addEventListener('submit', async event => {
    event.preventDefault();
    if (busy || completed) return;
    if (!form.checkValidity()) {show('generic');form.querySelector(':invalid')?.focus();return;}
    if (mode === 'join' && !invitation) { show('invitation_invalid'); return; }
    const fields = Object.fromEntries(new FormData(form));
    if (mode !== 'login' && fields.password !== fields.confirmation) { show('mismatch'); return; }
    const data = mode === 'password' ? {old_password: fields.old_password, new_password: fields.password}
      : {email: fields.email, password: fields.password};
    if (mode === 'join') data.token = invitation;
    busy = true;
    form.querySelector('button[type=submit]').disabled = true;
    show('pending');
    try {
      const sessionResponse = await fetch('/app/api/session/', {credentials: 'same-origin', cache: 'no-store'});
      if (!sessionResponse.ok) throw new Error('network');
      const session = await sessionResponse.json();
      const path = mode === 'join' ? 'invitations/accept' : mode === 'password' ? 'password' : 'login';
      const response = await fetch(`/app/api/${path}/`, {method: 'POST', credentials: 'same-origin',
        headers: {'Content-Type': 'application/json', 'X-CSRFToken': session.csrf_token}, body: JSON.stringify(data)});
      const result = await response.json().catch(() => ({error: 'forbidden'}));
      if (!response.ok) { show(result.error); return; }
      form.querySelectorAll('input[type=password]').forEach(input => { input.value = ''; });
      if (mode === 'login') {
        const next = new URL(new URLSearchParams(location.search).get('next') || '/app/', location.origin);
        let target = '/app/';
        if (next.origin === location.origin && next.pathname === '/app/') {
          const product = next.searchParams.get('product');
          if (product && /^\d+$/.test(product)) target = `/app/?product=${product}#inquiry-new`;
          else if (next.hash === '#inquiry-new') target = '/app/#inquiry-new';
        }
        location.assign(target);
        return;
      }
      invitation = '';
      completed = true;
      show('saved', true);
      document.querySelector('#return-login').hidden = false;
    } catch (_) { show('network'); }
    finally {
      busy = false;
      form.querySelector('button[type=submit]').disabled = completed;
    }
  });
  translate();
  if (mode === 'join' && !invitation) show('invitation_invalid');
})();
