/*
 * @Author: inferjay
 * @Date:   2016-03-26 17:47:29
 * GA4 bootstrap + lightweight conversion events (download / affiliate / mirror / sponsor).
 */
window.dataLayer = window.dataLayer || [];
function gtag() { dataLayer.push(arguments); }
gtag('js', new Date());

gtag('config', 'G-NQH6H0E3Y6');

// Used by inline onclick handlers on sponsor banners. The anchor itself performs the navigation,
// so this only reports the event (no window.open, otherwise a second tab would be opened).
window.trackOutboundLink = function (url, category, action) {
    gtag('event', 'sponsor_click', {
        sponsor_name: category || '',
        sponsor_action: action || 'click',
        link_url: url || '',
        page_path: window.location.pathname,
        transport_type: 'beacon'
    });
};

(function () {
    var DOWNLOAD_HOSTS = ['edgedl.me.gvt1.com', 'redirector.gvt1.com', 'dl.google.com', 'dl.google.cn'];
    var DOWNLOAD_EXT = /\.(exe|dmg|zip|tar\.gz|tgz|deb|rpm|apk|msi|pkg)$/i;

    function parse(href) {
        try { return new URL(href, window.location.href); } catch (e) { return null; }
    }

    function closestSectionId(el) {
        var node = el;
        while (node && node !== document.body) {
            if (node.id) { return node.id; }
            node = node.parentElement;
        }
        return '';
    }

    function send(name, params) {
        params.page_path = window.location.pathname;
        params.transport_type = 'beacon';
        gtag('event', name, params);
    }

    document.addEventListener('click', function (event) {
        var target = event.target;
        if (!target || typeof target.closest !== 'function') { return; }
        var a = target.closest('a[href]');
        if (!a) { return; }
        var url = parse(a.getAttribute('href'));
        if (!url || (url.protocol !== 'http:' && url.protocol !== 'https:')) { return; }

        var host = url.hostname.toLowerCase();
        var fileName = url.pathname.split('/').pop() || '';

        if (a.hasAttribute('data-sponsor')) {
            send('sponsor_click', {
                sponsor_name: a.getAttribute('data-sponsor') || '',
                link_url: url.href
            });
            return;
        }

        if (DOWNLOAD_HOSTS.indexOf(host) !== -1 || DOWNLOAD_EXT.test(url.pathname)) {
            send('download_click', {
                link_url: url.href,
                link_domain: host,
                file_name: fileName,
                section_id: closestSectionId(a)
            });
            return;
        }

        if (/(^|\.)lizhi\.shop$/.test(host) || /(^|&)cid=rmzbxelm(&|$)/.test(url.search.slice(1)) || a.hasAttribute('data-affiliate')) {
            send('affiliate_click', {
                link_url: url.href,
                link_domain: host,
                product_name: a.getAttribute('data-affiliate') || (a.textContent || '').trim().slice(0, 80)
            });
            return;
        }

        if (host.indexOf('mirrors.') === 0) {
            send('mirror_click', {
                link_url: url.href,
                mirror_host: host
            });
            return;
        }
    }, true);

})();
