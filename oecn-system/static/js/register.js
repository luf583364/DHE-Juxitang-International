import {phoneField,bindPhonePicker} from './phone-picker.js';
import {callingCodes} from './calling-codes.js';
import {t,esc,setLanguage,field} from './ui.js';
const form=document.querySelector('#registration-form'),status=document.querySelector('#registration-status');
const signInURL='/app/login/'+(form.dataset.loginTarget==='/app/'?'':'?next='+encodeURIComponent(form.dataset.loginTarget));
let csrf='',busy=false,completed=false,codeSentEmail='';
const currentEmail=()=>String(form.elements.email?.value||'').trim().toLowerCase();
const hasCode=()=>codeSentEmail===currentEmail()&&codeSentEmail!=='';
const fields=[
 ['email','Email','邮箱',{type:'email',maxlength:254}],
 ['full_name','Full name','姓名',{maxlength:200}],
 ['country','Country / region','国家／地区',{maxlength:100}],
 ['company_name','Company name','企业名称',{maxlength:200}],
 ['company_address','Company address','企业地址',{maxlength:500}],
 ['password','Password (at least 8 characters)','密码（至少 8 位）',{type:'password',maxlength:128}],
 ['confirmation','Confirm password','确认密码',{type:'password',maxlength:128}],
];
function render(){
 const old=Object.fromEntries(new FormData(form));
 const renderField=(key,wide=false)=>{
  const [,en,zh,options]=fields.find(row=>row[0]===key);
  return field(key,en,zh,old[key]||'',{...options,required:true,wide});
 };
 const group=(number,en,zh,content)=>'<fieldset class="registration-group"><legend><b>'+number+'</b>'+t(en,zh)+'</legend><div class="registration-grid">'+content+'</div></fieldset>';
 form.innerHTML=group('01','Verify your email','邮箱验证',
 renderField('email',true)+
 '<div class="registration-verify">'+field('captcha','Image code','图片验证码','',{required:!hasCode(),maxlength:5})+
 '<button id="refresh-captcha" type="button" aria-label="'+esc(t('Refresh verification image','刷新验证码'))+'"><img id="registration-captcha" src="/app/api/registration/captcha/" width="180" height="54" alt="'+esc(t('Verification image; click to refresh','图片验证码，点击刷新'))+'"></button></div>'+
 '<div class="registration-verify">'+field('code','Email code','邮箱验证码',old.code||'',{required:true,maxlength:6})+
 '<button id="send-code" type="button">'+t('Send code','发送验证码')+'</button></div>'+
 '<p class="registration-code-note" id="registration-code-note"></p>')+
 group('02','You & your company','联系人与企业',
 renderField('full_name')+renderField('country')+phoneField(old)+renderField('company_name')+renderField('company_address',true))+
 group('03','Secure your account','账号安全',renderField('password')+renderField('confirmation'))+
 '<div class="registration-submit"><p class="help">'+t('After creating your account, sign in. You can complete company verification from your workspace.','创建账号后请登录；进入工作台后可完善企业认证资料。')+'</p>'+
 '<div class="registration-actions"><a class="registration-signin" href="'+esc(signInURL)+'">'+t('Already registered? Sign in →','已有账号？直接登录 →')+'</a>'+
 '<button class="primary" type="submit"><span id="registration-submit-label"></span><span aria-hidden="true">↗</span></button></div></div>';
 form.elements.email.autocomplete='email';
 form.elements.password.autocomplete=form.elements.confirmation.autocomplete='new-password';
 form.elements.password.minLength=form.elements.confirmation.minLength=8;
 form.elements.code.inputMode='numeric';
 form.elements.full_name.autocomplete='name';
 bindPhonePicker(form);
 form.elements.company_name.autocomplete='organization';
 form.elements.email.placeholder='name@company.com';
 document.documentElement.lang=t('en','zh-CN');
 document.querySelectorAll('[data-lang]').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.lang===t('en','zh'))));
 form.querySelector('#refresh-captcha').onclick=refreshCaptcha;
 form.querySelector('#send-code').onclick=send;
 form.elements.email.addEventListener('input',updateCodeStep);
 updateCodeStep();
 document.querySelectorAll('[data-en]').forEach(node=>node.textContent=t(node.dataset.en,node.dataset.zh));
}
function updateCodeStep(){
 const ready=hasCode();
 form.elements.captcha.required=!ready;
 form.querySelector('#registration-submit-label').textContent=ready
  ?t('Create account & continue','创建账号并继续')
  :t('Send code & continue','发送验证码并继续');
 form.querySelector('#registration-code-note').textContent=ready
  ?t('Code sent. Enter it above, then create your account within 10 minutes.','验证码已发送。请在上方填写，并于 10 分钟内创建账号。')
  :t('First send a code. Your email code is valid for 10 minutes in this browser.','请先发送验证码；成功后在当前浏览器中于 10 分钟内完成注册。');
}
const messages={
 registration_disabled:['Self-registration is temporarily unavailable. Contact your administrator for an account.','自助注册暂时关闭，请联系管理员开通账号。'],
 captcha_invalid:['Incorrect or expired image code. Please try the new image.','图片验证码错误或已过期，请输入新验证码。'],
 registration_cooldown:['Please wait 60 seconds before requesting another code.','请间隔 60 秒后重新发送验证码。'],
 registration_code_invalid:['The code is invalid or expired. Request a new code in this browser, or sign in if you already have an account.','验证码错误或已过期，请在当前浏览器重新获取；已有账号请直接登录。'],
 registration_code_required:['Click Send code and wait for the success message before creating your account.','请先点击“发送验证码”，看到发送成功提示后再创建账号。'],
 registration_account_exists:['This email already has an account. Sign in instead.','该邮箱已注册，请直接登录。'],
 registration_password_mismatch:['Passwords do not match.','两次密码输入不一致。'],
 registration_delivery_failed:['The verification email could not be sent. Please contact support or try again later.','验证码邮件暂时无法发送，请稍后重试或联系管理员。'],
 too_many_attempts:['Too many attempts. Try again in 15 minutes.','尝试次数过多，请 15 分钟后再试。'],
 password_too_short:['Use at least 8 characters.','密码至少 8 位。'],
 password_too_common:['Choose a less common password.','请勿使用常见密码。'],
 password_entirely_numeric:['Include letters in your password.','密码不能只有数字。'],
 password_too_similar:['Avoid personal information in the password.','密码请避免使用个人信息。'],
};
function show(message){status.textContent=message;status.focus();}
function refreshCaptcha(){form.querySelector('#registration-captcha').src='/app/api/registration/captcha/?r='+Date.now();form.elements.captcha.value='';}
async function request(path,body){
 if(!csrf){const r=await fetch('/app/api/session/',{cache:'no-store'});if(!r.ok)throw new Error('network');csrf=(await r.json()).csrf_token;}
 const r=await fetch('/app/api/registration/'+path+'/',{method:'POST',headers:{'Content-Type':'application/json','X-CSRFToken':csrf},body:JSON.stringify(body)});
 const data=await r.json();if(!r.ok)throw new Error(data.error);return data;
}
function failure(error){show(messages[error.message]?t(...messages[error.message]):t('Check your details and try again.','请检查填写信息后重试。'));}
function lock(value){busy=value;form.querySelectorAll('button').forEach(b=>b.disabled=value);}
function registrationComplete(next){
 completed=true;status.hidden=true;form.hidden=true;
 document.querySelector('#form-title').textContent=t('Account created.','账号注册成功。');
 document.querySelector('.form-intro').textContent=t('Your account is ready. Sign in to continue to the workspace.','账号已经创建，请登录后进入企业工作台。');
 const panel=document.createElement('section');panel.id='registration-success';panel.className='registration-success';panel.tabIndex=-1;panel.setAttribute('role','status');
 panel.innerHTML='<span class="registration-success-mark" aria-hidden="true">✓</span><p class="eyebrow">'+t('REGISTRATION COMPLETE','注册完成')+'</p><h3>'+t('Welcome to OECN.','欢迎加入 OECN。')+'</h3><p>'+t('You will return to sign in in ','将在 ')+'<strong id="registration-countdown">3</strong>'+t(' seconds.',' 秒后返回登录页面。')+'</p><a class="primary" href="'+esc(next)+'"><span>'+t('Sign in now','立即登录')+'</span><span aria-hidden="true">↗</span></a>';
 form.insertAdjacentElement('afterend',panel);panel.focus();
 let seconds=3;
 const timer=setInterval(()=>{seconds-=1;panel.querySelector('#registration-countdown').textContent=seconds;if(seconds===0){clearInterval(timer);location.assign(next);}},1000);
}
async function send(){
 if(busy||completed)return;
 form.elements.captcha.required=true;
 const valid=form.elements.email.reportValidity()&&form.elements.captcha.reportValidity();
 form.elements.captcha.required=!hasCode();
 if(!valid)return;
 lock(true);
 try{const r=await request('code',{email:form.elements.email.value,captcha:form.elements.captcha.value});
 codeSentEmail=currentEmail();updateCodeStep();
 show(r.delivery==='local'?t('Local trial: enter verification code 111111.','本地测试：请输入邮箱验证码 111111。'):t('If this email can be registered, a code has been sent. Check your inbox.','若此邮箱可注册，验证码已发送，请查收邮箱。'));
 }catch(e){failure(e);}finally{refreshCaptcha();lock(false);}
}
form.noValidate=true;
form.addEventListener('submit',async event=>{
 event.preventDefault();if(busy||completed)return;
 if(!hasCode()){await send();return;}
 if(!form.elements.phone_region.value){
  form.elements.phone_region.reportValidity();return;
 }
 if(!form.reportValidity())return;
 const d=Object.fromEntries(new FormData(form));delete d.captcha;
 const prefix=callingCodes.find(([region])=>region===d.phone_region)?.[1];
 const local=String(d.mobile||'').trim();
 const digits=local.replace(/[ ()-]/g,'');
 if(!prefix||!/^[0-9 ()-]+$/.test(local)||digits.length<4||prefix.length+digits.length>15){
  form.elements.mobile.setCustomValidity(t('Enter your local number only, without + or a country calling code.','请只填写本地号码，不要输入 + 或国家区号。'));
  form.elements.mobile.reportValidity();return;
 }
 d.mobile='+'+prefix+digits;delete d.phone_region;
 if(d.password!==d.confirmation){failure(new Error('registration_password_mismatch'));return;}
 lock(true);try{await request('create',d);registrationComplete(signInURL);}catch(e){failure(e);}finally{lock(false);}
});
document.querySelectorAll('[data-lang]').forEach(b=>b.addEventListener('click',()=>{if(busy||completed)return;setLanguage(b.dataset.lang);render();}));
render();
