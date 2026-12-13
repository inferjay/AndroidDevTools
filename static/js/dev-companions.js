(function () {
    'use strict';

    // Developer tool companions. Prices come from the Lizhi promotion catalog
    // (static/data/software-picks.json). Never add ad-blockers or unrelated tools here.
    var SETS = {
        windows: [
            { id: 'reqable', name: 'Reqable', price: '¥14 起', platforms: 'Windows / macOS / Android / Linux', desc: 'HTTP / HTTPS 抓包与 API 调试，替代 Charles 的轻量选择。' },
            { id: 'charles', name: 'Charles', price: '¥199 起', platforms: 'Windows / macOS / Linux', desc: 'Android 开发经典的网络抓包与代理调试工具。' },
            { id: 'tableplus', name: 'TablePlus', price: '¥289 起', platforms: 'Windows / macOS / Linux', desc: '轻量高速的 SQLite / MySQL / PostgreSQL 客户端，调试 Room 数据库很顺手。' },
            { id: 'beyond-compare', name: 'Beyond Compare', price: '¥115 起', platforms: 'Windows / macOS / Linux', desc: '专业的代码、目录与文件差异对比工具。' }
        ],
        macos: [
            { id: 'proxyman', name: 'Proxyman', price: '¥329 起', platforms: 'macOS / Windows / iOS', desc: '现代原生的抓包与 HTTPS 调试工具。' },
            { id: 'tableplus', name: 'TablePlus', price: '¥289 起', platforms: 'macOS / Windows / Linux', desc: '原生数据库客户端，支持 SQLite 与 Room 调试。' },
            { id: 'navicat-premium', name: 'Navicat Premium', price: '¥938 起', platforms: 'macOS / Windows / Linux', desc: '多数据库开发与管理套件。' },
            { id: 'sqlpro-studio', name: 'SQLPro Studio', price: '¥499 起', platforms: 'macOS', desc: '为 macOS 打造的原生数据库 IDE。' }
        ]
    };

    function detectOs() {
        var uaData = navigator.userAgentData;
        var source = ((uaData && uaData.platform) || navigator.platform || navigator.userAgent || '').toLowerCase();
        if (/mac|iphone|ipad/.test(source)) { return 'macos'; }
        return 'windows';
    }

    function url(id) {
        return 'https://lizhi.shop/products/' + encodeURIComponent(id) + '?cid=rmzbxelm';
    }

    function render(container, os) {
        var grid = container.querySelector('.adt-companions__grid');
        if (!grid) { return; }
        var items = SETS[os] || SETS.windows;
        grid.textContent = '';
        items.forEach(function (item) {
            var li = document.createElement('li');
            li.className = 'adt-companion-card';
            var h = document.createElement('h3');
            h.className = 'adt-companion-card__name';
            h.textContent = item.name;
            var p = document.createElement('p');
            p.className = 'adt-companion-card__desc';
            p.textContent = item.desc + '（' + item.platforms + '）';
            var meta = document.createElement('div');
            meta.className = 'adt-companion-card__meta';
            var price = document.createElement('span');
            price.className = 'adt-companion-card__price';
            price.textContent = item.price;
            var a = document.createElement('a');
            a.className = 'adt-companion-card__cta';
            a.href = url(item.id);
            a.target = '_blank';
            a.rel = 'noopener sponsored';
            a.setAttribute('data-affiliate', item.id);
            a.textContent = '去看看';
            meta.appendChild(price);
            meta.appendChild(a);
            li.appendChild(h);
            li.appendChild(p);
            li.appendChild(meta);
            grid.appendChild(li);
        });
        var tabs = container.querySelectorAll('.adt-companions__tab');
        for (var i = 0; i < tabs.length; i++) {
            tabs[i].setAttribute('aria-pressed', String(tabs[i].getAttribute('data-os') === os));
        }
    }

    function init(container) {
        var os = detectOs();
        var tabs = container.querySelectorAll('.adt-companions__tab');
        for (var i = 0; i < tabs.length; i++) {
            tabs[i].addEventListener('click', function (event) {
                render(container, event.currentTarget.getAttribute('data-os'));
            });
        }
        if (os !== 'windows') { render(container, os); }
    }

    function start() {
        var list = document.querySelectorAll('[data-dev-companions]');
        for (var i = 0; i < list.length; i++) { init(list[i]); }
    }

    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', start, { once: true });
    } else {
        start();
    }
})();
