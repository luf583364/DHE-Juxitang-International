import {t,esc,field,button,date,badge,empty,state,money} from './ui.js';
import {icon} from './icons.js';
import {renderCompanyDirectory} from './company-directory.js';
import {enhanceDatePicker} from './date-picker.js';

// Older running Django workers may have cached workspace.html before this link existed.
if (!document.querySelector('link[href="/static/css/company.css"]')) {
  const stylesheet=document.createElement('link');
  stylesheet.rel='stylesheet';stylesheet.href='/static/css/company.css';
  document.head.append(stylesheet);
}

const companyFields = [
 ['name','Company name','企业名称'],['full_registered_name','Full registered name','企业注册全称'],
 ['country','Country of incorporation','注册国家 / 地区'],['registration_number','Company registration number','公司注册编号'],
 ['registered_address','Registered address','注册地址'],['head_office_address','Head office address','总部办公地址'],
 ['phone','Phone number','联系电话'],['immediate_parent','Immediate parent company','直接母公司'],
 ['ultimate_parent','Ultimate parent company','最终母公司'],['ownership_status','Ownership status','所有权形式'],
 ['exchange_symbol','Exchange and symbol','交易所及股票代码'],['website','Website','企业官网'],
];
const documentKinds=[['license','Business registration licence','营业执照'],['registration','Certificate of incorporation','公司注册证明'],['charter','Articles of association','公司章程'],['owners','Shareholders and beneficiaries','股东及受益人名单'],['bank','Bank reference','银行资信证明'],['other','Other documents','其他文件']];
const inquiryFields=[['requirements','Requirements','需求详情'],['trade_terms','Trade terms','贸易条件'],['transport_mode','Transport mode','运输方式'],['destination','Destination / port','目的地／港口'],['delivery_date','Requested delivery date','期望交付日期'],['payment_terms','Payment terms','付款条件']];
const quoteTerms=[['trade_terms','Trade terms','贸易条件'],['payment_terms','Payment terms','付款条件'],['transport_mode','Transport mode','运输方式'],['delivery_time','Delivery time','交付时间'],['destination','Destination / port','目的地／港口'],['tax_status','Tax treatment','税费处理'],['fees_note','Fees included / no additional fees','已计入单价的费用／无额外费用说明']];
export const pageHead=(en,zh,subEn='',subZh='',actions='')=>`<div class="page-head"><div><div class="eyebrow">OECN / ${esc(t('BUSINESS WORKSPACE','业务工作台'))}</div><h1>${esc(t(en,zh))}</h1><p class="lead">${esc(t(subEn,subZh))}</p></div>${actions}</div>`;
const details=entries=>`<dl class="detail-grid">${entries.map(([label,value,wide])=>`<div class="${wide?'wide':''}"><dt>${esc(label)}</dt><dd>${esc(value ?? '—')}</dd></div>`).join('')}</dl>`;
const units=[['kg','KG'],['t','T']];
const currencies=[['USD','USD'],['EUR','EUR'],['CNY','CNY']];
const positive={type:'number',step:'0.001',min:'0.001'};
const fileOptions={type:'file',accept:'.pdf,.jpg,.jpeg,.png',required:true};
function clearDirty(form){delete form.dataset.dirty;}
function decorateCompanyPage(root,c,user){
  if(user.role==='customer'){
    document.querySelector('#organization-name').textContent=c.name;
    document.querySelector('#organization-initials').textContent=c.name.trim().slice(0,2).toUpperCase();
  }
  const checks=[...companyFields.slice(0,7).map(([name,en,zh])=>({name,label:t(en,zh)})),
    ...documentKinds.slice(0,2).map(([kind,en,zh])=>({name:`document_${kind}`,kind,label:t(en,zh)}))];
  const panels=[...root.querySelectorAll(':scope > section.panel')];
  if(!panels.length)return;
  const layout=document.createElement('div'),main=document.createElement('div'),side=document.createElement('aside'),card=document.createElement('section');
  layout.className='company-page-grid';main.className='company-main';side.className='company-readiness';
  card.className='company-profile-card';
  const heading=(number,en,zh,noteEn,noteZh)=>`<div class="profile-section-heading"><span>${number}</span><div><h2>${esc(t(en,zh))}</h2><p>${esc(t(noteEn,noteZh))}</p></div></div>`;
  root.querySelector('.page-head').innerHTML=`<div><div class="eyebrow">COMPANY VERIFICATION</div><h1>${esc(t('One profile. Everything in place.','一次整理，清晰完善。'))}</h1><p class="lead">${esc(t('Organize your registered details, ownership information and supporting documents.','企业资料按注册信息、组织信息和证明材料分组填写。'))}</p></div><span class="profile-save-state" role="status">${esc(t(`Saved company version v${c.revision}`,`已保存企业资料 · v${c.revision}`))}</span>`;
  const policy=root.querySelector(':scope > .hint');
  const form=panels[0].querySelector('#company-form');
  const groups=[
    ['01','Company registration','企业注册信息','Match your registration documents. * Required for review; drafts can be incomplete.','请按照注册文件填写，带 * 项为审核必填，草稿可暂不填全。',['name','full_registered_name','country','registration_number','registered_address','head_office_address','phone','website']],
    ['02','Organization & ownership','组织与所有权','Add your parent company and ownership details.','补充集团与公司治理信息。',['immediate_parent','ultimate_parent','ownership_status','exchange_symbol']],
  ];
  const fields=form?[...form.querySelectorAll('.field')]:[];
  const actions=form?.querySelector('.actions');
  if(form){form.replaceChildren();card.append(form);}
  groups.forEach(([number,en,zh,noteEn,noteZh,names])=>{
    const section=document.createElement('section');section.className='profile-section';section.innerHTML=heading(number,en,zh,noteEn,noteZh);
    if(form){
      const grid=document.createElement('div');grid.className='form-grid';
      names.forEach(name=>{
        const label=fields.find(el=>el.querySelector(`[name="${name}"]`));
        label.querySelector('small')?.remove();
        if(companyFields.slice(0,7).some(([key])=>key===name)){
          const marker=document.createElement('em');marker.textContent=' *';label.querySelector('span').append(marker);
          label.querySelector('input').title=t('Required for review; may be left blank in a draft.','审核必填，保存草稿时可暂不填写。');
        }
        grid.append(label);
      });
      section.append(grid);form.append(section);
    }else{section.insertAdjacentHTML('beforeend',details(names.map(name=>{const [,en,zh]=companyFields.find(([key])=>key===name);return[t(en,zh),c[name]||'—'];})));card.append(section);}
  });
  if(form)actions.classList.add('profile-save-actions');
  const docs=panels[1];docs.className='profile-section profile-documents';
  docs.querySelector('h2').remove();docs.querySelector(':scope > p').remove();
  docs.insertAdjacentHTML('afterbegin',heading('03','Supporting documents','证明材料','PDF / JPG / PNG, up to 10 MiB each. Selected files upload when you save information.','PDF / JPG / PNG，单个不超过 10 MiB；所选文件随资料一起保存。'));
  const uploadGrid=document.createElement('div');uploadGrid.className='profile-upload-grid';
  [...docs.querySelectorAll('.file-row')].forEach((row,index)=>{
    const picker=row.querySelector('.field');
    if(picker){
      const input=picker.querySelector('input');
      const title=row.querySelector('strong'),download=row.querySelector('a');
      const hint=download?t('Choose file · Replace current','选择文件 · 替换当前文件'):index<2?t('Choose file · Required for review','选择文件 · 审核必需'):t('Choose file · Optional','选择文件 · 可选');
      input.setAttribute('aria-label',title.textContent);
      picker.querySelector('span').innerHTML=`${icon('add')}<strong>${esc(title.textContent)}</strong><span class="file-choice-name" aria-live="polite">${esc(hint)}</span>`;
      row.querySelector(':scope > div').remove();
      if(download){download.className='file-current-download';row.append(download);}
      input.addEventListener('change',()=>{picker.querySelector('.file-choice-name').textContent=input.files[0]?.name||hint;});
    }
    uploadGrid.append(row);
  });docs.append(uploadGrid);if(form){form.append(docs);}else{card.append(docs);}panels[0].remove();main.append(card);
  if(form){
    const submitPanel=panels.find(panel=>panel.querySelector('#submit-company'));
    const submitForm=submitPanel.querySelector('#submit-company');
    const save=actions.querySelector('button');
    save.classList.remove('primary');save.setAttribute('form','company-form');
    save.textContent=t('Save draft','保存草稿');save.title=t('Save information and documents without submitting a review.','保存资料及文件，不会自动提交审核。');
    actions.querySelector('.small')?.remove();
    const submit=submitForm.querySelector('button');
    submit.textContent=c.verification_status==='pending'?t('Under review','审核中'):c.verification_status==='approved'?t('Verified','已通过审核'):t('Submit for review →','提交审核 →');
    submitForm.replaceChildren(submit);actions.append(submitForm);card.append(actions);submitPanel.remove();
  }
  const historyPanel=panels[panels.length-1];
  if(c.submissions.length){
    const history=document.createElement('details');history.className='company-review-history profile-secondary-panel';
    history.open=c.verification_status==='returned'||(user.role==='admin'&&Boolean(historyPanel.querySelector('.review-company')));
    history.innerHTML=`<summary><span>${esc(t('Review history','审核记录'))}<small>${c.submissions.length}</small></span><span class="history-toggle">${esc(t('View details','查看记录'))}<span class="history-chevron" aria-hidden="true"></span></span></summary>`;
    historyPanel.querySelector('h2').remove();
    const content=document.createElement('div');content.className='history-content';content.append(...historyPanel.childNodes);history.append(content);main.append(history);
  }
  historyPanel.remove();
  side.innerHTML=`<section class="readiness-card"><div class="eyebrow">${user.role==='admin'?'REVIEW CONTEXT':'READY FOR REVIEW'}</div><h2>${esc(t('Pre-submission checklist','提交前检查'))}</h2><div class="readiness-heading"><span>${t('Profile completeness','资料完整度')}</span><strong></strong></div><progress class="profile-progress" max="${checks.length}" value="0" aria-label="${esc(form?t('Current form completeness','当前填写完整度'):t('Saved profile completeness','已保存资料完整度'))}"></progress><p class="readiness-live-note" role="status"></p><ul>${checks.map(({name,label})=>`<li data-check="${name}">${form?`<button type="button" data-check-target="${name}"><span>${esc(label)}</span><b></b></button>`:`<span>${esc(label)}</span><b></b>`}</li>`).join('')}</ul><div class="profile-review-state"><span>${esc(c.name)}</span>${badge(c.verification_status)}</div></section><div class="profile-guidance"><h3>${esc(t('Before you submit','资料填写提示'))}</h3><p>${esc(t('Company names and addresses should match the registration documents. Overseas companies can use their local registration number.','企业名称与地址应与注册文件一致。境外企业可填写当地注册编号。'))}</p><p>${esc(form?t('This checklist follows your current entries and selected files. Click an item to locate it. Save before submitting; files are validated on upload.','检查随当前填写和所选文件实时更新，点击检查项可定位。提交前请先保存；文件内容将在上传时校验。'):t('This checklist reflects the saved company information and documents.','此检查反映已保存的企业资料与证明文件。'))}</p></div>`;
  if(policy){policy.className='profile-policy';side.append(policy);}
  layout.append(main,side);root.append(layout);
  let hasEdits=false;
  function updateReadiness(changed=false){
    hasEdits=hasEdits||changed;
    let complete=0,pending=0;
    for(const {name,kind,label} of checks){
      const input=form?.elements.namedItem(name),file=kind?input?.files[0]:null;
      const validFile=file&&file.size>0&&file.size<=10*1024*1024&&/\.(pdf|jpe?g|png)$/i.test(file.name);
      const ready=kind?(file?Boolean(validFile):Boolean(c.documents[kind])):Boolean(String(input?input.value:c[name]||'').trim());
      if(ready)complete++;
      if(file&&validFile)pending++;
      const status=kind?(file?(validFile?t('Selected · unsaved','已选 · 待保存'):t('Replace file','需更换')):ready?t('Saved','已保存'):t('Not selected','未选择')):ready?t('Filled','已填写'):t('Missing','未填写');
      const row=side.querySelector(`[data-check="${name}"]`),mark=row.querySelector('b');
      mark.textContent=kind&&file?status:ready?'✓':'—';
      mark.className=file?'pending':ready?'ready':'';
      row.dataset.ready=String(ready);
      row.title=kind&&file&&!validFile?t('Choose a non-empty PDF, JPG or PNG file up to 10 MiB.','请选择非空的 PDF、JPG 或 PNG 文件，单个不超过 10 MiB。'):status;
      row.querySelector('button')?.setAttribute('aria-label',`${label} · ${status} · ${t('Locate field','点击定位')}`);
    }
    side.querySelector('.readiness-heading strong').textContent=`${Math.round(complete/checks.length*100)}%`;
    side.querySelector('.profile-progress').value=complete;
    const summary=t(`${complete} of ${checks.length} requirements complete`,`${complete} / ${checks.length} 项已齐全`)+(pending?t(` · ${pending} files awaiting save`,` · ${pending} 份文件待保存`):'')+(hasEdits?t(' · Unsaved changes',' · 有未保存修改'):'');
    const note=side.querySelector('.readiness-live-note');
    if(note.textContent!==summary)note.textContent=summary;
    if(hasEdits)root.querySelector('.profile-save-state').textContent=t('Unsaved changes','有未保存的修改');
  }
  if(form){
    form.addEventListener('input',()=>updateReadiness(true));
    form.addEventListener('change',()=>updateReadiness(true));
    side.querySelectorAll('[data-check-target]').forEach(button=>button.addEventListener('click',()=>{
      const input=form.elements.namedItem(button.dataset.checkTarget);
      input.scrollIntoView({block:'center'});input.focus({preventScroll:true});
    }));
  }
  updateReadiness();
}

