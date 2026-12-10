/* Photo-backed material inspection: calibrated loupe, damped pan/zoom and drag.
   No image deformation, WebGL or continuous idle animation. */
(() => {
  'use strict';
  const field=document.querySelector('.sales-specimen'),surface=document.querySelector('#carbon-fiber');
  const reset=document.querySelector('#carbon-reset'),photo=document.querySelector('#specimen-image');
  const main=document.querySelector('main');
  if(!field||!surface||!photo)return;
  const reduced=matchMedia('(prefers-reduced-motion: reduce)');
  const lens=document.createElement('div');lens.className='carbon-loupe';lens.setAttribute('aria-hidden','true');
  const crop=document.createElement('canvas');crop.setAttribute('aria-hidden','true');
  const cropContext=crop.getContext('2d');
  const label=document.createElement('span');lens.append(crop,label);surface.append(lens);
  let detail=false,hover=false,frame=0,last=0,onScreen=true,drag=null,suppressClick=false;
  let width=1,height=1,px=0,py=0,x=0,y=0;
  let current={x:0,y:0,zoom:1},target={...current};
  const clamp=(v,a,b)=>Math.max(a,Math.min(b,v));
  const active=()=>field.dataset.specimen==='cf';
  const visible=()=>active()&&onScreen&&!document.hidden&&!main.inert;
  function resize(){endDrag();width=field.clientWidth||1;height=field.clientHeight||1;aim();}
  function aim(){
    const overview=1;
    // Keep the perceived inspection scale consistent on standard and dense screens.
    const zoom=detail?2.2:overview;
    const pan=detail?Math.min(.30,Math.max(0,(zoom-1)/2)):0;
    target={x:-x*width*pan,y:-y*height*pan,zoom};
    field.classList.toggle('carbon-detail',detail);
    surface.setAttribute('aria-pressed',String(detail));surface.dataset.mode=detail?'detail':'overview';
    const touchHint=field.querySelector('.specimen-note .carbon-touch-hint');
    if(touchHint)touchHint.textContent=document.documentElement.lang==='zh-CN'
      ?(detail?'2.2× · 拖动查看 · 轻点返回':'轻点放大 · 上下滑动页面')
      :(detail?'2.2× · Drag to explore · tap to return':'Tap to magnify · swipe to scroll');
    requestDraw();
  }
  function paint(){
    field.style.setProperty('--cf-transform',current.zoom===1&&current.x===0&&current.y===0?'none':`translate3d(${current.x}px,${current.y}px,0) scale(${current.zoom})`);
    const show=hover&&!detail&&!reduced.matches&&visible()&&photo.complete&&photo.naturalWidth>0;
    surface.classList.toggle('loupe-visible',show);
    if(!show)return;
    const dpr=window.devicePixelRatio||1;
    const snap=(value)=>Math.round(value*dpr)/dpr;
    const size=snap(Math.min(clamp(width*.40,210,280),width-24,height-190)),radius=size/2;
    const cx=clamp(px,radius+12,width-radius-12),cy=clamp(py,radius+80,height-radius-105);
    lens.style.width=lens.style.height=`${size}px`;
    lens.style.transform=`translate3d(${snap(cx-radius)}px,${snap(cy-radius)}px,0)`;
    // Match the centered cover crop so the loupe samples the point under the pointer.
    const fit=Math.min(width/photo.naturalWidth,height/photo.naturalHeight);
    const iw=photo.naturalWidth*fit,ih=photo.naturalHeight*fit;
    const left=(width-iw)/2*current.zoom+width/2*(1-current.zoom)+current.x;
    const top=(height-ih)/2*current.zoom+height/2*(1-current.zoom)+current.y;
    if(px<left||px>left+iw*current.zoom||py<top||py>top+ih*current.zoom){
      surface.classList.remove('loupe-visible');return;
    }
    // 3x relative to the displayed photo. Interpolation enlarges the supplied texture;
    // it does not imply extra source resolution or microscopic measurement.
    const magnification=3;
    const sourceSide=size/(fit*current.zoom*magnification);
    const sourceX=clamp((px-left)/(fit*current.zoom)-sourceSide/2,0,photo.naturalWidth-sourceSide);
    const sourceY=clamp((py-top)/(fit*current.zoom)-sourceSide/2,0,photo.naturalHeight-sourceSide);
    const resolution=Math.round(size*dpr);
    if(crop.width!==resolution){crop.width=crop.height=resolution;}
    cropContext.imageSmoothingEnabled=true;
    cropContext.imageSmoothingQuality='high';
    cropContext.drawImage(photo,Math.round(sourceX),Math.round(sourceY),sourceSide,sourceSide,0,0,resolution,resolution);
    lens.dataset.sourcePixels=String(sourceSide);lens.dataset.displayPixels=String(resolution);lens.dataset.magnification=String(magnification);
    label.textContent=document.documentElement.lang==='zh-CN'?'3× · 纤维纹理':'3× · FIBER DETAIL';
  }
  function tick(now){
    frame=0;if(!visible())return;
    const dt=Math.min((now-last)/1000||1/60,.05);last=now;
    const follow=1-Math.exp(-dt*15);let error=0;
    for(const k of ['x','y','zoom']){current[k]+=(target[k]-current[k])*follow;error+=Math.abs(target[k]-current[k]);}
    if(error<.008){current={...target};surface.dataset.state='resting';}
    paint();
    if(error>=.008)frame=requestAnimationFrame(tick);
  }
  function requestDraw(){
    if(!visible())return;
    if(reduced.matches){current={...target};paint();surface.dataset.state='resting';return;}
    surface.dataset.state='moving';
    if(!frame){last=performance.now();frame=requestAnimationFrame(tick);}
  }
  function point(event){
    const r=surface.getBoundingClientRect();px=event.clientX-r.left;py=event.clientY-r.top;
    return {x:clamp(px/width*2-1,-1,1),y:clamp(py/height*2-1,-1,1)};
  }
  surface.addEventListener('pointermove',(event)=>{
    if(!visible()||(drag&&event.pointerId!==drag.id))return;
    const p=point(event);
    if(drag){
      const dx=event.clientX-drag.cx,dy=event.clientY-drag.cy;
      if(Math.hypot(dx,dy)>5)drag.moved=true;
      x=clamp(drag.x-dx/(width*.30),-1,1);y=clamp(drag.y-dy/(height*.30),-1,1);aim();
    }else if(event.pointerType!=='touch'&&!detail&&!reduced.matches){
      hover=py>80&&py<height-110;
      x=p.x;y=p.y;aim();paint(); // Move only the lens; keep the full overview framed.
    }
  });
  surface.addEventListener('pointerdown',(event)=>{
    if(!visible()||event.button!==0||!event.isPrimary)return;
    suppressClick=false;
    if(detail){
      drag={cx:event.clientX,cy:event.clientY,x,y,moved:false,id:event.pointerId};
      surface.setPointerCapture(event.pointerId);surface.classList.add('is-dragging');
    }
  });
  function endDrag(){
    if(!drag)return;
    suppressClick=drag.moved;
    if(surface.hasPointerCapture(drag.id))surface.releasePointerCapture(drag.id);
    drag=null;surface.classList.remove('is-dragging');
  }
  surface.addEventListener('pointerup',endDrag);
  surface.addEventListener('pointercancel',()=>{endDrag();suppressClick=true;hover=false;paint();});
  surface.addEventListener('lostpointercapture',()=>{drag=null;surface.classList.remove('is-dragging');});
  surface.addEventListener('pointerleave',()=>{hover=false;if(!detail){x=y=0;aim();}paint();});
  function home(){detail=false;hover=false;x=y=0;endDrag();aim();paint();}
  surface.addEventListener('click',(event)=>{
    if(!visible())return;
    if(suppressClick){suppressClick=false;return;}
    if(!detail&&event.detail){const p=point(event);x=p.x;y=p.y;}
    detail=!detail;hover=false;if(!detail)x=y=0;aim();paint();
  });
  reset.addEventListener('click',home);
  surface.addEventListener('keydown',(event)=>{
    if(!visible())return;
    if([' ','Enter'].includes(event.key)){event.preventDefault();detail=!detail;hover=false;x=y=0;aim();paint();return;}
    if(event.key.toLowerCase()==='r'||event.key==='Escape'){event.preventDefault();home();return;}
    const direction={ArrowLeft:[-.15,0],ArrowRight:[.15,0],ArrowUp:[0,-.15],ArrowDown:[0,.15]}[event.key];
    if(!direction)return;event.preventDefault();detail=true;hover=false;
    x=clamp(x+direction[0],-1,1);y=clamp(y+direction[1],-1,1);aim();paint();
  });
  function sync(){
    const isActive=active();
    if(!isActive&&document.activeElement===surface)document.querySelector('[data-specimen-tab="cf"]').focus({preventScroll:true});
    surface.hidden=!isActive;reset.hidden=!isActive;field.classList.add('carbon-ready');
    surface.setAttribute('aria-label',document.documentElement.lang==='zh-CN'
      ?'碳纤维材质细节。悬停局部放大，点击或按空格进入细节；鼠标拖动或方向键移动查看，R 或 Escape 返回。AI 示意图，非实拍。'
      :'Carbon fiber detail. Hover for a magnifier; click or press Space for detail. Drag or use arrow keys to pan; R or Escape to reset. AI illustration, not a product photograph.');
    if(!visible()||reduced.matches){hover=false;endDrag();}
    if(!isActive||reduced.matches){detail=false;x=y=0;}
    cancelAnimationFrame(frame);frame=0;
    width=field.clientWidth||1;height=field.clientHeight||1;aim();paint();
  }
  new MutationObserver(sync).observe(field,{attributes:true,attributeFilter:['data-specimen']});
  new MutationObserver(sync).observe(document.documentElement,{attributes:true,attributeFilter:['lang']});
  new MutationObserver(sync).observe(main,{attributes:true,attributeFilter:['inert']});
  new ResizeObserver(resize).observe(field);
  new IntersectionObserver(([entry])=>{onScreen=entry.isIntersecting;sync();}).observe(field);
  photo.addEventListener('load',aim);
  document.addEventListener('visibilitychange',sync);reduced.addEventListener('change',sync);
  sync();
})();
