import {t,esc,state,money} from './ui.js';
import {icon} from './icons.js';

// Presentation helpers move existing controls rather than duplicating business forms.
function fold(element, label, open=false) {
  if (!element) return;
  const disclosure=document.createElement('details'); disclosure.className='workflow-disclosure'; disclosure.open=open;
  const summary=document.createElement('summary'); summary.textContent=label;
  element.before(disclosure); disclosure.append(summary,element); return disclosure;
}
export function openAncestors(element) {
  for(let parent=element?.parentElement;parent;parent=parent.parentElement) if(parent.tagName==='DETAILS') parent.open=true;
}
export function revealInvalid(form) {
  const input=[...form.elements].find(control=>control.willValidate&&!control.validity.valid);
  openAncestors(input); input?.focus(); input?.reportValidity();
}
export function navigationGroups(user) {
  const customer=user.role==='customer',admin=user.role==='admin';
  const business=[
    ['overview',customer?'My tasks':'Work overview',customer?'我的待办':'工作概览','overview'],
    ['inquiries',customer?'My inquiries':'Inquiry management',customer?'我的询价':'询价管理','inquiries'],
    ['orders',customer?'My orders & contracts':'Orders & contracts',customer?'我的订单与合同':'订单与合同','orders'],
  ];
  if(!customer) business.push(['order-new','Directed order','定向订单','contract']);
  const company=[
    ['company',customer?'Company profile':admin?'Companies':'Customer companies',customer?'企业资料':admin?'企业管理':'客户企业','company'],
    ['files','File centre','文件中心','files'],
  ];
  if(customer) company.push(['settings','Account settings','账户设置','settings']);
  else company.push([admin?'admin-contract-preset':'contract-schemes','Contract detail schemes','合同资料方案','contract']);
  const groups=[[customer?['Procurement','采购业务']:['Business operations','业务办理'],business],[customer?['Company & account','企业与账户']:['Companies & records','企业与资料'],company]];
  if(admin) groups.push([['Management & settings','管理与配置'],[
    ['admin-products','Products','产品管理','products'],
    ['admin-users','Accounts & invitations','账号与邀请','users'],
    ['admin-audit','Audit records','操作记录','audit'],
    ['admin-mail','Test outbox','测试发件箱','mail'],
  ]]);
  return groups;
}
export function configureNavigation(user) {
  const nav=document.querySelector('#navigation');
  if(user.role==='admin'){
    const section=nav.querySelector('.nav-group:last-child'),heading=section.querySelector('p');
    const details=document.createElement('details'); details.className='nav-settings';
    details.open=sessionStorage.getItem('oecn-nav-settings')==='open'||location.hash.startsWith('#admin-');
    const summary=document.createElement('summary');summary.textContent=heading.textContent;heading.remove();
    section.before(details);details.append(summary,section);
    details.addEventListener('toggle',()=>sessionStorage.setItem('oecn-nav-settings',details.open?'open':'closed'));
  }
}
export function setupShell(app) {
  const sidebar=document.querySelector('.sidebar'),topbar=document.querySelector('.topbar-heading');
  sidebar.id='workspace-sidebar';
  const toggle=document.createElement('button');toggle.type='button';toggle.id='workspace-menu';toggle.className='workspace-menu';
  toggle.setAttribute('aria-controls',sidebar.id);toggle.setAttribute('aria-expanded','false');toggle.innerHTML=icon('overview');
  topbar.before(toggle);
  const backdrop=document.createElement('button');backdrop.className='workspace-nav-backdrop';backdrop.type='button';backdrop.hidden=true;
  document.body.append(backdrop);
  const mobile=window.matchMedia('(max-width: 900px)'),account=document.querySelector('.account-menu');
  function close(){document.body.classList.remove('nav-open');toggle.setAttribute('aria-expanded','false');backdrop.hidden=true;sidebar.inert=mobile.matches;account.open=false;topbar.before(toggle);toggle.innerHTML=icon('overview');labels();(mobile.matches?document.querySelector('.sidebar-bottom'):document.querySelector('.topbar-actions')).append(account);}
  close();
  function labels(){toggle.setAttribute('aria-label',document.body.classList.contains('nav-open')?t('Close navigation','关闭导航'):t('Open navigation','打开导航'));backdrop.setAttribute('aria-label',t('Close navigation','关闭导航'));}
  labels();
  toggle.addEventListener('click',()=>{labels();const open=!document.body.classList.contains('nav-open');document.body.classList.toggle('nav-open',open);toggle.setAttribute('aria-expanded',String(open));backdrop.hidden=!open;sidebar.inert=mobile.matches&&!open;if(open){sidebar.prepend(toggle);toggle.textContent='×';sidebar.querySelector('[aria-current]')?.focus();}else{topbar.before(toggle);toggle.innerHTML=icon('overview');}labels();});
  backdrop.addEventListener('click',()=>{close();toggle.focus();});
  document.querySelector('#navigation').addEventListener('click',event=>{if(event.target.closest('a'))close();});
  window.addEventListener('keydown',event=>{
    if(event.key==='Escape'&&document.body.classList.contains('nav-open')){close();toggle.focus();}
    if(document.body.classList.contains('nav-open')&&event.key==='Tab'){
      const controls=[...new Set([toggle,...sidebar.querySelectorAll('a,summary,button')])].filter(el=>el.getClientRects().length);
      const first=controls[0],last=controls.at(-1);
      if(event.shiftKey&&document.activeElement===first){event.preventDefault();last.focus();}
      if(!event.shiftKey&&document.activeElement===last){event.preventDefault();first.focus();}
    }
  });
  mobile.addEventListener('change',close);
  const search=document.createElement('button');search.type='button';search.id='workspace-search';search.innerHTML=icon('search')+'<span>'+t('Find a page','查找功能')+'</span><kbd>Ctrl K</kbd>';
  document.querySelector('.topbar-actions').prepend(search);
  const dialog=document.createElement('dialog');dialog.className='workspace-command';dialog.setAttribute('aria-label',t('Find a workspace page','查找工作台功能'));
  document.body.append(dialog);
  function openSearch(){
    dialog.innerHTML='<form method="dialog"><label>'+esc(t('Find a page','查找功能'))+'<input type="search" autofocus placeholder="'+esc(t('Inquiry, contract, company…','询价、合同、企业…'))+'"></label><button aria-label="'+esc(t('Close','关闭'))+'">×</button></form><div class="command-results"></div>';
    const input=dialog.querySelector('input'),results=dialog.querySelector('.command-results');
    const links=[...document.querySelectorAll('#navigation a'),document.querySelector('#notification-link')];
    function draw(){const matches=links.filter(a=>a.textContent.toLowerCase().includes(input.value.toLowerCase()));results.innerHTML=matches.map(a=>'<a href="'+esc(a.getAttribute('href'))+'">'+esc(a.querySelector(':scope > span:nth-child(2)')?.textContent||t('Notifications','站内通知'))+'<span>↗</span></a>').join('')||'<p>'+t('No matching page.','没有匹配的功能。')+'</p>';}
    input.addEventListener('input',draw);input.addEventListener('keydown',e=>{if(e.key==='Enter'){e.preventDefault();results.querySelector('a')?.click();}if(e.key==='ArrowDown'){e.preventDefault();results.querySelector('a')?.focus();}});
    results.addEventListener('click',event=>{if(event.target.closest('a'))dialog.close();});
    draw();dialog.showModal();input.focus();
  }
  search.addEventListener('click',openSearch);
  dialog.addEventListener('click',event=>{if(event.target===dialog)dialog.close();});
  window.addEventListener('keydown',event=>{if((event.ctrlKey||event.metaKey)&&event.key.toLowerCase()==='k'){event.preventDefault();if(!dialog.open)openSearch();}});
}
function actionBar(root,buttons,note) {
  if(!buttons.length)return;
  const bar=document.createElement('div');bar.className='workflow-actionbar';
  const copy=document.createElement('div');copy.className='workflow-action-note';copy.textContent=note;
  const actions=document.createElement('div');actions.className='workflow-action-buttons';bar.append(copy,actions);
  buttons.forEach(button=>{const form=button.closest('form');if(form&&button.type==='submit')button.setAttribute('form',form.id);actions.append(button);});
  root.append(bar);root.classList.add('has-workflow-actions');return bar;
}
function stageHeader(app,kind,data) {
  const {root,user}=app;
  let labels,index,next,back=kind==='company'?'company':kind==='inquiry'?'inquiries':'orders';
  if(kind==='order'){
    const direct=data.source==='direct';
    labels=direct?[t('Order draft','订单草稿'),t('Contract preparation','合同准备'),t('Customer confirmation','客户确认'),t('Completed','已完成')]:[t('Quotation accepted','报价成交'),t('Contract preparation','合同准备'),t('Customer confirmation','客户确认'),t('Execution review','执行核对'),t('In execution','执行中')];
    index=data.status==='completed'?3:data.status==='executing'?4:data.status==='pending_sales_review'?3:data.needs_contract_confirmation?2:1;
    next=data.status==='completed'?t('The customer confirmed this directed order.','客户已确认，定向订单完成。'):data.status==='executing'?t('The latest contract is confirmed. Keep execution records up to date.','最新合同已确认，继续跟进订单执行。'):data.status==='pending_sales_review'?(user.role==='customer'?t('Your contract is confirmed. Sales will complete the execution review.','合同已确认，等待销售完成执行核对。'):t('Check the confirmed contract, then start execution.','核对客户已确认的合同，然后进入执行。')):data.needs_contract_confirmation?(user.role==='customer'?t('Review and confirm the displayed formal contract version.','核对合同内容，确认当前正式版本。'):t('Waiting for the customer to confirm the submitted contract.','等待客户确认已提交的合同版本。')):user.role==='customer'?t('Sales is preparing your contract.','销售正在准备合同，提交后即可核对。'):t('Complete missing details, save and preview, then submit the contract.','补全缺项，保存并预览，核对后提交合同。');
    if(['cancelled','cancel_pending'].includes(data.status)){index=-1;next=state(data.status);}
  }else if(kind==='inquiry'){
    const quotes=app.record.quotes||[],latest=quotes[0];
    labels=[t('Draft requirements','填写需求'),t('Submitted to sales','需求已提交'),t('Quotation preparation','准备报价'),t('Customer decision','客户确认报价'),t('Order created','生成订单')];
    index=data.status==='ordered'?4:data.status==='draft'?0:latest?.status==='published'?3:2;
    next=index===4?t('The accepted quotation is now an order.','报价已成交，继续处理订单与合同。'):index===0?t('Save your requirements, then submit the saved version.','填写并保存需求，然后提交当前版本。'):user.role==='customer'?t('Review the latest valid quotation when sales publishes it.','销售发布报价后，请核对最新有效版本。'):latest?.status==='draft'?t('Review this saved quotation version before publishing it.','先核对已保存的报价版本，再发布给客户。'):t('Review customer requirements and prepare a quotation.','核对客户需求，再填写报价。');
  }else{
    labels=[t('Account created','账号已创建'),t('Company information','完善企业资料'),t('Verification review','企业审核'),t('Ready for business','开展业务')];
    index=data.verification_status==='approved'?3:data.verification_status==='pending'?2:1;
    next=data.verification_status==='pending'?(user.role==='admin'?t('Review submitted documents and assign a sales owner.','核对提交资料与证明文件，并分配负责销售。'):t('Company information is submitted. Wait for the verification review.','企业资料已提交，等待管理员审核。')):index===3&&user.role==='admin'&&!data.assigned_sales_id?t('Assign a sales owner to continue the company business.','分配负责销售，继续处理该企业的业务。'):index===3?t('Verified company details will be brought into orders and contracts.','认证资料将默认带入后续订单与合同。'):t('Complete the company information and documents, then submit for review.','补全企业信息与证明文件，再提交审核。');
  }
  const el=document.createElement('section');el.className='workflow-stage';el.setAttribute('aria-label',t('Business progress','业务进度'));
  el.innerHTML='<a class="workflow-back" href="#'+back+'">← '+t('Back to list','返回列表')+'</a><ol>'+labels.map((label,i)=>'<li class="'+(i===index?'current':i<index?'done':'')+'" '+(i===index?'aria-current="step"':'')+'><span>'+String(i+1).padStart(2,'0')+'</span>'+esc(label)+'</li>').join('')+'</ol><p><strong>'+t('Next step','下一步')+'</strong>'+esc(next)+'</p>';
  root.querySelector('.page-head')?.after(el);
}
function contractWorkspace(app) {
  const {root}=app,section=root.querySelector('.contract-generation'),data=app.record?.contract;
  if(!section||!data)return;
  section.classList.add('contract-workspace');
  const main=document.createElement('div');main.className='contract-workspace-main';
  const aside=document.createElement('aside');aside.className='contract-workspace-preview';
  const grid=document.createElement('div');grid.className='contract-workspace-grid';grid.append(main,aside);
  const form=root.querySelector('#contract-details-form'),editor=root.querySelector('#contract-details-editor');
  editor.before(form);editor.remove();
  const missing=data.missing.filter(key=>form.elements[key]&&!key.startsWith('clause_'));
  const quick=document.createElement('fieldset');quick.className='contract-quick-fields';
  quick.innerHTML='<legend>'+esc(missing.length?t(`${missing.length} details to complete`,`本单待补全 · ${missing.length} 项`):t('Ready for preview','本单资料已完整'))+'</legend><p>'+esc(t('Existing details are filled in. Only the missing fields need your input.','已有资料默认带入，只需处理下面的缺项。'))+'</p><div class="form-grid"></div>';
  missing.forEach(key=>{const label=form.elements[key].closest('.field');quick.querySelector('.form-grid').append(label);});
  form.prepend(quick);
  form.querySelectorAll(':scope > fieldset:not(.contract-quick-fields)').forEach(group=>{
    const label=group.querySelector('legend')?.textContent||t('Other details','其他资料');
    const disclosure=fold(group,label);disclosure.classList.add('contract-detail-fold');
  });
  const title=section.querySelector('.panel-head');main.append(title,form);
  const sources=section.querySelector('.contract-auto-summary');if(sources){main.append(sources);fold(sources,t('View automatic sources','查看自动带入的资料'));}
  const picker=section.querySelector('.contract-snapshot-picker');if(picker){main.append(picker);fold(picker,t('Switch seller detail scheme','切换卖方资料方案'));}
  const preview=root.querySelector('#contract-preview-link');
  aside.innerHTML='<div class="contract-preview-heading"><div><span class="eyebrow">'+t('SAVED DRAFT','已保存草稿')+'</span><h3>'+t('Contract preview','合同预览')+'</h3></div><span>v'+esc(data.revision)+'</span></div><p class="contract-preview-note">'+t('The preview shows the saved version. Save edits to refresh it.','预览展示已保存版本；修改后保存即可更新。')+'</p>';
  aside.append(preview);
  const frame=document.createElement('iframe');frame.title=t('Saved contract draft preview','已保存合同草稿预览');frame.loading='lazy';frame.src=preview.href+'&embedded=1';frame.className='contract-preview-frame';aside.append(frame);
  const previewFold=fold(frame,t('Show contract pages','展开合同正文'),matchMedia('(min-width: 1100px)').matches);
  previewFold.classList.add('contract-pages');
  const generation=root.querySelector('#generate-contract-form'),review=fold(generation,t('Final review & submission','最后核对与提交'));
  review.id='contract-submit-review';aside.append(review);
  const save=form.querySelector('button[type=submit]'),open=document.createElement('button');
  save?.classList.remove('primary');
  open.type='button';open.className='primary';open.id='contract-review-action';open.textContent=t('Review & submit contract','核对并提交合同');
  open.addEventListener('click',()=>{
    if(form.dataset.dirty==='1'){app.notify('Save the contract draft first.','请先保存本次修改的合同草稿。',true);return;}
    if(data.draft_stale){app.notify('Review and save the latest order terms first.','请先核对并保存最新订单条款。',true);return;}
    if(data.missing.length){app.notify('Complete the missing details and save before submitting.','请先补全缺项并保存，再提交合同。',true);openAncestors(form.elements[missing[0]]);form.elements[missing[0]]?.focus();return;}
    review.open=true;review.scrollIntoView({block:'center',behavior:'smooth'});generation.elements.reviewed.focus({preventScroll:true});
  });
  const stale=section.querySelector('[role=alert]');if(stale)main.prepend(stale);
  const complete=section.querySelector('#contract-completeness');if(complete){main.prepend(complete);complete.className='contract-completeness';}
  section.replaceChildren(grid);
  actionBar(root,[save,open],t('Draft stays private until submitted.','保存仅更新草稿，提交后客户才收到合同。'));
  form.addEventListener('input',()=>{section.classList.add('has-unsaved-edits');aside.querySelector('.contract-preview-note').textContent=t('Unsaved edits. Save to update the preview.','有未保存修改，请保存后核对最新预览。');review.open=false;});
}
function orderPresentation(app) {
  const {root,user}=app,order=app.record.data;
  const commercial=root.querySelector('.order-commercial-panel');
  if(user.role!=='customer'){
    const contract=root.querySelector('.contract-generation');
    if(contract){commercial?.after(contract);fold(commercial,t('Order terms & original quotation','订单条款与原始报价'));}
    const records=root.querySelector('.contract-records');if(records&&!order.contracts.length)fold(records,t('Contract versions & confirmation records','合同版本与确认记录'));
    const upload=root.querySelector('.contract-upload-section');if(upload)fold(upload,t('Upload a manually prepared contract','上传手工制作的合同'));
  }
  root.querySelectorAll(':scope > section.panel').forEach(panel=>{
    if(panel.querySelector('#cancel-order,.review-cancellation'))fold(panel,t('Cancellation & requests','取消与申请'),order.status==='cancel_pending');
    else if(panel.textContent.includes(t('Commercial version history','商业条款版本历史')))fold(panel,t('Commercial version history','商业条款版本历史'));
  });
  contractWorkspace(app);
  const draft=root.querySelector('.contract-workspace'),draftBar=root.querySelector('.workflow-actionbar');
  let draftFold;
  if(draft&&order.contracts.length){
    draftFold=fold(draft,t('Revise contract · prepare a new version','修订合同 · 准备新版本'));
    draftBar.hidden=true;
  }
  const execute=root.querySelector('#execute-order');
  if(execute)root.querySelector('.workflow-stage').after(execute.closest('section.panel'));
  const action=root.querySelector('#confirm-contract button[type=submit],#execute-order button[type=submit]');
  const primaryBar=action?actionBar(root,[action],user.role==='customer'?t('Confirm the displayed contract version.','确认当前显示的合同版本。'):t('Only the confirmed version can enter execution.','核对客户已确认版本后进入执行。')):null;
  if(draftFold)draftFold.addEventListener('toggle',()=>{draftBar.hidden=!draftFold.open;if(primaryBar)primaryBar.hidden=draftFold.open;});
  const latest=[...order.contracts].sort((a,b)=>b.version-a.version)[0];
  if(latest&&/\.(pdf|png|jpe?g)$/i.test(latest.filename)){
    const record=root.querySelector('.contract-record.is-current');
    const preview=document.createElement('details');preview.className='workflow-disclosure issued-contract-preview';
    preview.open=user.role==='customer'&&matchMedia('(min-width: 1100px)').matches;
    preview.innerHTML='<summary>'+t('View submitted contract','查看已提交的正式合同')+' v'+esc(latest.version)+'</summary><iframe loading="lazy" title="'+esc(t('Submitted contract version','已提交的合同版本'))+'" src="/app/api/documents/'+latest.document_id+'/download/?inline=1"></iframe>';
    record?.append(preview);
  }

}
function inquiryPresentation(app) {
  const {root,user}=app,quotes=app.record.quotes||[],q=app.record.data;
  if(user.role!=='customer'){
    const editor=root.querySelector('.quote-editor'),current=root.querySelector('.quote-history-panel');
    if(quotes[0]?.status==='draft'&&current){
      root.querySelector('.workflow-stage').after(current);
      if(editor)fold(editor,t('Revise quotation · create a new version','调整报价 · 创建新版本'));
    }
    root.querySelectorAll(':scope > section.panel').forEach(panel=>{
      if(panel!==current&&panel!==editor&&!panel.querySelector('#quote-form')){
        const title=panel.querySelector('h2')?.textContent;if(title)fold(panel,title,false);
      }
    });
    const publish=root.querySelector('.publish-quote');
    if(publish)actionBar(root,[publish],t('Publish the saved current version to the customer.','发布已保存的当前版本，客户才会收到报价。'));
    else if(editor){const button=editor.querySelector('button[type=submit]');actionBar(root,[button],t('Save first, then review the quotation before publishing.','先保存报价草稿，再核对并发布。'));}
  }else if(q.status==='draft'){
    const save=root.querySelector('#inquiry-form button[type=submit]'),submit=root.querySelector('#submit-inquiry');
    actionBar(root,[save,submit].filter(Boolean),t('Submission locks the saved requirement version.','提交时锁定已保存的需求版本。'));
  }
}
async function companyPresentation(app) {
  const {root,user,api}=app,c=app.record.data,review=root.querySelector('.review-company');
  if(user.role!=='admin')return;
  const decision=document.createElement('section');decision.className='panel company-decision';
  decision.innerHTML='<div class="panel-head"><div><span class="eyebrow">'+t('REVIEW & HANDOFF','审核与交接')+'</span><h2>'+t('Company verification & sales owner','企业审核与负责销售')+'</h2></div></div>';
  root.querySelector('.workflow-stage')?.after(decision);
  if(review){decision.append(review);}
  const {users}=await api('accounts/'),sales=users.filter(account=>account.role==='sales'&&account.is_active);
  const form=document.createElement('form');form.id='company-sales-assignment';
  form.innerHTML='<label class="field"><span>'+t('Assigned sales owner','负责销售')+'</span><select name="sales_id"><option value="">'+t('Unassigned','未分配')+'</option>'+sales.map(account=>'<option value="'+account.id+'" '+(Number(c.assigned_sales_id)===account.id?'selected':'')+'>'+esc(account.full_name||account.email)+'</option>').join('')+'</select><small>'+t('Sales can access this company after assignment.','分配后，销售才能查看该企业的询价和订单。')+'</small></label><div class="actions"><button type="submit">'+t('Save assignment','保存销售分配')+'</button></div>';
  decision.append(form);
  app.bindForm('#company-sales-assignment',async(form,d)=>{await api(`companies/${c.id}/sales/`,{method:'POST',body:{sales_id:d.sales_id?Number(d.sales_id):null}});delete form.dataset.dirty;await app.refresh();app.notify('Sales assignment saved.','负责销售已保存。');});
  const companyForm=root.querySelector('#company-form');
  if(companyForm){const panel=companyForm.closest('section.panel');if(panel)fold(panel,t('View / correct company information','查看或修正企业信息'));}
  const submit=root.querySelector('#submit-company')?.closest('section.panel');if(submit)fold(submit,t('Resubmit company information','重新提交企业资料'));
}
export async function enhanceWorkspace(app,route) {
  const {root}=app;root.classList.remove('has-workflow-actions');
  document.querySelector('#workspace-search span').textContent=t('Find a page','查找功能');
  const settings=document.querySelector('.nav-settings');
  if(settings?.querySelector('[aria-current]'))settings.open=true;
  const breadcrumb=document.querySelector('#breadcrumb');breadcrumb.textContent=t('Business workspace','业务工作台');
  const context=document.querySelector('#current-business')||document.createElement('section');context.id='current-business';
  context.className='current-business';if(!context.parentElement)document.querySelector('.sidebar-bottom').prepend(context);
  if(app.record){
    const {kind,data}=app.record;stageHeader(app,kind,data);
    context.hidden=false;context.innerHTML='<small>'+t('CURRENT RECORD','当前业务')+'</small><strong>'+esc(kind==='order'?'ORD-'+data.id:kind==='inquiry'?'RFQ-'+data.id:data.name)+'</strong><span>'+esc(data.company_name||data.name||'')+'</span><span>'+esc(state(data.status||data.verification_status))+'</span>';
    if(kind==='order')orderPresentation(app);
    else if(kind==='inquiry')inquiryPresentation(app);
    else if(kind==='company')await companyPresentation(app);
  }else context.hidden=true;
  if(route==='order-new'){
    const form=root.querySelector('#direct-order-form');
    if(form)actionBar(root,[form.querySelector('button[type=submit]')],t('Create a private draft, then review its contract.','先创建内部订单草稿，再进入合同预览。'));
  }
  root.querySelectorAll('table').forEach(table=>{
    const headers=[...table.querySelectorAll('thead th')].map(th=>th.textContent);
    table.querySelectorAll('tbody tr').forEach(row=>[...row.children].forEach((cell,i)=>cell.dataset.label=headers[i]||''));
  });
  if(route==='overview'||route==='tasks'){
    root.classList.add('workflow-overview');
    const queue=root.querySelector('#attention-panel');if(queue)root.querySelector('.page-head')?.after(queue);
  }else root.classList.remove('workflow-overview');
}
const drafts=new Map();
const draftRevision=record=>JSON.stringify([record?.kind,record?.data?.revision,record?.quotes?.[0]?.id,record?.quotes?.[0]?.status]);
const editableForms=new Set(['inquiry-form','quote-form','company-form','contract-details-form','direct-order-form']);
export function rememberDraft(root,route,record) {
  if([...root.querySelectorAll('input[type=file]')].some(input=>input.files.length))return false;
  const forms=[...root.querySelectorAll('form[data-dirty="1"]')];
  if(forms.some(form=>!editableForms.has(form.id)))return false;
  if(!forms.length)return true;
  drafts.set(route,{revision:draftRevision(record),forms:forms.map(form=>({id:form.id,values:[...form.elements].filter(el=>el.name&&!['password','file','hidden'].includes(el.type)&&!el.disabled).map(el=>({name:el.name,value:el.value,checked:el.checked,type:el.type}))}))});
  if(drafts.size>8)drafts.delete(drafts.keys().next().value);
  return true;
}
export function forgetDraft(route){drafts.delete(route);}
export function restoreDraft(app,route) {
  const draft=drafts.get(route);if(!draft)return;
  if(draft.revision!==draftRevision(app.record)){
    const conflict=document.createElement('details');conflict.className='workflow-disclosure draft-conflict';
    conflict.innerHTML='<summary>'+t('Previous unsaved edits · compare with the latest version','先前暂存的修改 · 请与新版本核对')+'</summary><dl></dl>';
    for(const saved of draft.forms){
      const form=app.root.querySelector('#'+saved.id);if(!form)continue;
      for(const value of saved.values){
        const el=form.elements[value.name];if(!el)continue;
        if(value.type==='checkbox'?el.checked===value.checked:el.value===value.value)continue;
        const label=el.closest('.field')?.querySelector('span')?.textContent||value.name;
        const text=value.type==='checkbox'?t(value.checked?'Checked':'Unchecked',value.checked?'已勾选':'未勾选'):value.value;
        conflict.querySelector('dl').insertAdjacentHTML('beforeend','<div><dt>'+esc(label)+'</dt><dd>'+esc(text)+'</dd></div>');
      }
    }
    app.root.querySelector('.page-head,.dashboard-heading')?.after(conflict);
    app.notify('The record changed. Your previous unsaved edits are kept below for comparison; review them before entering them into the latest version.','已显示最新业务版本；先前未保存的修改仍保留在暂存记录中，请核对后再带入。',true);return;
  }
  for(const saved of draft.forms){
    const form=app.root.querySelector('#'+saved.id);if(!form)continue;
    for(const value of saved.values){const el=form.elements[value.name];if(!el||el.type!==value.type)continue;el.value=value.value;if(['checkbox','radio'].includes(el.type))el.checked=value.checked;el.dispatchEvent(new Event('change',{bubbles:true}));}
    form.dataset.dirty='1';
  }
  app.notify('Your unsaved edits on this page have been restored.','已恢复本页暂存的未保存修改。');
}
export async function renderSalesSchemes(app) {
  const {orders}=await app.api('orders/');
  app.root.innerHTML='<div class="page-head"><div><div class="eyebrow">CONTRACT DETAILS</div><h1>'+t('Contract detail schemes','合同资料方案')+'</h1><p class="lead">'+t('Open an assigned order to select a saved seller snapshot. Scheme maintenance belongs to the administrator.','进入已分配客户的订单，选择已保存的卖方资料快照。方案由管理员统一维护。')+'</p></div></div><section class="panel">'+(orders.length?orders.map(order=>'<a class="scheme-order-link" href="#order-'+order.id+'"><strong>ORD-'+order.id+'</strong><span>'+esc(order.company_name)+'</span><span>'+esc(state(order.status))+' ↗</span></a>').join(''):'<div class="empty">'+t('No assigned orders yet.','暂无已分配的订单。')+'</div>')+'</section>';
}
