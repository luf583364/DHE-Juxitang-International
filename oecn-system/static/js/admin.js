import {esc, field, button, date, empty} from './ui.js';
import {icon} from './icons.js';
import {renderMail} from './mail.js';

// The internal administrator console is Chinese-first; customer pages remain bilingual.
const f = (name, label, value = '', options = {}) => field(name, label, label, value, options);
const b = (label, attrs = '') => button(label, label, attrs);
const roles = {customer: '客户', sales: '销售', admin: '管理员'};
const head = (title, subtitle, actions = '') => `<header class="page-head"><div><div class="eyebrow">OECN / 内部管理</div><h1>${esc(title)}</h1><p class="lead">${esc(subtitle)}</p></div>${actions}</header>`;
const table = (headers, rows) => `<div class="table-wrap"><table><thead><tr>${headers.map(x => `<th>${esc(x)}</th>`).join('')}</tr></thead><tbody>${rows.join('')}</tbody></table></div>`;
const role = value => `<span class="badge ${esc(value)}">${esc(roles[value] || value)}</span>`;
const companyName = (companies, id) => companies.find(x => x.id === id)?.name || '未关联';
const companyOptions = companies => [['', '暂不关联'], ...companies.map(x => [x.id, x.name])];

async function usersPage(app, freshInvitation = null) {
  const [{users}, {companies}, {invitations}] = await Promise.all([
    app.api('accounts/'), app.api('companies/'), app.api('invitations/'),
  ]);
  const invitationState = row => row.consumed_at ? '已使用' : row.revoked_at ? '已撤销'
    : new Date(row.expires_at) < new Date() ? '已过期' : '待接受';
  const inviteLink = freshInvitation ? `${location.origin}/app/join/#${encodeURIComponent(freshInvitation.token)}` : '';
  app.root.innerHTML = head('账号与邀请', '账号由邀请开通。客户归属和销售分配由管理员决定，不能凭企业同名自行加入。') + `
    ${freshInvitation ? `<section class="panel" id="invite-result" aria-live="polite"><h2>邀请已创建</h2>
      <p class="lead">${esc(freshInvitation.email)} · 有效至 ${esc(date(freshInvitation.expires_at))}</p>
      <p class="hint">仅用于当前本机测试。链接只显示在本页，不保存到浏览器存储；请只交给对应测试人员。离开本页后可通过测试发件箱核对，或创建新邀请。</p>
      ${f('invitation_link', '一次性邀请链接', inviteLink, {readonly: true})}
      <div class="actions">${b('复制链接', 'type="button" id="copy-invite"')}</div></section>` : ''}
    <section class="panel"><div class="panel-head"><h2>创建邀请</h2><span class="muted small">由测试人员自行设置密码</span></div>
      <form id="invite-form" class="invitation-form"><div class="form-grid">
        ${f('email', '邮箱', '', {type: 'email', required: true, maxlength: 254})}
        ${f('role', '角色', 'customer', {options: Object.entries(roles), required: true})}
        ${f('company_id', '客户企业', '', {options: companyOptions(companies), required: true})}
      </div><p class="muted small">若企业尚未建立，请先在企业管理中创建。邀请销售或管理员不关联客户企业。</p>
      <div class="actions">${b('创建邀请', 'type="submit" class="primary"')}</div></form></section>
    <section class="panel accounts-panel"><div class="panel-head"><h2>系统账号</h2><span class="muted small">${users.length} 个账号</span></div>
      ${users.length ? table(['账号', '角色', '状态', '企业关联', '操作'], users.map(user => `<tr data-user="${user.id}">
        <td>${esc(user.email)}${user.id === app.user.id ? '<small class="muted"> · 当前账号</small>' : ''}</td>
        <td>${role(user.role)}</td><td><span class="badge ${user.is_active ? 'approved' : 'cancelled'}">${user.is_active ? '启用' : '停用'}</span></td>
        <td>${user.role === 'customer' && user.is_active ? `<form class="member-form actions tight" data-user-id="${user.id}">
          <label class="field"><select name="company_id" aria-label="${esc(user.email)} 的企业">${companyOptions(companies).map(([id, name]) =>
            `<option value="${esc(id)}" ${String(id) === String(user.membership__company_id ?? '') ? 'selected' : ''}>${esc(name)}</option>`).join('')}</select></label>
          ${b('保存关联', 'type="submit"')}</form>` : esc(user.role === 'customer' ? companyName(companies, user.membership__company_id) : '—')}</td>
        <td><div class="actions tight">${user.is_active ? b('重置密码', `type="button" data-reset="${user.id}"`) : ''}
        ${b(user.is_active ? '停用' : '启用', `type="button" data-status="${user.id}" ${user.id === app.user.id ? 'disabled' : ''} ${user.is_active ? 'class="danger"' : ''}`)}</div></td></tr>`)) : empty('暂无账号。', '暂无账号。')}
    </section>
    <section class="panel"><h2>邀请记录</h2>${invitations.length ? table(['邮箱', '角色 / 企业', '有效期', '状态', '操作'], invitations.map(row => {
      const pending = invitationState(row) === '待接受';
      const existing = users.find(user => user.email === row.email);
      return `<tr><td>${esc(row.email)}</td><td>${role(row.role)} · ${esc(companyName(companies, row.company_id))}</td>
        <td>${esc(date(row.expires_at))}</td><td>${invitationState(row)}</td><td><div class="actions tight">
          ${pending ? b('撤销', `type="button" data-revoke="${row.id}" class="danger"`) : ''}
          ${!existing || existing.is_active ? b(existing ? '重发重置邀请' : '重新邀请', `type="button" data-reissue="${row.id}"`) : ''}
        </div></td></tr>`;
    })) : empty('暂无邀请。', '暂无邀请。')}</section>`;
  const inviteForm = app.root.querySelector('#invite-form');
  inviteForm.elements.role.addEventListener('change', () => {
    const customer = inviteForm.elements.role.value === 'customer';
    inviteForm.elements.company_id.disabled = !customer;
    inviteForm.elements.company_id.required = customer;
  });
  app.bindForm('#invite-form', async (_form, data) => {
    const result = await app.api('invitations/', {method: 'POST', body: {
      email: data.email, role: data.role, company_id: data.role === 'customer' ? Number(data.company_id) : null,
    }});
    await usersPage(app, result);
    app.root.querySelector('#invite-result').scrollIntoView({block: 'start'});
    app.notify('Invitation created.', '邀请已创建。');
  });
  app.bindForm('.member-form', async (form, data) => {
    const user = users.find(item => item.id === Number(form.dataset.userId));
    if (!window.confirm(`确认变更 ${user.email} 的企业关联？该账号的资料和文件权限会随之改变。`)) return;
    await app.api('memberships/', {method: 'POST', body: {user_id: user.id, company_id: data.company_id ? Number(data.company_id) : null}});
    await usersPage(app);
    app.notify('Company association saved.', '企业关联已保存。');
  });
  app.bindAction('[data-status]', async event => {
    const user = users.find(item => item.id === Number(event.currentTarget.dataset.status));
    if (!window.confirm(`确认${user.is_active ? '停用' : '启用'} ${user.email}？${user.is_active ? '已有登录会话将失效。' : ''}`)) return;
    await app.api(`accounts/${user.id}/status/`, {method: 'POST', body: {active: !user.is_active}});
    await usersPage(app);
    app.notify('Account status updated.', '账号状态已更新。');
  });
  async function reset(user) {
    if (!window.confirm(`为 ${user.email} 创建密码重置邀请？此前未使用的邀请会失效；密码由本人重新设置。`)) return;
    const result = await app.api('invitations/', {method: 'POST', body: {email: user.email, role: user.role,
      company_id: user.membership__company_id ?? null, reset: true}});
    await usersPage(app, result);
  }
  app.bindAction('[data-reset]', async event => reset(users.find(item => item.id === Number(event.currentTarget.dataset.reset))));
  app.bindAction('[data-revoke]', async event => {
    if (!window.confirm('撤销后，该邀请链接将立即失效。是否继续？')) return;
    await app.api(`invitations/${event.currentTarget.dataset.revoke}/revoke/`, {method: 'POST'});
    await usersPage(app);
    app.notify('Invitation revoked.', '邀请已撤销。');
  });
  app.bindAction('[data-reissue]', async event => {
    const row = invitations.find(item => item.id === Number(event.currentTarget.dataset.reissue));
    const user = users.find(item => item.email === row.email);
    if (user) return reset(user);
    if (!window.confirm(`重新邀请 ${row.email}？旧邀请会失效。`)) return;
    const result = await app.api('invitations/', {method: 'POST', body: {email: row.email, role: row.role, company_id: row.company_id}});
    await usersPage(app, result);
  });
  if (freshInvitation) app.bindAction('#copy-invite', async () => {
    try {
      await navigator.clipboard.writeText(inviteLink);
      app.notify('Invitation link copied.', '邀请链接已复制。');
    } catch (_) {
      const input = app.root.querySelector('[name=invitation_link]');
      input.focus(); input.select();
      app.notify('Select and copy the link manually.', '浏览器未允许自动复制，链接已选中，请手动复制。');
    }
  });
}

