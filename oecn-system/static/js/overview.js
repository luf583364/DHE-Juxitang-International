import {t,esc,lang,badge,money,empty} from './ui.js';
import {icon} from './icons.js';

const profileFields=['name','full_registered_name','country','registration_number','registered_address','head_office_address','phone'];
const arrow=()=>icon('arrowUpRight');
const count=value=>String(value).padStart(2,'0');
const link=(href,label,primary=false)=>`<a class="dashboard-button${primary?' primary':''}" href="${href}">${label}</a>`;
const product=order=>order.current_snapshot?.product?.model||t('Material order','材料订单');

function profileProgress(company){
  const complete=profileFields.filter(key=>String(company?.[key]||'').trim()).length+
    ['license','registration'].filter(key=>company?.documents?.[key]).length;
  return {complete,percent:Math.round(complete/9*100)};
}
function tasksFor(queries,orders,company,complete){
  const tasks=orders.filter(order=>order.needs_contract_confirmation).map(order=>({
    href:`#order-${order.id}`,glyph:'contract',tone:'amber',title:t('Confirm purchase contract','确认采购合同'),detail:`${product(order)} · ORD-${order.id}`,
  }));
  queries.filter(query=>query.management_status==='awaiting_confirmation').forEach(query=>tasks.push({
    href:`#inquiry-${query.id}`,glyph:'quoteReview',tone:'sage',title:t('Review and confirm quotation','查看并确认报价'),detail:`${query.product?.model||t('Material selection','待选型')} · RFQ-${query.id}`,
  }));
  if(!company||!['approved','pending'].includes(company.verification_status))tasks.push({
    href:'#company',glyph:'company',tone:'clay',title:!company?t('Contact your administrator to link a company','联系管理员关联企业'):company.verification_status==='returned'?t('Update your returned company profile','修改被退回的企业资料'):complete===9?t('Submit your company for verification','提交企业认证资料'):t('Complete company verification details','补全企业认证资料'),
    detail:!company?t('Your account needs a company profile','账号尚未关联企业'):t(`${complete} / 9 required details and documents saved`,`已完成 ${complete} / 9 项基础资料与证明材料`),
  });
  queries.filter(query=>query.status==='draft').forEach(query=>tasks.push({
    href:`#inquiry-${query.id}`,glyph:'inquiries',tone:'amber',title:t('Complete inquiry draft','完善询价草稿'),detail:`${query.product?.model||t('Material selection','待选型')} · RFQ-${query.id}`,
  }));
  return tasks;
}
function taskRows(tasks){
  return tasks.length?`<div class="dashboard-task-list">${tasks.map(task=>`<a class="dashboard-task" href="${task.href}"><span class="dashboard-icon ${task.tone}">${icon(task.glyph)}</span><span class="dashboard-task-copy"><strong>${esc(task.title)}</strong><small>${esc(task.detail)}</small></span>${arrow()}</a>`).join('')}</div>`:
    `<div class="dashboard-clear">${icon('checkCircle')}<strong>${t('Everything is up to date','当前没有需要处理的事项')}</strong><p>${t('New quotations and contracts that need your attention will appear here.','需要确认的新报价和合同会显示在这里。')}</p></div>`;
}
function companyCard(company,progress){
  const status=company?.verification_status,ready=status==='approved',pending=status==='pending';
  const label=ready?t('Verified','已认证'):pending?t('Under review','审核中'):status==='returned'?t('Changes needed','待修改'):t('To complete','待完善');
  const title=ready?t('Your company is ready<br>for the next purchase.','企业已通过认证<br>准备好下一笔采购。'):pending?t('Company profile submitted.<br>Review is in progress.','企业资料已提交<br>等待审核结果。'):t('Prepare your company<br>for the next purchase.','为下一笔交易<br>准备好企业资料');
  return `<aside class="dashboard-company"><div class="dashboard-company-top">${icon('company')}<span class="dashboard-company-status">${label}</span></div><div class="eyebrow">COMPANY PROFILE</div><h2>${title}</h2><div class="dashboard-progress-heading"><span>${t('Profile completeness','资料完整度')}</span><strong>${progress.percent}<small>%</small></strong></div><progress max="9" value="${progress.complete}" aria-label="${t('Saved company profile completeness','已保存企业资料完整度')}"></progress><p>${t(`${progress.complete} / 9 required details and documents saved`,`已完成 ${progress.complete} / 9 项基础资料与证明材料`)}</p>${link('#company',t(ready||pending?'View company profile':'Continue company profile',ready||pending?'查看企业资料':'继续完善资料')+icon('arrow'))}</aside>`;
}
function recentOrders(orders){
  return `<section class="dashboard-orders dashboard-panel"><div class="dashboard-panel-heading"><div><div class="eyebrow">PURCHASE ORDERS</div><h2>${t('Recent orders','近期订单')}</h2></div><a href="#orders">${t('All orders','全部订单')} ${arrow()}</a></div>${orders.length?`<div class="dashboard-table-wrap" role="region" aria-label="${t('Recent orders','近期订单')}" tabindex="0"><table><thead><tr><th>${t('Order / product','订单编号 / 产品')}</th><th>${t('Quantity','数量')}</th><th>${t('Order amount','订单金额')}</th><th>${t('Status','状态')}</th><th>${t('Details','详情')}</th></tr></thead><tbody>${orders.slice(0,5).map(order=>{const quote=order.current_snapshot.quote;return `<tr><td><a href="#order-${order.id}">ORD-${order.id}</a><small>${esc(product(order))}</small></td><td>${money(quote.quantity_milli,3)} ${esc(t(quote.unit,quote.unit==='t'?'吨':quote.unit))}</td><td>${esc(quote.currency)} ${money(quote.total_minor,2)}</td><td>${badge(order.status)}</td><td><a class="dashboard-order-view" href="#order-${order.id}" aria-label="${t('View','查看')} ORD-${order.id}">${arrow()}</a></td></tr>`;}).join('')}</tbody></table></div>`:empty('No orders yet. Orders appear here after a quotation is accepted.','暂无订单，接受报价后可在这里查看订单进度。')}</section>`;
}

