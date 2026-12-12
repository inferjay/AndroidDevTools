// Open external links in a new tab and tag editorial outbound links with UTM parameters.
// Download, mirror, cloud-drive and affiliate URLs are never rewritten.
(function () {
  var UTM_SOURCE = 'androiddevtools';
  var UTM_MEDIUM = 'website';
  var INTERNAL_HOSTS = ['androiddevtools.cn', 'www.androiddevtools.cn', 'androiddevtools.com', 'www.androiddevtools.com'];
  var NO_UTM_HOSTS = ['edgedl.me.gvt1.com', 'redirector.gvt1.com', 'dl.google.com', 'dl.google.cn', 'pan.baidu.com', 'baidu.com', 'lizhi.shop'];

  function endsWithHost(host, base) {
    return host === base || host.length > base.length && host.slice(-base.length - 1) === '.' + base;
  }

  function skipUtm(host) {
    if (host.indexOf('mirrors.') === 0) { return true; }
    for (var i = 0; i < NO_UTM_HOSTS.length; i++) {
      if (endsWithHost(host, NO_UTM_HOSTS[i])) { return true; }
    }
    return false;
  }

  function processLink(a) {
    if (a.dataset.utmProcessed === '1') { return; }
    var raw = a.getAttribute('href');
    if (!raw || !/^https?:\/\//i.test(raw)) { return; }
    var url;
    try { url = new URL(raw); } catch (e) { return; }
    a.dataset.utmProcessed = '1';

    var host = url.hostname.toLowerCase();
    if (INTERNAL_HOSTS.indexOf(host) !== -1) { return; }

    if (!a.getAttribute('target')) { a.setAttribute('target', '_blank'); }
    if (a.getAttribute('target') === '_blank') {
      var rel = (a.getAttribute('rel') || '').split(/\s+/).filter(Boolean);
      if (rel.indexOf('noopener') === -1) { rel.push('noopener'); }
      a.setAttribute('rel', rel.join(' '));
    }

    if (skipUtm(host) || url.searchParams.has('utm_source')) { return; }
    url.searchParams.set('utm_source', UTM_SOURCE);
    url.searchParams.set('utm_medium', UTM_MEDIUM);
    a.setAttribute('href', url.toString());
  }

  function processAll(root) {
    var links = (root || document).querySelectorAll('a[href^="http"]');
    for (var i = 0; i < links.length; i++) { processLink(links[i]); }
  }

  function start() {
    processAll(document);
    if (!('MutationObserver' in window) || !document.body) { return; }
    var scheduled = false;
    new MutationObserver(function () {
      if (scheduled) { return; }
      scheduled = true;
      setTimeout(function () { scheduled = false; processAll(document); }, 200);
    }).observe(document.body, { childList: true, subtree: true });
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', start, { once: true });
  } else {
    start();
  }
})();
