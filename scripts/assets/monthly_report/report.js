
(function(){
var MD={}, S={};
var reduce=window.matchMedia&&matchMedia('(prefers-reduced-motion: reduce)').matches;
var views=[].slice.call(document.querySelectorAll('.view')),links=[].slice.call(document.querySelectorAll('[data-view]'));
function reveal(scope){var els=[].slice.call(scope.querySelectorAll('.r'));els.forEach(function(e){e.classList.remove('in');e.style.transitionDelay=''});
 if(reduce){els.forEach(function(e){e.classList.add('in')});return}
 requestAnimationFrame(function(){requestAnimationFrame(function(){els.forEach(function(e,i){e.style.transitionDelay=(i*70)+'ms';e.classList.add('in')})})})}
function show(id,anim){var v=document.getElementById(id);if(!v||!v.classList.contains('view'))v=views[0];document.body.classList.toggle('noback',v.id==='overview'&&depth<1);
 views.forEach(function(x){x.hidden=(x!==v)});links.forEach(function(a){var on=a.getAttribute('data-view')===v.id;a.classList.toggle('on',on);if(on)a.setAttribute('aria-current','page');else a.removeAttribute('aria-current')});
 window.scrollTo(0,0);if(anim!==false)reveal(v);replay()}
var calmT=null;function replay(){var b=document.body;clearTimeout(calmT);b.classList.add('anim-reset');void b.offsetWidth;b.classList.remove('anim-reset');b.classList.remove('calm');calmT=setTimeout(function(){b.classList.add('calm')},3500)}
var depth=0;function go(id){if(location.hash.slice(1)===id)return;depth++;history.pushState({d:depth},'','#'+id);show(id);
 links.forEach(function(a){if(a.getAttribute('data-view')===id){a.classList.add('flash');setTimeout(function(){a.classList.remove('flash')},1300)}})}
document.addEventListener('click',function(e){var a=e.target.closest('[data-view],[data-go]');if(!a)return;e.preventDefault();go(a.getAttribute('data-view')||a.getAttribute('data-go'))});
window.addEventListener('popstate',function(e){depth=(e.state&&e.state.d)||0;show(location.hash.slice(1)||'overview')});
document.addEventListener('click',function(e){if(!e.target.closest('[data-back]'))return;e.preventDefault();if(depth>0)history.back();else go('overview')});
/* month picker */
[].forEach.call(document.querySelectorAll('.day'),function(b){b.addEventListener('click',function(){var m=MD[b.getAttribute('data-m')];
 [].forEach.call(document.querySelectorAll('.day'),function(x){x.classList.toggle('on',x===b)});
 document.getElementById('mTitle').textContent=m.label+', 2026';document.getElementById('mCost').textContent=m.cost;document.getElementById('mConv').textContent=m.conv;document.getElementById('mCpa').textContent=m.cpa})});
[].forEach.call(document.querySelectorAll('[data-step]'),function(b){b.addEventListener('click',function(){var ds=[].slice.call(document.querySelectorAll('.day')),i=ds.findIndex(function(x){return x.classList.contains('on')});
 var j=Math.max(0,Math.min(ds.length-1,i+parseInt(b.getAttribute('data-step'),10)));ds[j].click()})});
var tip=document.createElement('div');tip.className='tipbox';tip.setAttribute('role','tooltip');tip.id='tipbox';document.body.appendChild(tip);var tipEl=null;
function tipShow(el){tipEl=el;tip.textContent=el.getAttribute('data-tip');el.setAttribute('aria-describedby','tipbox');tip.style.maxWidth=Math.min(280,window.innerWidth-24)+'px';tip.classList.add('on');
 var r=el.getBoundingClientRect(),tw=tip.offsetWidth,th=tip.offsetHeight,x=Math.min(Math.max(12,r.left+r.width/2-tw/2),window.innerWidth-tw-12),y=r.top-th-10;if(y<8)y=r.bottom+10;tip.style.left=x+'px';tip.style.top=y+'px'}
function tipHide(){if(tipEl)tipEl.removeAttribute('aria-describedby');tipEl=null;tip.classList.remove('on')}
document.addEventListener('mouseover',function(e){var t=e.target.closest('.tt');if(t)tipShow(t)});
document.addEventListener('mouseout',function(e){var t=e.target.closest('.tt');if(t&&!t.contains(e.relatedTarget))tipHide()});
document.addEventListener('focusin',function(e){var t=e.target.closest('.tt');if(t)tipShow(t)});
document.addEventListener('focusout',function(e){if(e.target.closest('.tt'))tipHide()});
var wasOpen=false;document.addEventListener('pointerdown',function(e){var t=e.target.closest('.tt');wasOpen=!!(t&&tipEl===t&&tip.classList.contains('on'))},true);
document.addEventListener('click',function(e){var t=e.target.closest('.tt');if(t){e.preventDefault();e.stopPropagation();if(wasOpen&&e.pointerType&&e.pointerType!=='mouse')tipHide();else tipShow(t)}else tipHide()},true);
document.addEventListener('keydown',function(e){if(e.key==='Escape')tipHide()});window.addEventListener('scroll',function(){if(tipEl){var r=tipEl.getBoundingClientRect();if(r.bottom<0||r.top>innerHeight)tipHide();else tipShow(tipEl)}},{passive:true});
[].forEach.call(document.querySelectorAll('button.trb'),function(b){b.addEventListener('click',function(){var p=document.getElementById(b.getAttribute('aria-controls')),open=b.getAttribute('aria-expanded')!=='true';
 b.setAttribute('aria-expanded',open?'true':'false');p.hidden=!open;if(b.parentNode.classList.contains('mo'))b.parentNode.classList.toggle('open',open)})});
(function(){var el=document.getElementById('auData');if(!el)return;var D=JSON.parse(el.textContent),info=document.getElementById('chInfo'),area=document.querySelector('.ch-a'),cur=document.querySelector('.ch-cur'),hidden={};
 var MON=' ';function fmt(v){return v===null?'<span class="na">brak</span>':(v===5?'&lt;10%':(Math.round(v)+'%'))}
 function show(i){var html='<h4>'+parseInt(D.days[i].slice(8),10)+MON+'</h4>';D.order.forEach(function(k){if(hidden[k])return;html+='<div><i style="background:'+D.col[k]+'"></i>'+D.lab[k]+'<b>'+fmt(D.series[k][i])+'</b></div>'});info.innerHTML=html;
  var x=i/(D.days.length-1)*620;cur.setAttribute('x1',x);cur.setAttribute('x2',x);area.classList.add('act');[].forEach.call(document.querySelectorAll('.ch-col'),function(c){c.classList.toggle('sel',+c.getAttribute('data-i')===i)})}
 [].forEach.call(document.querySelectorAll('.ch-col'),function(c){var i=+c.getAttribute('data-i');c.addEventListener('mouseenter',function(){show(i)});c.addEventListener('click',function(){show(i)});c.addEventListener('focus',function(){show(i)})});
 [].forEach.call(document.querySelectorAll('.lgb'),function(b){b.addEventListener('click',function(){var k=b.getAttribute('data-k');hidden[k]=!hidden[k];b.classList.toggle('on',!hidden[k]);b.setAttribute('aria-pressed',hidden[k]?'false':'true');
  var ln=document.querySelector('.ln[data-k="'+k+'"]');if(ln)ln.classList.toggle('off',!!hidden[k]);var s=document.querySelector('.ch-col.sel');if(s)show(+s.getAttribute('data-i'))})});
 var cc=document.querySelector('.ch-cols');if(cc)scrub(cc,{n:D.days.length,f:show});
 show(D.days.length-1)})();
[].forEach.call(document.querySelectorAll('.ovb-btn'),function(b){b.addEventListener('click',function(){var x=document.getElementById(b.getAttribute('aria-controls')),o=b.getAttribute('aria-expanded')!=='true';b.setAttribute('aria-expanded',o?'true':'false');x.hidden=!o})});
[].forEach.call(document.querySelectorAll('[data-hs]'),function(b){b.addEventListener('click',function(){var k=b.getAttribute('data-hs');
 [].forEach.call(document.querySelectorAll('[data-hs]'),function(x){x.classList.toggle('on',x===b)});[].forEach.call(document.querySelectorAll('[data-hp]'),function(pn){pn.hidden=pn.getAttribute('data-hp')!==k});replay();hinit()})});
function hset(b){var hp=b.closest('.hp');[].forEach.call(hp.querySelectorAll('.hc'),function(x){x.classList.toggle('sel',x===b)});hp.querySelector('.hinfo').innerHTML=b.getAttribute('data-info')}
[].forEach.call(document.querySelectorAll('.hc'),function(b){b.addEventListener('mouseenter',function(){hset(b)});b.addEventListener('focus',function(){hset(b)});b.addEventListener('click',function(){hset(b)})});
function scrub(el,cb){function at(e){var r=el.getBoundingClientRect();var i=Math.max(0,Math.min(cb.n-1,Math.floor((e.clientX-r.left)/r.width*cb.n)));cb.f(i)}
 el.addEventListener('pointerdown',function(e){if(e.pointerType!=='mouse')at(e)});el.addEventListener('pointermove',function(e){if(e.pointerType!=='mouse'&&e.buttons)at(e)})}
[].forEach.call(document.querySelectorAll('.h24'),function(h){var cols=h.querySelectorAll('.hc');scrub(h,{n:cols.length,f:function(i){hset(cols[i])}})});
function hinit(){[].forEach.call(document.querySelectorAll('.hp'),function(hp){var s=hp.querySelector('.hc.sel');if(s)hset(s)})}hinit();
[].forEach.call(document.querySelectorAll('.tocb'),function(b){b.addEventListener('click',function(){var t=document.getElementById(b.getAttribute('data-sk'));if(t)t.scrollIntoView({behavior:'smooth',block:'start'})})});
var mp=document.getElementById('mPick');if(mp)mp.addEventListener('change',function(){location.href=mp.value+location.hash});
if('IntersectionObserver' in window){var tio=new IntersectionObserver(function(es){es.forEach(function(e){if(e.isIntersecting){var id=e.target.id;[].forEach.call(document.querySelectorAll('.tocb'),function(b){b.classList.toggle('on',b.getAttribute('data-sk')===id)})}})},{rootMargin:'-35% 0px -55% 0px'});[].forEach.call(document.querySelectorAll('#skrot .sty'),function(a){tio.observe(a)})}
function dockCenter(){var rl=document.querySelector('.rl'),a=document.querySelector('.rl a.on');if(!rl||!a||rl.scrollWidth<=rl.clientWidth)return;rl.scrollTo({left:a.offsetLeft-rl.clientWidth/2+a.offsetWidth/2,behavior:'smooth'})}
var rlx=document.querySelector('.rl');function rlEnd(){if(rlx)rlx.classList.toggle('end',rlx.scrollLeft+rlx.clientWidth>=rlx.scrollWidth-4)}if(rlx){rlx.addEventListener('scroll',rlEnd,{passive:true});setTimeout(rlEnd,500)}
window.addEventListener('hashchange',dockCenter);document.addEventListener('click',function(e){if(e.target.closest('[data-view],[data-go],[data-back]'))setTimeout(dockCenter,60)});setTimeout(dockCenter,400);
if('IntersectionObserver' in window){var io=new IntersectionObserver(function(es){es.forEach(function(e){e.target.classList.toggle('play',e.isIntersecting)})});
 [].forEach.call(document.querySelectorAll('svg.cv'),function(s){io.observe(s)})}else{[].forEach.call(document.querySelectorAll('svg.cv'),function(s){s.classList.add('play')})}

/* statistics toggle */
[].forEach.call(document.querySelectorAll('.seg button[data-s]'),function(b){b.addEventListener('click',function(){var s=S[b.getAttribute('data-s')];
 [].forEach.call(document.querySelectorAll('.seg button[data-s]'),function(x){x.classList.toggle('on',x===b)});
 [].forEach.call(document.querySelectorAll('[data-sv]'),function(el){el.textContent=s[el.getAttribute('data-sv')]})})});
/* conversion tabs */
[].forEach.call(document.querySelectorAll('.tabs button'),function(b){b.addEventListener('click',function(){var t=b.getAttribute('data-t');
 [].forEach.call(document.querySelectorAll('.tabs button'),function(x){x.classList.toggle('on',x===b)});
 [].forEach.call(document.querySelectorAll('[data-tp]'),function(p){p.hidden=p.getAttribute('data-tp')!==t})})});
/* keyword filter */
[].forEach.call(document.querySelectorAll('.flt button'),function(b){b.addEventListener('click',function(){var f=b.getAttribute('data-f');
 [].forEach.call(document.querySelectorAll('.flt button'),function(x){x.classList.toggle('on',x===b)});
 [].forEach.call(document.querySelectorAll('.kc'),function(c){c.classList.toggle('hide',f!=='all'&&c.getAttribute('data-m')!==f)})})});
var rail=document.querySelector('.rail');show(location.hash.slice(1)||'overview',false);
if(reduce){rail.classList.add('in');reveal(document.querySelector('.view:not([hidden])'))}
else{requestAnimationFrame(function(){rail.classList.add('in');setTimeout(function(){rail.classList.add('settled')},700);setTimeout(function(){reveal(document.querySelector('.view:not([hidden])'))},250)})}
})();
