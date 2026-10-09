import {t,esc,field,button,date,badge,empty,money} from './ui.js';
import {pageHead} from './buyer.js';
import {icon} from './icons.js';
import {renderContractGeneration} from './contract-generation.js';

const terms=[['trade_terms','Trade terms','贸易条件'],['payment_terms','Payment terms','付款条件'],['transport_mode','Transport mode','运输方式'],['delivery_time','Delivery time','交期'],['destination','Destination','目的地'],['tax_status','Tax treatment','税费'],['fees_note','Included fees / no additional fees','已计入单价／无额外费用说明']];
function termDifference(value) {
  return Object.entries(value).map(([key,item])=>{
    const label=terms.find(([name])=>name===key);
    if(key==='fees_final')return t('Fees settled','费用已明确')+'：'+(item?t('Yes','是'):t('No','否'));
    const content=key==='tax_status'?(item==='included'?t('Included','含税'):t('Excluded','未税')):item;
    return (label?t(label[1],label[2]):t('Term','条款'))+'：'+content;
  }).join('\n');
}
function commercial(snapshot) {
  const q=snapshot.quote;
  const rows=[[t('Product grade','产品型号'),snapshot.product?.model||'—'],[t('Quantity','数量'),money(q.quantity_milli,3)+' '+q.unit],[t('Unit price','单价'),q.currency+' '+money(q.unit_price_10000,4)+' / '+q.unit],...terms.map(([key,en,zh])=>[t(en,zh),key==='tax_status'?(q.terms[key]==='included'?t('Included','含税'):t('Excluded','未税')):q.terms[key]])];
  return `<div class="amount">${esc(q.currency)} ${money(q.total_minor,2)}</div><dl class="detail-grid">${rows.map(([label,value])=>`<div><dt>${esc(label)}</dt><dd>${esc(value||'—')}</dd></div>`).join('')}</dl>`;
}

function contractRecords(contracts, customer, order) {
  const latest=contracts[0];
  return `<section class="panel contract-records${customer&&order.status==='pending_contract'&&latest?' contract-review-panel':''}" aria-labelledby="contract-records-title">
    <div class="contract-panel-heading"><div><span class="contract-heading-icon">${icon('contract')}</span><h2 id="contract-records-title">${t('Contracts & confirmations','合同与确认记录')}</h2></div>
      <span class="contract-count">${t(`${contracts.length} versions`,`${contracts.length} 个版本`)}</span></div>
    ${contracts.length?contracts.map(c=>`<article class="contract-record ${c.id===latest.id?'is-current':''}">
      <div class="contract-record-heading"><div class="contract-version-label"><strong>${t('Contract','合同')} v${c.version}</strong>${c.id===latest.id?`<span class="contract-current-label">${t('Current version','当前版本')}</span>`:''}</div><time datetime="${esc(c.created_at)}">${date(c.created_at)}</time></div>
      <div class="contract-record-file"><a class="contract-document-link" href="/app/api/documents/${c.document_id}/download/"><span class="contract-document-icon">${icon('document')}</span><span><strong>${esc(c.filename)}</strong><small>${c.source==='generated'?t('Generated from order','由订单生成'):t('Uploaded contract','上传的合同')} · ${t('Commercial terms','商业条款')} v${c.order_revision} · ${t('Download contract','下载合同')}</small></span>${icon('arrowUpRight')}</a>
        <span class="contract-confirmation-state ${c.confirmation?'is-confirmed':''}">${icon(c.confirmation?'checkCircle':'quoteWaiting')}${c.confirmation?t('Customer confirmed','客户已确认'):t('Not confirmed','客户未确认')}</span></div>
      ${c.reason?`<p class="contract-record-reason"><span>${t('Change note','变更说明')}</span>${esc(c.reason)}</p>`:''}
      <p class="contract-confirmation-note">${c.confirmation?`${t('Confirmed by account','确认账号')} #${c.confirmation.customer_id} · ${date(c.confirmation.created_at)}`:t('No confirmation recorded for this version.','此版本尚未记录客户确认。')}</p>
      ${c.id===latest.id&&customer&&order.status==='pending_contract'?`<form id="confirm-contract"><label class="checkbox"><input name="acknowledge" type="checkbox" required>${t(`I have reviewed contract v${c.version} and its current commercial terms. I am confirming this specific version for my company; this is not electronic signing.`,`我已核对合同 v${c.version} 及其当前商业条款，代表本企业确认该指定版本；此操作不是电子签署。`)}</label><div class="actions">${button(`Confirm contract v${c.version}`,`确认合同 v${c.version}`,'type="submit" class="primary"')}</div></form>`:''}
    </article>`).join(''):`<div class="contract-empty">${icon('document')}<div><strong>${t('No contract uploaded','尚未上传合同')}</strong><p>${t('The contract and its confirmation history will appear here.','上传后可在这里查看合同文件、版本和客户确认记录。')}</p></div></div>`}
  </section>`;
}

