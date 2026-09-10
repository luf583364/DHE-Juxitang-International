(() => {
  // Include once per page. The widget itself handles visitor sessions and messages.
  if (window.DHESupport) return;
  const scriptElement = document.currentScript;
  const configUrl = scriptElement?.dataset.configUrl || '/api/chatwoot/config';
  const buttons = document.querySelectorAll('[data-chatwoot-open]');
  const status = document.getElementById('support-status');
  let ready = false;
  const update = (message, label) => {
    if (status) status.textContent = message;
    buttons.forEach(button => { button.textContent = label; button.disabled = !ready; });
  };
  window.DHESupport = {
    open() {
      if (!ready) return false;
      window.$chatwoot.toggle('open');
      return true;
    },
    close() { if (ready) window.$chatwoot.toggle('close'); },
  };
  buttons.forEach(button => button.addEventListener('click', () => window.DHESupport.open()));

  async function start() {
    try {
      const response = await fetch(configUrl, { signal: AbortSignal.timeout(10000), cache: 'no-store' });
      if (!response.ok) throw new Error('客服配置暂时无法读取，请刷新重试。');
      const config = await response.json();
      if (!config.enabled) {
        update('客服尚未启用，请网站管理员完成 Chatwoot 接入配置。', '客服暂未启用');
        return;
      }
      const base = new URL(config.baseUrl);
      if (!['http:', 'https:'].includes(base.protocol) || !config.websiteToken) {
        throw new Error('客服配置不完整，请联系网站管理员。');
      }
      if (location.protocol === 'https:' && base.protocol !== 'https:') {
        throw new Error('客服连接失败：HTTPS 网站需要配置 HTTPS 的 Chatwoot 地址。');
      }
      window.chatwootSettings = {
        position: 'right', locale: 'zh_CN', type: 'standard',
        hideMessageBubble: false, useBrowserLanguage: false,
      };
      update('正在连接客服，请稍候。', '正在连接…');
      const sdk = document.createElement('script');
      await new Promise((resolve, reject) => {
        const finish = (error) => {
          clearTimeout(timer);
          window.removeEventListener('chatwoot:ready', onReady);
          sdk.onerror = null;
          error ? reject(error) : resolve();
        };
        const onReady = () => {
          if (window.$chatwoot?.toggle) finish();
        };
        const timer = setTimeout(() => finish(new Error('客服连接超时，请检查网络后刷新重试。')), 20000);
        window.addEventListener('chatwoot:ready', onReady);
        sdk.src = `${base.origin}/packs/js/sdk.js`;
        sdk.async = true;
        sdk.onerror = () => finish(new Error('无法连接客服服务，请检查 Chatwoot 地址和网络后刷新重试。'));
        sdk.onload = () => {
          try {
            window.chatwootSDK.run({ websiteToken: config.websiteToken, baseUrl: base.origin });
          } catch { finish(new Error('客服组件启动失败，请刷新重试。')); }
        };
        document.head.appendChild(sdk);
      });
      ready = true;
      update('客服窗口已就绪。点击按钮开始咨询。', '联系客服 ↗');
    } catch (error) {
      update(error.name === 'TimeoutError' ? '客服配置读取超时，请刷新重试。' : error.message, '客服暂时不可用');
    }
  }
  start();
})();