export async function renderCompany(app,id) {
  const {root,api,user,bindForm,notify,refresh,go}=app;
  const data=await api('companies/');
  if(!id && data.companies.length===1 && user.role==='customer')id=data.companies[0].id;
  if(!id){
    if(user.role==='admin'){
      root.innerHTML=pageHead('Company management','企业管理','Keep company profiles, verification and account access organized.','集中管理企业档案、审核进度与账号关联。');
      renderCompanyDirectory(root,data.companies);
      bindForm('#create-company',async(form,d)=>{const c=await api('companies/',{method:'POST',body:d});clearDirty(form);go(`company-${c.id}`);});
      return;
    }
    root.innerHTML=pageHead('Company profiles','企业资料','Company membership is managed by your administrator.','企业成员由管理员关联，不会按同名企业自动加入。')+
      (user.role==='admin'?`<section class="panel"><h2>创建测试企业</h2><form id="create-company"><div class="form-grid">${field('name','Company name','企业名称','',{required:true})}</div><div class="actions">${button('Create company','创建企业','type="submit" class="primary"')}</div></form></section>`:'')+
      `<section class="panel">${data.companies.length?`<div class="table-wrap"><table><thead><tr><th>${t('Company','企业')}</th><th>${t('Verification','审核状态')}</th><th>${t('Revision','资料版本')}</th></tr></thead><tbody>${data.companies.map(c=>`<tr><td><a href="#company-${c.id}">${esc(c.name)}</a></td><td>${badge(c.verification_status)}</td><td>v${c.revision}</td></tr>`).join('')}</tbody></table></div>`:empty('No company has been linked to your account. Contact the trial administrator.','尚未关联企业，请联系试运行管理员。')}</section>`;
    bindForm('#create-company',async(form,d)=>{const c=await api('companies/',{method:'POST',body:d});clearDirty(form);go(`company-${c.id}`);});return;
  }
  const c=await api(`companies/${id}/`), editable=user.role!=='sales';
  root.innerHTML=pageHead(c.name,c.name,'Keep your registered company information up to date.','维护企业注册信息与证明文件。',badge(c.verification_status))+
    `<div class="hint">${t('You may submit inquiries before verification. Approval is required before accepting a quotation. Changing key registration details or the two required documents triggers re-verification.','审核前可提交询价。接受报价前必须审核通过；关键注册信息或两类必需证明文件变更后，需重新审核。')}</div>`+
    `<section class="panel"><div class="panel-head"><h2>${t('Company information','企业信息')}</h2><span class="muted">v${c.revision}</span></div>`+
    (editable?`<form id="company-form"><div class="form-grid">${companyFields.map(([name,en,zh],index)=>field(name,en,zh,c[name]||'',{type:name==='website'?'url':'text',help:index<7?t('Required for review','审核必需'):''})).join('')}</div><div class="actions">${button('Save information','保存资料','type="submit" class="primary"')}<span class="muted small">${t('Saving does not submit a review.','保存不会自动提交审核。')}</span></div></form>`:details(companyFields.map(([name,en,zh])=>[t(en,zh),c[name]||'—'])))+`</section>`+
    `<section class="panel"><h2>${t('Company documents','企业证明文件')}</h2><p class="lead">${t('PDF, JPG or PNG · Maximum 10 MiB each · Test documents only. Uploading a replacement updates this company version.','PDF、JPG、PNG · 单个不超过 10 MiB · 仅使用测试文件。替换文件会更新当前企业版本。')}</p>${documentKinds.map(([kind,en,zh],i)=>`<div class="file-row"><div><strong>${esc(t(en,zh))}${i<2?' *':''}</strong><p class="lead">${c.documents[kind]?`<a href="/app/api/documents/${c.documents[kind]}/download/">${t('Download current document','下载当前文件')} ↗</a>`:t('No file attached','尚未上传文件')}</p></div>${editable?`<div class="document-picker" data-kind="${kind}">${field('document_'+kind,en,zh,'',{...fileOptions,required:false})}</div>`:''}</div>`).join('')}</section>`+
    (editable?`<section class="panel"><h2>${t('Submit for review','提交企业审核')}</h2><p class="lead">${t('Review uses a snapshot of the current saved information and documents. Save your changes first.','审核以当前已保存的资料及文件快照为准，请先保存修改。')}</p><form id="submit-company"><div class="actions">${button('Submit current version','提交当前版本','type="submit" class="primary" '+(['pending','approved'].includes(c.verification_status)?'disabled':''))}</div></form></section>`:'')+
    `<section class="panel"><h2>${t('Review history','审核记录')}</h2>${c.submissions.length?c.submissions.map(s=>`<div class="version"><div class="panel-head"><strong>v${s.revision} · ${date(s.submitted_at)}</strong>${badge(s.status)}</div><p>${esc(s.reason||t('No review note','暂无审核意见'))}</p><details><summary>${t('Submitted company snapshot','提交时的企业快照')}</summary>${details(companyFields.map(([name,en,zh])=>[t(en,zh),s.snapshot[name]||'—']))}<div class="actions">${documentKinds.filter(([kind])=>s.snapshot.documents?.[kind]).map(([kind,en,zh])=>`<a href="/app/api/documents/${s.snapshot.documents[kind]}/download/">${esc(t(en,zh))}</a>`).join('')}</div></details>${user.role==='admin'&&s.status==='pending'&&s.revision===c.revision?`<form class="review-company" data-id="${s.id}"><div class="form-grid">${field('approve','Decision','审核结论','',{required:true,options:[['','请选择'],['true','通过'],['false','退回修改']]})}${field('reason','Review note','审核意见（退回必填）','',{type:'textarea'})}</div><div class="actions">${button('Record decision','记录审核结论','type="submit" class="primary"')}</div></form>`:''}</div>`).join(''):empty()}</section>`;
  decorateCompanyPage(root,c,user);
  // Keep successful uploads for a retry if a later file or the profile save fails.
  const stagedUploads=new Map();
  bindForm('#company-form',async(form,d)=>{
    const selected=[...form.querySelectorAll('.document-picker')].map(picker=>[picker.dataset.kind,picker.querySelector('input').files[0]]).filter(([,file])=>file);
    if(selected.some(([,file])=>file.size>10*1024*1024||!file.size||! /\.(pdf|jpe?g|png)$/i.test(file.name))){notify('Choose a non-empty PDF, JPG or PNG file up to 10 MiB.','请选择非空的 PDF、JPG 或 PNG 文件，单个不超过 10 MiB。',true);return;}
    const controls=[...form.querySelectorAll('input')].map(input=>[input,input.disabled]);
    controls.forEach(([input])=>input.disabled=true);
    try{
      const documents={...c.documents};
      for(const [kind,file] of selected){
        let uploaded=stagedUploads.get(kind);
        if(uploaded?.file!==file){
          const body=new FormData();body.set('file',file);body.set('kind',kind);body.set('company_id',id);
          const doc=await api('documents/',{method:'POST',body});
          uploaded={file,id:doc.id};stagedUploads.set(kind,uploaded);
        }
        documents[kind]=uploaded.id;
      }
      await api(`companies/${id}/`,{method:'POST',body:{...Object.fromEntries(companyFields.map(([name])=>[name,d[name]])),documents,expected_revision:c.revision}});
      clearDirty(form);await refresh();notify('Company information saved.','企业资料已保存。');
    }finally{controls.forEach(([input,disabled])=>input.disabled=disabled);}
  });
  bindForm('#submit-company',async(form)=>{if([...root.querySelectorAll('form[data-dirty="1"]')].some(item=>item!==form)){notify('Save your company edits before submitting this version.','提交审核前请先保存企业资料修改。',true);return;}await api(`companies/${id}/submit/`,{method:'POST',body:{expected_revision:c.revision}});await refresh();notify('Current company version submitted for review.','当前企业版本已提交审核。');});
  bindForm('.review-company',async(form,d)=>{if([...root.querySelectorAll('form[data-dirty="1"]')].some(item=>item!==form)){notify('Save or discard company edits before recording a review decision.','记录审核结论前，请先保存或放弃企业资料修改。',true);return;}if(!d.approve) return;if(d.approve==='false'&&!d.reason.trim()){notify('Give a reason when returning a submission.','退回审核必须填写原因。',true);return;}await api(`company-submissions/${form.dataset.id}/review/`,{method:'POST',body:{approve:d.approve==='true',reason:d.reason}});clearDirty(form);await refresh();notify('Review decision recorded.','审核结论已记录。');});
}