async function productsPage(app, currentPage = 1) {
  const {products} = await app.api('products/');
  const pageSize = 10, pageCount = Math.max(1, Math.ceil(products.length / pageSize));
  let page = Math.max(1, Math.min(currentPage, pageCount));
  function drawPage() {
    const start = (page - 1) * pageSize, shown = products.slice(start, start + pageSize);
    app.root.innerHTML = head('产品维护', '仅展示已核实的产品信息。不设公开售价，不模拟实时库存。',
      b('新增产品', 'type="button" class="primary" data-new-product')) + `<section class="panel products-panel">
      ${products.length ? table(['型号', '类别', '中文名称', '英文名称', '单位', '状态', '版本', '操作'], shown.map(product => `<tr data-product="${product.id}">
        <td><a href="#admin-product-${product.id}">${esc(product.model)}</a></td><td>${esc(product.family.toUpperCase())}</td>
        <td>${esc(product.name_zh)}</td><td>${esc(product.name_en)}</td><td>${esc(product.unit)}</td>
        <td><span class="badge ${product.is_active ? 'approved' : 'cancelled'}">${product.is_active ? '已上架' : '已下架'}</span></td>
        <td>v${product.revision}</td><td><div class="actions tight"><a href="#admin-product-${product.id}">编辑</a>
        ${b(product.is_active ? '下架' : '上架', `type="button" data-toggle-product="${product.id}"`)}</div></td></tr>`)) : empty('暂无产品。', '暂无产品。')}
      <div class="products-list-footer"><span role="status" aria-live="polite">显示 ${shown.length ? `${start + 1}–${start + shown.length}` : '0'}，共 ${products.length} 个产品</span><div class="products-pagination" role="group" aria-label="产品列表分页"><span>每页 10 个</span>${b('上一页', `type="button" data-product-page="-1" ${page === 1 ? 'disabled' : ''}`)}<span class="products-page-number">第 ${page} / ${pageCount} 页</span>${b('下一页', `type="button" data-product-page="1" ${page === pageCount ? 'disabled' : ''}`)}</div></div>
      <p class="muted small">下架不会删除历史报价、订单或技术附件。正式参数由管理员核实后维护。</p></section>`;
    app.root.querySelectorAll('[data-product-page]').forEach(button => button.addEventListener('click', () => {
      if (app.root.dataset.writeBusy) return;
      const step = button.dataset.productPage;
      page = Math.max(1, Math.min(page + Number(step), pageCount));
      drawPage();
      const control = app.root.querySelector(`[data-product-page="${step}"]:not(:disabled)`) || app.root.querySelector('[data-product-page]:not(:disabled)');
      control?.focus({preventScroll:true});
    }));
    app.bindAction('[data-new-product]', async () => app.go('admin-product-new'));
    app.bindAction('[data-toggle-product]', async event => {
      const product = products.find(item => item.id === Number(event.currentTarget.dataset.toggleProduct));
      if (!window.confirm(`确认${product.is_active ? '下架' : '上架'} ${product.model}？历史交易记录会保留。`)) return;
      await app.api(`products/${product.id}/`, {method: 'POST', body: {is_active: !product.is_active, expected_revision: product.revision}});
      await productsPage(app, page);
      app.notify('Product visibility updated.', '产品上下架状态已更新。');
    });
  }
  drawPage();
}