function renderContractUpload(app,order,latest) {
  const {root,api,bindForm,refresh,notify}=app,q=order.current_snapshot.quote,executing=order.status==='executing';
  root.insertAdjacentHTML('beforeend',`<section class="panel contract-upload-section" aria-labelledby="contract-upload-title">
    <div class="contract-panel-heading"><div><span class="contract-heading-icon">${icon('document')}</span><h2 id="contract-upload-title">${latest?'上传新合同版本':'上传合同'}</h2></div><span class="contract-count">新版本 v${(latest?.version||0)+1}</span></div>
    <form id="upload-contract">
      <section class="contract-form-section" aria-labelledby="contract-file-heading">
        <div class="contract-section-heading"><span>01</span><div><h3 id="contract-file-heading">合同文件 <small>必填</small></h3><p id="contract-file-help">支持 PDF、JPG 或 PNG，单个不超过 10 MiB。</p></div></div>
        <div class="contract-attachment-grid"><div>
          <label class="contract-file-picker" for="contract-file"><span class="contract-picker-icon">${icon('document')}</span><span class="contract-file-copy"><strong id="contract-file-name">选择合同文件</strong><span id="contract-file-status" aria-live="polite">点击此处，添加本次需要客户确认的合同</span></span><span class="contract-file-action" aria-hidden="true"><span id="contract-file-action-label">选择文件</span>${icon('add')}</span>
            <input id="contract-file" name="file" type="file" accept=".pdf,.jpg,.jpeg,.png" required aria-label="选择合同文件" aria-describedby="contract-file-help contract-file-status contract-file-error">
          </label><div class="contract-file-feedback"><p id="contract-file-error" role="alert" hidden></p><button id="contract-file-remove" type="button" hidden>移除已选文件</button></div>
        </div><aside class="contract-upload-context">${latest?`<div>${icon('files')}<strong>当前合同 v${latest.version}</strong></div><a href="/app/api/documents/${latest.document_id}/download/">${esc(latest.filename)} ${icon('arrowUpRight')}</a><p>新文件将保存为独立版本，历史文件与确认记录保留。</p>`:`<div>${icon('files')}<strong>尚未添加合同</strong></div><p>上传首份合同后，客户可下载查看并确认该版本。</p><small>上传成功后，文件才会保存到订单。</small>`}</aside></div>
      </section>
      <section class="contract-form-section" aria-labelledby="contract-change-heading">
        <div class="contract-section-heading"><span>02</span><div><h3 id="contract-change-heading">上传说明与变更</h3><p>${latest?'说明本次调整内容，方便客户核对新旧版本。':'可补充合同说明，方便客户查看与确认。'}</p></div></div>
        <div class="contract-change-grid"><div class="contract-change-note">${field('reason','Reason for change','上传／变更原因','',{type:'textarea',rows:5,required:!!latest})}<p class="contract-field-help">${latest?'例如：调整交付日期、补充约定，或修订合同附件。':'首次上传可不填写；后续更换合同须说明原因。'}</p></div>
          <div class="contract-options"><span id="contract-options-title" class="contract-options-title">变更设置</span><div class="contract-option-items" role="group" aria-labelledby="contract-options-title"><label class="contract-option"><input type="checkbox" name="change_commercial" id="change-commercial" aria-controls="commercial-fields" aria-expanded="false"><span><strong>同时变更商业条款</strong><small>调整数量、单价、币种或贸易条件，须与新合同一致。</small></span></label>
          ${executing?`<label class="contract-option contract-pause"><input type="checkbox" name="pause_acknowledgement" required><span><strong>确认暂停当前执行 <em>*</em></strong><small>客户确认新合同后，再由销售或管理员核对恢复执行。</small></span></label>`:''}</div><div class="contract-next-step">${icon('quoteWaiting')}<p>${executing?'更换执行中的合同，须先确认暂停执行。':order.source==='direct'?'客户确认最新合同后，该笔定向订单直接完成。':'上传后需客户确认新版本，再由销售或管理员核对执行。'}</p></div></div></div>
        <div id="commercial-fields" class="contract-commercial-fields" hidden><div class="contract-commercial-heading"><strong>本次商业条款</strong><span>请与上传的合同逐项核对</span></div><div class="form-grid">${field('quantity','Quantity','数量',money(q.quantity_milli,3),{type:'number',step:'.001',min:'.001'})}${field('unit_price','Unit price','单价',money(q.unit_price_10000,4),{type:'number',step:'.0001',min:'.0001'})}${field('unit','Unit','单位（不自动换算）',q.unit,{readonly:true})}${field('currency','Currency','币种',q.currency,{options:[['USD','USD'],['EUR','EUR'],['CNY','CNY']]})}${terms.map(([key,en,zh])=>field(key,en,zh,q.terms[key],{type:key==='fees_note'?'textarea':'text',options:key==='tax_status'?[['included','含税'],['excluded','未税']]:undefined,wide:key==='fees_note'})).join('')}</div><label class="checkbox"><input type="checkbox" name="fees_final">影响总额的所有税费已明确并计入单价或无需另付，没有待决费用。</label></div>
      </section>
      <div class="contract-form-footer"><span>${icon('contract')}<span>上传后保留历史版本，交由客户确认</span></span><button type="submit" class="primary">${icon('add')}<span>上传并生成合同版本</span></button></div>
    </form>
  </section>`);
  const form=root.querySelector('#upload-contract'),input=form.elements.file,picker=form.querySelector('.contract-file-picker'),remove=form.querySelector('#contract-file-remove'),error=form.querySelector('#contract-file-error');
  function updateFileSelection() {
    const file=input.files[0];
    const problem=!file?'':!/\.(pdf|jpe?g|png)$/i.test(file.name)?'请选择 PDF、JPG 或 PNG 文件。':!file.size?'文件为空，请重新选择有效文件。':file.size>10*1024*1024?'文件不能超过 10 MiB，请重新选择。':'';
    input.setCustomValidity(problem);
    input.setAttribute('aria-invalid',String(Boolean(problem)));
    picker.classList.toggle('has-file',Boolean(file)&&!problem);
    picker.classList.toggle('has-error',Boolean(problem));
    form.querySelector('#contract-file-name').textContent=file?file.name:'选择合同文件';
    form.querySelector('#contract-file-status').textContent=file?`${file.size<1024*1024?`${Math.max(1,Math.ceil(file.size/1024))} KiB`:`${(file.size/1024/1024).toFixed(1)} MiB`} · ${problem?'请重新选择':'待上传，可点击重新选择'}`:'点击此处，添加本次需要客户确认的合同';
    form.querySelector('#contract-file-action-label').textContent=file?'重新选择':'选择文件';
    error.textContent=problem;error.hidden=!problem;remove.hidden=!file;
    form.dataset.dirty='1';
  }
  input.addEventListener('change',updateFileSelection);
  remove.addEventListener('click',()=>{input.value='';updateFileSelection();input.focus();});
  const commercialFields=form.querySelector('#commercial-fields');
  function toggleCommercial() {
    const checked=form.elements.change_commercial.checked;
    commercialFields.hidden=!checked;
    form.elements.change_commercial.setAttribute('aria-expanded',String(checked));
    commercialFields.querySelectorAll('input,select,textarea').forEach(control=>control.disabled=!checked);
  }
  form.elements.change_commercial.addEventListener('change',toggleCommercial);toggleCommercial();
  bindForm('#upload-contract',async(form,d)=>{const body=new FormData();body.set('file',form.elements.file.files[0]);body.set('expected_revision',order.revision);body.set('reason',d.reason);if(executing&&!form.elements.pause_acknowledgement.checked)return;if(form.elements.change_commercial.checked){if(!form.elements.fees_final.checked){notify('Confirm all fees before changing commercial terms.','请先确认商业条款中的税费均已明确。',true);return;}body.set('changes',JSON.stringify({quantity:d.quantity,unit_price:d.unit_price,unit:d.unit,currency:d.currency,terms:{...Object.fromEntries(terms.map(([key])=>[key,d[key]])),fees_final:true}}));}else if(executing)body.set('changes','{}');await api(`orders/${order.id}/contracts/`,{method:'POST',body});delete form.dataset.dirty;await refresh();notify('New contract version uploaded. Customer confirmation is required.','新合同版本已上传，需客户重新确认。');});
}
export async function renderOrders(app,initialFilter='all'){
  const {orders}=await app.api('orders/');
  const filters=[['all','All orders','全部订单'],['direct_draft','Drafts','订单草稿'],['pending_contract','Contract preparation / confirmation','合同准备与确认'],['pending_sales_review','Execution review','待执行核对'],['executing','In execution','执行中'],['completed','Completed','已完成'],['cancel_pending','Cancellation requests','取消申请'],['cancelled','Cancelled','已取消']];
  let selected=filters.some(([key])=>key===initialFilter)?initialFilter:'all',query='';
  app.root.innerHTML=pageHead('Orders & contracts','订单与合同','Open an order to see its current stage and next action.','打开订单，查看当前阶段并继续下一步。')+
    '<section class="panel order-list"><div class="order-toolbar"><div class="order-filters" role="group" aria-label="'+t('Order status','订单状态')+'">'+filters.map(([key,en,zh])=>'<button type="button" data-order-filter="'+key+'" aria-pressed="'+(key===selected)+'">'+t(en,zh)+'</button>').join('')+'</div><input id="order-search" class="order-search" type="search" aria-label="'+t('Search order number, company or grade','搜索订单编号、企业或牌号')+'" placeholder="'+t('Order / company / grade','订单编号 / 企业 / 牌号')+'"></div><div id="order-results"></div><p id="order-count" class="order-result-count" role="status"></p></section>';
  if(app.user.role!=='customer')app.root.querySelector('.page-head').insertAdjacentHTML('beforeend','<a class="button primary" href="#order-new">'+t('Create directed order','创建定向订单')+' ↗</a>');
  function draw(){
    const list=orders.filter(order=>(selected==='all'||order.status===selected)&&[`ORD-${order.id}`,order.company_name,order.current_snapshot.product?.model].join(' ').toLowerCase().includes(query.trim().toLowerCase()));
    app.root.querySelector('#order-results').innerHTML=list.length?'<div class="table-wrap"><table><thead><tr>'+[t('Order / grade','订单 / 牌号'),t('Company','客户企业'),t('Amount','当前金额'),t('Current stage','当前阶段'),t('Next step','下一步')].map(label=>'<th scope="col">'+label+'</th>').join('')+'</tr></thead><tbody>'+list.map(order=>{
      const next=order.status==='completed'?t('View record','查看记录'):order.status==='pending_sales_review'?t('Review for execution','执行前核对'):order.needs_contract_confirmation?t('Review contract','核对合同'):['direct_draft','pending_contract'].includes(order.status)?t('Prepare contract','准备合同'):t('View order','查看订单');
      return '<tr><td data-label="'+t('Order / grade','订单 / 牌号')+'"><div><a href="#order-'+order.id+'">ORD-'+order.id+'</a><small>'+esc(order.current_snapshot.product?.model||'—')+'</small></div></td><td data-label="'+t('Company','客户企业')+'">'+esc(order.company_name)+'</td><td data-label="'+t('Amount','金额')+'">'+esc(order.current_snapshot.quote.currency)+' '+money(order.current_snapshot.quote.total_minor,2)+'</td><td data-label="'+t('Stage','阶段')+'">'+badge(order.status)+'</td><td data-label="'+t('Next step','下一步')+'"><a href="#order-'+order.id+'">'+next+' ↗</a></td></tr>';
    }).join('')+'</tbody></table></div>':empty(orders.length?'No orders match this filter.':'No orders yet. Accept a valid quotation or prepare a directed order.',orders.length?'没有符合当前筛选条件的订单。':'暂无订单，可接受有效报价或创建定向订单。');
    app.root.querySelector('#order-count').textContent=t(`${list.length} records`,`共 ${list.length} 条订单`);
  }
  app.root.querySelector('#order-search').addEventListener('input',e=>{query=e.target.value;draw();});
  app.root.querySelectorAll('[data-order-filter]').forEach(button=>button.addEventListener('click',()=>{selected=button.dataset.orderFilter;app.root.querySelectorAll('[data-order-filter]').forEach(item=>item.setAttribute('aria-pressed',String(item===button)));draw();}));
  draw();
}

