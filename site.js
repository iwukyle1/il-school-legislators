/* Shared by every page of Fund Illinois Schools.
   - hearing banner: when a watched bill is scheduled for a committee hearing (data/hearings.json, checked nightly)
   - footer links: About this data, En español
   - member story form (on why.html and why-es.html, in any element with id="storyform") and the correction form (about.html)
     Both send through Web3Forms, so no email address appears on the site. Put the access key below to turn them on.
   - optional visitor counter (GoatCounter): put your GoatCounter code below to turn it on */
(function(){
const FORM_KEY='';                        // Web3Forms access key (web3forms.com); messages are delivered privately, the address is never shown
const GOATCOUNTER='';                     // e.g. 'fundilschools' after signing up at goatcounter.com
const ES=document.documentElement.lang==='es';
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const css=document.createElement('style');css.textContent=`
.hbar{background:light-dark(#fff4d6,#3a2e0c);border-bottom:2px solid light-dark(#e0a800,#b38600);color:var(--ink,#14171c)}
.hbar .hb{max-width:1280px;margin:0 auto;padding:10px max(4vw,16px);display:flex;gap:10px;align-items:flex-start;font-size:15px;line-height:1.45}
.hbar .hb>span{flex:1}.hbar .hb>span:first-child{flex:none}.hbar a{color:inherit}.hbar a.go{margin-left:4px;font-weight:800}
.hbar button{flex:none;border:0;background:none;font-size:20px;line-height:1;cursor:pointer;color:inherit;min-width:36px;min-height:36px}
.sform{border:2px solid var(--ink,#14171c);border-radius:14px;padding:16px 18px;margin:14px 0}
.sform label{display:block;font-weight:600;font-size:15px;margin:10px 0 4px}
.sform input[type=text],.sform textarea{width:100%;font:16px/1.45 inherit;font-family:inherit;padding:10px;border-radius:10px;border:1px solid var(--line,#ddd);background:var(--bg,#fff);color:var(--ink,#14171c)}
.sform .chk{display:flex;gap:8px;align-items:flex-start;font-weight:400;font-size:14px}.sform .chk input{margin-top:4px;width:18px;height:18px}
.sform button{margin-top:12px;min-height:44px;padding:10px 18px;border-radius:10px;border:0;background:var(--ink,#14171c);color:var(--bg,#fff);font:700 15px inherit;font-family:inherit;cursor:pointer}
.sform .note{font-size:13px;color:var(--mute,#666);margin:8px 0 0}.sform .ok{font-weight:600;margin:10px 0 0}
@media print{.hbar{display:none!important}}`;document.head.appendChild(css);
const T=ES?{hear:'Se necesitan notas de testigo',file:'Presente una nota de testigo a favor →',inC:'en el comité de',inCh:{House:'la Cámara',Senate:'el Senado'},up:'tiene una audiencia en',close:'Cerrar',about:'Sobre estos datos',lang:'English',langHref:'why.html'}
 :{hear:'Witness slips needed',file:'File a witness slip as a proponent →',inC:'in the',inCh:{House:'House',Senate:'Senate'},up:'is scheduled for a hearing',close:'Dismiss',about:'About this data',lang:'En español',langHref:'why-es.html'};
// hearing banner
fetch('data/hearings.json?v='+Math.floor(Date.now()/36e5)).then(r=>r.ok?r.json():null).then(j=>{
  const it=(j&&j.items||[]);if(!it.length)return;const key='hbar:'+it.map(i=>i.k).join(',');
  try{if(sessionStorage.getItem(key))return;}catch(e){}
  const nav=document.querySelector('.topnav');const bar=document.createElement('div');bar.className='hbar';bar.setAttribute('role','region');bar.setAttribute('aria-label',T.hear);
  const one=i=>`<b>${esc(i.bill)}</b>${i.note?` (${esc(i.note)})`:''} ${T.up} ${T.inC} ${esc(T.inCh[i.chamber]||i.chamber)}${i.committee?' '+esc(i.committee):''}. <a class="go" href="${esc(i.url||i.schedule)}" target="_blank" rel="noopener">${T.file}</a>`;
  bar.innerHTML=`<div class="hb"><span aria-hidden="true">⚑</span><span><b>${T.hear}:</b> ${it.slice(0,3).map(one).join(' · ')}</span><button type="button" aria-label="${T.close}">×</button></div>`;
  bar.querySelector('button').onclick=()=>{bar.remove();try{sessionStorage.setItem(key,'1');}catch(e){}};
  if(nav)nav.after(bar);else document.body.prepend(bar);}).catch(()=>{});
// footer links
const fl=document.querySelector('.sitefoot .fl');
if(fl&&!document.getElementById('askkyle'))fl.insertAdjacentHTML('afterend',ES?'<p id="askkyle" style="margin:8px 0 0">¿Legisladores con preguntas sobre algo en este sitio? Comuníquense con Kyle Stern, presidente del West Suburban Teachers Union, Local 571 (IFT/AFT).</p>':'<p id="askkyle" style="margin:8px 0 0">Lawmakers: questions about anything on this site? Contact Kyle Stern, President of the West Suburban Teachers Union, Local 571 (IFT/AFT).</p>');
if(fl){if(!/about\.html/.test(location.pathname))fl.insertAdjacentHTML('beforeend',` <a href="about.html">${T.about}</a>`);
  if(/why(-es)?\.html/.test(location.pathname))fl.insertAdjacentHTML('beforeend',` <a href="${T.langHref}" lang="${ES?'en':'es'}">${T.lang}</a>`);}
// member story form
const sf=document.getElementById('storyform');
if(sf){const q=new URLSearchParams(location.search);const pre=q.get('district')||'';
  const L=ES?{h:'Comparta su historia',p:'¿Cómo afecta la falta de fondos a sus estudiantes, a su trabajo o a su familia? Kyle Stern lee cada historia antes de publicarla.',who:'Su nombre o su puesto (por ejemplo, maestra de tercer grado, padre de familia, conductor de autobús)',dist:'Distrito escolar',story:'Su historia',ok:'Doy permiso para publicar esta historia en este sitio con el nombre o puesto que escribí arriba.',send:'Enviar',n:'Su historia llega de forma privada y no se publica hasta revisarla.',thx:'Gracias. Recibimos su historia.',err:'No se pudo enviar. Intente de nuevo más tarde.',off:'El formulario para compartir historias estará disponible pronto.',subj:'Historia para el sitio Fund Illinois Schools'}
   :{h:'Share your story',p:'How does underfunding affect your students, your job or your family? Kyle Stern reads every story before it goes on the site.',who:'Your name or role (for example, 3rd grade teacher, parent, bus driver)',dist:'School district',story:'Your story',ok:'I give permission to post this story on this site with the name or role I wrote above.',send:'Send',n:'Your story is sent privately and is not posted until it is reviewed.',thx:'Thank you. Your story was received.',err:'Sorry, it could not be sent. Please try again later.',off:'Story sharing will be available soon.',subj:'Story for the Fund Illinois Schools site'};
  if(!FORM_KEY){sf.innerHTML=`<div class="sform"><b style="font-size:19px">${L.h}</b><p style="margin:4px 0 0">${L.off}</p></div>`;}else{
  sf.innerHTML=`<form class="sform" id="sfm"><b style="font-size:19px">${L.h}</b><p style="margin:4px 0 0">${L.p}</p>
  <label for="sfw">${L.who}</label><input type="text" id="sfw" required maxlength="120">
  <label for="sfd">${L.dist}</label><input type="text" id="sfd" value="${esc(pre)}" maxlength="120">
  <label for="sft">${L.story}</label><textarea id="sft" rows="6" required maxlength="3000"></textarea>
  <label class="chk"><input type="checkbox" id="sfo" required> <span>${L.ok}</span></label>
  <button type="submit">${L.send}</button><p class="note">${L.n}</p></form>`;
  sf.querySelector('form').onsubmit=e=>{e.preventDefault();const v=id=>document.getElementById(id).value.trim();
    const body=`${L.who}: ${v('sfw')}\n${L.dist}: ${v('sfd')}\n\n${v('sft')}\n\n${ES?'Permiso para publicar: sí':'Permission to post: yes'}`;
    send(L.subj,body,e.target,L);};}}
// error reports (about.html)
document.querySelectorAll('[data-contact]').forEach(a=>{if(!FORM_KEY){a.remove();return;}
  const C={h:'Report an error',q:'What looks wrong? Include the page and what you expected to see.',send:'Send',thx:'Thank you. Your report was received.',err:'Sorry, it could not be sent. Please try again later.'};
  const f=document.createElement('form');f.className='sform';f.innerHTML=`<label for="cfq">${C.q}</label><textarea id="cfq" rows="4" required maxlength="3000"></textarea><button type="submit">${C.send}</button>`;
  f.onsubmit=e=>{e.preventDefault();send(a.dataset.contact,document.getElementById('cfq').value.trim()+'\n\nPage: '+location.href,f,C);};a.replaceWith(f);});
function send(subject,message,form,L){const b=form.querySelector('button');b.disabled=true;
  fetch('https://api.web3forms.com/submit',{method:'POST',headers:{'Content-Type':'application/json',Accept:'application/json'},body:JSON.stringify({access_key:FORM_KEY,subject,from_name:'Fund Illinois Schools site',message})})
  .then(r=>r.json()).then(j=>{if(!j.success)throw 0;form.innerHTML=`<p class="ok">${L.thx}</p>`;}).catch(()=>{b.disabled=false;form.insertAdjacentHTML('beforeend',`<p class="note">${L.err}</p>`);});}
// fit the 8-item menu on one line on laptop screens
try{const st=document.createElement('style');st.textContent='@media(min-width:901px) and (max-width:1700px){.topnav .links a{padding:0 9px;font-size:14px}.topnav .tn{gap:8px;padding-left:max(2vw,16px);padding-right:max(2vw,16px)}}@media(min-width:901px){.topnav.tnwrap .tn{flex-wrap:wrap;row-gap:2px;padding-top:8px;padding-bottom:6px}.topnav.tnwrap .links{margin-left:0;width:100%;flex-wrap:wrap;overflow:visible}}';document.head.appendChild(st);}catch(e){}
try{const fitNav=()=>{const n=document.querySelector('.topnav'),l=n&&n.querySelector('.links');if(!l)return;n.classList.remove('tnwrap');if(innerWidth>900&&l.scrollWidth>l.clientWidth+1)n.classList.add('tnwrap');};addEventListener('resize',fitNav);if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',fitNav);else fitNav();addEventListener('load',fitNav);if(document.fonts)document.fonts.ready.then(fitNav);}catch(e){}
// site-wide polish: mobile menu, headline color, focus rings, skip link, "On this page" links, back-to-top
try{
const P=/(factsheet|congress-sheet)\.html/.test(location.pathname);
const st2=document.createElement('style');st2.textContent=`
:root{--brand:light-dark(#6a3fb5,#c8a6ff)}
html{scroll-behavior:smooth}[id]{scroll-margin-top:84px}
.brandh1 h1{color:var(--brand);letter-spacing:-.01em}
a:focus-visible,button:focus-visible,input:focus-visible,select:focus-visible,textarea:focus-visible,summary:focus-visible{outline:3px solid var(--brand);outline-offset:2px;border-radius:6px}
.skip{position:absolute;left:-9999px;top:8px;z-index:100;background:var(--ink,#14171c);color:var(--bg,#fff);padding:10px 14px;border-radius:10px;font-weight:700;text-decoration:none}.skip:focus{left:12px}
.menubtn{display:none}
@media(max-width:900px){
 .topnav{position:sticky!important;top:0}
 .topnav .tn{flex-wrap:nowrap!important;padding-top:6px!important;padding-bottom:6px!important;min-height:54px}
 .menubtn{display:inline-flex;align-items:center;gap:6px;margin-left:auto;min-height:40px;padding:0 14px;border-radius:999px;border:1px solid var(--line,#ddd);background:var(--card,#f6f6f6);color:var(--ink,#14171c);font:700 15px/1 inherit;font-family:inherit;cursor:pointer}
 .menubtn svg{width:18px;height:18px}
 .topnav .links{display:none!important}
 .topnav.open .tn{flex-wrap:wrap!important}
 .topnav.open .links{display:grid!important;grid-template-columns:1fr 1fr;gap:6px!important;width:100%!important;margin:6px 0 4px!important;overflow:visible!important}
 .topnav.open .links a{justify-content:center;text-align:center;white-space:normal;min-height:44px;padding:6px 10px!important}
}
.otp{margin:18px 0 22px;padding:14px 16px;border:1px solid var(--line,#ddd);border-radius:14px;background:var(--card,#f6f6f6)}
.otp b{display:block;font-size:13px;text-transform:uppercase;letter-spacing:.06em;color:var(--mute,#666);margin:0 0 8px}
.otp ul{list-style:none;margin:0;padding:0;display:flex;flex-wrap:wrap;gap:6px}
.otp a{display:inline-flex;align-items:center;min-height:34px;padding:4px 12px;border-radius:999px;background:var(--bg,#fff);border:1px solid var(--line,#ddd);color:var(--ink,#14171c);text-decoration:none;font-size:14px;font-weight:600}
.otp a:hover{border-color:var(--brand)}
.totop{position:fixed;right:16px;bottom:16px;z-index:55;min-height:44px;padding:0 16px;border-radius:999px;border:0;background:var(--brand);color:#fff;font:700 14px/1 inherit;font-family:inherit;box-shadow:0 4px 14px rgba(0,0,0,.18);cursor:pointer;opacity:0;pointer-events:none;transition:opacity .2s}
.totop.on{opacity:1;pointer-events:auto}
.tscroll{overflow-x:auto;max-width:100%;-webkit-overflow-scrolling:touch}
@media print{.otp,.totop,.skip,.menubtn{display:none!important}}`;document.head.appendChild(st2);
if(!P)document.documentElement.classList.add('brandh1');
const nav=document.querySelector('.topnav'),tn=nav&&nav.querySelector('.tn'),links=nav&&nav.querySelector('.links');
if(tn&&links){if(!links.id)links.id='sitelinks';const cur=links.querySelector('[aria-current=page]');
 const b=document.createElement('button');b.type='button';b.className='menubtn';b.setAttribute('aria-expanded','false');b.setAttribute('aria-controls',links.id);
 b.innerHTML='<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" aria-hidden="true"><path d="M4 7h16M4 12h16M4 17h16"/></svg><span>'+(ES?'Menú':'Menu')+'</span>';
 b.onclick=()=>{const o=nav.classList.toggle('open');b.setAttribute('aria-expanded',o);};
 links.before(b);links.addEventListener('click',e=>{if(e.target.closest('a'))nav.classList.remove('open');});}
const h1=document.querySelector('h1');
if(h1&&!P){if(!h1.id)h1.id='content';h1.tabIndex=-1;const sk=document.createElement('a');sk.className='skip';sk.href='#'+h1.id;sk.textContent=ES?'Saltar al contenido':'Skip to content';document.body.prepend(sk);}
const hs=[...document.querySelectorAll('main h2, .wrap h2, article h2, body > section h2')].filter(h=>!h.closest('.sitefoot,.topnav,#panel,.otp'));
const H2=hs.length?hs:[...document.querySelectorAll('h2')].filter(h=>!h.closest('.sitefoot,.topnav,#panel'));
if(!P&&H2.length>=6&&!document.getElementById('panel')){
 const slug=t=>t.toLowerCase().replace(/[’']/g,'').replace(/[^a-z0-9]+/g,'-').replace(/^-|-$/g,'').slice(0,48);
 const items=H2.map(h=>{if(!h.id)h.id=slug(h.textContent)||('s'+Math.random().toString(36).slice(2,7));return `<li><a href="#${h.id}">${esc(h.textContent.replace(/^\d+\.\s*/,''))}</a></li>`;}).join('');
 const box=document.createElement('nav');box.className='otp';box.setAttribute('aria-label',ES?'En esta página':'On this page');
 box.innerHTML=`<b>${ES?'En esta página':'On this page'}</b><ul>${items}</ul>`;H2[0].before(box);}
const wrapT=()=>document.querySelectorAll('table').forEach(t=>{if(t.parentElement.classList.contains('tscroll')||t.closest('.tscroll'))return;if(t.getBoundingClientRect().right>document.documentElement.clientWidth+.5||t.scrollWidth>t.parentElement.clientWidth+1){const d=document.createElement('div');d.className='tscroll';t.before(d);d.appendChild(t);}});
if(!P){wrapT();addEventListener('load',wrapT);setTimeout(wrapT,2500);}
if(!P&&document.documentElement.scrollHeight>3*innerHeight){const t=document.createElement('button');t.type='button';t.className='totop';t.textContent=ES?'↑ Arriba':'↑ Top';
 t.onclick=()=>{scrollTo({top:0});(document.getElementById('content')||document.body).focus({preventScroll:true});};document.body.appendChild(t);
 const on=()=>t.classList.toggle('on',scrollY>1200);addEventListener('scroll',on,{passive:true});on();}
}catch(e){}
// back link: return to the legislator page when that is where the reader came from
try{const b=document.querySelector('a.back');if(b&&new URLSearchParams(location.search).get('for')!=='district'&&/\/legislators\.html/.test(document.referrer)){b.href='legislators.html';b.textContent='← Back to For legislators';}}catch(e){}
// visitor counter
if(GOATCOUNTER){const s=document.createElement('script');s.async=true;s.src='https://gc.zgo.at/count.js';s.dataset.goatcounter='https://'+GOATCOUNTER+'.goatcounter.com/count';document.head.appendChild(s);}
})();
