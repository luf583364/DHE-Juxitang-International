import {t,esc,field,button} from './ui.js';
import {pageHead,quoteDeliveryField,bindQuoteDeliveryField} from './buyer.js';
import {icon} from './icons.js';

const terms=[
  ['trade_terms','Trade terms','贸易条款'],
  ['payment_terms','Payment terms','付款条件'],
  ['transport_mode','Transport mode','运输方式'],
  ['delivery_time','Delivery time','交付时间'],
  ['destination','Destination / port','目的地／港口'],
  ['fees_note','Fees included / additional charges','税费及额外费用说明'],
];
const choices={
  trade_terms:[
    ['FOB','FOB · Free on Board','FOB · 船上交货'],
    ['CIF','CIF · Cost, insurance and freight','CIF · 成本、保险费加运费'],
    ['CFR','CFR · Cost and freight','CFR · 成本加运费'],
    ['EXW','EXW · Ex works','EXW · 工厂交货'],
    ['DAP','DAP · Delivered at place','DAP · 目的地交货'],
  ],
  payment_terms:[
    ['30% advance, 70% before dispatch','30% advance, 70% before dispatch','预付 30%，发货前付清 70%'],
    ['100% T/T advance','100% T/T advance','电汇预付 100%'],
    ['L/C at sight','L/C at sight','即期信用证'],
    ['Net 30','Net 30 days','30 天账期'],
  ],
  transport_mode:[
    ['Sea','Sea freight','海运'],
    ['Air','Air freight','空运'],
    ['Rail','Rail freight','铁路运输'],
    ['Road','Road freight','公路运输'],
    ['Multimodal','Multimodal','多式联运'],
  ],
};
function choiceField(key,en,zh){
  const options=[['',t('Choose an option','请选择')],...choices[key].map(([value,enLabel,zhLabel])=>[value,t(enLabel,zhLabel)]),['custom',t('Other · specify','其他 · 自行填写')]];
  return '<div class="direct-order-choice" data-direct-choice="'+key+'">'+
    field(key,en,zh,'',{options,required:true})+
    '<div class="direct-order-custom" hidden>'+field(key+'_custom','Custom '+en,'自定义'+zh,'',{required:false})+'</div></div>';
}
function companyField(eligible){
  return field('company_id','Registered company','已注册企业','',{
    required:true,
    options:[['',t('Select a company','请选择企业')],...eligible.map(c=>[c.id,c.full_registered_name||c.name])],
  }).replace('<label class="field ','<label class="field direct-company-field ')
    .replace('</select></label>','</select><span class="direct-company-check" hidden aria-hidden="true">'+icon('checkCircle')+'</span></label>');
}
export async function renderDirectOrder(app){
  const {root,api,bindForm,go,user}=app;
  if(user.role==='customer')return;
  const [{companies},{products}]=await Promise.all([api('companies/'),api('products/')]);
  const eligible=companies.filter(c=>c.has_customers);
  const bytes=crypto.getRandomValues(new Uint8Array(16));
  bytes[6]=(bytes[6]&15)|64;
  bytes[8]=(bytes[8]&63)|128;
  const hex=Array.from(bytes,b=>b.toString(16).padStart(2,'0')).join('');
  const requestId=[hex.slice(0,8),hex.slice(8,12),hex.slice(12,16),hex.slice(16,20),hex.slice(20)].join('-');
  root.innerHTML=pageHead(
    'Create a directed order','定向创建订单',
    'Choose a registered company, prepare its order, then preview and submit the contract. Customer confirmation completes this order.',
    '选择已注册客户企业，填写订单、预览合同并提交。客户确认合同后，该笔定向订单直接完成.'
  )+'<section class="panel"><ol class="contract-draft-steps"><li>'+t('Select customer','选择客户')+
    '</li><li>'+t('Prepare order & preview contract','填写订单并预览合同')+
    '</li><li>'+t('Customer confirms · completed','客户确认即完成')+
    '</li></ol><form id="direct-order-form"><div class="form-grid">'+
    companyField(eligible)+
    field('product_id','Product / grade','产品／牌号','',{required:true,options:[['',t('Select a product','请选择产品')],...products.filter(p=>p.is_active).map(p=>[p.id,p.model])]})+
    field('quantity','Quantity','数量','',{type:'number',step:'0.001',min:'0.001',required:true})+
    field('unit','Unit','单位','kg',{options:[['kg','kg'],['t','t']],required:true})+
    field('unit_price','Unit price','单价','',{type:'number',step:'0.0001',min:'0.0001',required:true})+
    field('currency','Currency','币种','USD',{options:['USD','EUR','CNY'].map(c=>[c,c]),required:true})+
    field('requirements','Customer requirements','客户需求','',{type:'textarea',maxlength:4000,required:true,wide:true})+
    terms.map(([key,en,zh])=>key==='delivery_time'
      ?quoteDeliveryField('',{required:true})
      :choices[key]?choiceField(key,en,zh):field(key,en,zh,'',{type:'textarea',rows:2,required:true})).join('')+
    field('tax_status','Tax status','税费状态','',{required:true,options:[['',t('Select','请选择')],['included',t('Included','含税')],['excluded',t('Excluded','未税')]]})+
    '</div><label class="checkbox"><input type="checkbox" name="fees_final" required>'+
    t('The stated taxes and fees are final.','以上税费已明确，无待定项目。')+
    '</label><p class="muted">'+
    t('The draft is private. Customer details are carried over automatically. Publication requires completed company verification.',
      '草稿仅内部可见，客户资料自动带入；企业认证通过后可正式提交合同。')+
    '</p><div class="actions">'+button('Create draft & preview contract','创建草稿并进入合同预览','type="submit" class="primary"')+
    '</div></form></section>';
  const form=root.querySelector('#direct-order-form');
  const companyCheck=form.querySelector('.direct-company-check');
  const updateCompany=()=>{companyCheck.hidden=!eligible.some(c=>c.id===Number(form.elements.company_id.value));};
  form.elements.company_id.addEventListener('change',updateCompany);
  updateCompany();
  form.elements.product_id.addEventListener('change',()=>{
    const product=products.find(p=>p.id===Number(form.elements.product_id.value));
    if(product)form.elements.unit.value=product.unit;
  });
  for(const key of Object.keys(choices)){
    const select=form.elements[key];
    const custom=form.elements[key+'_custom'];
    const customBox=custom.closest('.direct-order-custom');
    const update=()=>{const selected=select.value==='custom';customBox.hidden=!selected;custom.required=selected;if(!selected)custom.value='';};
    select.addEventListener('change',update);
    update();
  }
  bindQuoteDeliveryField(form,{required:true});
  bindForm('#direct-order-form',async(form,data)=>{
    const company=eligible.find(c=>c.id===Number(data.company_id));
    const result=await api('orders/direct/',{method:'POST',body:{
      company_id:company.id,company_revision:company.revision,product_id:Number(data.product_id),request_id:requestId,
      quantity:data.quantity,unit_price:data.unit_price,unit:data.unit,currency:data.currency,requirements:data.requirements,
      terms:{...Object.fromEntries(terms.map(([key])=>[key,choices[key]&&data[key]==='custom'?data[key+'_custom'].trim():data[key]])),
        tax_status:data.tax_status,fees_final:form.elements.fees_final.checked},
    }});
    delete form.dataset.dirty;
    go('order-'+result.id);
  });
}
