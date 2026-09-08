import {api} from './api.js';
import {t, esc, lang, setLanguage, state, badge, date, empty, errorText} from './ui.js';
import {renderCompany, renderInquiry, renderInquiries} from './buyer.js';
import {renderOrder, renderOrders} from './orders.js';
import {renderAdmin} from './admin.js';
import {extraEvents, documentLabels} from './i18n-extra.js';
import {icon} from './icons.js';

const root = document.querySelector('#content');
const message = document.querySelector('#global-message');
let user, currentRoute = '', navigating = false;
function notify(en, zh, error = false) {
  message.textContent = t(en, zh); message.classList.toggle('error', error); message.hidden = false;
  if (error) message.focus();
}
function failure(error) {
  const text = errorText(error.code || 'network'); notify(text, text, true);
  if (error.status === 401) {
    const link = document.createElement('a'); link.href = '/app/login/'; link.target = '_blank'; link.rel = 'noopener';
    link.textContent = t(' Sign in in a new tab', ' 在新标签页重新登录'); message.append(link);
  }
}
function bindForm(selector, callback) {
  root.querySelectorAll(selector).forEach(form => {
    form.noValidate = true;
    form.addEventListener('submit', async event => {
    event.preventDefault(); if (form.dataset.busy || root.dataset.writeBusy) return;
    if (!form.checkValidity()) {notify('Please complete the required fields in the indicated format.','请按提示格式补全必填项。',true);form.querySelector(':invalid')?.focus();return;}
    root.dataset.writeBusy='1';form.dataset.busy = '1'; form.setAttribute('aria-busy', 'true');
    const controls = [...root.querySelectorAll('button')].map(el=>[el,el.disabled]); controls.forEach(([el]) => el.disabled = true);
    message.hidden = true;
    try { await callback(form, Object.fromEntries(new FormData(form)), event.submitter); }
    catch (error) { failure(error); }
    finally {delete root.dataset.writeBusy; delete form.dataset.busy; form.removeAttribute('aria-busy'); controls.forEach(([el,disabled]) => el.disabled = disabled); }
  });});
}
function bindAction(selector, callback) {
  root.querySelectorAll(selector).forEach(el => el.addEventListener('click', async event => {
    event.preventDefault(); if (el.dataset.busy || root.dataset.writeBusy) return;
    root.dataset.writeBusy='1';el.dataset.busy = '1'; el.disabled = true; message.hidden = true;
    try { await callback(event); } catch (error) { failure(error); }
    finally {delete root.dataset.writeBusy; delete el.dataset.busy; el.disabled = false; }
  }));
}
function go(hash) { const target = '#' + hash.replace(/^#/, ''); if (location.hash === target) render(); else location.hash = target; }
const app = {root, get user() {return user;}, api, t, esc, notify, go, refresh: () => render(), bindForm, bindAction};
function head(en, zh, subEn, subZh) {
  return `<div class="page-head"><div><div class="eyebrow">OECN / ${esc(t('WORKSPACE', '业务工作台'))}</div><h1>${esc(t(en, zh))}</h1><p class="lead">${esc(t(subEn, subZh))}</p></div></div>`;
}
function navigation() {
  const customer = user.role === 'customer', admin = user.role === 'admin';
  const items = [['overview','Overview','工作概览','overview'],['inquiries','Inquiries & quotes','询价与报价','inquiries'],['orders','Orders & contracts','订单与合同','orders'],['company',customer ? 'Company profile' : 'Companies', '企业资料','company'],['files','Files','文件中心','files'],['notifications','Notifications','站内通知','notifications']];
  if (admin) items.push(['admin-users','Accounts & invitations','账号与邀请','users'],['admin-products','Products','产品管理','products'],['admin-audit','Audit records','操作记录','audit'],['admin-mail','Test outbox','测试发件箱','mail']);
  document.querySelector('#navigation').innerHTML = items.map(([key,en,zh,glyph]) => `<a href="#${key}" data-nav="${key}"><span class="nav-mark">${icon(glyph)}</span><span>${esc(t(en,zh))}</span></a>`).join('');
  document.querySelector('#role-label').textContent = state(user.role) + t(' / WORKSPACE',' / 工作台');
  document.title = t('OECN · Workspace','OECN · 业务工作台');
  document.querySelector('#navigation').setAttribute('aria-label',t('Workspace navigation','工作台导航'));
  document.querySelector('.skip').textContent=t('Skip to content','跳至正文');
  document.querySelector('#account-label').textContent = user.email;
  document.querySelector('#password-link').textContent = t('Change password','修改密码');
  document.querySelector('#logout').textContent = t('Sign out','退出登录');
  document.querySelector('#local-note').textContent = t('Local trial · Test data only','本地试运行 · 仅限测试数据');
  document.querySelector('#language-toggle').textContent = lang() === 'zh' ? 'EN' : '中文';
  document.querySelector('#refresh-workspace').textContent = t('Refresh','刷新');
  document.querySelector('#notification-label').innerHTML = icon('notifications')+`<span>${t('Notifications','通知')}</span>`;
  document.querySelector('#workspace-footer').textContent = t('Independent internal trial. Contract confirmations are system records, not electronic signatures.','独立内部试运行。合同确认仅为系统操作记录，不是电子签署。');
}
async function unread() {
  try { const data = await api('notifications/'); document.querySelector('#unread').textContent = data.unread_count; } catch (_) { /* The current page reports request failures. */ }
}
async function overview() {
  const [inq, ord, companies] = await Promise.all([api('inquiries/'),api('orders/'),api('companies/')]);
  const queries = inq.inquiries, orders = ord.orders;
  root.innerHTML = head('A clearer path to your next order.', '让下一笔合作，清晰向前。', 'Your company, inquiries and contracts — in one place.', '企业、询价与合同，在同一处推进。') +
    `<div class="stats">${[[t('Inquiries','询价'),queries.length,'inquiries'],[t('Awaiting contract','待合同确认'),orders.filter(o=>o.status==='pending_contract').length,'orders'],[t('In execution','执行中'),orders.filter(o=>o.status==='executing').length,'execution'],[t('Companies','企业'),companies.companies.length,'company']].map(([label,n,glyph])=>`<div class="stat"><div class="stat-heading"><small>${esc(label)}</small>${icon(glyph)}</div><strong>${n}</strong></div>`).join('')}</div>`+
    `<div class="grid-2"><a class="link-card" href="${user.role==='customer'?'#inquiry-new':'#inquiries'}"><div class="eyebrow">01 / ${t('MATERIALS','材料')}</div><h2>${t('From a material to a quotation','从一个型号，到一份报价')} ↗</h2><p class="lead">${t('One inquiry, one grade. Your requirements stay in their original language.','单张询价对应单个型号，原始需求按填写语言保留。')}</p></a><a class="link-card" href="#company"><div class="eyebrow">02 / ${t('COMPANY','企业')}</div><h2>${t('Company verification','企业资料审核')} ↗</h2><p class="lead">${t('Inquire at any time. Company approval is required to accept a quotation.','可先提交询价；接受报价生成订单前，须通过企业审核。')}</p></a></div>`+
    `<section class="panel" style="margin-top:24px"><div class="panel-head"><h2>${t('Recent inquiries','最近询价')}</h2><a href="#inquiries">${t('View all','查看全部')} →</a></div>${queries.length ? `<div class="table-wrap"><table><thead><tr><th>ID</th><th>${t('Grade','型号')}</th><th>${t('Company','企业')}</th><th>${t('Status','状态')}</th></tr></thead><tbody>${queries.slice(0,5).map(q=>`<tr><td><a href="#inquiry-${q.id}">RFQ-${q.id}</a></td><td>${esc(q.product?.model || t('Material selection','待选型'))}</td><td>${esc(q.company_name)}</td><td>${badge(q.status)}</td></tr>`).join('')}</tbody></table></div>` : empty()}</section>`;
}
const eventNames = {
  ...extraEvents,
  'invitation.created':['Invitation created','已创建邀请'], 'account.created':['Account created','已创建账号'],
  'company.submitted':['Company submitted for review','企业已提交审核'], 'company.approved':['Company approved','企业审核通过'],
  'company.returned':['Company returned for changes','企业资料已退回'], 'company.sales_assigned':['Sales representative assigned','已分配销售'],
  'inquiry.submitted':['Inquiry submitted','询价已提交'], 'inquiry.product_clarified':['Product clarified','已明确产品型号'],
  'inquiry.change_requested':['Changes requested','收到修改需求'], 'quote.published':['Quotation published','报价已发布'],
  'quote.withdrawn':['Quotation withdrawn','报价已撤回'], 'quote.accepted':['Quotation accepted; order created','报价已接受并生成订单'],
  'contract.uploaded':['New contract version available','有新的合同版本'], 'contract.confirmed':['Contract version confirmed','合同版本已确认'],
  'order.executing':['Order in execution','订单已进入执行'], 'order.cancelled':['Order cancelled','订单已取消'],
  'order.cancellation_requested':['Cancellation requested','收到取消申请'], 'order.cancellation_approved':['Cancellation approved','取消申请已批准'],
  'order.cancellation_rejected':['Cancellation rejected','取消申请已驳回'],
};
function targetLabel(target) {
  const [kind,id]=target.split(':');
  const names={company:t('Company','企业'),company_submission:t('Company submission','企业提交'),inquiry:t('Inquiry','询价'),inquiry_change:t('Change request','修改需求'),quote:t('Quotation','报价'),order:t('Order','订单'),contract:t('Contract','合同'),cancellation:t('Cancellation request','取消申请'),user:t('Account','账号'),invitation:t('Invitation','邀请'),document:t('Document','文件'),product:t('Product','产品')};
  return (names[kind]||t('Record','记录'))+(id?' #'+id:'');
}
async function notifications() {
  const data = await api('notifications/');
  root.innerHTML = head('Notifications','站内通知','Only notifications available to your current account and company.','仅展示当前账号及所属企业权限内的通知。') + `<section class="panel"><ul class="timeline" id="notification-items"></ul><div class="pagination"><button id="load-more" ${data.next_cursor?'':'hidden'}>${t('Load earlier','加载更早')}</button></div></section>`;
  let cursor = data.next_cursor;
  const append = items => {
    const list = root.querySelector('#notification-items');
    if (!items.length && !list.children.length) list.innerHTML = empty();
    for (const row of items) {
      const li = document.createElement('li'); li.className = row.read_at ? '' : 'unread';
      li.innerHTML = `<strong>${esc(eventNames[row.action] ? t(...eventNames[row.action]) : t('Business record updated','业务记录已更新'))}</strong><br><small>${esc(targetLabel(row.target))} · ${date(row.created_at)} ${row.version ? ' · v'+row.version : ''}</small>${row.read_at ? '' : `<div><button class="text-button" data-read="${row.id}">${t('Mark as read','标为已读')}</button></div>`}`;
      list.append(li);
      li.querySelector('button')?.addEventListener('click', async event=> { const el=event.currentTarget; el.disabled=true; try {await api(`notifications/${row.id}/read/`,{method:'POST'}); li.classList.remove('unread'); el.remove(); await unread();}catch(error){failure(error);el.disabled=false;} });
    }
  };
  append(data.items);
  bindAction('#load-more', async()=> { const more=await api(`notifications/?before=${cursor}`); cursor=more.next_cursor; append(more.items); root.querySelector('#load-more').hidden=!cursor; });
}
async function files() {
  const data = await api('documents/list/');
  root.innerHTML=head('File centre','文件中心','Private company records and technical documents. Every download checks current access.','企业私有文件及技术资料。每次下载均重新检查当前权限。')+`<section class="panel">${data.documents.length ? `<div class="table-wrap"><table><thead><tr><th>${t('File','文件')}</th><th>${t('Category','类别')}</th><th>${t('Size','大小')}</th><th>${t('Uploaded','上传时间')}</th></tr></thead><tbody>${data.documents.map(d=>`<tr><td><a href="/app/api/documents/${d.id}/download/">${esc(d.name)}</a></td><td>${esc(documentLabels[d.kind]?t(...documentLabels[d.kind]):t('Document','文件'))}</td><td>${(d.size/1024).toFixed(1)} KiB</td><td>${date(d.created_at)}</td></tr>`).join('')}</tbody></table></div>`:empty()}</section>`;
}
async function render() {
  if (!user) return;
  const route = location.hash.slice(1) || (new URLSearchParams(location.search).has('product') ? 'inquiry-new' : 'overview');
  currentRoute = route; navigation();
  const activeKey = route.startsWith('inquiry') ? 'inquiries' : route.startsWith('order') ? 'orders' : route.startsWith('company') ? 'company' : route.startsWith('admin-product') ? 'admin-products' : route;
  const selected=document.querySelector(`[data-nav="${CSS.escape(activeKey)}"]`);
  selected?.classList.add('active');selected?.setAttribute('aria-current','page');
  document.querySelector('#breadcrumb').textContent = document.querySelector('.active')?.textContent || t('Workspace','工作台');
  root.innerHTML=empty('Loading…','正在加载…'); root.setAttribute('aria-busy','true'); navigating=true;
  try {
    if(route==='overview') await overview();
    else if(route==='inquiries') await renderInquiries(app);
    else if(/^inquiry-(new|\d+)$/.test(route)) await renderInquiry(app,route.split('-')[1]);
    else if(route==='orders') await renderOrders(app);
    else if(/^order-\d+$/.test(route)) await renderOrder(app,Number(route.split('-')[1]));
    else if(/^company(-\d+)?$/.test(route)) await renderCompany(app,Number(route.split('-')[1]) || null);
    else if(route==='notifications') await notifications();
    else if(route==='files') await files();
    else if(route.startsWith('admin-') && user.role==='admin') await renderAdmin(app,route);
    else root.innerHTML=empty('Page not found. Use the navigation to continue.','页面不存在，请使用导航继续。');
  } catch(error) {root.innerHTML=empty('Unable to load this page.','页面加载失败。')+`<button id="retry-page">${t('Try again','重试')}</button>`; bindAction('#retry-page',render); failure(error);}
  finally {root.removeAttribute('aria-busy'); navigating=false; await unread();}
  if(location.hash.slice(1) && location.hash.slice(1)!==currentRoute) await render();
}
window.addEventListener('hashchange',()=>{
  if(root.dataset.writeBusy && root.querySelector('form[data-dirty="1"]')){history.replaceState(null,'',location.pathname+location.search+'#'+currentRoute);notify('Please wait for the current operation to finish.','请等待当前操作完成。');return;}
  if(root.querySelector('form[data-dirty="1"]')&&!window.confirm(t('Leave this page and discard unsaved changes?','离开此页并放弃未保存的修改？'))){history.replaceState(null,'',location.pathname+location.search+'#'+currentRoute);return;}
  if(!navigating){message.hidden=true;render();}
});
window.addEventListener('beforeunload',event=> {if(root.querySelector('form[data-dirty="1"]')){event.preventDefault();event.returnValue='';}});
root.addEventListener('input',event=> { const form=event.target.closest('form'); if(form)form.dataset.dirty='1'; });
document.querySelector('#language-toggle').addEventListener('click',()=>{
  if(root.querySelector('form[data-dirty="1"]')){notify('Save your changes before switching language. Your entries have been kept.','请先保存修改再切换语言，当前输入已保留。',true);return;}
  setLanguage(lang()==='zh'?'en':'zh');message.hidden=true;render();
});
document.querySelector('#refresh-workspace').addEventListener('click',()=>{
  if(root.dataset.writeBusy)return;
  if(root.querySelector('form[data-dirty="1"]')&&!window.confirm(t('Refresh and discard unsaved changes?','刷新并放弃未保存的修改？')))return;
  message.hidden=true;render();
});
setInterval(()=>{if(user&&!document.hidden)unread();},30000);
document.querySelector('#logout').addEventListener('click',async()=>{try{await api('logout/',{method:'POST'});root.querySelectorAll('form').forEach(f=>delete f.dataset.dirty);location.assign('/app/login/');}catch(error){failure(error);}});
(async()=> {try {const session=await api('session/');user=session.user;if(!user){location.assign('/app/login/?next='+encodeURIComponent(location.pathname+location.search));return;}if(user.role!=='customer')setLanguage('zh');else setLanguage(lang());await render();}catch(error){failure(error);}})();
