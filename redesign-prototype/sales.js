(() => {
  'use strict';
  const $ = (selector) => document.querySelector(selector);
  const $$ = (selector) => [...document.querySelectorAll(selector)];
  const motionPreference = matchMedia('(prefers-reduced-motion: reduce)');
  let language = 'en';
  try { language = localStorage.getItem('oecn-language') === 'zh' ? 'zh' : 'en'; } catch (_) { /* Optional preference storage. */ }
  const text = (en, zh) => language === 'zh' ? zh : en;
  const products = [
    { code: 'PPH Y40', family: 'pp' },
    { code: 'PPH Y26', family: 'pp' },
    { code: 'PPH Y16', family: 'pp' },
    { code: 'OEGQ800', family: 'cf' },
    { code: 'OEGQ1000', family: 'cf' }
  ];
  const familyName = (family) => family === 'pp' ? text('Polypropylene', '聚丙烯') : text('Carbon fiber', '碳纤维');
  const materialImages = {
    pp: 'assets/polypropylene-natural-pellets-v1.png',
    cf: 'assets/carbon-fiber-tow-v1.png'
  };
  const materialAlt = (family) => family === 'pp'
    ? text('AI illustration of natural translucent polypropylene pellets; not a specific grade photograph', 'AI 生成的本色半透明聚丙烯颗粒示意图，非具体牌号实拍')
    : text('AI illustration of continuous black carbon fiber tow on a cardboard core; not a specific grade photograph', 'AI 生成的纸芯黑色碳纤维丝束卷筒示意图，非具体牌号实拍');
  let selectedProduct = products[0];
  let filter = 'all';
  let specimen = 'pp';
  const translatedNodes = $$('[data-zh]');
  translatedNodes.forEach((element) => { element.dataset.en = element.textContent; });

  function selectProduct(product) {
    selectedProduct = product;
    $('.grade-preview').dataset.previewFamily = product.family;
    $('#grade-preview-image').src = materialImages[product.family];
    $('#grade-preview-image').alt = materialAlt(product.family);
    $('#grade-preview-model').textContent = product.code;
    $('#grade-preview-family').textContent = familyName(product.family);
    $('#grade-preview-quote').dataset.product = product.code;
    $$('.grade-row').forEach((row) => {
      const active = row.dataset.code === product.code;
      row.classList.toggle('is-active', active);
      row.querySelector('.grade-select').setAttribute('aria-pressed', String(active));
    });
  }

  function renderProducts() {
    const query = $('#grade-search').value.trim().toLowerCase().replace(/\s+/g, '');
    const matches = products.filter((product) => {
      const haystack = `${product.code} ${product.family} ${product.family === 'pp' ? 'polypropylene 聚丙烯' : 'carbon fiber 碳纤维'}`.toLowerCase().replace(/\s+/g, '');
      return (filter === 'all' || filter === product.family) && haystack.includes(query);
    });
    const list = $('#grade-list');
    list.replaceChildren();
    matches.forEach((product) => {
      const row = document.createElement('article');
      row.className = 'grade-row';
      row.dataset.code = product.code;
      const select = document.createElement('button');
      select.type = 'button';
      select.className = 'grade-select';
      select.setAttribute('aria-label', text('Select ', '选择 ') + product.code);
      const number = document.createElement('span');
      number.textContent = String(products.indexOf(product) + 1).padStart(2, '0');
      const title = document.createElement('strong');
      title.textContent = product.code;
      const family = document.createElement('small');
      family.textContent = familyName(product.family);
      select.append(number, title, family);
      select.addEventListener('click', () => selectProduct(product));
      row.addEventListener('pointerenter', (event) => { if (event.pointerType === 'mouse') selectProduct(product); });
      select.addEventListener('focus', () => selectProduct(product));
      const quote = document.createElement('button');
      quote.type = 'button';
      quote.className = 'grade-quote';
      quote.dataset.openRfq = '';
      quote.dataset.product = product.code;
      quote.textContent = text('Get quote ↗', '询价 ↗');
      quote.setAttribute('aria-label', text('Request a quote for ', '询价 ') + product.code);
      row.append(select, quote);
      list.append(row);
    });
    $('.grade-empty').hidden = matches.length > 0;
    $('.grade-preview').hidden = matches.length === 0;
    $('.grade-layout').classList.toggle('is-empty', matches.length === 0);
    $('#grade-count').textContent = `${String(matches.length).padStart(2, '0')} / 05`;
    $('#grade-count').setAttribute('aria-label', text(`${matches.length} matching grades`, `${matches.length} 个匹配型号`));
    if (matches.length) selectProduct(matches.find((product) => product.code === selectedProduct.code) || matches[0]);
    $$('[data-grade-filter]').forEach((button) => {
      const active = button.dataset.gradeFilter === filter;
      button.classList.toggle('is-active', active);
      button.setAttribute('aria-pressed', String(active));
    });
  }

  function setFilter(value) {
    filter = value;
    renderProducts();
  }
  $$('[data-grade-filter]').forEach((button) => button.addEventListener('click', () => setFilter(button.dataset.gradeFilter)));
  $$('[data-category-link]').forEach((link) => link.addEventListener('click', () => {
    $('#grade-search').value = '';
    setFilter(link.dataset.categoryLink);
  }));
  $('#grade-search').addEventListener('input', renderProducts);

  const main = $('main');
  const drawer = $('.rfq-drawer');
  const backdrop = $('.drawer-backdrop');
  const rfqForm = $('#rfq-form');
  const formStatus = $('.form-status');
  let previousFocus = null;
  let previewReady = false;
  let oldOverflow = '';

  function updateInquirySummary() {
    if (!previewReady) { formStatus.textContent = ''; return; }
    const values = new FormData(rfqForm);
    const unit = values.get('unit') === 'kg' ? text('kg', '千克') : text('tonnes', '吨');
    formStatus.textContent = [
      text('Inquiry preview ready — nothing has been sent.', '询价摘要已生成，尚未发送。'),
      `${values.get('product')} · ${values.get('quantity')} ${unit}`,
      `${text('Destination', '目的地')}: ${values.get('destination')}`,
      `${values.get('company')} · ${values.get('email')}`,
      values.get('notes') ? `${text('Requirements', '补充要求')}: ${values.get('notes')}` : ''
    ].filter(Boolean).join('\n');
  }

  function openInquiry(trigger) {
    previousFocus = trigger;
    previewReady = false;
    updateInquirySummary();
    rfqForm.elements.product.value = trigger.dataset.product || '';
    oldOverflow = document.body.style.overflow;
    backdrop.hidden = false;
    drawer.inert = false;
    drawer.setAttribute('aria-hidden', 'false');
    drawer.classList.add('is-open');
    document.body.style.overflow = 'hidden';
    rfqForm.elements.product.focus({ preventScroll: true });
    main.inert = true;
    $('.prototype-bar').inert = true;
    $('.skip-link').inert = true;
  }

  function closeInquiry() {
    if (!drawer.classList.contains('is-open')) return;
    main.inert = false;
    $('.prototype-bar').inert = false;
    $('.skip-link').inert = false;
    drawer.classList.remove('is-open');
    document.body.style.overflow = oldOverflow;
    backdrop.hidden = true;
    if (previousFocus?.isConnected) previousFocus.focus({ preventScroll: true });
    drawer.inert = true;
    drawer.setAttribute('aria-hidden', 'true');
  }
  document.addEventListener('click', (event) => {
    const open = event.target.closest('[data-open-rfq]');
    if (open) openInquiry(open);
    if (event.target.closest('[data-close-rfq]')) closeInquiry();
  });
  document.addEventListener('keydown', (event) => {
    if (!drawer.classList.contains('is-open')) return;
    if (event.key === 'Escape') { event.preventDefault(); closeInquiry(); }
    if (event.key === 'Tab') {
      const controls = [...drawer.querySelectorAll('button, input, select, textarea, a[href]')].filter((element) => !element.disabled && element.getClientRects().length);
      const first = controls[0], last = controls[controls.length - 1];
      if (event.shiftKey && document.activeElement === first) { event.preventDefault(); last.focus(); }
      else if (!event.shiftKey && document.activeElement === last) { event.preventDefault(); first.focus(); }
    }
  });
  rfqForm.addEventListener('submit', (event) => {
    event.preventDefault();
    if (!rfqForm.reportValidity()) return;
    previewReady = true;
    updateInquirySummary();
    formStatus.scrollIntoView({ block: 'nearest', behavior: motionPreference.matches ? 'auto' : 'smooth' });
  });
  rfqForm.addEventListener('input', () => { previewReady = false; updateInquirySummary(); });

  function translatePage() {
    document.documentElement.lang = language === 'zh' ? 'zh-CN' : 'en';
    document.title = text('OECN · Polypropylene & Carbon Fiber', 'OECN · 聚丙烯与碳纤维');
    $('meta[name="description"]').content = text('Explore OECN polypropylene and carbon fiber grades. Select a material and prepare your request for quotation.', '浏览 OECN 聚丙烯和碳纤维型号，选择材料并准备采购询价。');
    translatedNodes.forEach((element) => { element.textContent = element.dataset[language]; });
    $('#language-toggle').setAttribute('aria-label', text('切换为中文', 'Switch to English'));
    $('#grade-search').placeholder = text('Search a grade, e.g. Y40', '搜索型号，例如 Y40');
    $('#grade-search').setAttribute('aria-label', text('Search material grades', '搜索材料型号'));
    $('#sales-nav').setAttribute('aria-label', text('Main navigation', '主导航'));
    $('.grade-filters').setAttribute('aria-label', text('Filter material grades', '筛选材料型号'));
    $('.specimen-tabs').setAttribute('aria-label', text('Material preview', '材料预览'));
    $('.sales-home').setAttribute('aria-label', text('OECN sales website', 'OECN 销售网站'));
    $$('[data-family] .family-arrow').forEach((link) => link.setAttribute('aria-label', text('Browse ', '浏览 ') + familyName(link.closest('[data-family]').dataset.family)));
    $('[data-close-rfq][aria-label]').setAttribute('aria-label', text('Close inquiry', '关闭询价'));
    rfqForm.elements.product.placeholder = text('e.g. PPH Y40', '例如：PPH Y40');
    rfqForm.elements.quantity.placeholder = text('e.g. 20', '例如：20');
    rfqForm.elements.destination.placeholder = text('City, country or port', '城市、国家或港口');
    rfqForm.elements.notes.placeholder = text('End use, delivery timing, trade terms, technical requirements…', '最终用途、交期、贸易条款、技术要求等…');
    $$('[data-image-family]').forEach((image) => { image.alt = materialAlt(image.dataset.imageFamily); });
    refreshMenuLabel();
    renderProducts();
    updateSpecimenCaption();
    updateInquirySummary();
  }
  $('#language-toggle').addEventListener('click', () => {
    language = language === 'en' ? 'zh' : 'en';
    try { localStorage.setItem('oecn-language', language); } catch (_) { /* Works without local storage. */ }
    translatePage();
  });
  function refreshMenuLabel() {
    const open = $('#sales-menu').getAttribute('aria-expanded') === 'true';
    $('#sales-menu').setAttribute('aria-label', open ? text('Close menu', '关闭菜单') : text('Open menu', '打开菜单'));
  }
  function closeMenu() {
    $('#sales-menu').setAttribute('aria-expanded', 'false');
    $('#sales-nav').classList.remove('is-open');
    refreshMenuLabel();
  }
  $('#sales-menu').addEventListener('click', () => {
    const open = $('#sales-menu').getAttribute('aria-expanded') !== 'true';
    $('#sales-menu').setAttribute('aria-expanded', String(open));
    $('#sales-nav').classList.toggle('is-open', open);
    refreshMenuLabel();
  });
  $$('#sales-nav a').forEach((link) => link.addEventListener('click', closeMenu));
  document.addEventListener('keydown', (event) => { if (event.key === 'Escape') closeMenu(); });
  $$('[data-screen-target]').forEach((button) => button.addEventListener('click', () => {
    const target = button.dataset.screenTarget;
    $$('[data-screen]').forEach((screen) => screen.classList.toggle('is-active', screen.dataset.screen === target));
    $$('.switch-btn').forEach((item) => item.classList.toggle('is-active', item.dataset.screenTarget === target));
    window.scrollTo({ top: 0, behavior: 'instant' });
  }));
  $('[data-screen="workspace"]').lang = 'zh-CN';

  const field = $('.sales-specimen');
  // Use an expanded backdrop in the wide hero without resizing the frame.
  const specimenPhoto = $('#specimen-image');
  const specimenPicture = document.createElement('picture');
  const specimenWideSource = document.createElement('source');
  specimenWideSource.media = '(min-width: 1700px)';
  specimenPhoto.before(specimenPicture);
  specimenPicture.append(specimenWideSource, specimenPhoto);
  function updateSpecimenCaption() {
    specimenWideSource.srcset = specimen === 'cf' ? 'assets/carbon-fiber-hero-wide-v8.png' : '';
    $('#specimen-category').textContent = familyName(specimen).toUpperCase();
    $('#specimen-model').textContent = specimen === 'pp' ? 'PPH Y40' : 'OEGQ800';
    // Keep the dedicated hero photograph separate from the product-card images.
    $('#specimen-image').src = specimen === 'cf' ? 'assets/carbon-fiber-hero-crisp-v6.png' : materialImages[specimen];
    $('#specimen-image').alt = materialAlt(specimen);
  }
  function resetImageMotion(element) {
    element.style.setProperty('--mx', '0px');
    element.style.setProperty('--my', '0px');
  }
  field.addEventListener('pointermove', (event) => {
    if (specimen === 'pp' || field.classList.contains('carbon-ready') || motionPreference.matches || event.pointerType !== 'mouse') return;
    const rect = field.getBoundingClientRect();
    field.style.setProperty('--mx', `${(event.clientX - rect.left - rect.width / 2) * .022}px`);
    field.style.setProperty('--my', `${(event.clientY - rect.top - rect.height / 2) * .022}px`);
  });
  field.addEventListener('pointerleave', () => resetImageMotion(field));
  $$('[data-specimen-tab]').forEach((button) => button.addEventListener('click', () => {
    specimen = button.dataset.specimenTab;
    field.dataset.specimen = specimen;
    $$('[data-specimen-tab]').forEach((item) => {
      const active = item === button;
      item.classList.toggle('is-active', active);
      item.setAttribute('aria-pressed', String(active));
    });
    updateSpecimenCaption();
  }));
  if ('IntersectionObserver' in window && !motionPreference.matches) {
    document.documentElement.classList.add('sales-motion');
    const revealObserver = new IntersectionObserver((entries, observer) => {
      entries.forEach((entry) => {
        if (entry.isIntersecting) {
          entry.target.classList.add('is-visible');
          observer.unobserve(entry.target);
        }
      });
    }, { threshold: .08 });
    $$('.reveal').forEach((element) => revealObserver.observe(element));
  }
  motionPreference.addEventListener('change', () => {
    if (motionPreference.matches) {
      [field, ...$$('.magnetic')].forEach((element) => {
        resetImageMotion(element);
        element.style.translate = '0 0';
      });
    }
  });
  $$('.magnetic').forEach((element) => {
    element.addEventListener('pointermove', (event) => {
      if (motionPreference.matches || event.pointerType !== 'mouse') return;
      const rect = element.getBoundingClientRect();
      const x = (event.clientX - rect.left - rect.width / 2) * .035;
      const y = (event.clientY - rect.top - rect.height / 2) * .035;
      element.style.setProperty('--mx', `${x}px`); element.style.setProperty('--my', `${y}px`);
      if (element.classList.contains('magnetic')) element.style.translate = `${x}px ${y}px`;
    });
    element.addEventListener('pointerleave', () => {
      element.style.setProperty('--mx', '0px'); element.style.setProperty('--my', '0px'); element.style.translate = '0 0';
    });
  });
  translatePage();
})();