export async function renderOrder(app,id){
  const {root,api,user,bindForm,refresh,notify}=app,order=await api(`orders/${id}/`);
  app.record={kind:'order',data:order};
  const customer=user.role==='customer', current=order.current_snapshot;
  const contracts=[...order.contracts].sort((a,b)=>b.version-a.version),latest=contracts[0];
  const needsContractReview=customer&&order.status==='pending_contract'&&Boolean(latest);
  root.innerHTML=pageHead(`ORD-${order.id}`,`ORD-${order.id}`,order.company_name,order.company_name,badge(order.status))+
    `<div class="hint">${order.source==='direct'?t('Directed order: customer confirmation completes this order. The draft stays private until a contract is submitted.','定向订单：客户确认合同后即完成。草稿在正式提交前仅内部可见。'):t('A contract confirmation records this account’s confirmation of a specific version. It is not an electronic signature. Sales or an administrator checks the confirmed contract before execution.','合同确认仅记录当前账号对指定版本的确认，不是电子签署。客户确认后，由销售或管理员核对，订单才进入执行。')}</div>`+
    (needsContractReview?`<div class="order-review-intro"><div><span>${esc(t('CONTRACT REVIEW','合同核对'))}</span><h2>${esc(t('Review this version before confirming','确认前，请核对这一版'))}</h2><p>${esc(t(`Commercial terms v${order.current_commercial_version} and contract v${latest.version} are the versions you are confirming.`,`本次确认对应商业条款 v${order.current_commercial_version} 与合同 v${latest.version}。`))}</p></div><ol><li>${esc(t('Review terms','核对条款'))}</li><li>${esc(t('Open contract','查看合同'))}</li><li>${esc(t('Confirm version','确认版本'))}</li></ol></div><div class="order-review-grid">`:'')+
    `<section class="panel order-commercial-panel"><div class="panel-head"><h2>${t('Current commercial terms','当前商业条款')} · v${order.current_commercial_version}</h2>${order.inquiry_id?`<a href="#inquiry-${order.inquiry_id}">RFQ-${order.inquiry_id} ↗</a>`:`<span class="badge">${t('Directed order','定向订单')}</span>`}</div>${needsContractReview?`<span class="order-commercial-total-label">${esc(t('ORDER TOTAL','订单总额'))}</span>`:''}${commercial(current)}<p class="muted small">${t('Server-calculated totals. System revision: ','服务器计算总额。系统记录版本：')}v${order.revision}</p><details><summary>${order.source==='direct'?t('Original order snapshot','初始订单快照'):t('Original accepted quotation (immutable)','最初接受的报价（不可覆盖）')}</summary>${commercial(order.snapshot)}</details></section>`+
    contractRecords(contracts,customer,order)+(needsContractReview?'</div>':'');
  if(needsContractReview){
    root.querySelectorAll('.contract-review-panel .contract-record:not(.is-current)').forEach(record=>{
      const fold=document.createElement('details');
      fold.className='contract-previous';
      const summary=document.createElement('summary');
      const version=record.querySelector('.contract-version-label strong')?.textContent||t('Earlier contract','历史合同');
      const filename=record.querySelector('.contract-document-link strong')?.textContent||'';
      summary.textContent=`${version} · ${filename}`;
      record.replaceWith(fold);
      fold.append(summary,record);
    });
  }
  bindForm('#confirm-contract',async(form)=>{if(!form.elements.acknowledge.checked)return;await api(`contracts/${latest.id}/confirm/`,{method:'POST',body:{expected_revision:order.revision}});delete form.dataset.dirty;await refresh();notify(order.source==='direct'?'Contract confirmed. This order is completed.':'This contract version is confirmed. Awaiting an execution check by sales or an administrator.',order.source==='direct'?'合同已确认，该笔定向订单已完成。':'已确认此合同版本，待销售或管理员核对后执行。');});
  if(!customer && order.status==='pending_sales_review'){
    root.insertAdjacentHTML('beforeend',`<section class="panel"><h2>执行前核对</h2><p class="lead">客户已确认最新合同。销售或管理员核对合同版本与商业条款后，可将订单标记为执行中。</p><form id="execute-order"><label class="checkbox"><input type="checkbox" name="acknowledge" required>已核对客户确认的最新合同 v${latest?.version} 与当前商业条款，准备进入执行。</label><div class="actions">${button('Mark as in execution','核对并标记执行中','class="primary" type="submit"')}</div></form></section>`);
    bindForm('#execute-order',async(form)=>{if(!form.elements.acknowledge.checked)return;await api(`orders/${id}/execute/`,{method:'POST',body:{expected_revision:order.revision}});delete form.dataset.dirty;await refresh();notify('Order marked as in execution.','订单已标记为执行中。');});
  }
  if(!customer&&['direct_draft','pending_contract','pending_sales_review','executing'].includes(order.status))await renderContractGeneration(app,order,latest);
  if(!customer&&['direct_draft','pending_contract','pending_sales_review','executing'].includes(order.status))renderContractUpload(app,order,latest);
  root.insertAdjacentHTML('beforeend',`<section class="panel"><h2>${t('Commercial version history','商业条款版本历史')}</h2>${order.commercial_revisions.length?order.commercial_revisions.map(rev=>`<details class="version"><summary>v${rev.version} · ${date(rev.created_at)} · ${esc(rev.reason||t('Initial contract','首次合同'))}</summary>${commercial(rev.snapshot)}<h3>${t('Changes from preceding version','相对上一版的差异')}</h3>${Object.keys(rev.differences).length?`<dl class="detail-grid">${Object.entries(rev.differences).map(([key,diff])=>`<div class="wide"><dt>${esc(({quantity_milli:t('Quantity','数量'),unit_price_10000:t('Unit price','单价'),total_minor:t('Total','总额'),terms:t('Terms','商业条款'),currency:t('Currency','币种')})[key]||key)}</dt><dd>${esc(key==='quantity_milli'?money(diff.before,3):key==='unit_price_10000'?money(diff.before,4):key==='total_minor'?money(diff.before,2):typeof diff.before==='object'?termDifference(diff.before):diff.before)} → ${esc(key==='quantity_milli'?money(diff.after,3):key==='unit_price_10000'?money(diff.after,4):key==='total_minor'?money(diff.after,2):typeof diff.after==='object'?termDifference(diff.after):diff.after)}</dd></div>`).join('')}</dl>`:empty('No commercial term changes.','无商业条款变更。')}</details>`).join(''):empty('The accepted quotation is the current baseline.','目前以接受时的报价快照为基线。')}</section>`);
  const canCancel=['direct_draft','pending_contract','pending_sales_review'].includes(order.status),canApply=customer&&order.status==='executing';
  root.insertAdjacentHTML('beforeend',`<section class="panel"><h2>${t('Cancellation & requests','取消与申请')}</h2>${canCancel||canApply?`<form id="cancel-order"><p class="lead">${canApply?t('Sales will review your cancellation request. No cancellation is final until approved.','取消申请由销售处理，批准前不视为已取消。'):t('This order has not entered execution. A reason is required to cancel.','订单尚未进入执行，取消必须记录原因。')}</p><div class="form-grid">${field('reason','Reason','原因','',{type:'textarea',required:true,wide:true})}</div><div class="actions">${button(canApply?'Request cancellation':'Cancel order',canApply?'申请取消':'取消订单','type="submit" class="danger"')}</div></form>`:''}${order.cancellation_requests.length?order.cancellation_requests.map(c=>`<article class="version"><div class="panel-head"><strong>${date(c.created_at)}</strong>${badge(c.state)}</div><p>${esc(c.reason)}</p>${c.review_reason?`<p class="lead">${t('Sales decision','销售处理意见')}：${esc(c.review_reason)}</p>`:''}${!customer&&c.state==='pending'&&order.status==='cancel_pending'?`<form class="review-cancellation" data-id="${c.id}"><div class="form-grid">${field('approve','Decision','处理结论','',{required:true,options:[['','请选择'],['true','批准取消'],['false','驳回并继续执行']]})}${field('reason','Reason','处理原因','',{required:true,type:'textarea'})}</div><div class="actions">${button('Record decision','记录处理结论','type="submit" class="primary"')}</div></form>`:''}</article>`).join(''):!canCancel&&!canApply?empty('No cancellation requests.','暂无取消申请。'):''}</section>`);
  bindForm('#cancel-order',async(form,d)=>{if(!window.confirm(t(canApply?'Submit this cancellation request to sales?':'Cancel this order? This cannot be undone.',canApply?'向销售提交取消申请？':'取消此订单？此操作不可撤销。')))return;await api(`orders/${id}/${canApply?'cancellations':'cancel'}/`,{method:'POST',body:{reason:d.reason,expected_revision:order.revision}});delete form.dataset.dirty;await refresh();notify(canApply?'Cancellation request submitted.':'Order cancelled.',canApply?'取消申请已提交。':'订单已取消。');});
  bindForm('.review-cancellation',async(form,d)=>{await api(`cancellations/${form.dataset.id}/review/`,{method:'POST',body:{approve:d.approve==='true',reason:d.reason,expected_revision:order.revision}});delete form.dataset.dirty;await refresh();notify('Cancellation decision recorded.','取消申请处理结论已记录。');});
}
