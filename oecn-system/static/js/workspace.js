import {api} from './api.js';
import {t, esc, lang, setLanguage, state, badge, date, empty, errorText} from './ui.js';
import {renderCompany, renderInquiry, renderInquiries} from './buyer.js';
import {renderOrder, renderOrders} from './orders.js';
import {renderDirectOrder} from './direct-orders.js';
import {renderAdmin} from './admin.js';
import {extraEvents, documentLabels} from './i18n-extra.js';
import {icon} from './icons.js';
import {renderBuyerOverview} from './overview.js';
import {renderAccountSettings,renderWorkspaceGuide} from './sidebar-pages.js';

const root = document.querySelector('#content');
const message = document.querySelector('#global-message');
// A running local worker can keep an older cached workspace template after static JS changes.
if (!document.querySelector('#attention-link')) {
  document.querySelector('#notification-link')?.insertAdjacentHTML('beforebegin',
    '<a href="#overview" id="attention-link" hidden><span>To do</span><strong id="attention-count">0</strong></a>');
}
if (!document.querySelector('#pending-alert')) {
  message.insertAdjacentHTML('beforebegin',
    '<section id="pending-alert" class="pending-alert" role="status" aria-live="polite" hidden><span class="pending-alert-mark" aria-hidden="true">!</span><div class="pending-alert-copy"><strong id="pending-alert-title"></strong><span id="pending-alert-detail"></span></div><a id="pending-alert-action" href="#overview"></a></section>');
}
document.querySelector('#attention-link')?.insertAdjacentHTML('afterbegin',icon('tasks'));
document.querySelector('.pending-alert-mark').innerHTML=icon('tasks');
let refreshing = false;
function updateToolbar() {
  const languageButton = document.querySelector('#language-toggle');
  languageButton.innerHTML = `<span aria-hidden="true" class="${lang()==='zh'?'is-current':''}">中文</span><span aria-hidden="true" class="${lang()==='en'?'is-current':''}">EN</span>`;
  languageButton.setAttribute('aria-label', t('Switch to Chinese. Current language: English.', '切换为英文，当前语言：中文。'));
  languageButton.title = t('Switch to Chinese', '切换为英文');
  languageButton.disabled = refreshing;
  const refreshButton = document.querySelector('#refresh-workspace');
  const label = refreshing ? t('Refreshing…','刷新中…') : t('Refresh','刷新');
  refreshButton.innerHTML = `${icon('refresh')}<span>${label}</span>`;
  refreshButton.setAttribute('aria-label', label);
  refreshButton.setAttribute('aria-busy', String(refreshing));
  refreshButton.title = t('Reload the current page data', '重新获取当前页面数据');
  refreshButton.disabled = refreshing;
}
let user, currentRoute = '', navigating = false, renderQueued = false, navigationKey = '', identityCompanies=null;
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
const app = {root, get user() {return user;}, api, t, esc, notify, reportError: failure, go, refresh: () => render(), bindForm, bindAction};
function head(en, zh, subEn, subZh) {
  const area = user?.role === 'admin' ? t('ADMINISTRATION','管理后台') : user?.role === 'sales' ? t('SALES WORKSPACE','销售工作台') : t('BUYER WORKSPACE','采购工作台');
  return `<div class="page-head"><div><div class="eyebrow">OECN / ${esc(area)}</div><h1>${esc(t(en, zh))}</h1><p class="lead">${esc(t(subEn, subZh))}</p></div></div>`;
}
function initials(value) {
  const parts = String(value || 'OECN').trim().split(/\s+/).filter(Boolean);
  return (parts.length > 1 ? parts.slice(0,2).map(item=>item[0]).join('') : parts[0]?.slice(0,2) || 'OE').toUpperCase();
}
function setIdentity(companies = identityCompanies) {
  identityCompanies=companies;
  const customer = user.role === 'customer';
  const name = customer ? (companies === null ? t('Loading company…','正在加载企业…') : companies[0]?.name || t('Company not linked','尚未关联企业')) : user.role === 'admin' ? t('OECN administration','OECN 管理中心') : t('Assigned customer portfolio','已分配客户组合');
  document.querySelector('#organization-name').textContent = name;
  document.querySelector('#organization-initials').textContent = initials(name);
  document.querySelector('#role-label').textContent = user.role === 'admin' ? t('Administration','管理后台') : user.role === 'sales' ? t('Sales workspace','销售工作台') : t('Company workspace','企业采购空间');
}
function navigation() {
  const key = `${user.role}:${lang()}`;
  if (navigationKey === key) return;
  navigationKey = key;
  if(!document.querySelector('link[href="/static/css/sidebar.css"]')){
    const stylesheet=document.createElement('link');stylesheet.rel='stylesheet';stylesheet.href='/static/css/sidebar.css';document.head.append(stylesheet);
  }
  const customer = user.role === 'customer', admin = user.role === 'admin';
  const business = [['overview','Overview','工作概览','overview'],['inquiries','Inquiry management','询价管理','inquiries'],['orders','Orders & contracts','订单与合同','orders']];
  if(!customer)business.push(['order-new','Directed order','定向订单','contract']);
  if(customer)business.splice(1,0,['tasks','To-do centre','待办中心','tasks']);
  const company = [['company',customer ? 'Company profile' : 'Companies',customer ? '企业认证' : '企业管理','company'],['files','Files','文件中心','files'],['notifications','Notifications','站内通知','notifications']];
  if(customer){
    business.find(([key])=>key==='orders').splice(1,2,'Order centre','订单中心');
    company.splice(2,1,['settings','Account settings','账户设置','settings']);
  }
  document.body.dataset.workspaceRole=user.role;
  document.querySelector('.brand small').textContent=customer?t('Buyer workspace','采购工作台'):'ORIENTAL MATERIALS';
  const bottom=document.querySelector('.sidebar-bottom');
  if(customer&&!document.querySelector('#workspace-help'))bottom.insertAdjacentHTML('beforeend','<a id="workspace-help" href="#help"></a>');
  const help=document.querySelector('#workspace-help');
  if(help){help.hidden=!customer;help.innerHTML=`${t('Workspace guide','使用说明')}${icon('arrowUpRight')}`;}
  const governance = [['admin-users','Accounts & invitations','账号与邀请','users'],['admin-products','Products','产品管理','products'],['admin-contract-preset','Contract defaults','合同资料预填','contract'],['admin-audit','Audit records','操作记录','audit'],['admin-mail','Test outbox','测试发件箱','mail']];
  const groups = [[admin ? ['Business visibility','业务全局'] : customer ? ['Procurement','采购业务'] : ['Sales operations','销售业务'], business],[admin ? ['Company governance','企业与治理'] : ['Company & records','企业与资料'],company]];
  if (admin) groups.push([['System control','系统控制'],governance]);
  const itemHtml = ([key,en,zh,glyph]) => '<a href="#'+key+'" data-nav="'+key+'"><span class="nav-mark">'+icon(glyph)+'</span><span>'+esc(t(en,zh))+'</span>'+(!customer&&key==='overview'?'<span class="nav-review-count" data-overview-count hidden aria-hidden="true"></span>':'')+(!customer&&key==='inquiries'?'<span class="nav-review-count" data-inquiry-count hidden aria-hidden="true"></span>':'')+(!customer&&key==='orders'?'<span class="nav-review-count" data-order-count hidden aria-hidden="true"></span>':'')+(admin&&key==='company'?'<span class="nav-review-count" data-review-count hidden aria-hidden="true"></span>':'')+'</a>';
  document.querySelector('#navigation').innerHTML = groups.map(([label,items])=>`<section class="nav-group"><p>${esc(t(...label))}</p>${items.map(itemHtml).join('')}</section>`).join('');
  setIdentity();
  document.title = user.role === 'admin' ? t('OECN · Administration','OECN · 管理后台') : user.role === 'sales' ? t('OECN · Sales workspace','OECN · 销售工作台') : t('OECN · Buyer workspace','OECN · 采购工作台');
  document.querySelector('#navigation').setAttribute('aria-label',t('Workspace navigation','工作台导航'));
  document.querySelector('.skip').textContent=t('Skip to content','跳至正文');
  document.querySelector('#account-label').textContent = user.email;
  document.querySelector('#password-link').textContent = t('Change password','修改密码');
  document.querySelector('#logout').textContent = t('Sign out','退出登录');
  document.querySelector('#local-note').textContent = t('Local trial · Test data only','本地试运行 · 仅限测试数据');
  document.querySelector('#sidebar-promise').textContent = user.role === 'admin' ? t('Every business rule stays accountable.','让每条业务规则都有据可查。') : user.role === 'sales' ? t('Every assigned customer stays in view.','让每个已分配客户清晰可见。') : t('Every purchase,\nwith a clear next step.','让每一笔采购，\n都有清晰的下一步。');
  if(customer)document.querySelector('.sidebar-kicker').textContent='YOUR PROCUREMENT, ORGANIZED';
  updateToolbar();
  document.querySelector('#attention-link > span').textContent=t('To do','待处理');
  document.querySelector('#notification-label').innerHTML = icon('notifications')+`<span>${t('Notifications','通知')}</span>`;
  document.querySelector('#workspace-footer').textContent = t('Independent internal trial. Contract confirmations are system records, not electronic signatures.','独立内部试运行。合同确认仅为系统操作记录，不是电子签署。');
}
let attentionRefreshBusy = false;
function attentionItems(queries, orders, companies=[]) {
  const items = [];
  if (user.role === 'admin') items.push({label:t('Company reviews','企业认证审核'),count:companies.filter(item=>item.verification_status==='pending').length,href:'#company?status=pending',icon:'company'});
  items.push({label:t('Quotations to prepare','待回复询价'),count:queries.filter(item=>item.management_status==='awaiting_quote').length,href:'#inquiries?status=awaiting_quote',icon:'inquiries'});
  const uploadOrders=orders.filter(item=>item.status==='pending_contract'&&!item.needs_contract_confirmation);
  items.push({label:t('Contracts to upload','待上传合同'),count:uploadOrders.length,href:uploadOrders.length===1?'#order-'+uploadOrders[0].id:'#orders',icon:'contract'});
  const reviewOrders=orders.filter(item=>item.status==='pending_sales_review');
  items.push({label:t('Execution checks','待执行核对'),count:reviewOrders.length,href:reviewOrders.length===1?'#order-'+reviewOrders[0].id:'#orders',icon:'orders'});
  const cancellationOrders=orders.filter(item=>item.status==='cancel_pending');
  items.push({label:t('Cancellation reviews','待处理取消申请'),count:cancellationOrders.length,href:cancellationOrders.length===1?'#order-'+cancellationOrders[0].id:'#orders',icon:'notifications'});
  return items;
}
function attentionMarkup(items) {
  const pending=items.filter(item=>item.count>0);
  const total=pending.reduce((sum,item)=>sum+item.count,0);
  return `<div class="attention-heading"><div><div class="eyebrow">${t('ACTION QUEUE','待处理事项')}</div><h2>${total?t(`${total} items need action`,`${total} 项业务等待处理`):t('Everything is up to date','当前没有待处理事项')}</h2><p>${total?t('Choose a task below to open the record and continue.','选择下方事项，直接进入对应业务继续处理。'):t('Unread notifications are separate from pending business actions.','未读通知与待处理业务分别统计。')}</p></div><strong class="attention-total" aria-label="${esc(t(`${total} pending actions`,`${total} 项待处理`))}">${total}</strong></div>${total?`<div class="attention-links">${pending.map(item=>`<a class="has-pending" href="${item.href}">${icon(item.icon)}<span>${esc(item.label)}</span><strong>${item.count}</strong><span aria-hidden="true">↗</span></a>`).join('')}</div>`:''}`;
}
function setNavCount(key,attribute,count,labelEn,labelZh,href) {
  const link=document.querySelector(`#navigation [data-nav="${key}"]`),badge=link?.querySelector(`[${attribute}]`);
  if(!badge)return;
  badge.hidden=count===0;
  badge.textContent=count>99?'99+':String(count);
  link.href=count?href:'#'+key;
  link.setAttribute('aria-label',count?t(`${labelEn}, ${count} pending`,`${labelZh}，${count} 项待处理`):t(labelEn,labelZh));
}
async function unread() {
  if (!user || attentionRefreshBusy) return;
  attentionRefreshBusy=true;
  try {
    const [notices,companies,queries,orders]=await Promise.all([
      api('notifications/'),
      user.role==='admin'?api('companies/'):Promise.resolve(null),
      user.role!=='customer'?api('inquiries/'):Promise.resolve(null),
      user.role!=='customer'?api('orders/'):Promise.resolve(null),
    ]);
    const unreadCount=notices.unread_count;
    const notificationLink=document.querySelector('#notification-link');
    document.querySelector('#unread').textContent=unreadCount>99?'99+':String(unreadCount);
    notificationLink.classList.toggle('has-unread',unreadCount>0);
    notificationLink.setAttribute('aria-label',t(`Notifications, ${unreadCount} unread`,`通知，${unreadCount} 条未读`));
    if(user.role==='customer')return;
    const items=attentionItems(queries.inquiries,orders.orders,companies?.companies);
    const total=items.reduce((sum,item)=>sum+item.count,0);
    const actionLink=document.querySelector('#attention-link');
    actionLink.hidden=false;
    actionLink.classList.toggle('has-pending',total>0);
    actionLink.querySelector('#attention-count').textContent=total>99?'99+':String(total);
    actionLink.setAttribute('aria-label',t(`${total} pending actions`,`${total} 项待处理`));
    setNavCount('overview','data-overview-count',total,'Overview','工作概览','#overview');
    const alert=document.querySelector('#pending-alert'),first=items.find(item=>item.count>0);
    alert.hidden=!total;
    if(first){
      const signature=items.map(item=>item.count+':'+item.href).join('|');
      if(alert.dataset.signature!==signature){
        alert.querySelector('#pending-alert-title').textContent=t(`${total} business actions need attention`,`有 ${total} 项业务等待处理`);
        alert.querySelector('#pending-alert-detail').textContent=t(`First: ${first.label} (${first.count})`,`优先处理：${first.label}（${first.count}）`);
        const button=alert.querySelector('#pending-alert-action');
        button.href=first.href;
        button.textContent=t('Handle now','立即处理')+' ↗';
        alert.dataset.signature=signature;
      }
    }
    if(user.role==='admin')setNavCount('company','data-review-count',items[0].count,'Companies','企业管理','#company?status=pending');
    setNavCount('inquiries','data-inquiry-count',queries.inquiries.filter(item=>item.management_status==='awaiting_quote').length,'Inquiry management','询价管理','#inquiries?status=awaiting_quote');
    setNavCount('orders','data-order-count',items.slice(user.role==='admin'?2:1).reduce((sum,item)=>sum+item.count,0),'Orders & contracts','订单与合同','#orders');
    if(currentRoute==='overview'&&!navigating){
      const panel=root.querySelector('#attention-panel');
      const signature=items.map(item=>item.count+':'+item.href).join('|');
      if(panel&&panel.dataset.signature!==signature){
        panel.innerHTML=attentionMarkup(items);
        panel.classList.toggle('has-pending',total>0);
        panel.dataset.signature=signature;
      }
      const quoteArea=root.querySelector('#quote-queue-live');
      if(quoteArea){
        const quoteSignature=queries.inquiries.filter(item=>item.management_status==='awaiting_quote').map(item=>item.id).join(',');
        if(quoteArea.dataset.signature!==quoteSignature){
          quoteArea.innerHTML=quoteQueue(queries.inquiries);
          quoteArea.dataset.signature=quoteSignature;
        }
      }
      if(user.role==='admin'){
        const reviewCount=items[0].count;
        const heading=root.querySelector('[data-admin-review-heading]');
        if(heading)heading.textContent=total?t(`${total} business actions need attention.`,`${total} 项业务等待处理。`):t('No business actions are waiting.','当前没有待处理业务。');
        const reviewLink=root.querySelector('[data-admin-review-link]');
        if(reviewLink){
          reviewLink.href=first?.href||'#company';
          reviewLink.firstChild.textContent=total?t('Handle first task ','处理首项待办 '):t('View companies ','查看企业 ');
        }
        const reviewMetric=root.querySelector('.stats .stat:first-child strong');
        if(reviewMetric)reviewMetric.textContent=String(reviewCount);
        const reviewCommand=root.querySelector('.command-list>a:first-child b');
        if(reviewCommand)reviewCommand.textContent=String(reviewCount);
      }
    }
  } catch (_) { /* Keep the last known counts until the next refresh. */ }
  finally {attentionRefreshBusy=false;}
}
async function overview(tasksOnly=false) {
  const [inq, ord, companies] = await Promise.all([api('inquiries/'),api('orders/'),api('companies/')]);
  const queries = inq.inquiries, orders = ord.orders;
  setIdentity(companies.companies);
  if (user.role === 'admin') return adminOverview({queries,orders,companies:companies.companies});
  const customer = user.role === 'customer', company = companies.companies[0];
  if(customer)return renderBuyerOverview({root,queries,orders,company,tasksOnly});
  const metrics = [[t('Inquiries','询价'),queries.length,'inquiries'],[t('Awaiting contract','待合同确认'),orders.filter(o=>o.status==='pending_contract').length,'orders'],[t('In execution','执行中'),orders.filter(o=>o.status==='executing').length,'execution'],[customer?t('Company status','企业状态'):t('Assigned companies','已分配企业'),customer?(company?state(company.verification_status):'—'):companies.companies.length,'company']];
  root.innerHTML = head(customer ? 'Good to have you back.' : 'Keep every customer moving.', customer ? '欢迎回来，采购工作从这里继续。' : '让每个客户，都有清晰的下一步。', customer ? 'Track verification, inquiries, quotations and contracts from one calm workspace.' : 'Your assigned companies, inquiries and orders — in one operational view.', customer ? '企业认证、询价、报价与合同，集中在一个清晰的工作台。' : '集中查看已分配企业、询价与订单。') +
    `<section class="workspace-welcome"><div><div class="eyebrow">${customer?t('NEXT ACTION','下一步'):t('TODAY\'S PORTFOLIO','今日客户')}</div><h2>${customer?t('Start with a material, finish with a traceable order.','从选材料开始，到可追溯的订单。'):t('Prioritize the requests that need your response.','优先处理等待响应的客户需求。')}</h2><p>${customer?t('One inquiry corresponds to one grade. All quotation and contract versions remain visible.','一张询价对应一个型号，报价与合同版本全程留痕。'):t('Only customers assigned to you appear here.','此处仅展示分配给你的客户。')}</p></div><a class="primary-action" href="${customer?'#inquiry-new':'#inquiries'}">${customer?t('Create an inquiry','创建询价'):t('Review inquiries','处理询价')} <span>↗</span></a></section>`+
    `<section class="attention-panel ${attentionItems(queries,orders).some(item=>item.count)?'has-pending':''}" id="attention-panel" aria-live="polite">${attentionMarkup(attentionItems(queries,orders))}</section>`+
    `<div id="quote-queue-live">${quoteQueue(queries)}</div>`+
    metricCards(metrics)+
    `<div class="overview-grid"><section class="panel recent-panel"><div class="panel-head"><div><div class="eyebrow">01 / ${t('PROCUREMENT','采购进度')}</div><h2>${t('Recent inquiries','最近询价')}</h2></div><a href="#inquiries">${t('View all','查看全部')} →</a></div>${inquiryTable(queries)}</section>${companySummary(company,customer,companies.companies.length)}</div>`+
    `<section class="quick-actions"><div class="section-intro"><div class="eyebrow">03 / ${t('SHORTCUTS','快捷入口')}</div><h2>${t('Continue the work','继续处理')}</h2></div><div class="quick-action-list"><a href="${customer?'#inquiry-new':'#inquiries'}">${icon('inquiries')}<span><strong>${customer?t('New material inquiry','新建材料询价'):t('Inquiry queue','询价队列')}</strong><small>${customer?t('Select one grade and describe the requirement.','选择单个型号并填写需求。'):t('Review requirements and publish quotations.','查看需求并发布报价。')}</small></span><b>↗</b></a><a href="#orders">${icon('orders')}<span><strong>${t('Orders & contracts','订单与合同')}</strong><small>${t('Review locked terms and contract versions.','核对锁定条款与合同版本。')}</small></span><b>↗</b></a></div></section>`;
}
function quoteQueue(queries) {
  const pending=queries.filter(q=>q.management_status==='awaiting_quote');
  if(!pending.length)return '';
  return `<section class="panel quote-queue" aria-label="${esc(t('Quotations waiting','待报价询价'))}"><div class="panel-head"><div><div class="eyebrow">QUOTE ACTIONS</div><h2>${t('New requests need a quotation','新询价等待报价')} <span class="quote-queue-count">${pending.length}</span></h2><p class="lead">${t('Open a request to review its requirements and prepare a quotation.','点击询价查看需求，填写并发布报价。')}</p></div><a href="#inquiries?status=awaiting_quote">${t('View all pending','查看全部待报价')} →</a></div><div class="quote-queue-list">${pending.slice(0,3).map(q=>`<a href="#inquiry-${q.id}"><strong>RFQ-${q.id} · ${esc(q.product?.model||t('Material selection','待选型'))}</strong><span>${esc(q.company_name)} · ${esc(q.quantity||'—')} ${esc(q.unit)}</span><b>→</b></a>`).join('')}</div></section>`;
}
function metricCards(metrics) {
  return `<div class="stats">${metrics.map(([label,n,glyph])=>`<article class="stat"><div class="stat-heading"><small>${esc(label)}</small>${icon(glyph)}</div><strong>${esc(String(n))}</strong><span class="stat-rule"></span></article>`).join('')}</div>`;
}
function inquiryTable(queries) {
  return queries.length ? `<div class="table-wrap"><table><thead><tr><th>ID</th><th>${t('Grade','型号')}</th><th>${t('Company','企业')}</th><th>${t('Status','状态')}</th></tr></thead><tbody>${queries.slice(0,5).map(q=>`<tr><td><a href="#inquiry-${q.id}">RFQ-${q.id}</a></td><td>${esc(q.product?.model || t('Material selection','待选型'))}</td><td>${esc(q.company_name)}</td><td>${badge(q.status)}</td></tr>`).join('')}</tbody></table></div>` : empty('No inquiries yet. Create one from a product grade when you are ready.','暂无询价，可从产品型号开始创建。');
}
function companySummary(company,customer,count) {
  const status = company ? state(company.verification_status) : t('Not linked','未关联');
  const approved = company?.verification_status === 'approved';
  return `<aside class="panel company-summary"><div class="eyebrow">02 / ${customer?t('COMPANY READINESS','企业准备'):t('PORTFOLIO','客户组合')}</div><div class="summary-title"><span class="summary-seal">${esc(initials(company?.name))}</span><div><h2>${esc(customer?(company?.name||t('Company profile','企业资料')):t('Assigned companies','已分配企业'))}</h2><p>${customer?badge(company?.verification_status||'draft'):`<strong class="portfolio-count">${count}</strong> ${t('companies','家企业')}`}</p></div></div><div class="summary-rule"></div><h3>${customer?(approved?t('Verified and ready','审核已通过'):t('Verification is the next gate','企业审核是下一道关口')):t('Access follows sales assignment','权限遵循销售分配')}</h3><p class="lead">${customer?(approved?t('You can accept a valid latest quotation and generate an order.','可接受最新且有效的报价并生成订单。'):t(`Current status: ${status}. You may submit inquiries now; approval is required before accepting a quotation.`,`当前状态：${status}。可先提交询价，接受报价前须通过审核。`)):t('Only inquiries, orders and files from assigned customers are available.','仅可查看已分配客户的询价、订单和文件。')}</p><a class="summary-link" href="#company">${customer?t('Open company profile','打开企业资料'):t('View assigned companies','查看已分配企业')} <span>→</span></a></aside>`;
}
async function adminOverview({queries,orders,companies}) {
  const [accounts,invites,products] = await Promise.all([api('accounts/'),api('invitations/'),api('products/')]);
  const pending = companies.filter(item=>item.verification_status==='pending').length;
  const openInvites = invites.invitations.filter(item=>!item.consumed_at&&!item.revoked_at&&new Date(item.expires_at)>new Date()).length;
  const activeProducts = products.products.filter(item=>item.is_active).length;
  const initialActions=attentionItems(queries,orders,companies);
  const initialTotal=initialActions.reduce((sum,item)=>sum+item.count,0);
  const firstAction=initialActions.find(item=>item.count>0);
  const reviewHref=pending?'#company?status=pending':'#company';
  root.innerHTML = head('Control the system without losing the business context.','把系统治理，放回真实业务现场。','Review companies, accounts, products and records from one accountable workspace.','企业审核、账号、产品与操作记录，在同一套可追溯工作台中管理。')+
    `<section class="workspace-welcome admin-welcome"><div><div class="eyebrow">${t('ADMIN COMMAND CENTRE','管理控制台')}</div><h2 data-admin-review-heading>${initialTotal?t(`${initialTotal} business actions need attention.`,`${initialTotal} 项业务等待处理。`):t('No business actions are waiting.','当前没有待处理业务。')}</h2><p>${t('Business data remains separated by role; every critical operation leaves a record.','业务数据按角色隔离，关键操作全部留痕。')}</p></div><a class="primary-action" data-admin-review-link href="${firstAction?.href||'#company'}">${initialTotal?t('Handle first task','处理首项待办'):t('View companies','查看企业')} <span>↗</span></a></section>`+
    `<section class="attention-panel ${initialTotal?'has-pending':''}" id="attention-panel" aria-live="polite">${attentionMarkup(initialActions)}</section>`+
    `<div id="quote-queue-live">${quoteQueue(queries)}</div>`+
    metricCards([[t('Pending reviews','待企业审核'),pending,'company'],[t('Active accounts','启用账号'),accounts.users.filter(item=>item.is_active).length,'users'],[t('Active products','上架产品'),activeProducts,'products'],[t('Open invitations','有效邀请'),openInvites,'mail']])+
    `<div class="overview-grid admin-overview-grid"><section class="panel command-panel"><div class="panel-head"><div><div class="eyebrow">01 / ${t('GOVERNANCE','治理事项')}</div><h2>${t('Administrative work','管理工作')}</h2></div></div><div class="command-list"><a href="${reviewHref}"><span class="command-index">${icon('company')}</span><span><strong>${t('Company review & assignment','企业审核与销售分配')}</strong><small>${t('Review submitted profiles and assign responsible sales.','审核企业资料并分配负责销售。')}</small></span><b>${pending}</b>${icon('arrowUpRight')}</a><a href="#admin-users"><span class="command-index">${icon('users')}</span><span><strong>${t('Accounts & invitations','账号与邀请')}</strong><small>${t('Invite trial users and link customer accounts to companies.','邀请试用账号并关联客户企业。')}</small></span><b>${openInvites}</b>${icon('arrowUpRight')}</a><a href="#admin-products"><span class="command-index">${icon('products')}</span><span><strong>${t('Product catalogue','产品目录')}</strong><small>${t('Maintain bilingual content, units, documents and availability.','维护双语介绍、单位、附件与上下架。')}</small></span><b>${products.products.length}</b>${icon('arrowUpRight')}</a></div></section><aside class="panel control-summary"><div class="eyebrow">02 / ${t('CONTROL & TRACE','控制与追溯')}</div><h2>${t('System records','系统记录')}</h2><p class="lead">${t('Audit events are read-only. Test messages stay in the local outbox and are not sent externally.','操作记录只读；测试邮件只进入本地发件箱，不对外发送。')}</p><div class="control-links"><a href="#admin-audit">${icon('audit')}<span>${t('Audit records','操作记录')}</span><b>→</b></a><a href="#admin-mail">${icon('mail')}<span>${t('Test outbox','测试发件箱')}</span><b>→</b></a><a href="#notifications">${icon('notifications')}<span>${t('System notifications','系统通知')}</span><b>→</b></a></div></aside></div>`+
    `<section class="panel recent-panel"><div class="panel-head"><div><div class="eyebrow">03 / ${t('BUSINESS VISIBILITY','业务全局')}</div><h2>${t('Recent inquiries','最近询价')}</h2></div><a href="#inquiries">${t('View all','查看全部')} →</a></div>${inquiryTable(queries)}</section>`;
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
      const companyReview=user.role==='admin'&&row.action==='company.submitted'&&row.company_id;
      const inquiryRequest=user.role!=='customer'&&row.action==='inquiry.submitted'&&/^inquiry:\d+$/.test(row.target);
      const contractNotice=row.action==='contract.uploaded'&&row.order_id;
      const actionHref=contractNotice?'#order-'+row.order_id:companyReview?'#company-'+row.company_id:inquiryRequest?'#inquiry-'+row.target.split(':')[1]:null;
      const title=inquiryRequest?t('New inquiry needs a quotation','新询价待报价')+' · '+(row.company_name||targetLabel(row.target)):row.action==='company.submitted'&&row.company_name?t('Company review needed','企业认证待审核')+' · '+row.company_name:(eventNames[row.action]?t(...eventNames[row.action]):t('Business record updated','业务记录已更新'));
      li.innerHTML = '<strong>'+esc(title)+'</strong><br><small>'+esc(companyReview?row.company_name:targetLabel(row.target))+' · '+date(row.created_at)+(row.version?' · v'+row.version:'')+'</small>'+(actionHref?'<div><a class="notification-review-link" data-record-link href="'+actionHref+'">'+(contractNotice?t('Review contract','查看并确认合同'):companyReview?t('Open company review','打开企业审核'):t('Open inquiry to quote','打开询价并报价'))+' ↗</a></div>':'')+(row.read_at?'':'<div><button class="text-button" data-read="'+row.id+'">'+t('Mark as read','标为已读')+'</button></div>');
      list.append(li);
      li.querySelector('[data-record-link]')?.addEventListener('click',async event=>{
        event.preventDefault();
        const href=event.currentTarget.getAttribute('href');
        try{if(!row.read_at)await api('notifications/'+row.id+'/read/',{method:'POST'});await unread();go(href);}
        catch(error){failure(error);}
      });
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
  if (navigating) { renderQueued = true; return; }
  const fullRoute = location.hash.slice(1) || (new URLSearchParams(location.search).has('product') ? 'inquiry-new' : 'overview');
  const [route,queryString='']=fullRoute.split('?'),routeParams=new URLSearchParams(queryString);
  const routeChanged = currentRoute !== fullRoute;
  currentRoute = fullRoute; navigation();
  document.querySelectorAll('#navigation [aria-current]').forEach(el=>{el.classList.remove('active');el.removeAttribute('aria-current');});
  const activeKey = route==='order-new' ? 'order-new' : route.startsWith('inquiry') ? 'inquiries' : route.startsWith('order') ? 'orders' : route.startsWith('company') ? 'company' : route.startsWith('admin-product') ? 'admin-products' : route;
  const selected=document.querySelector(`[data-nav="${CSS.escape(activeKey)}"]`);
  selected?.classList.add('active');selected?.setAttribute('aria-current','page');
  const activeLabel = selected?.querySelector(':scope > span:nth-child(2)')?.textContent || (route==='help'?t('Workspace guide','使用说明'):route==='notifications'?t('Notifications','站内通知'):t('Workspace','工作台'));
  const areaLabel = user.role === 'admin' ? t('Administration','管理后台') : user.role === 'sales' ? t('Sales workspace','销售工作台') : t('Buyer workspace','采购工作台');
  document.querySelector('#breadcrumb').textContent = `OECN / ${areaLabel}`;
  document.querySelector('#topbar-title').textContent = activeLabel;
  // Keep the previous layout while fetching; block actions on its stale controls.
  root.setAttribute('aria-busy','true'); root.inert=true; navigating=true;
  try {
    if(user.role==='customer' && identityCompanies===null) setIdentity((await api('companies/')).companies);
    if(route==='overview') await overview();
    else if(route==='tasks'&&user.role==='customer') await overview(true);
    else if(route==='inquiries') await renderInquiries(app,routeParams.get('status'));
    else if(/^inquiry-(new|\d+)$/.test(route)) await renderInquiry(app,route.split('-')[1]);
    else if(route==='orders') await renderOrders(app,routeParams.get('status'));
    else if(route==='order-new'&&user.role!=='customer') await renderDirectOrder(app);
    else if(/^order-\d+$/.test(route)) await renderOrder(app,Number(route.split('-')[1]));
    else if(/^company(-\d+)?$/.test(route)) await renderCompany(app,Number(route.split('-')[1]) || null,routeParams.get('status'));
    else if(route==='notifications') await notifications();
    else if(route==='files') await files();
    else if(route==='settings'&&user.role==='customer') renderAccountSettings(app);
    else if(route==='help'&&user.role==='customer') renderWorkspaceGuide(app);
    else if(route.startsWith('admin-') && user.role==='admin') await renderAdmin(app,route);
    else root.innerHTML=empty('Page not found. Use the navigation to continue.','页面不存在，请使用导航继续。');
  } catch(error) {root.innerHTML=empty('Unable to load this page.','页面加载失败。')+`<button id="retry-page">${t('Try again','重试')}</button>`; bindAction('#retry-page',render); failure(error);}
  finally {
    root.removeAttribute('aria-busy'); root.inert=false; navigating=false;
    if(routeChanged) window.scrollTo({top:0,behavior:'instant'});
    void unread();
  }
  if(renderQueued || (location.hash.slice(1) && location.hash.slice(1)!==currentRoute)) {renderQueued=false;await render();}
}
window.addEventListener('hashchange',()=>{
  if(root.dataset.writeBusy && root.querySelector('form[data-dirty="1"]')){history.replaceState(null,'',location.pathname+location.search+'#'+currentRoute);notify('Please wait for the current operation to finish.','请等待当前操作完成。');return;}
  if(root.querySelector('form[data-dirty="1"]')&&!window.confirm(t('Leave this page and discard unsaved changes?','离开此页并放弃未保存的修改？'))){history.replaceState(null,'',location.pathname+location.search+'#'+currentRoute);return;}
  message.hidden=true;render();
});
window.addEventListener('beforeunload',event=> {if(root.querySelector('form[data-dirty="1"]')){event.preventDefault();event.returnValue='';}});
root.addEventListener('input',event=> { const form=event.target.closest('form'); if(form)form.dataset.dirty='1'; });
document.querySelector('#language-toggle').addEventListener('click',()=>{
  if(root.querySelector('form[data-dirty="1"]')){notify('Save your changes before switching language. Your entries have been kept.','请先保存修改再切换语言，当前输入已保留。',true);return;}
  setLanguage(lang()==='zh'?'en':'zh');message.hidden=true;render();
});
document.querySelector('#refresh-workspace').addEventListener('click',async()=>{
  if(root.dataset.writeBusy || navigating || refreshing)return;
  if(root.querySelector('form[data-dirty="1"]')&&!window.confirm(t('Refresh and discard unsaved changes?','刷新并放弃未保存的修改？')))return;
  refreshing=true;updateToolbar();message.hidden=true;
  try {await render();} finally {refreshing=false;updateToolbar();}
});
setInterval(()=>{if(user&&!document.hidden)void unread();},8000);
window.addEventListener('focus',()=>{if(user)void unread();});
document.addEventListener('visibilitychange',()=>{if(user&&!document.hidden)void unread();});
window.addEventListener('storage',event=>{if(event.key==='oecn-workspace-change'&&user)void unread();});
document.querySelector('#attention-link').addEventListener('click',event=>{
  if(currentRoute==='overview'&&root.querySelector('#attention-panel')){
    event.preventDefault();
    root.querySelector('#attention-panel').scrollIntoView({block:'start',behavior:'smooth'});
  }
});
document.querySelector('#logout').addEventListener('click',async()=>{try{await api('logout/',{method:'POST'});root.querySelectorAll('form').forEach(f=>delete f.dataset.dirty);location.assign('/app/login/');}catch(error){failure(error);}});
(async()=> {try {const session=await api('session/');user=session.user;if(!user){location.assign('/app/login/?next='+encodeURIComponent(location.pathname+location.search));return;}if(user.role!=='customer')setLanguage('zh');else setLanguage(lang());await render();}catch(error){failure(error);}})();