async function productEditor(app, id) {
  const product = id ? await app.api(`products/${id}/`) : {family: 'pp', unit: 'kg', is_active: true};
  app.root.innerHTML = head(id ? `编辑产品 · ${product.model}` : '新增产品',
    id ? `当前版本 v${product.revision}。保存新版本不会覆盖历史交易快照。` : '填写真实、已核实的产品资料。', '<a class="product-back" href="#admin-products">返回产品列表</a>') + `
    <section class="panel product-editor"><form id="product-form"><section class="product-form-section" aria-labelledby="product-info-heading">
      <div class="product-section-heading"><span>01</span><div><h2 id="product-info-heading">产品信息</h2><p>维护型号、双语介绍与展示状态，带 * 的项目为必填。</p></div></div><div class="form-grid">
      ${f('model', '型号', product.model, {required: true, maxlength: 80})}
      ${f('family', '材料类别', product.family, {options: [['pp', '聚丙烯 PP'], ['cf', '碳纤维 CF']], required: true})}
      ${f('name_zh', '中文名称', product.name_zh, {required: true, maxlength: 200})}
      ${f('name_en', '英文名称', product.name_en, {required: true, maxlength: 200})}
      ${f('description_zh', '中文介绍', product.description_zh, {type: 'textarea', maxlength: 12000, rows: 6})}
      ${f('description_en', '英文介绍', product.description_en, {type: 'textarea', maxlength: 12000, rows: 6})}
      ${f('unit', '计价单位', product.unit, {options: [['kg', 'kg · 千克'], ['t', 't · 吨']], required: true})}
      ${f('is_active', '展示状态', String(product.is_active), {options: [['true', '上架'], ['false', '下架']]})}
    </div></section><section class="product-form-section product-attachment-section" aria-labelledby="product-attachment-heading">
      <div class="product-section-heading"><span>02</span><div><h2 id="product-attachment-heading">技术附件 <small>可选</small></h2><p id="product-file-help">支持 PDF、JPG 或 PNG，单个不超过 10 MiB。保存产品时一并上传。</p></div></div>
      <div class="product-attachment-grid"><div>
        <label class="product-file-picker" for="product-file">
          <span class="product-file-icon">${icon('document')}</span><span class="product-file-copy"><strong id="product-file-title">选择技术附件</strong><span id="product-file-status" aria-live="polite">点击此处，添加产品规格书或技术资料</span></span><span class="product-file-action" aria-hidden="true">选择文件 ${icon('add')}</span>
          <input id="product-file" name="file" type="file" accept=".pdf,.jpg,.jpeg,.png" aria-label="选择技术附件" aria-describedby="product-file-help product-file-status">
        </label><button type="button" id="clear-product-file" class="product-clear-file" hidden>移除已选文件</button>
      </div><div class="product-current-document">${product.technical_document ? `<div class="product-document-title">${icon('checkCircle')}<strong>已保存的附件</strong></div><a href="/app/api/documents/${product.technical_document}/download/">下载当前技术附件 ${icon('arrowUpRight')}</a>
        <label class="checkbox"><input name="remove_document" type="checkbox">解除当前附件关联，保留历史文件</label>` : `<div class="product-document-title">${icon('files')}<strong>尚未添加附件</strong></div><p>可添加产品规格书、检测报告等资料，方便登录用户查阅。</p>`}<small>新附件不会覆盖历史版本。</small></div></div>
    </section><div class="product-form-actions"><span>确认信息后保存至产品目录</span><div class="actions"><a class="product-cancel" href="#admin-products">取消</a>${b('保存产品', 'type="submit" class="primary"')}</div></div></form></section>`;
  const fileInput = app.root.querySelector('#product-file');
  const clearFile = app.root.querySelector('#clear-product-file');
  function updateFileSelection() {
    const file = fileInput.files[0];
    app.root.querySelector('#product-file-title').textContent = file ? file.name : '选择技术附件';
    app.root.querySelector('#product-file-status').textContent = file
      ? `${file.size < 1024 * 1024 ? `${Math.max(1, Math.ceil(file.size / 1024))} KB` : `${(file.size / 1024 / 1024).toFixed(1)} MB`} · 待保存，可点击重新选择`
      : '点击此处，添加产品规格书或技术资料';
    app.root.querySelector('.product-file-picker').classList.toggle('has-file', Boolean(file));
    clearFile.hidden = !file;
  }
  fileInput.addEventListener('change', updateFileSelection);
  clearFile.addEventListener('click', () => {
    fileInput.value = '';
    fileInput.dispatchEvent(new Event('change', {bubbles: true}));
    fileInput.focus();
  });
  app.bindForm('#product-form', async (form, data) => {
    let documentId = data.remove_document ? null : product.technical_document ?? null;
    const file = form.elements.file.files[0];
    if (file && data.remove_document) { app.notify('Choose replacement or removal, not both.', '请选择替换附件或解除关联，不要同时操作。', true); return; }
    if (file) {
      const upload = new FormData(); upload.set('kind', 'product'); upload.set('file', file);
      documentId = (await app.api('documents/', {method: 'POST', body: upload})).id;
    }
    const body = Object.fromEntries(['model', 'family', 'name_en', 'name_zh', 'description_en', 'description_zh', 'unit'].map(key => [key, data[key]]));
    body.is_active = data.is_active === 'true'; body.technical_document = documentId;
    if (id) body.expected_revision = product.revision;
    await app.api(id ? `products/${id}/` : 'products/', {method: 'POST', body});
    delete form.dataset.dirty;
    app.notify('Product saved.', '产品已保存。');
    app.go('admin-products');
  });
}

