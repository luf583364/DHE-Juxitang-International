import {extraErrors} from './i18n-extra.js';
let language = 'en';
try { language = localStorage.getItem('oecn-language') === 'zh' ? 'zh' : 'en'; } catch (_) {}
export const lang = () => language;
export function setLanguage(value) {
  language = value === 'zh' ? 'zh' : 'en';
  document.documentElement.lang = language === 'zh' ? 'zh-CN' : 'en';
  try { localStorage.setItem('oecn-language', language); } catch (_) {}
}
export const t = (en, zh) => language === 'zh' ? zh : en;
export const esc = value => String(value ?? '').replace(/[&<>"']/g, char => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[char]));
let fieldIndex = 0;
export function field(name, en, zh, value = '', options = {}) {
  const label = t(en, zh);
  const id = `f-${name}-${++fieldIndex}`;
  const attrs = `name="${esc(name)}" id="${esc(id)}" ${options.required ? 'required' : ''} ${options.readonly ? 'readonly' : ''}`;
  let input;
  if (options.options) input = `<select ${attrs}>${options.options.map(([key, title]) => `<option value="${esc(key)}" ${String(key) === String(value) ? 'selected' : ''}>${esc(title)}</option>`).join('')}</select>`;
  else if (options.type === 'textarea') input = `<textarea ${attrs} rows="${options.rows || 3}" maxlength="${options.maxlength || 2000}">${esc(value)}</textarea>`;
  else input = `<input ${attrs} type="${esc(options.type || 'text')}" value="${esc(value)}" ${options.step ? `step="${esc(options.step)}"` : ''} ${options.min !== undefined ? `min="${esc(options.min)}"` : ''} maxlength="${options.maxlength || 2000}" ${options.accept ? `accept="${esc(options.accept)}"` : ''}>`;
  return `<label class="field ${options.wide ? 'wide' : ''}" for="${esc(id)}"><span>${esc(label)}${options.required ? ' *' : ''}</span>${input}${options.help ? `<small>${esc(options.help)}</small>` : ''}</label>`;
}
export const button = (en, zh, attrs = '') => `<button ${attrs}>${esc(t(en, zh))}</button>`;
export const date = value => value ? new Date(value).toLocaleString(language === 'zh' ? 'zh-CN' : 'en-GB', {timeZoneName: 'short'}) : '—';
export const states = {
  draft: ['Draft', '草稿'], submitted: ['Submitted', '已提交'], ordered: ['Order created', '已生成订单'],
  pending: ['Under review', '待审核'], approved: ['Approved', '已通过'], returned: ['Returned', '已退回'],
  published: ['Published', '已发布'], superseded: ['Superseded', '已被新版本替代'], withdrawn: ['Withdrawn', '已撤回'], accepted: ['Accepted', '已接受'],
  direct_draft:['Order draft','订单草稿'], completed:['Completed','已完成'],
  pending_contract: ['Pending contract confirmation', '待合同确认'], pending_sales_review: ['Pending execution check', '待执行核对'],
  executing: ['In execution', '执行中'], cancel_pending: ['Cancellation requested', '待处理取消申请'], cancelled: ['Cancelled', '已取消'],
  rejected: ['Rejected', '已驳回'], customer: ['Customer', '客户'], sales: ['Sales', '销售'], admin: ['Administrator', '管理员'],
};
export const state = value => states[value] ? t(...states[value]) : value;
export const badge = value => `<span class="badge ${esc(value)}">${esc(state(value))}</span>`;
export const empty = (en = 'Nothing here yet.', zh = '暂无记录。') => `<div class="empty">${esc(t(en, zh))}</div>`;
export const money = (n, places) => {
  if (n === null || n === undefined) return '—';
  const str = String(n).padStart(places + 1, '0');
  return `${str.slice(0, -places)}.${str.slice(-places)}`;
};
export const errors = {
  registration_disabled: ['Self-registration is temporarily unavailable. Contact your administrator for an account.', '自助注册暂时关闭，请联系管理员开通账号。'],
  csrf_failed: ['Your session token expired. Refresh the page and try again; your entries are still here.', '会话校验已过期，请刷新后重试；本页填写内容仍在。'],
  session_changed: ['The signed-in account changed. Review the account before retrying; your entries are still here.', '登录账号已变化，请核对账号后重试；本页填写内容仍在。'],
  forbidden: ['You no longer have permission. Refresh or contact your administrator.', '你没有此操作权限，请刷新或联系管理员。'],
  authentication_required: ['Your session expired. Sign in again; unsaved entries remain on this page.', '登录已过期，请重新登录；本页未保存的内容仍保留。'],
  version_conflict: ['This version has changed. Refresh and review the latest record before trying again.', '记录版本已变更，请刷新核对最新内容后重试。'],
  state_conflict: ['The record has changed. Refresh before continuing.', '记录状态已变更，请刷新后再操作。'],
  database_busy: ['The system is busy. No success was confirmed; refresh the record before retrying.', '系统繁忙，本次未确认成功，请刷新记录后再重试。'],
  company_required: ['Ask your administrator to associate your account with a company.', '请管理员将你的账号关联到企业。'],
  company_unverified: ['Your company must be approved before accepting a quotation.', '接受报价前，企业必须通过审核。'],
  company_not_approved: ['Your company must be approved before accepting a quotation.', '接受报价前，企业必须通过审核。'],
  quote_expired: ['This quotation has expired. Ask sales for a new version.', '此报价已过期，请联系销售发布新版本。'],
  quote_unavailable: ['This quotation is no longer available. Refresh to see the current version.', '此报价已不可接受，请刷新查看当前版本。'],
  quote_not_current: ['This is not the latest valid quotation.', '这不是最新有效报价。'],
  file_too_large: ['Files must be no larger than 10 MiB.', '文件不能超过 10 MiB。'],
  file_required: ['Please select a file.', '请选择文件。'],
  invalid_file: ['Use a valid PDF, JPG or PNG file.', '请使用有效的 PDF、JPG 或 PNG 文件。'],
  file_type_not_allowed: ['Only PDF, JPG and PNG files are supported.', '仅支持 PDF、JPG 和 PNG 文件。'],
  file_storage_unavailable: ['File storage is unavailable. Your operation was not completed.', '文件存储暂不可用，操作未完成。'],
  document_missing: ['A required file is missing. Ask your administrator to check storage.', '必需的文件缺失，请联系管理员检查存储。'],
  company_incomplete: ['Complete all required company fields and the two required documents.', '请补全企业必填信息及两类必需文件。'],
  reason_required: ['Please give a reason.', '请填写原因。'],
  inquiry_incomplete: ['Complete all required inquiry fields before submitting.', '提交前请补全询价必填项。'],
  invalid_fields: ['Please check the fields and try again.', '请检查填写字段后重试。'],
  quantity_invalid: ['Enter a positive quantity with at most 3 decimal places.', '请输入正数数量，最多三位小数。'],
  number_invalid: ['Check the quantity or price, including its decimal precision.', '请检查数量或价格及小数位数。'],
  unit_mismatch: ['The quotation unit must match the inquiry unit; no automatic conversion is performed.', '报价单位必须与询价单位一致，不进行自动换算。'],
  product_unit_changed: ['The product catalog unit changed after this draft was saved. Save a new quotation version before publishing.', '产品目录的计价单位在此草稿保存后发生变化，请保存新的报价版本再发布。'],
  currency_invalid: ['Choose USD, EUR or CNY.', '请选择 USD、EUR 或 CNY。'],
  quote_terms_incomplete: ['Complete every quotation term, including settled taxes and fees.', '请补全报价条款，并确认税费没有待决项目。'],
  confirmation_required: ['The customer must confirm the latest contract first.', '请先由客户确认最新合同。'],
  contract_required: ['Upload a contract before confirming the order.', '请先上传合同。'],
  network: ['The request could not be completed. Check the local server, then refresh to verify before retrying.', '请求未完成，请检查本地服务，刷新核实结果后重试。'],
};
export const errorText = code => (errors[code] || extraErrors[code]) ? t(...(errors[code] || extraErrors[code])) : t('Please check the information or refresh the record. Reference: ', '请检查填写内容或刷新记录。错误编号：') + code;
