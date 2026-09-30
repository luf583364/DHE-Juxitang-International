import {callingCodes} from './calling-codes.js';
import {t,esc} from './ui.js';

function regions(){
 const names=new Intl.DisplayNames([t('en','zh-CN')],{type:'region'});
 const preferred=['CN','HK','MO','TW','SG','US','CA','GB','AU'];
 return callingCodes.map(([id,code])=>({id,code,name:names.of(id)})).sort((a,b)=>{
  const ai=preferred.indexOf(a.id),bi=preferred.indexOf(b.id);
  return ai!==-1||bi!==-1?(ai===-1?999:ai)-(bi===-1?999:bi):a.name.localeCompare(b.name,t('en','zh-CN'));
 });
}

export function phoneField(old){
 const selected=old.phone_region||'';
 const options=regions().map(row=>'<option value="'+row.id+'"'+(selected===row.id?' selected':'')+'>'+esc(row.name+' +'+row.code)+'</option>').join('');
 return '<div class="registration-phone"><span id="mobile-label">'+t('Mobile number','手机号码')+' *</span><div class="phone-controls">'+
  '<select id="phone-region" name="phone_region" required aria-label="'+esc(t('Country calling code','国家／地区区号'))+'"><option value="">'+t('Select code','选择区号')+'</option>'+options+'</select>'+
  '<input type="tel" name="mobile" id="mobile-number" value="'+esc(old.mobile||'')+'" required maxlength="24" inputmode="tel" autocomplete="tel-national" aria-labelledby="mobile-label" aria-describedby="mobile-help"'+(selected?'':' disabled')+'></div>'+
  '<small id="mobile-help">'+t('The calling code is added automatically.','区号自动添加，只需填写本地号码。')+'</small></div>';
}

export function bindPhonePicker(form){
 const region=form.elements.phone_region,mobile=form.elements.mobile;
 region.addEventListener('change',()=>{
  mobile.disabled=!region.value;
  mobile.placeholder=region.value?t('Local number','填写本地号码'):t('Select calling code first','请先选择区号');
  mobile.setCustomValidity('');
 });
 mobile.addEventListener('input',()=>mobile.setCustomValidity(''));
 mobile.placeholder=region.value?t('Local number','填写本地号码'):t('Select calling code first','请先选择区号');
}
