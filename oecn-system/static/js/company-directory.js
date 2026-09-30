import {t,esc,field,badge} from './ui.js';
import {icon} from './icons.js';

export function renderCompanyDirectory(root,companies,initialFilter='all') {
  const needsInfo=c=>['draft','returned'].includes(c.verification_status);
  const filters=[['all','All companies','全部企业'],['pending','Under review','待审核'],['approved','Approved','已通过'],['incomplete','To complete','待完善']];
  initialFilter=filters.some(([key])=>key===initialFilter)?initialFilter:'all';
  const matches=(c,filter)=>filter==='all'||(filter==='incomplete'?needsInfo(c):c.verification_status===filter);
  const count=filter=>companies.filter(c=>matches(c,filter)).length;
  const notes={
    draft:['Complete the profile and submit for review.','完善企业资料后，可提交审核。'],
    pending:['The submitted profile is awaiting review.','资料已提交，等待审核确认。'],
    approved:['The company has passed verification.','企业已通过认证，可继续推进交易。'],
    returned:['Update the profile using the review notes.','请根据审核意见补充或修改资料。'],
  };
  root.insertAdjacentHTML('beforeend',`<div class="company-directory">
    <section class="directory-summary" aria-label="${t('Company overview','企业状态概览')}">
      ${[['all','company','Company profiles','企业档案','All registered companies','已建立的企业档案'],['pending','quoteWaiting','Awaiting review','待审核','Submitted for verification','等待确认提交资料'],['approved','checkCircle','Verified companies','已通过','Verification complete','已完成企业认证'],['incomplete','document','Profiles to complete','待完善','Drafts and returned profiles','草稿及退回修改的资料']].map(([key,glyph,en,zh,hintEn,hintZh])=>`<div class="directory-metric"><span class="directory-metric-icon ${key}">${icon(glyph)}</span><div><span>${t(en,zh)}</span><strong data-count="${key}">${count(key).toString().padStart(2,'0')}</strong><small>${t(hintEn,hintZh)}</small></div></div>`).join('')}
    </section>
    <div class="directory-layout">
      <section class="directory-list" aria-labelledby="directory-title">
        <header class="directory-list-heading"><div><div class="eyebrow">COMPANY DIRECTORY</div><h2 id="directory-title">${t('Company directory','企业名录')}</h2><p>${t('Find a company to view its profile and verification progress.','查找企业，查看资料与审核进度。')}</p></div><span class="directory-total">${t(`${companies.length} companies`,`${companies.length} 家企业`)}</span></header>
        <div class="directory-tools"><div class="directory-filters" role="group" aria-label="${t('Filter by verification status','按审核状态筛选')}">${filters.map(([key,en,zh])=>`<button type="button" data-company-filter="${key}" aria-pressed="${key===initialFilter}">${t(en,zh)}</button>`).join('')}</div><label class="directory-search">${icon('search')}<input type="search" aria-label="${t('Search company names','搜索企业名称')}" placeholder="${t('Search company names','搜索企业名称')}"></label></div>
        <div class="directory-results"></div>
        <footer class="directory-list-footer"><span class="directory-result-count" role="status" aria-live="polite"></span><div class="directory-pagination" role="group" aria-label="${t('Company pages','企业列表分页')}"><span>${t('10 per page','每页 10 家')}</span><button type="button" data-page-step="-1">${t('Previous','上一页')}</button><span class="directory-page-number"></span><button type="button" data-page-step="1">${t('Next','下一页')}</button></div></footer>
      </section>
      <aside class="directory-side">
        <section class="directory-create" aria-labelledby="create-company-title"><span class="directory-create-icon">${icon('add')}</span><div class="eyebrow">NEW COMPANY</div><h2 id="create-company-title">${t('Start a company profile','建立企业档案')}</h2><p>${t('Start with a name, then complete the registered details and supporting documents.','从企业名称开始，再逐步补全注册信息与证明材料。')}</p>
          <form id="create-company">${field('name','Company name','企业名称','',{required:true,maxlength:200})}<button type="submit" class="primary">${icon('add')}${t('Create company','创建企业')}</button></form>
          <small>${t('A new company starts as a draft.','新建企业将保存为草稿。')}</small>
        <section class="directory-guide"><h3>${t('What happens next','建档后的下一步')}</h3><ol><li><span>01</span><div><strong>${t('Complete the profile','完善企业资料')}</strong><p>${t('Add registered details and supporting documents.','补充注册信息，上传证明材料。')}</p></div></li><li><span>02</span><div><strong>${t('Submit for verification','提交资料审核')}</strong><p>${t('Review the saved profile before submitting.','核对已保存的资料，再提交审核。')}</p></div></li><li><span>03</span><div><strong>${t('Associate member accounts','关联企业成员')}</strong><p>${t('Manage company access in Accounts & invitations.','在“账号与邀请”中设置企业关联。')}</p></div></li></ol><a href="#admin-users">${t('Manage accounts & invitations','管理账号与邀请')}${icon('arrowUpRight')}</a></section>
        </section>
      </aside>
    </div>
  </div>`);
  const directory=root.querySelector('.company-directory');
  const pageSize=10;
  let filter=initialFilter,page=1;
  const search=directory.querySelector('input[type=search]');
  function updateResults(){
    const term=search.value.trim().toLocaleLowerCase();
    const filtered=companies.filter(c=>matches(c,filter)&&c.name.toLocaleLowerCase().includes(term));
    const pages=Math.max(1,Math.ceil(filtered.length/pageSize));
    page=Math.max(1,Math.min(page,pages));
    const start=(page-1)*pageSize;
    const shown=filtered.slice(start,start+pageSize);
    directory.querySelector('.directory-results').innerHTML=shown.length?`<div class="directory-table-wrap"><table><thead><tr><th scope="col">${t('Company','企业')}</th><th scope="col">${t('Verification','审核状态')}</th><th scope="col">${t('Version','资料版本')}</th><th scope="col">${t('Action','操作')}</th></tr></thead><tbody>${shown.map(c=>`<tr><td><div class="directory-company"><span class="directory-company-icon">${icon('company')}</span><div><a class="directory-company-name" href="#company-${c.id}">${esc(c.name)}</a><p>${esc(t(...(notes[c.verification_status]||['View company profile.','查看企业资料。'])))}</p></div></div></td><td>${badge(c.verification_status)}</td><td><span class="directory-version">v${esc(c.revision)}</span></td><td><a class="directory-view" href="#company-${c.id}">${t('View profile','查看资料')}${icon('arrowUpRight')}</a></td></tr>`).join('')}</tbody></table></div>`:`<div class="directory-empty">${icon(companies.length?'search':'company')}<h3>${companies.length?t('No matching companies','没有匹配的企业'):t('Your company directory starts here','从第一家企业开始')}</h3><p>${companies.length?t('Try another name or verification status.','试试其他企业名称或审核状态。'):t('Create a profile to manage company information and verification.','创建企业档案，集中管理资料与审核进度。')}</p></div>`;
    const range=shown.length?`${start+1}–${start+shown.length}`:'0';
    directory.querySelector('.directory-result-count').textContent=t(`Showing ${range} of ${filtered.length} companies`,`显示 ${range}，共 ${filtered.length} 家企业`);
    directory.querySelector('.directory-page-number').textContent=t(`Page ${page} of ${pages}`,`第 ${page} / ${pages} 页`);
    directory.querySelector('[data-page-step="-1"]').disabled=page===1;
    directory.querySelector('[data-page-step="1"]').disabled=page===pages;
  }
  directory.querySelectorAll('[data-company-filter]').forEach(button=>button.addEventListener('click',()=>{
    filter=button.dataset.companyFilter;
    page=1;
    directory.querySelectorAll('[data-company-filter]').forEach(item=>item.setAttribute('aria-pressed',String(item===button)));
    updateResults();
  }));
  search.addEventListener('input',()=>{page=1;updateResults();});
  directory.querySelectorAll('[data-page-step]').forEach(button=>button.addEventListener('click',()=>{
    page+=Number(button.dataset.pageStep);
    updateResults();
  }));
  updateResults();
}
