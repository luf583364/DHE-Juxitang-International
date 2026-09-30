// System labels only. Never translate customer requirements, filenames, contract contents or review reasons.
export const extraErrors = {
  direct_customer_required:['Select a company with a registered customer account.','请选择已关联注册客户账号的企业。'],
  contract_draft_stale: ['The order terms changed after this draft was saved. Review the current terms and save the draft again before previewing.', '订单商业条款已变化，请核对当前条款并重新保存草稿，再预览合同。'],
  contract_details_invalid: ['Check the contract fields and their length (maximum 500 characters).', '请检查合同字段及长度（最多 500 字）。'],
  contract_details_required: ['Complete the required contract details before generation.', '请先补全合同必填资料。'],
  contract_date_invalid: ['Enter valid contract dates.', '请填写有效的合同日期。'],
  contract_date_past: ['Shipment and payment deadlines cannot be in the past.', '最迟装运和到账截止日期不能早于今天。'],
  contract_email_invalid: ['Enter valid contact email addresses.', '请填写有效的联系人邮箱。'],
  contract_correspondent_incomplete: ['Provide both correspondent bank and SWIFT, or leave both empty.', '中转银行名称和 SWIFT 请同时填写或同时留空。'],
  contract_preset_incomplete: ['Complete and save the required seller, bank and contact details before creating a snapshot.', '请先补全并保存卖方、收款银行和联系人必填资料，再生成快照。'],
  contract_snapshot_label_invalid: ['Give the snapshot a name of up to 100 characters.', '请为快照填写不超过 100 字的名称。'],
  contract_snapshot_exists: ['This saved version already has a snapshot. Save a change before creating another.', '当前预填版本已有快照，请修改并保存资料后再生成新快照。'],
  contract_snapshot_invalid: ['This snapshot is unavailable. Refresh and choose a saved card.', '此快照不可用，请刷新后重新选择。'],
  contract_contact_incomplete: ['Provide both the second sales contact name and email.', '请同时填写第二销售联系人的姓名和邮箱。'],
  contract_renderer_unavailable: ['PDF generation failed. Check Chrome or the installed Playwright browser, then retry.', 'PDF 生成失败，请检查 Chrome 或已安装的 Playwright 浏览器后重试。'],
  "account_changed": [
    "This account changed during the request. Sign in again before retrying.",
    "账号信息已变更，请重新登录后再试。"
  ],
  "account_exists": [
    "An account with this email already exists. Use its sign-in or reset process.",
    "此邮箱已有账号，请使用登录或密码重置流程。"
  ],
  "account_invalid": [
    "This account is unavailable. Refresh the account list.",
    "该账号不可用，请刷新账号列表。"
  ],
  "cannot_disable_self": [
    "You cannot disable your own account. Ask another administrator.",
    "不能停用自己的账号，请其他管理员处理。"
  ],
  "company_binding_invalid": [
    "Check the company associated with this invitation or account.",
    "请核对邀请或账号关联的企业。"
  ],
  "company_invalid": [
    "The selected company is unavailable. Refresh and select it again.",
    "所选企业不可用，请刷新后重新选择。"
  ],
  "invalid_company": [
    "Choose a valid company for this document.",
    "请为文件选择有效的所属企业。"
  ],
  "email_invalid": [
    "Enter a valid email address.",
    "请输入有效的邮箱地址。"
  ],
  "invitation_invalid": [
    "This invitation is invalid, expired or already used. Ask the administrator for a new one.",
    "邀请无效、已过期或已使用，请联系管理员获取新邀请。"
  ],
  "last_admin_required": [
    "At least one active administrator must remain.",
    "至少需要保留一名可用管理员。"
  ],
  "member_invalid": [
    "Choose an available customer account before assigning company membership.",
    "关联企业成员前，请选择可用的客户账号。"
  ],
  "password_current_invalid": [
    "Your current password is incorrect.",
    "当前密码不正确。"
  ],
  "password_invalid": [
    "Enter a valid password that meets the displayed requirements.",
    "请输入符合页面要求的有效密码。"
  ],
  "reset_binding_invalid": [
    "This password reset no longer matches the account. Request a new invitation.",
    "密码重置邀请与当前账号不匹配，请申请新的重置邀请。"
  ],
  "role_invalid": [
    "Choose one of the supported account roles.",
    "请选择系统支持的账号角色。"
  ],
  "sales_invalid": [
    "Select an active sales account.",
    "请选择可用的销售账号。"
  ],
  "invalid_credentials": [
    "Email or password is incorrect.",
    "邮箱或密码不正确。"
  ],
  "too_many_attempts": [
    "Too many attempts. Please try again in 15 minutes.",
    "尝试次数过多，请 15 分钟后重试。"
  ],
  "invalid_json": [
    "The request could not be read. Refresh the page and try again.",
    "请求内容无法读取，请刷新页面后重试。"
  ],
  "invalid_request": [
    "This request is not supported. Refresh the page and try again.",
    "此请求不受支持，请刷新页面后重试。"
  ],
  "not_found": [
    "This record is no longer available to your account. Refresh the list.",
    "当前账号无法访问此记录，请刷新列表。"
  ],
  "service_unavailable": [
    "The service is temporarily unavailable. Refresh the record to check the result before retrying.",
    "服务暂不可用，请刷新记录核实操作结果后再重试。"
  ],
  "validation_failed": [
    "Some entries are invalid. Check the required fields and the permitted length or format.",
    "部分内容不符合要求，请检查必填项、长度和格式。"
  ],
  "invalid_document_kind": [
    "Choose a supported document category.",
    "请选择受支持的文件类别。"
  ],
  "empty_file": [
    "The selected file is empty. Choose a file that contains the required information.",
    "所选文件为空，请选择包含所需内容的文件。"
  ],
  "invalid_file_content": [
    "The file content does not match a valid PDF, JPG or PNG. Choose another file.",
    "文件内容不是有效的 PDF、JPG 或 PNG，请重新选择文件。"
  ],
  "invalid_file_name": [
    "The file name is invalid. Rename the file and try again.",
    "文件名无效，请重命名文件后重试。"
  ],
  "invalid_storage_path": [
    "The file location is unavailable. Ask the administrator to check file storage.",
    "文件位置不可用，请联系管理员检查文件存储。"
  ],
  "unsupported_file_type": [
    "Use a PDF, JPG or PNG file.",
    "请使用 PDF、JPG 或 PNG 文件。"
  ],
  "multiple_files_not_allowed": [
    "Upload one file at a time.",
    "每次只能上传一个文件。"
  ],
  "audit_read_only": [
    "Operation records are read-only and cannot be changed or deleted.",
    "操作记录为只读，不能修改或删除。"
  ],
  "audit_use_event_service": [
    "This operation cannot create an audit record directly. Use the supported business action.",
    "不能直接创建操作记录，请使用对应业务操作。"
  ],
  "audit_detail_too_large": [
    "The operation record is too large. Reduce the submitted details or contact the administrator.",
    "操作记录内容过长，请精简提交信息或联系管理员。"
  ],
  "event_key_conflict": [
    "The request conflicts with an existing operation. Refresh to check its result.",
    "此请求与已有操作冲突，请刷新核实处理结果。"
  ],
  "invalid_audit_detail": [
    "The operation could not be recorded. Check the information or contact the administrator.",
    "无法记录此操作，请检查填写内容或联系管理员。"
  ],
  "invalid_test_mail": [
    "The test outbox entry is invalid. Check its recipient and content.",
    "测试发件箱记录无效，请核对收件人和内容。"
  ],
  "unsafe_audit_detail": [
    "The operation record contains unsupported sensitive fields. Contact the administrator.",
    "操作记录包含不允许保存的敏感字段，请联系管理员。"
  ],
  "invalid_cursor": [
    "The list position has changed. Refresh the list and try again.",
    "列表位置已变更，请刷新列表后重试。"
  ],
  "contract_history_read_only": [
    "Contract history is read-only. Upload a new version to record changes.",
    "合同历史为只读，请上传新版本记录变更。"
  ],
  "cancellation_invalid": [
    "This cancellation request is unavailable. Refresh the order.",
    "此取消申请不可用，请刷新订单。"
  ],
  "cancellation_pending": [
    "A cancellation request is already pending. Wait for the sales decision.",
    "已有取消申请待处理，请等待销售处理结论。"
  ],
  "cancellation_request_required": [
    "An order in execution needs a cancellation request reviewed by sales.",
    "执行中的订单需要先提交取消申请，由销售处理。"
  ],
  "contract_invalid": [
    "This contract version is unavailable. Refresh the order and review the current version.",
    "此合同版本不可用，请刷新订单查看当前版本。"
  ],
  "explicit_price_required": [
    "Confirm the unit price explicitly when changing the currency; no conversion is automatic.",
    "变更币种时必须明确新的单价，系统不会自动换汇。"
  ],
  "order_changes_invalid": [
    "Check the proposed commercial changes and supported fields.",
    "请检查拟变更的商业条款及允许修改的字段。"
  ],
  "order_invalid": [
    "This order is unavailable. Refresh the order list.",
    "此订单不可用，请刷新订单列表。"
  ],
  "order_locked": [
    "The order cannot be changed in its current state. Refresh and review the available actions.",
    "订单当前状态不允许此操作，请刷新查看可执行的操作。"
  ],
  "order_not_executing": [
    "Only an order in execution can use this cancellation-request process.",
    "只有执行中的订单可以使用此取消申请流程。"
  ],
  "pause_acknowledgement_required": [
    "Confirm that replacing this contract will pause execution until the new version is confirmed.",
    "请确认更换合同会暂停执行，待新版本完成确认后恢复。"
  ],
  "quote_terms_invalid": [
    "Check the quotation terms, their length and the tax selection.",
    "请检查报价条款、内容长度及税费选项。"
  ],
  "delivery_date_invalid": [
    "Enter a valid requested delivery date.",
    "请输入有效的期望交付日期。"
  ],
  "delivery_date_past": [
    "The requested delivery date cannot be in the past.",
    "期望交付日期不能早于今天。"
  ],
  "inquiry_detail_invalid": [
    "Check the inquiry details and keep them within the allowed length.",
    "请检查询价详情，确保内容未超过允许长度。"
  ],
  "inquiry_fields_required": [
    "Enter a positive quantity and complete every required inquiry field before submitting.",
    "提交前请输入正数数量，并补全所有必填询价信息。"
  ],
  "inquiry_invalid": [
    "This inquiry is unavailable. Refresh the inquiry list.",
    "此询价不可用，请刷新询价列表。"
  ],
  "inquiry_locked": [
    "This inquiry no longer allows that action. Review the current version or send a change request.",
    "此询价当前不允许该操作，请查看最新版本或发送修改需求。"
  ],
  "note_required": [
    "Enter a note or requested change, within 4,000 characters.",
    "请填写说明或修改需求，最多 4,000 字符。"
  ],
  "product_invalid": [
    "Select a valid product grade.",
    "请选择有效的产品型号。"
  ],
  "product_unavailable": [
    "This grade is no longer available for trading. Contact sales to confirm another selection.",
    "此型号当前不可交易，请联系销售确认其他选型。"
  ],
  "product_unchanged": [
    "The selected grade is unchanged. Choose the revised grade before recording clarification.",
    "所选型号没有变化，请选择调整后的型号再记录澄清。"
  ],
  "unit_invalid": [
    "Choose a supported unit: kg or tonne.",
    "请选择支持的单位：千克或吨。"
  ],
  "inquiry_history_read_only": [
    "Submitted inquiry history cannot be overwritten. Record a change request instead.",
    "已提交的询价历史不能覆盖，请通过修改需求记录变更。"
  ],
  "amount_too_large": [
    "The calculated amount exceeds the permitted limit. Check the quantity and unit price.",
    "计算金额超过允许上限，请核对数量和单价。"
  ],
  "order_snapshot_read_only": [
    "The accepted order snapshot is read-only. Use a versioned commercial change.",
    "成交订单快照为只读，请通过商业条款新版本记录变更。"
  ],
  "quote_read_only": [
    "Published quotation history cannot be overwritten. Ask sales to create a new version.",
    "已发布的报价历史不能覆盖，请联系销售创建新版本。"
  ],
  "expiry_invalid": [
    "Enter a valid quotation expiry date and time.",
    "请输入有效的报价到期日期和时间。"
  ],
  "inquiry_revision_invalid": [
    "The inquiry version has changed. Refresh before preparing a quotation.",
    "询价版本已变更，请刷新后再准备报价。"
  ],
  "quote_incomplete": [
    "Complete the price, quantity, currency, unit, expiry and required commercial terms.",
    "请补全单价、数量、币种、单位、有效期及必需商业条款。"
  ],
  "quote_invalid": [
    "This quotation is unavailable. Refresh the inquiry to review its latest versions.",
    "此报价不可用，请刷新询价查看最新报价版本。"
  ],
  "already_approved": [
    "This company is already approved. Refresh to see its current status.",
    "企业已经审核通过，请刷新查看当前状态。"
  ],
  "company_fields_required": [
    "Complete the required registered company information before submitting for review.",
    "提交审核前，请补全必需的企业注册信息。"
  ],
  "company_name_invalid": [
    "Enter a company name within the permitted length.",
    "请填写企业名称，且不要超过允许长度。"
  ],
  "documents_invalid": [
    "Check that each file has the correct category and belongs to this company or product.",
    "请核对文件类别及其所属企业或产品。"
  ],
  "documents_required": [
    "Upload and attach both the business licence and registration certificate before submitting.",
    "提交前请上传并关联营业执照及公司注册证明。"
  ],
  "review_invalid": [
    "Choose either approval or return for changes.",
    "请选择审核通过或退回修改。"
  ],
  "submission_invalid": [
    "This company submission is unavailable. Refresh its review history.",
    "此企业提交版本不可用，请刷新审核记录。"
  ],
  "required": [
    "Complete this required field.",
    "请填写此必填项。"
  ],
  "invalid": [
    "Enter a valid value in the required format.",
    "请按要求格式填写有效内容。"
  ],
  "invalid_choice": [
    "Choose a value from the available options.",
    "请从可用选项中选择。"
  ],
  "max_length": [
    "This value is too long. Shorten it before submitting.",
    "内容过长，请缩短后再提交。"
  ],
  "min_length": [
    "This value is too short. Add the required information.",
    "内容过短，请补全要求的信息。"
  ],
  "max_value": [
    "This value exceeds the permitted maximum.",
    "该数值超过允许上限。"
  ],
  "min_value": [
    "This value is below the permitted minimum.",
    "该数值低于允许下限。"
  ],
  "unique": [
    "This value is already in use. Check the existing record.",
    "该内容已被使用，请核对已有记录。"
  ],
  "null": [
    "This value cannot be empty.",
    "此项不能为空。"
  ],
  "blank": [
    "This value cannot be blank.",
    "此项不能留空。"
  ],
  "password_too_short": [
    "Use at least 12 characters for your password.",
    "密码至少需要 12 位。"
  ],
  "password_too_common": [
    "Choose a less common password.",
    "请勿使用常见密码。"
  ],
  "password_too_similar": [
    "Avoid personal information in your password.",
    "请勿在密码中使用个人信息。"
  ],
  "password_entirely_numeric": [
    "Your password cannot consist only of numbers.",
    "密码不能仅包含数字。"
  ]
};

