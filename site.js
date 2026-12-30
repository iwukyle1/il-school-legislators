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
try{const st=document.createElement('style');st.textContent='@media(min-width:901px) and (max-width:1440px){.topnav .links a{padding:0 9px;font-size:14px}.topnav .tn{gap:8px}}';document.head.appendChild(st);}catch(e){}
// back link: return to the legislator page when that is where the reader came from
try{const b=document.querySelector('a.back');if(b&&new URLSearchParams(location.search).get('for')!=='district'&&/\/legislators\.html/.test(document.referrer)){b.href='legislators.html';b.textContent='← Back to For legislators';}}catch(e){}
// visitor counter
if(GOATCOUNTER){const s=document.createElement('script');s.async=true;s.src='https://gc.zgo.at/count.js';s.dataset.goatcounter='https://'+GOATCOUNTER+'.goatcounter.com/count';document.head.appendChild(s);}
})();
