(() => {
  'use strict';
  const $ = (selector) => document.querySelector(selector);
  const $$ = (selector) => [...document.querySelectorAll(selector)];
  const motionPreference = matchMedia('(prefers-reduced-motion: reduce)');
  let language = 'en';
  try { language = localStorage.getItem('oecn-language') === 'zh' ? 'zh' : 'en'; } catch (_) { /* Optional preference storage. */ }
  const text = (en, zh) => language === 'zh' ? zh : en;
  let products = [];
  let loadState = 'loading';
  const familyName = (family) => family === 'pp' ? text('Polypropylene', '聚丙烯') : text('Carbon fiber', '碳纤维');
  const materialImages = {
    pp: '/static/catalog/assets/polypropylene-natural-pellets-v1.png',
    cf: '/static/catalog/assets/carbon-fiber-tow-v1.png'
  };
  const materialAlt = (family) => family === 'pp'
    ? text('Illustration of natural translucent polypropylene pellets; not a specific grade photograph', '本色半透明聚丙烯颗粒示意图，非具体牌号实拍')
    : text('Illustration of continuous black carbon fiber tow on a cardboard core; not a specific grade photograph', '纸芯黑色碳纤维丝束卷筒示意图，非具体牌号实拍');
  // Published applications: http://www.chinadhe.com/ywfz/jbx.html (PP)
  // and http://oe.e-juxitang.com/Home/CFList (CF). Administrator descriptions take priority.
  const gradeApplications = {
    'PPH Y16': {
      en: 'Common applications: appliance housings and components, automotive interior parts, household goods and office supplies.',
      zh: '应用场景：家电外壳及零部件、汽车内饰件、日用品与办公用品。'
    },
    'PPH Y26': {
      en: 'Common applications: carpets, artificial grass yarn and spunbond nonwovens.',
      zh: '应用场景：地毯、草坪丝与纺粘无纺布等纤维制品。'
    },
    'PPH Y40': {
      en: 'Common applications: spunbond nonwovens and filter fabrics.',
      zh: '应用场景：纺粘无纺布、滤布等非织造材料。'
    },
    'OEGQ800': {
      en: 'Application areas: aerospace, high-end sports equipment, industrial and new energy applications, and robotics.',
      zh: '应用方向：航空航天、高端运动器材、工业与新能源领域、机器人等。'
    },
    'OEGQ1000': {
      en: 'Application areas: aerospace, high-end industrial applications and premium sports equipment.',
      zh: '应用方向：航空航天、高端工业应用与高端运动器材。'
    }
  };
  let selectedProduct = null;
  let filter = 'all';
  let specimen = 'pp';
  const translatedNodes = $$('[data-zh]');
  translatedNodes.forEach((element) => { element.dataset.en = element.textContent; });

  function selectProduct(product) {
    selectedProduct = product;
    $('.grade-preview').dataset.previewFamily = product.family;
    $('#grade-preview-image').src = materialImages[product.family];
    $('#grade-preview-image').alt = materialAlt(product.family);
    $('#grade-preview-model').textContent = product.model;
    $('#grade-preview-family').textContent = familyName(product.family);
    setBusinessTarget($('#grade-preview-quote'), inquiryURL(product.id));
    const description = $('#grade-description');
    description.textContent = (product['description_' + language] || '').trim() || gradeApplications[product.model]?.[language] || '';
    description.hidden = !description.textContent;
    $('#grade-unit').textContent = text('Unit: ', '单位：') + (product.unit === 't' ? text('tonne', '吨') : text('kg', '千克'));
    const documentLink = $('#grade-document');
    documentLink.hidden = !product.technical_document;
    documentLink.href = '/app/api/documents/' + product.technical_document + '/download/';
    documentLink.textContent = text('Technical document · sign in required ↗', '技术资料 · 需登录 ↗');
    documentLink.onclick = async (event) => {
      event.preventDefault();
      try {
        const response = await fetch('/app/api/session/', {credentials: 'same-origin'});
        const session = response.ok ? await response.json() : null;
        location.href = session?.user ? documentLink.href : '/app/login/?next=' + encodeURIComponent(documentLink.getAttribute('href'));
      } catch (_) {
        $('#catalog-status').textContent = text('Unable to check your session. Please try again.', '无法确认登录状态，请重试。');
      }
    };
    $$('.grade-row').forEach((row) => {
      const active = row.dataset.code === product.model;
      row.classList.toggle('is-active', active);
      row.querySelector('.grade-select').setAttribute('aria-pressed', String(active));
    });
  }

  function renderProducts() {
    const query = $('#grade-search').value.trim().toLowerCase().replace(/\s+/g, '');
    const matches = products.filter((product) => {
      const haystack = `${product.model} ${product.family} ${product.family === 'pp' ? 'polypropylene 聚丙烯' : 'carbon fiber 碳纤维'}`.toLowerCase().replace(/\s+/g, '');
      return (filter === 'all' || filter === product.family) && haystack.includes(query);
    });
    const list = $('#grade-list');
    list.replaceChildren();
    matches.forEach((product) => {
      const row = document.createElement('article');
      row.className = 'grade-row';
      row.dataset.code = product.model;
      const select = document.createElement('button');
      select.type = 'button';
      select.className = 'grade-select';
      select.setAttribute('aria-label', text('Select ', '选择 ') + product.model);
      const number = document.createElement('span');
      number.textContent = String(products.indexOf(product) + 1).padStart(2, '0');
      const title = document.createElement('strong');
      title.textContent = product.model;
      const family = document.createElement('small');
      family.textContent = familyName(product.family);
      select.append(number, title, family);
      select.addEventListener('click', () => selectProduct(product));
      row.addEventListener('pointerenter', (event) => { if (event.pointerType === 'mouse') selectProduct(product); });
      select.addEventListener('focus', () => selectProduct(product));
      const quote = document.createElement('a');
      quote.className = 'grade-quote';
      quote.dataset.inquiryLink = '';
      setBusinessTarget(quote, inquiryURL(product.id));
      const quoteLabel = document.createElement('span');
      quoteLabel.textContent = text('Get quote', '询价');
      const quoteArrow = document.createElement('i');
      quoteArrow.textContent = '↗';
      quoteArrow.setAttribute('aria-hidden', 'true');
      quote.append(quoteLabel, quoteArrow);
      quote.setAttribute('aria-label', text('Request a quote for ', '询价 ') + product.model);
      row.append(select, quote);
      list.append(row);
    });
    $('.grade-empty').hidden = loadState !== 'ready' || matches.length > 0;
    $('.grade-preview').hidden = matches.length === 0;
    $('.grade-layout').classList.toggle('is-empty', matches.length === 0);
    $('#grade-count').textContent = `${String(matches.length).padStart(2, '0')} / ${String(products.length).padStart(2, '0')}`;
    $('#grade-count').setAttribute('aria-label', text(`${matches.length} matching grades`, `${matches.length} 个匹配型号`));
    if (matches.length) selectProduct(matches.find((product) => product.model === selectedProduct?.model) || matches[0]);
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

  const inquiryURL = (id) => id ? '/app/?product=' + encodeURIComponent(id) + '#inquiry-new' : '/app/#inquiry-new';
  let businessSession = null;
  let businessSessionKnown = false;
  const sessionPromise = fetch('/app/api/session/', {credentials: 'same-origin', cache: 'no-store'})
    .then(response => response.ok ? response.json() : null).catch(() => null).then(session => {
      businessSession = session;
      businessSessionKnown = true;
      $$('[data-inquiry-link],[data-workspace-link]').forEach(link => setBusinessTarget(link, link.dataset.businessTarget || link.getAttribute('href')));
      return session;
    });
  const loginURL = target => '/app/login/?next=' + encodeURIComponent(target);
  const inquiryDialog = $('#inquiry-entry-dialog');
  function openInquiryDialog(target) {
    const productId = new URL(target, location.origin).searchParams.get('product');
    const product = products.find(item => String(item.id) === productId);
    $('#inquiry-dialog-model').textContent = product?.model || text('New inquiry', '采购询价');
    $('#inquiry-dialog-family').textContent = product
      ? familyName(product.family) + text(' · selected grade', ' · 已选型号')
      : text('Tell us what you need', '填写采购需求');
    $('#inquiry-dialog-intro').textContent = product
      ? text('Sign in to send your requirements for this grade to our sales team.', '登录后即可为此型号填写采购需求，并提交给销售。')
      : text('Sign in to choose a grade and send your requirements to our sales team.', '登录后选择产品型号，填写采购需求并提交给销售。');
    $('#inquiry-dialog-saved').hidden = !product;
    $('#inquiry-dialog-login').href = loginURL(target);
    const registrationLink = $('#inquiry-dialog-register');
    if (registrationLink) registrationLink.href = '/app/register/?next=' + encodeURIComponent(target);
    inquiryDialog.showModal();
  }
  $('#inquiry-dialog-close').addEventListener('click', () => inquiryDialog.close());
  $('#inquiry-dialog-browse').addEventListener('click', () => inquiryDialog.close());
  inquiryDialog.addEventListener('click', event => { if (event.target === inquiryDialog) inquiryDialog.close(); });
  function setBusinessTarget(link, target) {
    link.dataset.businessTarget = target;
    link.href = businessSessionKnown && !businessSession?.user ? loginURL(target) : target;
  }
  $$('[data-inquiry-link],[data-workspace-link]').forEach(link => {
    setBusinessTarget(link, link.getAttribute('href'));
  });
  document.addEventListener('click', async event => {
    const link = event.target.closest('[data-inquiry-link],[data-workspace-link]');
    if (!link || event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    const session = await sessionPromise;
    const target = link.dataset.businessTarget;
    if (session?.user) location.assign(target);
    else if (link.matches('[data-inquiry-link]')) openInquiryDialog(target);
    else location.assign(loginURL(target));
  });
  function refreshStatus() {
    $('#catalog-status').textContent = loadState === 'loading'
      ? text('Loading material grades…', '正在加载产品型号…')
      : loadState === 'error'
        ? text('The catalog is temporarily unavailable. Please try again.', '产品目录暂时不可用，请重试。')
        : products.length ? '' : text('No materials are currently listed.', '目前暂无上架产品。');
    $('#catalog-retry').hidden = loadState !== 'error';
    $('#grade-list').setAttribute('aria-busy', String(loadState === 'loading'));
  }
  async function loadProducts() {
    loadState = 'loading';
    refreshStatus();
    try {
      const response = await fetch('/app/api/products/', {credentials: 'same-origin'});
      if (!response.ok) throw new Error('Catalog unavailable');
      const data = await response.json();
      if (!Array.isArray(data.products)) throw new Error('Invalid catalog');
      products = data.products.filter(item => item.is_active);
      loadState = 'ready';
    } catch (_) {
      products = [];
      selectedProduct = null;
      loadState = 'error';
    }
    renderProducts();
    refreshStatus();
    $$('[data-family]').forEach(card => {
      const matches = products.filter(item => item.family === card.dataset.family);
      card.querySelector('.family-models').textContent = matches.map(item => item.model).join(' / ');
      setBusinessTarget(card.querySelector('[data-inquiry-link]'), inquiryURL(matches[0]?.id));
    });
    updateSpecimenCaption();
  }
  $('#catalog-retry').addEventListener('click', loadProducts);
  function translatePage() {
    document.documentElement.lang = language === 'zh' ? 'zh-CN' : 'en';
    document.title = text('OECN · Polypropylene & Carbon Fiber', 'OECN · 聚丙烯与碳纤维');
    $('meta[name="description"]').content = text('Explore OECN polypropylene and carbon fiber grades. Select a material and prepare your request for quotation.', '浏览 OECN 聚丙烯和碳纤维型号，选择材料并准备采购询价。');
    translatedNodes.forEach((element) => { element.textContent = element.dataset[language]; });
    $('#inquiry-dialog-close').setAttribute('aria-label', text('Close', '关闭弹窗'));
    $('#language-toggle').setAttribute('aria-label', text('切换为中文', 'Switch to English'));
    $('#grade-search').placeholder = text('Search a grade, e.g. Y40', '搜索型号，例如 Y40');
    $('#grade-search').setAttribute('aria-label', text('Search material grades', '搜索材料型号'));
    $('#sales-nav').setAttribute('aria-label', text('Main navigation', '主导航'));
    $('.grade-filters').setAttribute('aria-label', text('Filter material grades', '筛选材料型号'));
    $('.specimen-tabs').setAttribute('aria-label', text('Material preview', '材料预览'));
    $('.sales-home').setAttribute('aria-label', text('OECN sales website', 'OECN 销售网站'));
    $$('[data-family] .family-arrow').forEach((link) => link.setAttribute('aria-label', text('Browse ', '浏览 ') + familyName(link.closest('[data-family]').dataset.family)));
    $$('[data-image-family]').forEach((image) => { image.alt = materialAlt(image.dataset.imageFamily); });
    refreshMenuLabel();
    renderProducts();
    updateSpecimenCaption();
    refreshStatus();
  }
  $('#language-toggle').addEventListener('click', () => {
    language = language === 'en' ? 'zh' : 'en';
    try { localStorage.setItem('oecn-language', language); } catch (_) { /* Works without local storage. */ }
    translatePage();
  });
  $$('#sales-contact-open,#sales-selection-open').forEach(button => button.addEventListener('click', () => window.dispatchEvent(new Event('oecn-support:open'))));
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

  const field = $('.sales-specimen');
  // Match the wide hero with an expanded backdrop; retain the square source on smaller screens.
  const specimenPhoto = $('#specimen-image');
  const specimenPicture = document.createElement('picture');
  const specimenWideSource = document.createElement('source');
  specimenWideSource.media = '(min-width: 1700px)';
  specimenPhoto.before(specimenPicture);
  specimenPicture.append(specimenWideSource, specimenPhoto);
  function updateSpecimenCaption() {
    specimenWideSource.srcset = specimen === 'cf' ? '/static/catalog/assets/carbon-fiber-hero-wide-v8.png' : '';
    $('#specimen-category').textContent = familyName(specimen).toUpperCase();
    $('#specimen-model').textContent = products.find(item => item.family === specimen)?.model || specimen.toUpperCase();
    // Keep the dedicated hero photograph separate from the product-card images.
    $('#specimen-image').src = specimen === 'cf' ? '/static/catalog/assets/carbon-fiber-hero-detail-v7.png' : materialImages[specimen];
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
  loadProducts();
})();
