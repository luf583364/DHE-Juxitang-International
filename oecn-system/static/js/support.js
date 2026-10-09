(() => {
  const $ = id => document.getElementById(id);
  const panel = $('support-panel');
  if (!panel) return;
  const launcher = $('support-launcher'), input = $('support-input'), send = $('support-send');
  const log = $('support-messages'), retry = $('support-retry'), history = $('support-history');
  const messages = new Map();
  const messageData = new Map();
  let enabled = false, busy = false, connecting = false, polling = false, csrf = '', timer;
  let statusKey = 'loading', exhausted = false;
  let position, drag = null, suppressClick = false;
  const positionKey = 'oecn-support-position';
  const mobile = matchMedia('(max-width:600px)');
  const launcherParent = launcher.parentElement, launcherNext = launcher.nextSibling;
  const clamp = (value, min, max) => Math.max(min, Math.min(value, Math.max(min, max)));
  function placePanel() {
    if (!position || panel.hidden || mobile.matches) return;
    const width = panel.offsetWidth, height = panel.offsetHeight;
    const x = position.x * innerWidth, y = position.y * innerHeight;
    const left = x > innerWidth / 2 ? x - 38 - width : x + 38;
    panel.classList.add('is-positioned');
    panel.style.left = clamp(left, 12, innerWidth - width - 12) + 'px';
    panel.style.top = clamp(y - height / 2, 12, innerHeight - height - 12) + 'px';
  }
  function placeLauncher(x, y) {
    x = clamp(x, 38, innerWidth - 38);
    y = clamp(y, 38, innerHeight - 38);
    position = { x: x / innerWidth, y: y / innerHeight };
    const left = x < innerWidth / 2;
    launcher.classList.toggle('is-left', left);
    Object.assign(launcher.style, {
      left: left ? (x - launcher.offsetHeight / 2) + 'px' : 'auto',
      right: left ? 'auto' : (innerWidth - x - launcher.offsetHeight / 2) + 'px',
      top: (y - launcher.offsetHeight / 2) + 'px', bottom: 'auto', transform: 'none',
    });
    placePanel();
  }
  function rememberPosition() {
    try { localStorage.setItem(positionKey, JSON.stringify(position)); } catch (_) { /* Optional preference. */ }
  }
  function snapToEdge() {
    if (position) placeLauncher(position.x < .5 ? 38 : innerWidth - 38, position.y * innerHeight);
  }
  function dockLauncher() {
    const menu = $('sales-menu');
    if (!menu) return;
    if (mobile.matches) {
      menu.before(launcher);
      for (const property of ['left','right','top','bottom','transform']) launcher.style.removeProperty(property);
      launcher.classList.remove('is-left');
      panel.classList.remove('is-positioned');
      panel.style.removeProperty('left'); panel.style.removeProperty('top');
    } else {
      launcherParent.insertBefore(launcher, launcherNext);
      snapToEdge();
    }
  }
  mobile.addEventListener('change', dockLauncher);
  launcher.addEventListener('pointerdown', event => {
    if (mobile.matches || !event.isPrimary || event.button !== 0) return;
    const icon = launcher.querySelector('svg').getBoundingClientRect();
    drag = { id: event.pointerId, x: event.clientX, y: event.clientY,
      centerX: icon.x + icon.width / 2, centerY: icon.y + icon.height / 2, moved: false };
    suppressClick = false;
    launcher.setPointerCapture(event.pointerId);
  });
  launcher.addEventListener('pointermove', event => {
    if (!drag || event.pointerId !== drag.id) return;
    const dx = event.clientX - drag.x, dy = event.clientY - drag.y;
    if (!drag.moved && Math.hypot(dx, dy) < 6) return;
    drag.moved = true;
    launcher.classList.add('is-dragging');
    placeLauncher(drag.centerX + dx, drag.centerY + dy);
  });
  function endDrag(event) {
    if (!drag || event.pointerId !== drag.id) return;
    const moved = drag.moved;
    suppressClick = moved;
    drag = null;
    launcher.classList.remove('is-dragging');
    if (moved) { snapToEdge(); rememberPosition(); }
    // Handle touch taps directly; native click synthesis varies after a touch drag.
    // Suppress any later compatibility click so one tap only toggles once.
    if (!moved && event.type === 'pointerup' && event.pointerType === 'touch') {
      event.preventDefault(); toggleChat(); suppressClick = true;
    }
  }
  launcher.addEventListener('pointerup', endDrag);
  launcher.addEventListener('pointercancel', endDrag);
  launcher.addEventListener('lostpointercapture', endDrag);
  launcher.addEventListener('keydown', event => {
    if (mobile.matches) return;
    const delta = { ArrowLeft: [-20, 0], ArrowRight: [20, 0], ArrowUp: [0, -20], ArrowDown: [0, 20] }[event.key];
    if (!delta) return;
    event.preventDefault();
    const icon = launcher.querySelector('svg').getBoundingClientRect();
    const x = delta[0] ? (delta[0] < 0 ? 38 : innerWidth - 38) : icon.x + icon.width / 2;
    placeLauncher(x, icon.y + icon.height / 2 + delta[1]);
    snapToEdge();
    rememberPosition();
  });
  window.addEventListener('resize', () => {
    if (!mobile.matches) snapToEdge();
  });
  try {
    const saved = JSON.parse(localStorage.getItem(positionKey));
    if (saved && Number.isFinite(saved.x) && Number.isFinite(saved.y)) {
      placeLauncher(saved.x < .5 ? 38 : innerWidth - 38, saved.y * innerHeight);
    }
  } catch (_) { /* Use the default side position if storage is unavailable. */ }
  dockLauncher();
  const strings = {
    launcher: ['Contact us', '联系客服'], title: ['Customer service', '客户服务'],
    welcomeLabel: ['HERE TO HELP', '每一次咨询，都认真对待'],
    materials: ['Materials', '产品选型'], purchase: ['Purchasing', '采购询价'], order: ['Orders', '订单咨询'],
    materialsDraft: ['Hello, I would like help selecting a material.', '你好，我想咨询产品选型。'],
    purchaseDraft: ['Hello, I would like to ask about pricing and delivery.', '你好，我想了解采购报价与交期。'],
    orderDraft: ['Hello, I would like to ask about my order.', '你好，我想咨询订单进度。'],
    welcome: ["Let's start a conversation.", '从一次对话开始。'], intro: ['Ask us about materials, purchasing or your order.', '产品选型、采购需求或订单进度，都可以在这里咨询。'],
    retry: ['Reconnect', '重新连接'], history: ['Load earlier messages', '加载更早消息'],
    input: ['Your message', '输入消息'], hint: ['Enter to send · Shift + Enter for a new line', 'Enter 发送 · Shift + Enter 换行'],
    send: ['Send', '发送'], sending: ['Sending', '发送中'], loading: ['Preparing customer service…', '正在准备客服连接…'],
    ready: ['Send a message to start a conversation with our team.', '发送消息，即可发起客服会话。'],
    sent: ['Message sent. Waiting for a reply.', '消息已发送，等待客服回复。'],
    support_not_configured: ['Chat is not connected yet. You can write a draft; sending will be available after setup.', '客服暂未接通。可以先输入内容，完成配置后即可发送。'],
    support_configuration_error: ['Chat is temporarily unavailable. Please contact the site administrator.', '客服配置暂不可用，请联系网站管理员。'],
    support_unreachable: ['Unable to connect. Your draft is kept. Check the conversation before sending again.', '暂时无法连接，已保留输入内容。请先确认会话中是否已有该消息，再重试。'],
    support_upstream_error: ['Chat service returned an error. Your draft is kept; reconnect to check for delivery.', '客服服务响应异常，已保留输入内容。请重新连接并确认消息是否送达。'],
    support_rate_limited: ['Please wait a moment before sending again.', '发送较频繁，请稍后再试。'],
    support_invalid_message: ['Enter a message of 1–2000 characters.', '请输入 1–2000 字的消息。'],
    support_session_required: ['Session expired. Reconnect to continue.', '会话已过期，请重新连接。'],
    csrf_failed: ['Session changed. Reconnect before sending.', '会话已变化，请重新连接后发送。'],
    attachment: ['[Attachment received. This simple chat supports text only.]', '［收到附件，此简易聊天暂仅支持文字显示。］'],
  };
  const text = key => (strings[key] || strings.support_unreachable)[document.documentElement.lang.startsWith('zh') ? 1 : 0];
  function renderMessage(node, item) {
    const language = document.documentElement.lang.startsWith('zh') ? 'zh' : 'en';
    const content = item.attachment_only ? text('attachment') :
      (item.role === 'agent' && item.translations?.[language]) || item.content;
    if (node.textContent !== content) node.textContent = content;
  }
  function controls() {
    send.disabled = !enabled || busy || !input.value.trim();
    send.querySelector('span').textContent = text(busy ? 'sending' : 'send');
    send.setAttribute('aria-busy', String(busy));
    $('support-count').textContent = `${input.value.length} / 2000`;
    input.style.height = 'auto';
    input.style.height = Math.min(input.scrollHeight, 126) + 'px';
  }
  function status(key) {
    statusKey = key;
    $('support-status').textContent = text(key);
    retry.hidden = ['loading', 'ready', 'sent'].includes(key);
  }
  function translate() {
    panel.querySelectorAll('[data-support-text]').forEach(el => { el.textContent = text(el.dataset.supportText); });
    launcher.querySelector('span').textContent = text('launcher');
    launcher.setAttribute('aria-label', text('launcher'));
    launcher.title = mobile.matches ? text('launcher') : document.documentElement.lang.startsWith('zh') ? '点击咨询 · 拖动调整位置 · 方向键移动' : 'Click to chat · Drag or use arrow keys to move';
    launcher.style.setProperty('--support-expanded-width', Math.ceil(launcher.querySelector('span').scrollWidth + 64) + 'px');
    $('support-close').setAttribute('aria-label', document.documentElement.lang.startsWith('zh') ? '关闭对话' : 'Close chat');
    panel.querySelector('.support-topics').setAttribute('aria-label', document.documentElement.lang.startsWith('zh') ? '咨询主题' : 'Conversation topics');
    input.placeholder = document.documentElement.lang.startsWith('zh') ? '请输入你的问题…' : 'Write your message…';
    messages.forEach((node, id) => renderMessage(node, messageData.get(id)));
    status(statusKey); controls();
  }
  async function api(path, options = {}) {
    try {
      const response = await fetch('/app/api/support/' + path + '/', {
        credentials: 'same-origin', cache: 'no-store', signal: AbortSignal.timeout(30000), ...options,
      });
      const result = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(result.error || (response.status === 403 ? 'csrf_failed' : 'support_unreachable'));
      return result;
    } catch (error) { throw new Error(strings[error.message] ? error.message : 'support_unreachable'); }
  }
  function merge(items) {
    const nearBottom = log.scrollHeight - log.scrollTop - log.clientHeight < 70;
    items.forEach(item => {
      messageData.set(item.id, item);
      if (messages.has(item.id)) { renderMessage(messages.get(item.id), item); return; }
      const node = document.createElement('p');
      node.className = 'support-message ' + (item.role === 'visitor' ? 'visitor' : 'agent');
      renderMessage(node, item);
      messages.set(item.id, node);
      const next = [...messages.keys()].sort((a, b) => a - b).find(id => id > item.id);
      log.insertBefore(node, next ? messages.get(next) : null);
    });
    history.hidden = messages.size === 0 || exhausted;
    panel.querySelector('.support-welcome').hidden = messages.size > 0;
    if (nearBottom && items.length) log.scrollTop = log.scrollHeight;
  }
  async function poll() {
    if (panel.hidden || document.hidden || !enabled || polling || busy) return;
    polling = true;
    try { merge((await api('messages')).messages); }
    catch (error) { status(error.message); }
    finally { polling = false; }
  }
  async function connect() {
    if (connecting || busy) return;
    connecting = true; enabled = false; status('loading'); controls();
    try {
      const config = await api('config');
      csrf = config.csrfToken; enabled = config.enabled;
      status(enabled ? 'ready' : config.error || 'support_not_configured');
      if (enabled) await poll();
    } catch (error) { status(error.message); }
    finally { connecting = false; controls(); }
  }
  function close() {
    panel.hidden = true; launcher.setAttribute('aria-expanded', 'false');
    clearInterval(timer); launcher.focus();
  }
  function toggleChat() {
    if (!panel.hidden) return close();
    panel.hidden = false; launcher.setAttribute('aria-expanded', 'true');
    placePanel();
    input.focus(); connect();
    timer = setInterval(poll, 4000);
  }
  window.addEventListener('oecn-support:draft', event => {
    const draft = typeof event.detail?.message === 'string' ? event.detail.message.trim() : '';
    if (!draft) return;
    if (panel.hidden) toggleChat();
    input.value = draft.slice(0, input.maxLength);
    controls(); input.focus();
  });
  window.addEventListener('oecn-support:open', () => {
    if (panel.hidden) toggleChat();
    else input.focus();
  });
  launcher.addEventListener('click', event => {
    if (suppressClick && event.detail !== 0) { suppressClick = false; return; }
    suppressClick = false;
    toggleChat();
  });
  $('support-close').addEventListener('click', close);
  panel.addEventListener('keydown', event => { if (event.key === 'Escape') close(); });
  retry.addEventListener('click', connect);
  input.addEventListener('input', controls);
  panel.querySelectorAll('[data-support-topic]').forEach(button => button.addEventListener('click', () => {
    // Selecting another topic replaces the draft; sending remains a separate action.
    input.value = text(button.dataset.supportTopic + 'Draft');
    controls(); input.focus();
  }));
  input.addEventListener('keydown', event => {
    if (event.key === 'Enter' && !event.shiftKey && !event.isComposing) {
      event.preventDefault(); if (!send.disabled) $('support-form').requestSubmit();
    }
  });
  $('support-form').addEventListener('submit', async event => {
    event.preventDefault();
    if (!enabled || busy || !input.value.trim()) return;
    const content = input.value;
    busy = true; controls();
    try {
      const result = await api('messages', { method: 'POST', headers: {
        'Content-Type': 'application/json', 'X-CSRFToken': csrf,
      }, body: JSON.stringify({ content }) });
      merge([result.message]);
      if (input.value === content) input.value = '';
      status('sent'); log.scrollTop = log.scrollHeight;
    } catch (error) { status(error.message); }
    finally { busy = false; controls(); input.focus(); }
  });
  history.addEventListener('click', async () => {
    history.disabled = true;
    const height = log.scrollHeight, scroll = log.scrollTop;
    try {
      const before = Math.min(...messages.keys());
      const response = await fetch('/app/api/support/messages/?before=' + before, {
        credentials: 'same-origin', cache: 'no-store', signal: AbortSignal.timeout(15000),
      });
      if (!response.ok) throw new Error('support_unreachable');
      const data = await response.json();
      exhausted = data.messages.length === 0;
      merge(data.messages); log.scrollTop = scroll + log.scrollHeight - height;
    } catch (_) { status('support_unreachable'); }
    finally { history.disabled = false; }
  });
  new MutationObserver(translate).observe(document.documentElement, { attributes: true, attributeFilter: ['lang'] });
  document.addEventListener('visibilitychange', () => { if (!document.hidden) poll(); });
  translate();
})();
