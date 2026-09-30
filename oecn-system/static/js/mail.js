import {esc, date} from './ui.js';
import {icon} from './icons.js';

// Mail contents stay in this page's memory and are always rendered as plain text.
export async function renderMail(app) {
  const [initial,registration] = await Promise.all([app.api('test-mail/'),app.api('registration/mail/')]);
  let items = initial.items, cursor = initial.next_cursor;
  let selected = items[0]?.id, query = '', original = false;
  app.root.innerHTML = `
    <header class="page-head"><div><div class="eyebrow">OECN / 内部管理</div><h1>测试发件箱</h1>
      <p class="lead">集中查看测试邮件，核对收件信息与正文。</p></div><span class="mail-private">${icon('mail')}仅管理员可见</span></header>
    <div class="mail-notice">${icon('company')}<p><strong>测试发件箱 · 未发送。</strong>邮件仅保存在本机，邀请链接仅用于当前本机试运行。</p></div>
    <section class="mail-workbench" aria-label="测试邮件阅读器">
      <aside class="mail-sidebar" aria-label="邮件列表">
        <div class="mail-list-heading"><h2>全部邮件</h2><span class="mail-count"></span></div>
        <label class="mail-search">${icon('search')}<input type="search" aria-label="搜索已加载邮件" placeholder="搜索主题、收件人或正文"><button type="button" class="mail-clear" aria-label="清除搜索" hidden>×</button></label>
        <div class="mail-list-caption"><span>最新在前 · 下滑查看更多</span><span class="mail-results" role="status"></span></div>
        <div class="mail-list"></div>
        <div class="mail-list-footer"><span class="mail-load-note"></span><button type="button" data-mail-more>加载更早邮件</button></div>
      </aside>
      <section class="mail-reader" aria-label="邮件详情"></section>
    </section>
    <dialog class="mail-dialog" aria-labelledby="mail-dialog-title"></dialog>`;
  if(registration.items.length)app.root.querySelector('.mail-notice').insertAdjacentHTML('afterend',
    '<details class="panel" id="registration-test-mail"><summary>注册验证码测试邮件（仅管理员可见）</summary>'+registration.items.map(item=>'<article><strong>'+esc(item.recipient)+'</strong><pre>'+esc(item.body)+'</pre><small>有效至 '+esc(date(item.expires_at))+'</small></article>').join('')+'</details>');
  const workbench = app.root.querySelector('.mail-workbench');
  const list = workbench.querySelector('.mail-list');
  const reader = workbench.querySelector('.mail-reader');
  const search = workbench.querySelector('input[type=search]');
  const clear = workbench.querySelector('.mail-clear');
  const more = workbench.querySelector('[data-mail-more]');
  const dialog = app.root.querySelector('.mail-dialog');
  const filtered = () => items.filter(item => [item.subject, item.recipient, item.body].some(value => value.toLowerCase().includes(query)));
  const current = () => items.find(item => item.id === selected);
  const bodyMarkup = item => `<div class="mail-body ${original ? 'is-original' : ''}" tabindex="0" aria-label="邮件正文">${esc(item.body)}</div>${item.body ? '' : '<p class="mail-no-body">这封邮件没有正文。</p>'}`;
  const metadata = item => `<dl class="mail-metadata"><div><dt>收件人</dt><dd>${esc(item.recipient)}</dd></div><div><dt>生成时间</dt><dd>${esc(date(item.created_at))}</dd></div></dl>`;

  function renderList() {
    const scrollTop = list.scrollTop;
    const matches = filtered();
    workbench.querySelector('.mail-count').textContent = `${items.length}${cursor ? '+' : ''}`;
    workbench.querySelector('.mail-results').textContent = query ? `${matches.length} 封匹配` : `${items.length} 封已加载`;
    workbench.querySelector('.mail-load-note').textContent = cursor ? '搜索范围：已加载邮件' : '已显示全部邮件';
    more.hidden = !cursor;
    clear.hidden = !search.value;
    list.innerHTML = matches.length ? matches.map(item => `
      <button type="button" class="mail-item" data-mail-id="${esc(item.id)}" ${item.id === selected ? 'aria-current="true"' : ''}>
        <span class="mail-item-top"><span class="mail-recipient">${esc(item.recipient)}</span><time datetime="${esc(item.created_at)}" title="${esc(date(item.created_at))}">${esc(new Date(item.created_at).toLocaleDateString('zh-CN', {year: 'numeric', month: '2-digit', day: '2-digit'}))}</time></span>
        <strong>${esc(item.subject || '无主题')}</strong>
        <span class="mail-snippet">${esc(item.body.replace(/\s+/g, ' ').slice(0, 100) || '暂无正文')}</span>
      </button>`).join('') : `<div class="mail-empty">${icon('search')}<strong>${query ? '没有匹配的邮件' : '暂无测试邮件'}</strong><p>${query ? '换个关键词，或清除搜索后查看。' : '生成测试邮件后，将在这里显示。'}</p></div>`;
    list.scrollTop = scrollTop;
  }

  function renderReader() {
    reader.scrollTop = 0;
    const item = current(), matches = filtered();
    if (!item || !matches.some(row => row.id === selected)) {
      reader.innerHTML = `<div class="mail-empty mail-reader-empty">${icon('mail')}<strong>${query ? '没有匹配的邮件' : '暂无邮件可阅读'}</strong><p>${query ? '请调整左侧搜索条件。' : '测试邮件生成后，可在这里直接阅读正文。'}</p></div>`;
      return;
    }
    const index = matches.findIndex(row => row.id === selected);
    reader.innerHTML = `
      <div class="mail-reader-toolbar"><button type="button" class="mail-back" data-mail-back>← 邮件列表</button><span class="mail-reader-label">${icon('document')}邮件预览</span>
        <div class="mail-pager"><span>${index + 1} / ${matches.length}</span><button type="button" data-mail-step="-1" aria-label="上一封" title="上一封" ${index === 0 ? 'disabled' : ''}>←</button><button type="button" data-mail-step="1" aria-label="下一封" title="下一封" ${index === matches.length - 1 ? 'disabled' : ''}>→</button></div></div>
      <div class="mail-message"><header class="mail-message-heading"><div class="mail-message-kicker"><span>本机测试邮件</span><span class="mail-status">未发送</span></div>
        <h2 tabindex="-1">${esc(item.subject || '无主题')}</h2>${metadata(item)}</header>
        <div class="mail-body-toolbar"><div class="mail-view-switch" role="group" aria-label="正文显示方式"><button type="button" data-mail-view="reading" aria-pressed="${!original}">阅读视图</button><button type="button" data-mail-view="original" aria-pressed="${original}">原始正文</button></div>
          <div class="mail-body-actions"><button type="button" data-mail-copy>${icon('document')}复制正文</button><button type="button" data-mail-expand>${icon('arrowUpRight')}放大阅读</button></div></div>
        <div class="mail-body-wrap">${bodyMarkup(item)}</div><p class="mail-copy-feedback" role="status"></p>
        <div class="mail-message-footer"><span>邮件原文 · 只读预览</span><span>仅本机保存，未向外部邮箱发送</span></div>
      </div>`;
  }

  function selectMail(id, focus = false) {
    selected = id;
    renderList(); renderReader();
    workbench.classList.add('show-reader');
    if (focus) reader.querySelector('h2')?.focus({preventScroll: true});
    if (window.matchMedia('(max-width: 900px)').matches) reader.scrollIntoView({block: 'start'});
  }
  list.addEventListener('click', event => {
    const target = event.target.closest('[data-mail-id]');
    if (target) selectMail(Number(target.dataset.mailId), true);
  });
  function updateSearch() {
    query = search.value.trim().toLowerCase();
    const matches = filtered();
    if (!matches.some(item => item.id === selected)) selected = matches[0]?.id;
    renderList(); renderReader();
  }
  search.addEventListener('input', () => { list.scrollTop = 0; updateSearch(); });
  clear.addEventListener('click', () => { search.value = ''; updateSearch(); search.focus(); });

  reader.addEventListener('click', async event => {
    const button = event.target.closest('button');
    if (!button) return;
    if (button.hasAttribute('data-mail-back')) {
      workbench.classList.remove('show-reader');
      const active = list.querySelector('[aria-current]');
      active?.focus({preventScroll: true});
      active?.scrollIntoView({block: 'nearest'});
    } else if (button.hasAttribute('data-mail-step')) {
      const matches = filtered(), index = matches.findIndex(item => item.id === selected);
      const next = matches[index + Number(button.dataset.mailStep)];
      if (next) selectMail(next.id, true);
    } else if (button.hasAttribute('data-mail-view')) {
      original = button.dataset.mailView === 'original';
      renderReader();
      reader.querySelector(`[data-mail-view="${button.dataset.mailView}"]`).focus();
    } else if (button.hasAttribute('data-mail-expand')) {
      const item = current();
      dialog.innerHTML = `<div class="mail-dialog-toolbar"><span>${icon('document')}放大阅读</span><button type="button" data-mail-close autofocus>关闭 <span aria-hidden="true">×</span></button></div>
        <article class="mail-message"><header class="mail-message-heading"><div class="mail-message-kicker"><span>本机测试邮件</span><span class="mail-status">未发送</span></div><h2 id="mail-dialog-title">${esc(item.subject || '无主题')}</h2>${metadata(item)}</header><div class="mail-body-wrap">${bodyMarkup(item)}</div></article>`;
      dialog.showModal();
    } else if (button.hasAttribute('data-mail-copy')) {
      const item = current(), body = reader.querySelector('.mail-body'), feedback = reader.querySelector('.mail-copy-feedback');
      button.disabled = true;
      try {
        await navigator.clipboard.writeText(item.body);
        feedback.textContent = '正文已复制';
      } catch (_) {
        if (body.isConnected) {
          const range = document.createRange(); range.selectNodeContents(body);
          const selection = window.getSelection(); selection.removeAllRanges(); selection.addRange(range);
          body.focus({preventScroll: true});
          feedback.textContent = '自动复制不可用，正文已选中，请按 Ctrl+C 或 ⌘C 复制。';
        }
      } finally { button.disabled = false; }
    }
  });
  dialog.addEventListener('click', event => {
    if (event.target.closest('[data-mail-close]')) dialog.close();
  });
  dialog.addEventListener('close', () => reader.querySelector('[data-mail-expand]')?.focus({preventScroll: true}));
  app.bindAction('[data-mail-more]', async () => {
    const result = await app.api(`test-mail/?before=${encodeURIComponent(cursor)}`);
    if (!workbench.isConnected) return;
    const existing = new Set(items.map(item => item.id));
    items = [...items, ...result.items.filter(item => !existing.has(item.id))];
    cursor = result.next_cursor;
    updateSearch();
    if (more.hidden) search.focus({preventScroll: true});
  });
  renderList(); renderReader();
}
