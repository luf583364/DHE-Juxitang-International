import {t, esc, lang} from './ui.js';

const iso = date => `${date.getFullYear()}-${String(date.getMonth()+1).padStart(2,'0')}-${String(date.getDate()).padStart(2,'0')}`;
const parse = value => value ? new Date(`${value}T12:00:00`) : new Date();
const moveMonth = (date, amount) => new Date(date.getFullYear(), date.getMonth()+amount, Math.min(date.getDate(),new Date(date.getFullYear(),date.getMonth()+amount+1,0).getDate()),12);

// Preserve the native date input for typing, validation and ISO form submission.
export function enhanceDatePicker(input) {
  if (!input || !('showPopover' in HTMLElement.prototype)) return;
  if (!document.querySelector('link[href="/static/css/date-picker.css"]')) {
    const css=document.createElement('link');css.rel='stylesheet';css.href='/static/css/date-picker.css';document.head.append(css);
  }
  const oldLabel=input.closest('label.field');
  const fieldLabel=oldLabel.firstElementChild.textContent.trim();
  const field=document.createElement('div');field.className=oldLabel.className;
  const label=document.createElement('label');label.htmlFor=input.id;label.textContent=oldLabel.firstElementChild.textContent;
  oldLabel.firstElementChild.replaceWith(label);
  field.append(...oldLabel.childNodes);oldLabel.replaceWith(field);
  const wrapper=document.createElement('div');wrapper.className='date-picker-control';input.before(wrapper);wrapper.append(input);
  const panel=document.createElement('div');panel.className='workspace-calendar';panel.id=`${input.id}-calendar`;panel.setAttribute('popover','auto');panel.setAttribute('role','dialog');panel.setAttribute('aria-label',t('Choose date','选择日期')+': '+fieldLabel);panel.tabIndex=-1;
  const toggle=document.createElement('button');toggle.type='button';toggle.className='date-picker-toggle';toggle.setAttribute('aria-label',t('Open calendar','打开日历')+': '+fieldLabel);toggle.setAttribute('aria-haspopup','dialog');toggle.setAttribute('aria-controls',panel.id);toggle.setAttribute('aria-expanded','false');
  toggle.innerHTML='<svg class="ui-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" aria-hidden="true"><rect x="3" y="5" width="18" height="16" rx="2"/><path d="M7 2v6M17 2v6M3 11h18"/></svg>';
  const display=document.createElement('span');
  display.className='date-picker-display';
  display.setAttribute('aria-hidden','true');
  wrapper.append(display,toggle,panel);
  function syncDisplay() {
    const value=input.value;
    display.classList.toggle('is-placeholder',!value);
    display.textContent=value
      ? new Intl.DateTimeFormat(lang()==='zh'?'zh-CN':'en-GB',
          {year:'numeric',month:lang()==='zh'?'long':'short',day:lang()==='zh'?'numeric':'2-digit'}).format(parse(value))
      : t('YYYY-MM-DD','\u5e74 / \u6708 / \u65e5');
  }
  syncDisplay();
  input.addEventListener('input',syncDisplay);
  input.addEventListener('change',syncDisplay);
  let cursor=parse(input.value);
  const valid=date=>(!input.min||iso(date)>=input.min)&&(!input.max||iso(date)<=input.max);
  function position() {
    const rect=wrapper.getBoundingClientRect();
    panel.style.left=`${Math.max(8,Math.min(rect.left,innerWidth-panel.offsetWidth-8))}px`;
    const below=innerHeight-rect.bottom-8;
    panel.style.top=`${Math.max(8,below>=panel.offsetHeight?rect.bottom+7:rect.top-panel.offsetHeight-7)}px`;
  }
  function render(focus=true) {
    const year=cursor.getFullYear(),month=cursor.getMonth();
    const first=new Date(year,month,1,12),offset=(first.getDay()+6)%7;
    const weekdays=t(['Mon','Tue','Wed','Thu','Fri','Sat','Sun'],['一','二','三','四','五','六','日']);
    const title=cursor.toLocaleDateString(lang()==='zh'?'zh-CN':'en-GB',{year:'numeric',month:'long'});
    if(panel.matches(':popover-open'))panel.focus({preventScroll:true});
    panel.innerHTML=`<div class="calendar-heading"><button type="button" data-month="-1" aria-label="${t('Previous month','上个月')}">‹</button><strong aria-live="polite">${esc(title)}</strong><button type="button" data-month="1" aria-label="${t('Next month','下个月')}">›</button></div><div class="calendar-weekdays" aria-hidden="true">${weekdays.map(day=>`<span>${day}</span>`).join('')}</div><div class="calendar-days" role="group" aria-label="${esc(title)}">${Array.from({length:42},(_,index)=>{
      const date=new Date(year,month,1-offset+index,12),value=iso(date),selected=value===input.value;
      return `<button type="button" data-date="${value}" tabindex="${value===iso(cursor)?'0':'-1'}" class="${date.getMonth()!==month?'outside-month ':''}${value===iso(new Date())?'is-today':''}" aria-label="${esc(date.toLocaleDateString(lang()==='zh'?'zh-CN':'en-GB',{year:'numeric',month:'long',day:'numeric',weekday:'long'}))}" aria-pressed="${selected}" ${value===iso(new Date())?'aria-current="date"':''} ${valid(date)?'':'disabled'}>${date.getDate()}</button>`;
    }).join('')}</div><div class="calendar-footer"><button type="button" data-clear>${t('Clear','清除日期')}</button><button type="button" data-today ${valid(new Date())?'':'disabled'}>${t('Today','今天')}</button></div>`;
    if(panel.matches(':popover-open'))position();
    if(focus)panel.querySelector(`[data-date="${iso(cursor)}"]:not(:disabled)`)?.focus({preventScroll:true});
  }
  function choose(value) {
    input.value=value;input.dispatchEvent(new Event('input',{bubbles:true}));input.dispatchEvent(new Event('change',{bubbles:true}));
    panel.hidePopover();toggle.focus({preventScroll:true});
  }
  toggle.addEventListener('click',()=>{
    if(panel.matches(':popover-open')) {panel.hidePopover();return;}
    cursor=parse(input.value);render(false);panel.showPopover();position();
    panel.querySelector(`[data-date="${iso(cursor)}"]:not(:disabled)`)?.focus({preventScroll:true});
  });
  panel.addEventListener('toggle',()=>toggle.setAttribute('aria-expanded',String(panel.matches(':popover-open'))));
  panel.addEventListener('click',event=>{
    const button=event.target.closest('button');if(!button||button.disabled)return;
    if(button.dataset.month){cursor=moveMonth(cursor,Number(button.dataset.month));render(false);panel.querySelector(`[data-month="${button.dataset.month}"]`).focus({preventScroll:true});}
    else if(button.dataset.date)choose(button.dataset.date);
    else if(button.hasAttribute('data-clear'))choose('');
    else if(button.hasAttribute('data-today'))choose(iso(new Date()));
  });
  panel.addEventListener('keydown',event=>{
    if(event.key==='Escape'){event.preventDefault();panel.hidePopover();toggle.focus({preventScroll:true});return;}
    if(event.key==='Tab') {
      const controls=[...panel.querySelectorAll('button:not(:disabled)')].filter(button=>button.tabIndex>=0);
      if((!event.shiftKey&&event.target===controls.at(-1))||(event.shiftKey&&event.target===controls[0])){event.preventDefault();controls[event.shiftKey?controls.length-1:0].focus();}
      return;
    }
    if(!event.target.dataset.date)return;
    const shifts={ArrowLeft:-1,ArrowRight:1,ArrowUp:-7,ArrowDown:7,Home:-(cursor.getDay()+6)%7,End:6-(cursor.getDay()+6)%7};
    let next;
    if(event.key in shifts){next=new Date(cursor);next.setDate(next.getDate()+shifts[event.key]);}
    else if(event.key==='PageUp'||event.key==='PageDown')next=moveMonth(cursor,event.key==='PageUp'?-1:1);
    if(next&&valid(next)){event.preventDefault();cursor=next;render();}
  });
  // A scroll or resize changes the anchor; close instead of leaving a floating panel behind.
  const closeOnMove=()=>{if(panel.matches(':popover-open'))panel.hidePopover();};
  let controller;
  panel.addEventListener('toggle',()=>{
    controller?.abort();
    if(panel.matches(':popover-open')){
      controller=new AbortController();
      window.addEventListener('resize',closeOnMove,{signal:controller.signal});
      window.addEventListener('scroll',closeOnMove,{signal:controller.signal});
    }
  });
}