export function renderBuyerOverview({root,queries,orders,company,tasksOnly=false}){
  if(!document.querySelector('link[href="/static/css/overview.css"]')){
    const stylesheet=document.createElement('link');stylesheet.rel='stylesheet';stylesheet.href='/static/css/overview.css';document.head.append(stylesheet);
  }
  const progress=profileProgress(company),tasks=tasksFor(queries,orders,company,progress.complete);
  const nav=document.querySelector('[data-nav=tasks]');
  nav?.querySelectorAll('.dashboard-nav-count').forEach(el=>el.remove());
  if(nav&&tasks.length)nav.insertAdjacentHTML('beforeend',`<b class="dashboard-nav-count">${tasks.length}</b>`);
  if(tasksOnly){
    root.innerHTML=`<div class="buyer-dashboard"><div class="dashboard-heading"><div><div class="eyebrow">YOUR NEXT STEPS</div><h1>${t('Every next step, in one place.','每一个下一步，都在这里。')}</h1><p>${t(`${tasks.length} items need your attention.`,`${tasks.length} 项待办，逐项处理采购进展。`)}</p></div>${link('#overview',t('Back to overview','返回工作概览')+icon('arrow'))}</div><section class="dashboard-panel dashboard-tasks"><div class="dashboard-panel-heading"><h2>${t('All to-dos','全部待办')} <span>${tasks.length}</span></h2></div>${taskRows(tasks)}</section></div>`;
    return;
  }
  const now=new Date(),hour=now.getHours(),greeting=hour<12?t('Good morning','上午好'):hour<18?t('Good afternoon','下午好'):t('Good evening','晚上好');
  const metrics=[
    ['awaiting_quote',t('Awaiting quotation','等待报价'),queries.filter(q=>q.management_status==='awaiting_quote').length,'quoteWaiting','amber',t('Waiting for a sales quotation','等待销售提供报价'),'#inquiries?status=awaiting_quote'],
    ['awaiting_confirmation',t('Quotations to confirm','待确认报价'),queries.filter(q=>q.management_status==='awaiting_confirmation').length,'quoteReview','clay',t('Review prices and trade terms','核对价格与贸易条款'),'#inquiries?status=awaiting_confirmation'],
    ['executing',t('Orders in execution','执行中订单'),orders.filter(o=>o.status==='executing').length,'execution','sage',t('View orders and related files','查看订单及关联文件'),'#orders?status=executing'],
    ['tasks',t('To-do items','待办事项'),tasks.length,'tasks','clay',t('Contracts, quotations and company profile','合同、报价与企业资料'),'#tasks'],
  ];
  root.innerHTML=`<div class="buyer-dashboard"><div class="dashboard-heading"><div><div class="eyebrow">A CLEAR START TO YOUR DAY</div><h1>${esc(greeting)}${t(', procurement team', '，采购团队')}<em>.</em></h1><p>${tasks.length?t(`You have ${tasks.length} items to handle. Start with the next priority.`,`当前有 <strong>${tasks.length} 项待办</strong>，从最需要你关注的采购开始。`):t('Everything is up to date. Start your next purchase when you are ready.','当前待办已处理完毕，随时开始下一笔采购。')}</p></div><div class="dashboard-heading-actions"><div>${link('#inquiry-new',icon('add')+t('New inquiry','新建询价'),true)}${link('#orders',t('View orders','查看订单')+arrow())}</div><time datetime="${now.getFullYear()}-${String(now.getMonth()+1).padStart(2,'0')}-${String(now.getDate()).padStart(2,'0')}">${esc(now.toLocaleDateString(lang()==='zh'?'zh-CN':'en-GB',{year:'numeric',month:'long',day:'numeric',weekday:'long'}))}</time></div></div><div class="dashboard-metrics">${metrics.map(([key,title,value,glyph,tone,description,href])=>`<a class="dashboard-metric" data-metric="${key}" href="${href}"><div><span>${title}</span><span class="dashboard-icon ${tone}">${icon(glyph)}</span></div><strong>${count(value)}</strong><p><span>${description}</span>${icon('arrow')}</p></a>`).join('')}</div><div class="dashboard-middle"><section class="dashboard-panel dashboard-tasks"><div class="dashboard-panel-heading"><div><div class="eyebrow">NEXT UP</div><h2>${t('Priority actions','优先处理')} <span>${tasks.length}</span></h2></div><a href="#tasks">${t('All to-dos','全部待办')} ${arrow()}</a></div>${taskRows(tasks.slice(0,3))}<div class="dashboard-task-foot">${t('Handle the key confirmations and keep purchasing moving.','集中处理关键确认，让采购继续向前。')}</div></section>${companyCard(company,progress)}</div>${recentOrders(orders)}</div>`;
}