async function recordsPage(app, before = null) {
  const result = await app.api(`audit/${before ? `?before=${encodeURIComponent(before)}` : ''}`);
  app.root.innerHTML = head('操作审计', '只读记录真实业务操作、操作者和版本。不会记录密码、会话令牌或文件全文。') + `
    <div class="hint">记录用于内部追溯，不代表防数据库管理员篡改的存证系统。</div>
    <section class="panel audit-panel">${result.items.length ? table(['时间', '操作者', '操作', '对象 / 版本', '变更摘要'], result.items.map(item => `<tr>
        <td>${esc(date(item.created_at))}</td><td>${esc(item.actor_email)}</td><td>${esc(item.action)}</td>
        <td>${esc(item.target)}${item.version !== null ? ` · v${item.version}` : ''}</td>
        <td><details class="audit-record"><summary><span class="audit-record-label audit-label-closed">展开记录</span><span class="audit-record-label audit-label-open">收起记录</span><span class="audit-record-chevron" aria-hidden="true"></span></summary><div class="audit-record-content"><div class="audit-record-heading"><strong>记录详情</strong><span>只读 · JSON</span></div><pre tabindex="0" aria-label="变更记录详情">${esc(JSON.stringify(item.detail, null, 2))}</pre></div></details></td></tr>`))
      : empty('暂无记录。', '暂无记录。')}
      <div class="pagination actions">${before ? b('返回最新记录', 'type="button" data-latest') : ''}
      ${result.next_cursor ? b('查看更早记录', `type="button" data-before="${result.next_cursor}"`) : ''}</div></section>`;
  app.bindAction('[data-before]', async event => recordsPage(app, event.currentTarget.dataset.before));
  app.bindAction('[data-latest]', async () => recordsPage(app));
}

export async function renderAdmin(app, route) {
  if (app.user?.role !== 'admin') { app.root.innerHTML = empty('无管理权限。', '无管理权限。'); return; }
  if (route === 'admin-users') return usersPage(app);
  if (route === 'admin-products') return productsPage(app);
  if (route === 'admin-product-new') return productEditor(app);
  if (/^admin-product-\d+$/.test(route)) return productEditor(app, Number(route.split('-').pop()));
  if (route === 'admin-mail') return renderMail(app);
  if (route === 'admin-audit') return recordsPage(app);
  app.root.innerHTML = empty('管理页面不存在。', '管理页面不存在。');
}
