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
const flag=row=>'<img src="/static/assets/flags/'+row.id.toLowerCase()+'.svg" alt="" width="22" height="16" loading="lazy">';
export function phoneField(old){
 return '<div class="registration-phone"><span id="mobile-label">'+t('Mobile number','手机号码')+' *</span><div class="phone-controls">'+
 '<div class="phone-region-wrap"><input type="hidden" name="phone_region" value="'+esc(old.phone_region||'')+'">'+
 '<button id="phone-region-trigger" type="button" aria-haspopup="dialog" aria-expanded="false" aria-controls="phone-region-popup"></button></div>'+
 '<input type="tel" name="mobile" id="mobile-number" value="'+esc(old.mobile||'')+'" required maxlength="24" inputmode="tel" autocomplete="tel-national" aria-labelledby="mobile-label" aria-describedby="mobile-help"'+(!old.phone_region?' disabled':'')+'></div>'+
 '<small id="mobile-help">'+t('The calling code is added automatically.','区号自动添加，只需填写手机号码。')+'</small>'+
 '<div id="phone-region-popup" class="phone-region-popup" popover="auto" role="dialog" aria-label="'+esc(t('Choose country calling code','选择国家／地区区号'))+'">'+
 '<input id="phone-region-search" type="search" autocomplete="off" placeholder="'+esc(t('Search country or code','搜索国家／地区或区号'))+'" aria-label="'+esc(t('Search country or code','搜索国家／地区或区号'))+'" aria-controls="phone-region-options">'+
 '<div id="phone-region-options" role="listbox" aria-label="'+esc(t('Country calling codes','国家／地区区号'))+'"></div></div></div>';
}
export function bindPhonePicker(form){
 const rows=regions(),region=form.elements.phone_region,mobile=form.elements.mobile;
 const trigger=form.querySelector('#phone-region-trigger'),popup=form.querySelector('#phone-region-popup');
 const search=popup.querySelector('input'),list=popup.querySelector('[role=listbox]');
 function update(){
  const row=rows.find(item=>item.id===region.value);
  trigger.innerHTML=(row?flag(row):'<span class="phone-empty-icon" aria-hidden="true">◎</span>')+
   '<span class="phone-selected-text">'+esc(row?'+'+row.code:t('Select code','选择区号'))+'</span><span class="phone-chevron" aria-hidden="true">⌄</span>';
  trigger.closest('.phone-region-wrap').dataset.selected=String(Boolean(row));
  trigger.title=row?row.name+' +'+row.code:t('Select country calling code','选择国家／地区区号');
  trigger.setAttribute('aria-label',t('Country calling code: ','国家／地区区号：')+trigger.title);
  trigger.removeAttribute('aria-invalid');
  mobile.disabled=!row;
  mobile.placeholder=row?t('Local number','填写本地号码'):t('Select calling code first','请先选择区号');
  mobile.setCustomValidity('');
 }
 function draw(){
  const query=search.value.trim().toLocaleLowerCase();
  const matched=rows.filter(row=>(row.name+' '+row.id+' +'+row.code).toLocaleLowerCase().includes(query));
  list.innerHTML=matched.map(row=>'<button type="button" role="option" tabindex="-1" data-region="'+row.id+'" aria-selected="'+(row.id===region.value)+'">'+flag(row)+'<span>'+esc(row.name)+'</span><small>+'+row.code+'</small></button>').join('')||
   '<p class="phone-no-results" role="status">'+t('No matching country or code','未找到对应国家／地区或区号')+'</p>';
 }
 function place(){
  const box=trigger.closest('.phone-controls').getBoundingClientRect();
  const below=innerHeight-box.bottom-12,above=box.top-12,up=below<230&&above>below;
  const height=Math.max(130,Math.min(330,up?above:below));
  const width=Math.min(Math.max(box.width,300),innerWidth-24);
  popup.style.width=width+'px';popup.style.maxHeight=height+'px';
  popup.style.left=Math.max(12,Math.min(box.left,innerWidth-width-12))+'px';
  popup.style.top=(up?Math.max(12,box.top-height-6):box.bottom+6)+'px';
 }
 function close(restore=false){popup.hidePopover();trigger.setAttribute('aria-expanded','false');if(restore)trigger.focus();}
 trigger.onclick=()=>{
  if(popup.matches(':popover-open')){close();return;}
  search.value='';draw();place();popup.showPopover();trigger.setAttribute('aria-expanded','true');search.focus({preventScroll:true});
 };
 popup.addEventListener('toggle',()=>trigger.setAttribute('aria-expanded',String(popup.matches(':popover-open'))));
 search.oninput=draw;
 popup.addEventListener('click',event=>{
  const option=event.target.closest('[data-region]');if(!option)return;
  region.value=option.dataset.region;update();close();mobile.focus();
 });
 popup.addEventListener('keydown',event=>{
  if(event.key==='Escape'){event.preventDefault();close(true);return;}
  const options=[...list.querySelectorAll('[role=option]')],index=options.indexOf(document.activeElement);
  if(event.key==='Enter'&&event.target===search){event.preventDefault();options[0]?.click();return;}
  if(['ArrowDown','ArrowUp','Home','End'].includes(event.key)&&(event.target!==search||event.key.startsWith('Arrow'))){
   event.preventDefault();
   const next=event.key==='Home'?0:event.key==='End'?options.length-1:event.key==='ArrowDown'?Math.min(index+1,options.length-1):Math.max(index-1,0);
   options[next]?.focus({preventScroll:true});options[next]?.scrollIntoView({block:'nearest'});
  }
 });
 popup.addEventListener('focusout',event=>{if(popup.matches(':popover-open')&&event.relatedTarget&&!popup.contains(event.relatedTarget)&&event.relatedTarget!==trigger)close();});
 // Resize/scroll listeners belong to this rendered form and are cleared on re-render.
 const abort=new AbortController();
 window.addEventListener('resize',()=>{if(popup.matches(':popover-open'))place();},{signal:abort.signal});
 document.addEventListener('scroll',event=>{if(popup.matches(':popover-open')&&!popup.contains(event.target))place();},{capture:true,signal:abort.signal});
 mobile.oninput=()=>mobile.setCustomValidity('');
 update();
 return ()=>abort.abort();
}
