import {t,esc,field,button} from './ui.js';

const groups = [
  ['buyer','Buyer details','买方合同资料'],
  ['seller','Seller details','卖方合同主体'],
  ['shipment','Packing & shipment','包装与装运'],
  ['bank','Beneficiary bank','收款银行资料'],
  ['contacts','Business contacts','业务联系人'],
];
const termFields = [
  ['trade_terms','Trade terms','贸易条款'],
  ['payment_terms','Payment terms','付款条件'],
  ['transport_mode','Transport mode','运输方式'],
  ['delivery_time','Delivery time','交期'],
  ['destination','Destination','目的地'],
  ['fees_note','Fees and charges','费用说明'],
];

function automaticSummary(data) {
  const sources={
    buyer:t('Company verification recorded with this order','本订单对应的企业认证资料'),
    seller:t('Seller contract details','卖方签约主体资料'),
    shipment:t('Order destination and shipment details','订单目的地及装运资料'),
    bank:t('Seller beneficiary bank details','卖方收款银行资料'),
    contacts:t('Assigned sales / quotation author and business contacts','负责销售／报价人与业务联系人'),
  };
  return '<div class="contract-auto-summary">'+groups.map(([group,en,zh])=>{
    const rows=data.fields.filter(f=>f.group===group && (f.required || data.values[f.key]));
    if(!rows.length)return '';
    return `<section><h3>${t(en,zh)}</h3><p class="muted">${sources[group]}</p><dl>${rows.map(f=>`<div><dt>${esc(t(f.en,f.zh))}</dt><dd class="${data.values[f.key]?'':'contract-source-missing'}">${esc(data.values[f.key]||t('Source not available yet','尚缺对应资料'))}</dd></div>`).join('')}</dl></section>`;
  }).join('')+'</div>';
}

function snapshotPicker(data) {
  if (!data.can_generate || !data.preset_snapshots?.length) return '';
  return `<section class="contract-snapshot-picker" aria-labelledby="contract-snapshot-title">
    <div class="contract-snapshot-heading"><div><span class="eyebrow">${t('REUSABLE DETAILS','可复用资料')}</span><h3 id="contract-snapshot-title">${t('Choose a saved seller snapshot','选择卖方资料快照')}</h3></div><p>${t('Click a card to copy its seller, bank and contact details into this order draft. Buyer and shipment details stay tied to this order.','点击卡片，将固定版本的卖方、收款和联系人资料带入本单草稿；买方及装运资料仍按本单填写。')}</p></div>
    <div class="contract-snapshot-grid">${data.preset_snapshots.map(item=>`<button type="button" class="contract-snapshot-card ${data.applied_snapshot_id===item.id?'is-applied':''}" data-preset-snapshot="${item.id}" aria-label="${esc(t('Use snapshot ','使用快照 ')+item.label)}">
      <span class="contract-snapshot-meta"><span>${t('Snapshot','快照')} ${esc(item.source_revision)} · ${esc(new Date(item.created_at).toLocaleDateString())}</span>${data.applied_snapshot_id===item.id?`<span class="badge approved">${t('Used for this order','本单已使用')}</span>`:''}</span>
      <strong>${esc(item.label)}</strong><span class="contract-snapshot-party">${esc(item.seller_name)}</span>
      <span class="contract-snapshot-facts">${esc(item.bank_name)}<br>${esc(item.trader1_name)} / ${esc(item.operations_name)}</span>
      <span class="contract-snapshot-use">${t('Use this snapshot','使用此快照')} <span aria-hidden="true">↗</span></span>
    </button>`).join('')}</div></section>`;
}