export const extraEvents = {
  'account.registered':['Customer registered','客户已注册'],
  'order.direct_created':['Directed order drafted','已创建定向订单草稿'],
  'contract.details_saved': ['Contract details saved', '合同资料已保存'],
  "invitation.accepted": [
    "Invitation accepted",
    "邀请已接受"
  ],
  "invitation.revoked": [
    "Invitation revoked",
    "邀请已撤销"
  ],
  "membership.changed": [
    "Company membership changed",
    "企业成员归属已变更"
  ],
  "account.password_changed": [
    "Password changed",
    "密码已修改"
  ],
  "account.enabled": [
    "Account enabled",
    "账号已启用"
  ],
  "account.disabled": [
    "Account disabled",
    "账号已停用"
  ],
  "company.created": [
    "Company created",
    "企业已创建"
  ],
  "company.updated": [
    "Company information updated",
    "企业资料已更新"
  ],
  "inquiry.draft_saved": [
    "Inquiry draft saved",
    "询价草稿已保存"
  ],
  "quote.draft_saved": [
    "Quotation draft saved",
    "报价草稿已保存"
  ],
  "product.saved": [
    "Product information saved",
    "产品信息已保存"
  ],
  "document.uploaded": [
    "Document uploaded",
    "文件已上传"
  ],
  "document.downloaded": [
    "Document downloaded",
    "文件已下载"
  ]
};

export const documentLabels = {
  "license": [
    "Business registration licence",
    "营业执照"
  ],
  "registration": [
    "Certificate of incorporation",
    "公司注册证明"
  ],
  "charter": [
    "Articles of association",
    "公司章程"
  ],
  "owners": [
    "Ownership documents",
    "股权资料"
  ],
  "bank": [
    "Bank information",
    "银行资料"
  ],
  "other": [
    "Other supporting documents",
    "其他证明材料"
  ],
  "contract": [
    "Contract",
    "合同"
  ],
  "product": [
    "Product technical attachment",
    "产品技术附件"
  ]
};
