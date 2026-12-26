(function(){
var d=document;
var burger=d.querySelector('.burger'),nav=d.getElementById('mainnav');
if(burger&&nav){burger.addEventListener('click',function(){var o=nav.classList.toggle('open');burger.setAttribute('aria-expanded',o?'true':'false');});}
var items=d.querySelectorAll('nav.main .item');
items.forEach(function(it){
var b=it.querySelector('button.top');
if(!b)return;
b.addEventListener('click',function(e){
e.stopPropagation();
var was=it.classList.contains('open');
items.forEach(function(x){x.classList.remove('open');var t=x.querySelector('button.top');if(t)t.setAttribute('aria-expanded','false');});
if(!was){it.classList.add('open');b.setAttribute('aria-expanded','true');}
});
});
d.addEventListener('click',function(){items.forEach(function(x){x.classList.remove('open');var t=x.querySelector('button.top');if(t)t.setAttribute('aria-expanded','false');});});
d.addEventListener('keydown',function(e){if(e.key==='Escape'){items.forEach(function(x){x.classList.remove('open');});}});
d.querySelectorAll('pre').forEach(function(pre){
if(!navigator.clipboard)return;
var btn=d.createElement('button');btn.type='button';btn.className='copy';btn.textContent='Copy';btn.setAttribute('aria-label','Copy code');
btn.addEventListener('click',function(){
var code=pre.querySelector('code');
navigator.clipboard.writeText((code||pre).innerText).then(function(){btn.textContent='Copied';setTimeout(function(){btn.textContent='Copy';},1500);});
});
pre.appendChild(btn);
});
d.addEventListener('click',function(e){
var a=e.target.closest&&e.target.closest('a');
if(!a||typeof window.gtag!=='function')return;
var href=a.getAttribute('href')||'';
if(a.hasAttribute('data-dl')){window.gtag('event','download_click',{link_url:href,file_name:(a.textContent||'').trim(),page_path:location.pathname});}
else if(/^https?:\/\//.test(href)&&href.indexOf(location.host)<0){window.gtag('event','outbound_click',{link_url:href,page_path:location.pathname});}
});
})();
