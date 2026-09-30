import {t,esc,state,lang} from './ui.js';
import {icon} from './icons.js';

const heading=(en,zh,noteEn,noteZh)=>`<div class="page-head"><div><div class="eyebrow">BUYER WORKSPACE</div><h1>${t(en,zh)}</h1><p class="lead">${t(noteEn,noteZh)}</p></div></div>`;
export function renderAccountSettings({root,user}){
  const language=lang();
  root.innerHTML=heading('Account settings','账户设置','Your account, security and workspace preferences in one place.','管理账户与登录安全，让工作台更贴合你的使用习惯。')+`<div class="account-settings">
    <section class="account-identity" aria-labelledby="account-identity-title"><div class="account-avatar" aria-hidden="true">${esc(user.email.slice(0,2).toUpperCase())}</div><div class="account-identity-copy"><span class="account-kicker">${t('YOUR ACCOUNT','我的账户')}</span><h2 id="account-identity-title">${esc(user.email)}</h2><p>${t('Use this email to sign in to your procurement workspace.','使用此邮箱登录你的采购工作台。')}</p></div><span class="account-role">${icon('users')}${esc(state(user.role))}</span></section>
    <div class="account-settings-grid"><div class="account-main">
      <section class="account-card" aria-labelledby="account-security-title"><header class="account-card-heading"><span class="account-section-icon">${icon('lock')}</span><div><h2 id="account-security-title">${t('Sign-in & security','登录与安全')}</h2><p>${t('Keep your sign-in details secure.','妥善管理登录信息，保护账户访问。')}</p></div></header>
        <dl class="account-info"><div><dt>${t('Sign-in email','登录邮箱')}</dt><dd>${esc(user.email)}</dd></div><div><dt>${t('Account role','账户角色')}</dt><dd>${esc(state(user.role))}</dd></div></dl>
        <div class="account-password-row"><div><h3>${t('Account password','账户密码')}</h3><p>${t('Change your password on the dedicated security page.','前往密码设置页，更新你的登录密码。')}</p></div><a class="account-button" href="/app/password/">${t('Change password','修改密码')}${icon('arrowUpRight')}</a></div>
      </section>
      <section class="account-card" aria-labelledby="account-language-title"><header class="account-card-heading"><span class="account-section-icon sage">${icon('languages')}</span><div><h2 id="account-language-title">${t('Language preferences','语言偏好')}</h2><p>${t('Choose the language used throughout your workspace.','选择你习惯的工作台显示语言。')}</p></div></header>
        <div class="account-language-options" role="group" aria-labelledby="account-language-title">${[['zh','简体中文','Chinese'],['en','English','英语']].map(([value,title,subtitle])=>`<button type="button" class="account-language-option" data-account-language="${value}" ${value!==language?'id="settings-language"':''} aria-pressed="${value===language}"><span class="account-language-symbol" aria-hidden="true">${value==='zh'?'文':'Aa'}</span><span><strong>${title}</strong><small>${subtitle}</small></span><span class="account-language-check" aria-hidden="true">${icon('checkCircle')}</span></button>`).join('')}</div>
        <p class="account-preference-note">${icon('checkCircle')}${t('Changes apply immediately and are saved in this browser.','选择后立即生效，偏好保存在当前浏览器。')}</p>
      </section></div>
      <aside class="account-support" aria-labelledby="account-support-title"><span class="account-kicker">${t('WORKSPACE SUPPORT','工作台支持')}</span><h2 id="account-support-title">${t('A little help, when you need it.','需要帮助？从这里开始。')}</h2><p>${t('Find practical guidance and your company details.','查看操作指引，或继续完善企业采购资料。')}</p>
        <a class="account-support-link" href="#help"><span class="account-support-icon">${icon('guide')}</span><span><strong>${t('Workspace guide','使用说明')}</strong><small>${t('Learn the steps of procurement','了解采购业务的操作流程')}</small></span>${icon('arrowUpRight')}</a>
        <a class="account-support-link" href="#company"><span class="account-support-icon">${icon('company')}</span><span><strong>${t('Company details','企业资料')}</strong><small>${t('Manage your company profile','查看企业信息与认证进度')}</small></span>${icon('arrowUpRight')}</a>
        <div class="account-support-note">${t('Account settings apply to your sign-in and display preferences. Company information is managed separately in Company verification.','账户设置用于管理个人登录与显示偏好。企业信息请在「企业认证」中维护。')}</div>
      </aside></div></div>`;
  root.querySelectorAll('[data-account-language]').forEach(button=>button.addEventListener('click',()=>{
    if(button.dataset.accountLanguage!==lang())document.querySelector('#language-toggle').click();
  }));
}
export function renderWorkspaceGuide({root}){
  const steps=[
    ['company','Company verification','企业认证','Complete your company profile, save the documents and submit for review. Returned profiles include the reason for changes.','完善企业资料并保存证明文件，再提交审核。资料被退回时可查看原因并修改。'],
    ['inquiries','Inquiries and quotations','询价与报价','Create an inquiry, save the draft, then submit it to sales. Review published prices and terms in inquiry details.','新建询价，保存草稿后提交给销售。在询价详情中查看已发布的价格和贸易条款。'],
    ['orders','Orders and contracts','订单与合同','After company approval, accept a valid quotation to create an order. Confirm the uploaded contract; sales or an administrator checks it before execution.','企业审核通过后，接受有效报价生成订单。客户确认上传的合同后，由销售或管理员核对并进入执行。'],
    ['tasks','To-do centre','待办中心','Find quotations, contracts, company details and drafts that need your attention.','集中查看需要处理的报价、合同、企业资料与询价草稿。'],
    ['files','File centre','文件中心','Download permitted company records and technical documents.','下载权限范围内的企业资料与技术文件。'],
    ['notifications','Notifications','站内通知','Open the bell in the top bar to view business updates.','点击顶部铃铛查看业务进度与站内通知。'],
  ];
  root.innerHTML=heading('Workspace guide','使用说明','A clear path from company details to purchase execution.','从完善资料到采购执行，了解每一步如何操作。')+steps.map(([href,en,zh,noteEn,noteZh])=>`<section class="panel"><h2>${t(en,zh)}</h2><p class="lead">${t(noteEn,noteZh)}</p><div class="actions"><a href="#${href}">${t('Open','前往')} ${t(en,zh)} ${icon('arrowUpRight')}</a></div></section>`).join('');
}