function commercialFields(data) {
  const q=data.commercial;
  if (!q) return '';
  return `<fieldset class="contract-details-group"><legend>${t('Order terms in this draft','本次合同草稿的订单条款')}</legend>
    <p class="muted">${t('Changes stay in this draft until you generate and submit a new contract. The customer must confirm the new version. Product and unit follow the original order.','修改先保存在草稿中；生成并提交后，才形成新的订单及合同版本，由客户重新确认。产品和单位沿用原订单。')}</p>
    <div class="form-grid">
      ${field('draft_quantity','Quantity','数量',q.quantity,{type:'number',step:'0.001',min:'0.001',required:true})}
      ${field('draft_unit','Unit','单位',q.unit,{readonly:true})}
      ${field('draft_unit_price','Unit price','单价',q.unit_price,{type:'number',step:'0.0001',min:'0.0001',required:true})}
      ${field('draft_currency','Currency','币种',q.currency,{options:['USD','CNY','EUR'].map(c=>[c,c]),required:true})}
      ${termFields.map(([key,en,zh])=>field('draft_'+key,en,zh,q.terms[key],{type:'textarea',rows:2,required:true})).join('')}
      ${field('draft_tax_status','Tax status','税费状态',q.terms.tax_status,{options:[['included',t('Tax included','含税')],['excluded',t('Tax excluded','不含税')]],required:true})}
    </div>
    <label class="checkbox"><input name="draft_fees_final" type="checkbox" ${q.terms.fees_final?'checked':''} required>${t('All taxes and fees are settled in these terms.','已核对以上条款中的全部税费，无待定项目。')}</label>
    <p class="contract-draft-total">${t('Saved draft total','已保存草稿金额')}：<strong>${esc(q.currency)} ${esc(q.total)}</strong> <span class="muted">${t('Recalculated when you save.','保存后自动重新计算。')}</span></p>
    ${data.has_commercial_changes?`<p class="hint">${t('This draft changes the current order terms. Add a version note before submitting.','本草稿包含订单条款变更，提交时须填写变更说明。')}</p>`:''}
  </fieldset>`;
}

function clauseEditor(data) {
  return `<fieldset class="contract-details-group contract-clause-editor"><legend>${t('Contract wording','合同内容条款')}</legend>
    <p class="muted">${t('The original template is shown below. Edit individual clauses for this order, save the draft, then check every page in preview. Existing contract versions stay unchanged.','下方保留原模板文字。可逐条修改本订单条款，保存后请逐页预览核对；已有合同版本不受影响。')}</p>
    ${data.clause_sections.map(section=>{
      const rows=section.fields.map(key=>data.fields.find(f=>f.key===key));
      const edited=rows.filter(f=>data.values[f.key]!==data.clause_defaults[f.key]).length;
      return `<details class="contract-clause-section"><summary><span>${esc(t(section.en,section.zh))}</span><small>${edited?esc(t(`${edited} edited`,`已修改 ${edited} 条`)):esc(t(`${rows.length} template clauses`,`模板原文 · ${rows.length} 条`))}</small></summary>
        <div class="contract-clause-list">${rows.map((f,index)=>`<details class="contract-clause-item" data-clause-key="${esc(f.key)}"><summary><span class="contract-clause-number">${String(index+1).padStart(2,'0')}</span><span>${esc(t(f.en,f.zh))}</span><small data-clause-state>${esc(data.values[f.key]===data.clause_defaults[f.key]?t('Template text','模板原文'):t('Edited','已修改'))}</small></summary>
          <div class="contract-clause-body">${field(f.key,f.en,f.zh,data.values[f.key],{type:'textarea',rows:6,maxlength:8000,required:true,wide:true})}<button type="button" class="contract-clause-reset" data-clause-reset="${esc(f.key)}">${t('Restore template text','恢复模板原文')}</button></div></details>`).join('')}</div></details>`;
    }).join('')}
  </fieldset>`;
}