export async function renderInquiries(app,initialStatus='all'){
  const {root,api,user}=app,{inquiries}=await api('inquiries/');
  if(!document.querySelector('link[href="/static/css/inquiries.css"]')){
    const link=document.createElement('link');link.rel='stylesheet';link.href='/static/css/inquiries.css';document.head.append(link);
  }
  const filters=[['all','All','全部'],['draft','Drafts','草稿'],['awaiting_quote','Awaiting quote','待报价'],['awaiting_confirmation','Awaiting confirmation','待确认报价'],['ordered','Converted to order','已转订单']];
  let selected=filters.some(([key])=>key===initialStatus)?initialStatus:'all',query='';
  root.innerHTML=`<div class="inquiry-management"><div class="page-head"><div><div class="eyebrow">REQUESTS FOR QUOTATION</div><h1>${t('From requirements to a clear quotation.','从采购需求，到明确报价。')}</h1><p class="lead">${t('Manage product requirements, trade terms and sales quotations in one place.','集中管理产品需求、贸易条款与销售报价。')}</p></div>${user.role==='customer'?`<a href="#inquiry-new" class="primary inquiry-create">+ ${t('New inquiry','新建询价')}</a>`:''}</div><section class="inquiry-list-card" aria-label="${t('Inquiries','询价列表')}"><div class="inquiry-toolbar"><div class="inquiry-filters" role="group" aria-label="${t('Filter by status','按询价状态筛选')}">${filters.map(([key,en,zh])=>`<button type="button" data-inquiry-filter="${key}" aria-pressed="${key==='all'}">${t(en,zh)}</button>`).join('')}</div><label class="inquiry-search">${icon('search')}<input id="inquiry-search" type="search" aria-label="${t('Search inquiry number, product, destination or company','搜索询价编号、产品、目的港或企业')}" placeholder="${t('Search number / product / destination','搜索编号 / 产品 / 目的港')}"></label></div><div id="inquiry-table"></div><div class="inquiry-list-footer"><span id="inquiry-count" role="status"></span><span>${t('Sales will quote after submission','提交后由销售报价')}</span></div></section></div>`;
  function table(){
    const list=inquiries.filter(q=>(selected==='all'||q.management_status===selected)&&[`RFQ-${q.id}`,q.company_name,q.product?.model,q.destination].join(' ').toLowerCase().includes(query.trim().toLowerCase()));
    root.querySelector('#inquiry-table').innerHTML=list.length?`<div class="table-wrap" tabindex="0" role="region" aria-label="${t('Inquiry results','询价结果')}"><table><thead><tr><th scope="col">${t('Inquiry / product','询价编号 / 产品')}</th><th scope="col">${t('Quantity','数量')}</th><th scope="col">${t('Destination / delivery','目的港 / 交期')}</th><th scope="col">${t('Trade terms','贸易条款')}</th><th scope="col">${t('Status','状态')}</th><th scope="col"><span class="inquiry-sr-only">${t('Actions','操作')}</span></th></tr></thead><tbody>${list.map(q=>{
      const status=q.management_status||q.status,label=filters.find(([key])=>key===status);
      return `<tr data-inquiry-id="${q.id}"><td><a class="inquiry-product" href="#inquiry-${q.id}">${esc(q.product?.model||t('Selection required','待选型'))}</a><small>RFQ-${q.id}</small>${user.role!=='customer'?`<small>${esc(q.company_name)}</small>`:''}</td><td>${esc(q.quantity||'—')} ${esc(t(q.unit,q.unit==='t'?'吨':q.unit))}</td><td>${esc(q.destination||'—')}<small>${esc(q.delivery_date||'—')}</small></td><td>${esc(q.trade_terms||'—')}<small>${esc(q.currency)}</small></td><td><span class="inquiry-status ${esc(status)}">${esc(label?t(label[1],label[2]):state(status))}</span></td><td><a class="inquiry-view" href="#inquiry-${q.id}" aria-label="${esc(t('View','查看')+' RFQ-'+q.id)}">${t('View','查看')} <span aria-hidden="true">↗</span></a></td></tr>`;
    }).join('')}</tbody></table></div>`:empty(inquiries.length?'No inquiries match these filters.':'No inquiries yet. Create an inquiry to get started.',inquiries.length?'没有符合当前筛选条件的询价。':'暂无询价，点击右上角“新建询价”开始。');
    root.querySelector('#inquiry-count').textContent=t(`${list.length} records`,`共 ${list.length} 条记录`);
  }
  root.querySelector('#inquiry-search').addEventListener('input',event=>{query=event.target.value;table();});
  root.querySelectorAll('[data-inquiry-filter]').forEach(button=>button.addEventListener('click',()=>{selected=button.dataset.inquiryFilter;root.querySelectorAll('[data-inquiry-filter]').forEach(item=>item.setAttribute('aria-pressed',String(item===button)));table();}));
  root.querySelectorAll('[data-inquiry-filter]').forEach(item=>item.setAttribute('aria-pressed',String(item.dataset.inquiryFilter===selected)));
  table();
}
export async function renderInquiry(app,id){
  const {root,api,user,bindForm,bindAction,notify,go,refresh}=app;
  const isNew=id==='new', q=isNew?{status:'draft',unit:'kg',currency:'USD',revision:0}:await api(`inquiries/${id}/`);
  const {products}=await api('products/');
  if(isNew && user.role!=='customer'){root.innerHTML=empty('Only customers create inquiries.','仅客户可以创建询价。');return;}
  if(isNew){const selected=new URLSearchParams(location.search).get('product');if(selected&&products.some(p=>String(p.id)===selected)){q.product_id=Number(selected);q.unit=products.find(p=>p.id===q.product_id).unit;}}
  root.innerHTML=pageHead(isNew?'New material inquiry':`RFQ-${q.id}`,isNew?'创建材料询价':`RFQ-${q.id}`,'Your original requirements are preserved, not automatically translated.','原始需求按填写语言保留，不自动翻译。',isNew?'':badge(q.status));
  if(q.status==='draft'&&user.role==='customer'){
    root.insertAdjacentHTML('beforeend',`<div class="hint">${t('Save a draft first, then submit it to sales. Drafts are shared with your company. You do not need company approval to inquire.','先保存草稿，再提交给销售。草稿由本企业共享；提交询价不要求企业已审核通过。')}</div><section class="panel"><form id="inquiry-form"><div class="form-grid">${field('product_id','Product grade','产品型号',q.product_id||'',{options:[['',t('Help me select a material','请协助选型')],...products.filter(p=>p.is_active).map(p=>[p.id,p.model])]})}${field('quantity','Quantity (up to 3 decimals)','数量（最多三位小数）',q.quantity||'',positive)}${field('unit','Quantity & price unit','数量与计价单位',q.unit,{options:units,help:t('Use the product unit; KG / T are not automatically converted.','须使用产品单位，KG / T 不自动换算。')})}${field('currency','Currency','币种',q.currency,{options:currencies})}${field('target_price','Target unit price (optional)','目标单价（可选）',q.target_price||'',{type:'number',step:'0.0001',min:'0.0001'})}${field('budget','Budget (optional)','预算（可选）',q.budget||'',{type:'number',step:'.01',min:'.01'})}${inquiryFields.map(([name,en,zh])=>field(name,en,zh,q[name]||'',{type:name==='requirements'?'textarea':name==='delivery_date'?'date':'text',wide:name==='requirements',help:t('Required when submitting','正式提交时必填'),maxlength:name==='requirements'?4000:500})).join('')}</div><div class="inquiry-form-actions"><a class="inquiry-back" href="#inquiries">${icon('arrow')}<span>${t('Back to list','返回列表')}</span></a>${button('Save draft','保存草稿','type="submit" class="primary"')}</div></form></section>`);
    enhanceDatePicker(root.querySelector('#inquiry-form [name=delivery_date]'));
    root.querySelector('[name=product_id]').addEventListener('change',event=>{const p=products.find(p=>String(p.id)===event.target.value);if(p)root.querySelector('[name=unit]').value=p.unit;});
    bindForm('#inquiry-form',async(form,d)=>{const data={...d,product_id:d.product_id?Number(d.product_id):null};if(!isNew)data.expected_revision=q.revision;const saved=await api(isNew?'inquiries/':`inquiries/${id}/`,{method:'POST',body:data});clearDirty(form);if(isNew)history.replaceState(null,'','/app/#inquiry-'+saved.id);await app.refresh();notify('Draft saved to the database. You can now submit it to sales.','草稿已保存到数据库，现在可提交给销售。');});
    if(!isNew){root.insertAdjacentHTML('beforeend',`<section class="panel"><h2>${t('Submit this saved draft','提交已保存的草稿')}</h2><p class="lead">${t('Submission locks the saved requirements. Later changes are recorded as requests. Save any edits above first.','提交后锁定已保存需求，后续修改通过需求记录沟通。请先保存上方未保存的修改。')}</p><div class="actions">${button('Submit inquiry','提交询价','id="submit-inquiry" class="primary"')}</div></section>`);
      bindAction('#submit-inquiry',async()=>{if(root.querySelector('form[data-dirty="1"]')){notify('Save your draft edits before submitting.','提交前请先保存草稿修改。',true);return;}await api(`inquiries/${id}/submit/`,{method:'POST',body:{expected_revision:q.revision}});await refresh();notify('Inquiry submitted to sales.','询价已提交给销售。');});}
    return;
  }
  root.insertAdjacentHTML('beforeend',`<section class="panel"><h2>${t('Submitted requirements','已提交的需求')} · v${q.revision}</h2>${details([[t('Product grade','产品型号'),q.product?.model||t('Selection required','待选型')],[t('Company','企业'),q.company_name],[t('Quantity','数量'),q.quantity+' '+q.unit],[t('Currency','币种'),q.currency],[t('Target unit price','目标单价'),q.target_price||'—'],[t('Budget','预算'),q.budget||'—'],...inquiryFields.map(([name,en,zh])=>[t(en,zh),q[name],name==='requirements'])])}${q.revisions?.length?`<details><summary>${t('Original and clarified requirement versions','原始及选型澄清版本')}</summary>${q.revisions.map(rev=>`<h3>v${rev.revision} · ${date(rev.created_at)}</h3><p>${esc(rev.note)}</p>${details([[t('Grade','型号'),rev.snapshot.product?.model||'—'],[t('Quantity','数量'),money(rev.snapshot.quantity_milli,3)+' '+rev.snapshot.unit],...inquiryFields.map(([key,en,zh])=>[t(en,zh),rev.snapshot.details[key],key==='requirements'])])}`).join('')}</details>`:''}</section>`);
  if(q.status==='submitted'&&user.role!=='customer'){
    root.insertAdjacentHTML('beforeend',`<section class="panel"><details><summary>${q.product_id?'调整并记录选型澄清':'确认需求对应的产品型号'}</summary><p class="lead">选型改变会使已有报价版本不可接受。不得自动换算单位或覆盖客户原文。</p><form id="clarify-product"><div class="form-grid">${field('product_id','Product','产品型号',q.product_id||'',{options:products.filter(p=>p.is_active).map(p=>[p.id,p.model]),required:true})}${field('note','Clarification','选型澄清说明','',{type:'textarea',required:true})}</div><div class="actions">${button('Confirm selection','记录选型澄清','type="submit"')}</div></form></details></section>`);
    bindForm('#clarify-product',async(form,d)=>{await api(`inquiries/${id}/clarify-product/`,{method:'POST',body:{product_id:Number(d.product_id),note:d.note,expected_revision:q.revision}});clearDirty(form);await refresh();notify('Product clarification recorded.','选型澄清已记录。');});
  }
  root.insertAdjacentHTML('beforeend',`<section class="panel"><h2>${t('Requested changes','需求修改记录')}</h2>${q.change_requests?.length?`<ul class="timeline">${q.change_requests.map(c=>`<li><small>${date(c.created_at)} · v${c.based_on_revision}</small><p>${esc(c.note)}</p></li>`).join('')}</ul>`:empty('No change requests.','暂无修改需求。')}${user.role==='customer'&&q.status==='submitted'?`<form id="request-change"><div class="form-grid">${field('note','Describe the change you need','描述需要修改的内容','',{type:'textarea',required:true,wide:true,maxlength:4000})}</div><div class="actions">${button('Send change request','发送修改需求','type="submit"')}</div></form>`:''}</section>`);
  bindForm('#request-change',async(form,d)=>{await api(`inquiries/${id}/changes/`,{method:'POST',body:d});clearDirty(form);await refresh();notify('Your change request has been sent to sales.','修改需求已发送给销售。');});
  const {quotes}=await api(`inquiries/${id}/quotes/`);
  root.insertAdjacentHTML('beforeend',`<section class="panel"><h2>${t('Quotations & history','报价与版本历史')}</h2>${quotes.length?quotes.map(quote=>`<article class="version" data-quote="${quote.id}"><div class="panel-head"><h3>${t('Quotation','报价')} v${quote.version} · ${esc(quote.product?.model||'—')}</h3>${badge(quote.status)}</div><div class="amount">${esc(quote.currency)} ${esc(quote.total??'—')}</div>${details([[t('Quantity','数量'),(quote.quantity||'—')+' '+quote.unit],[t('Unit price','单价'),quote.currency+' '+(quote.unit_price||'—')+' / '+quote.unit],[t('Expires at (your timezone)','有效期（本地时区）'),date(quote.expires_at)],...quoteTerms.map(([key,en,zh])=>[t(en,zh),key==='tax_status'?(quote.terms[key]==='included'?t('Included','含税'):quote.terms[key]==='excluded'?t('Excluded','未税'):'—'):quote.terms[key],key==='fees_note'])])}<p class="muted small">${t('Total is calculated by the server. No automatic taxes, currency or unit conversions.','总额由服务器计算，不自动计算税费、换汇或换算单位。')}</p><div class="actions">${user.role==='customer'&&quote.status==='published'&&q.status==='submitted'?button('Accept quotation & create order','接受报价并生成订单',`class="primary accept-quote" data-id="${quote.id}"`):''}${user.role!=='customer'&&quote.status==='draft'&&quote.version===Math.max(...quotes.map(v=>v.version))&&q.status==='submitted'?button('Publish this version','发布此版本',`class="primary publish-quote" data-id="${quote.id}"`):''}</div>${user.role!=='customer'&&quote.status==='published'&&q.status==='submitted'?`<form class="withdraw-quote" data-id="${quote.id}"><div class="form-grid">${field('reason','Withdrawal reason','撤回原因','',{required:true})}</div><div class="actions">${button('Withdraw quotation','撤回报价','type="submit" class="danger"')}</div></form>`:''}</article>`).join(''):empty('No quotation has been published yet.','尚无报价。')}</section>`);
  bindAction('.accept-quote',async(event)=>{const quote=quotes.find(v=>v.id===Number(event.currentTarget.dataset.id));if(!window.confirm(t(`Accept quotation v${quote.version} for ${quote.currency} ${quote.total} and create an order pending contract confirmation? This is not an electronic signature.`,`接受报价 v${quote.version}，金额 ${quote.currency} ${quote.total}，生成待合同确认订单？此操作不是电子签署。`)))return;const result=await api(`quotes/${quote.id}/accept/`,{method:'POST'});go(`order-${result.order_id}`);notify('Quotation accepted. Your order is pending contract confirmation.','报价已接受，订单进入待合同确认。');});
  bindAction('.publish-quote',async(event)=>{await api(`quotes/${event.currentTarget.dataset.id}/publish/`,{method:'POST'});await refresh();notify('Quotation published to the customer.','报价已发布给客户。');});
  bindForm('.withdraw-quote',async(form,d)=>{await api(`quotes/${form.dataset.id}/withdraw/`,{method:'POST',body:d});clearDirty(form);await refresh();notify('Quotation withdrawn.','报价已撤回。');});
  if(q.status==='submitted'&&user.role!=='customer'){
    const latest=quotes[0], terms=latest?.terms||{},version=Math.max(0,...quotes.map(v=>v.version));
    root.insertAdjacentHTML('beforeend',`<section class="panel"><h2>创建报价 v${version+1}</h2><p class="lead">保存生成新版本，客户看不到草稿。发布新版本后，之前的已发布版本失效。</p><form id="quote-form"><div class="form-grid">${field('quantity','Quantity','数量',latest?.quantity||q.quantity,positive)}${field('unit','Unit','计价单位',latest?.unit||q.unit,{options:units})}${field('currency','Currency','币种',latest?.currency||q.currency,{options:currencies})}${field('unit_price','Unit price','单价（最多四位小数）',latest?.unit_price||'',{type:'number',step:'.0001',min:'.0001'})}${field('expires_at','Valid until','有效期（本机时区）','',{type:'datetime-local',wide:true})}${quoteTerms.map(([key,en,zh])=>field(key,en,zh,terms[key]||q[key]||'',{type:key==='fees_note'?'textarea':'text',wide:key==='fees_note',options:key==='tax_status'?[['','请选择'],['included','含税'],['excluded','未税']]:undefined})).join('')}</div><label class="checkbox"><input type="checkbox" name="fees_final">影响总额的税费均已明确并计入单价或无需另付，没有待决费用；系统不会自动加税或运费。</label><div class="actions">${button('Save new quotation draft','保存新报价草稿','type="submit" class="primary"')}</div></form></section>`);
    bindForm('#quote-form',async(form,d)=>{const quote={quantity:d.quantity,unit:d.unit,currency:d.currency,unit_price:d.unit_price,expires_at:d.expires_at?new Date(d.expires_at).toISOString():null,terms:{...Object.fromEntries(quoteTerms.map(([key])=>[key,d[key]])),fees_final:form.elements.fees_final.checked},expected_latest_version:version};await api(`inquiries/${id}/quotes/`,{method:'POST',body:quote});clearDirty(form);await refresh();notify('New quotation draft saved. Review it before publishing.','新报价草稿已保存，请核对后发布。');});
  }
}