export async function renderContractGeneration(app,order,latest) {
  const {root,api,user,bindForm,bindAction,refresh,notify}=app;
  const data=await api(`orders/${order.id}/contract-details/`);
  const customer=user.role==='customer';
  const editable=data.fields.some(f=>f.editable);
  root.insertAdjacentHTML('beforeend',`<section class="panel contract-generation" aria-labelledby="contract-generation-title">
    <div class="panel-head"><h2 id="contract-generation-title">${t('Contract draft & preview','合同草稿与预览')}</h2><span class="badge">${t('XJP sales contract','XJP 销售合同模板')}</span></div>
    ${customer?'':`<ol class="contract-draft-steps"><li>${t('Collect existing information','自动汇总已有资料')}</li><li>${t('Preview and revise','预览核对、返回修改')}</li><li>${t('Generate and submit','生成并提交客户确认')}</li></ol>`}
    <p class="lead">${t('Company verification and confirmed order information is brought into the contract automatically. Preview it directly; open the editor only if a correction is needed.','合同默认带入企业认证和已确认订单资料，可直接预览；需要调整时再展开修改，无需重复填写已有信息。')}</p>
    <p class="muted">${customer?t('Sales will prepare the contract for your confirmation.','销售核对并生成合同后，你可以在合同记录中下载和确认。'):t('Saving or previewing does not send the draft to the customer. Submit the final version when ready; the customer can download it in their account and receives a system notification. Existing contract files remain unchanged.','保存或预览不会把草稿发给客户。核对无误后再生成并提交，客户将在账号内收到通知并可下载、确认合同。已有合同文件保留不变。')}</p>
    ${data.can_generate&&data.missing.length?`<div class="contract-missing-callout" role="status"><div><strong>${t(`${data.missing.length} contract details need confirmation`,`还有 ${data.missing.length} 项合同资料待补全`)}</strong><p>${t('Seller and bank defaults are maintained by the administrator; product details come from the catalogue. Confirm ports and dates for this order.','卖方及银行资料可由管理员统一预填，产品资料来自产品管理；港口与日期请在本订单确认。')}</p></div><button type="button" id="contract-fill-missing">${t('Complete contract details','补全合同资料')} →</button></div>`:''}
    ${data.draft_stale?`<p class="hint" role="alert">${t('The order changed after this draft was saved. Current order terms are shown below; review and save again before previewing.','草稿保存后，订单已有新版本。下方已显示最新订单条款，请重新核对并保存后再预览。')}</p>`:''}
    <div class="hint" id="contract-completeness">${data.missing.length ? esc(t('Missing sources: ','尚缺对应资料：')+data.missing.map(key=>{const f=data.fields.find(f=>f.key===key);return t(f.en,f.zh);}).join('、')) : t('Required fields are complete. Preview and review before submitting.','必填资料已完整，请预览核对后提交。')}</div>
    ${snapshotPicker(data)}
    ${automaticSummary(data)}
    <details id="contract-details-editor"><summary>${t('Edit contract details and clauses','修改本单合同资料与条款')} <span class="muted">${t('(for this order)','（仅本订单）')}</span></summary>
    <form id="contract-details-form">${data.can_generate?commercialFields(data)+clauseEditor(data):''}${groups.map(([key,en,zh])=>{
      const rows=data.fields.filter(f=>f.group===key && (!customer||key==='buyer'));
      return rows.length?`<fieldset class="contract-details-group"><legend>${t(en,zh)}</legend><div class="form-grid">${rows.map(f=>field(f.key,f.en,f.zh,data.values[f.key],{type:f.type,readonly:!f.editable,maxlength:500,wide:f.type==='textarea'})).join('')}</div></fieldset>`:'';
    }).join('')}
    ${editable?`<div class="actions">${button('Save contract draft','保存合同草稿','class="primary" type="submit"')}</div>`:''}</form></details>
    ${data.can_generate?`<div class="contract-generation-actions"><p>${t('Preview directly using existing information. Missing sources are marked in the draft. Save only if you edit the contract.','可直接预览自动带入的内容，缺少资料的位置会在草稿中标注；只有修改后才需要保存。')}</p>
      <a id="contract-preview-link" class="button" target="_blank" rel="noopener" href="/app/api/orders/${order.id}/contract-preview/?revision=${data.revision}">${t('Preview contract draft','预览合同草稿')} ↗</a>
      <form id="generate-contract-form">${field('reason','Version / change note','版本／变更说明','',{required:!!latest||data.has_commercial_changes,type:'textarea'})}
        <label class="checkbox"><input name="reviewed" type="checkbox" required>${t('I have reviewed the draft, including amounts, terms, parties and bank details, and am ready to submit it to the customer.','我已核对草稿中的金额、条款、买卖双方及收款资料，确认可提交客户。')}</label>
        ${order.status==='executing'?`<label class="checkbox"><input name="pause" type="checkbox" required>${t('Pause execution until the customer confirms this new version.','暂停当前执行，待客户确认新版本后重新核对执行。')}</label>`:''}
        <div class="actions">${button('Generate and submit for confirmation','生成并提交客户确认','class="primary" type="submit"')}</div>
      </form></div>`:''}
  </section>`);
  const detailsForm=root.querySelector('#contract-details-form');
  root.querySelector('#contract-fill-missing')?.addEventListener('click',()=>{
    const editor=root.querySelector('#contract-details-editor');
    editor.open=true;
    editor.scrollIntoView({block:'start',behavior:'smooth'});
    const first=data.missing.find(key=>detailsForm.elements[key]);
    if(first)detailsForm.elements[first].focus({preventScroll:true});
  });
  function checkSaved(forGeneration=false){
    if(detailsForm.dataset.dirty==='1'){notify('Save the contract draft first.','请先保存本次修改的合同草稿。',true);return false;}
    if(data.draft_stale){notify('Review the updated order terms and save the draft again.','请核对最新订单条款并重新保存草稿。',true);return false;}
    if(forGeneration && data.missing.length){notify('Confirmed sources are still missing. You can preview the draft first.','尚缺已确认的合同资料，可以先预览草稿。',true);return false;}
    return true;
  }
  bindAction('[data-preset-snapshot]',async event=>{
    if(!checkSaved())return;
    const snapshotId=Number(event.currentTarget.dataset.presetSnapshot);
    await api(`orders/${order.id}/contract-preset/apply/`,{method:'POST',body:{expected_revision:data.revision,snapshot_id:snapshotId}});
    await refresh();
    notify('Snapshot copied into this order draft.','快照资料已带入本单合同草稿。');
  });
  detailsForm.addEventListener('input',()=>{detailsForm.dataset.dirty='1';});
  detailsForm.addEventListener('change',()=>{detailsForm.dataset.dirty='1';});
  detailsForm.querySelectorAll('[data-clause-key]').forEach(item=>{
    const key=item.dataset.clauseKey;
    const input=item.querySelector('textarea');
    input.addEventListener('input',()=>{
      item.querySelector('[data-clause-state]').textContent=input.value.trim()===data.clause_defaults[key]?t('Template text','模板原文'):t('Edited','已修改');
      const section=item.closest('.contract-clause-section');
      const count=[...section.querySelectorAll('[data-clause-key]')].filter(row=>row.querySelector('textarea').value.trim()!==data.clause_defaults[row.dataset.clauseKey]).length;
      section.querySelector('summary small').textContent=count?t(`${count} edited`,`已修改 ${count} 条`):t(`${section.querySelectorAll('[data-clause-key]').length} template clauses`,`模板原文 · ${section.querySelectorAll('[data-clause-key]').length} 条`);
    });
  });
  detailsForm.querySelectorAll('[data-clause-reset]').forEach(reset=>reset.addEventListener('click',()=>{
    const input=detailsForm.elements[reset.dataset.clauseReset];
    input.value=data.clause_defaults[reset.dataset.clauseReset];
    input.dispatchEvent(new Event('input',{bubbles:true}));
  }));
  bindForm('#contract-details-form',async(form,d)=>{
    const values=Object.fromEntries(data.fields.filter(f=>f.editable).map(f=>[f.key,d[f.key]??'']));
    const body={expected_revision:data.revision,values};
    if(data.can_generate){
      body.changes={quantity:d.draft_quantity,unit_price:d.draft_unit_price,currency:d.draft_currency,
        terms:{...Object.fromEntries(termFields.map(([key])=>[key,d['draft_'+key]])),
          tax_status:d.draft_tax_status,fees_final:form.elements.draft_fees_final.checked}};
    }
    await api(`orders/${order.id}/contract-details/`,{method:'POST',body});
    delete form.dataset.dirty;await refresh();notify('Contract draft saved.','合同草稿已保存。');
  });
  root.querySelector('#contract-preview-link')?.addEventListener('click',event=>{if(!checkSaved())event.preventDefault();});
  bindForm('#generate-contract-form',async(form,d)=>{
    if(!checkSaved(true)||!form.elements.reviewed.checked)return;
    await api(`orders/${order.id}/contracts/generate/`,{method:'POST',body:{expected_revision:data.revision,reason:d.reason,pause_acknowledgement:!!form.elements.pause?.checked}});
    delete form.dataset.dirty;await refresh();notify('PDF contract generated. Awaiting customer confirmation.','PDF 合同已生成并提交，等待客户确认此版本。');
  });
}
