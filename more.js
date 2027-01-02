/* more.js — extra evidence on the district and legislator pages (index.html, legislators.html).
   Adds: progress since Evidence-Based Funding began, unfilled positions, the district as a local employer,
   local school tax referenda, a "kindergartner" timeline line, statewide "not just Chicago" numbers,
   and extra totals for each legislator. Reuses data the Contract Finder site publishes on the same
   GitHub Pages site (../il-district-contracts/data/), so it updates when that site updates. */
(function(){
const CF='../il-district-contracts/data/';
const J=f=>fetch(CF+f+'?v='+Math.floor(Date.now()/36e5)).then(r=>r.ok?r.json():null).catch(()=>null);
const M={};let P=null;
const X=()=>window.MX?window.MX():{};   // the page's own data and helpers (exposed by index.html / legislators.html)
const money=n=>X().money(n),esc=s=>X().esc(s),ebfOf=id=>X().ebfOf?X().ebfOf(id):null,stOf=id=>X().stOf?X().stOf(id):null;
window.moreLoad=()=>P||(P=Promise.all(['ebf_hist.json','rc_history.json','unfilled.json','reportcard.json','referenda.json'].map(J).concat(['referenda_recent.json','millionaire_2024.json','ebf_pop.json','imrf_tiers.json','fp_history.json','trs_tiers.json','idea_gap.json','title1_gap.json'].map(f=>fetch('data/'+f+'?v='+Math.floor(Date.now()/36e5)).then(r=>r.ok?r.json():null).catch(()=>null))))
  .then(([eh,rh,un,rc,rf,rr,mt,ep,im,fp,tr,ig,t1])=>{Object.assign(M,{eh,rh,un,rc,rf,rr,mt,ep,im,fp,tr,ig,t1,ok:true});return M;}));
const css=document.createElement('style');
css.textContent=`.moreb{margin:14px 0 4px;padding:12px 14px;border-radius:12px;border:1px solid var(--line);background:var(--card)}
.moreb>b{display:block;font-size:16px;margin-bottom:4px}.moreb p{margin:6px 0 0;line-height:1.45}.moreb .src{font-size:12px;color:var(--mute)}
.moreb ul{margin:6px 0 0;padding-left:20px}.moreb li{margin:3px 0}
.kg{margin:8px 0 0;padding:8px 12px;border-left:4px solid var(--r,#c9473d);background:light-dark(#fdf1ef,#2a1714);border-radius:6px;line-height:1.45}
.njc table{width:100%;border-collapse:collapse;font-size:14px;margin-top:6px}.njc th,.njc td{padding:5px 6px;border-bottom:1px solid var(--line);text-align:left}.njc td.n,.njc th.n{text-align:right}`;
document.head.appendChild(css);
const ord=n=>n+(n%100>=11&&n%100<=13?'th':['th','st','nd','rd'][n%10]||'th');
const N=n=>Math.round(n).toLocaleString('en-US');
const key=(T,id)=>{if(!T)return null;if(T[id])return id;const E=X().EBFP,p=E&&E[id];return p&&T[p]?p:null;};
const idx=(T,name)=>T&&T.k?T.k.indexOf(name):-1;

/* "A child starting kindergarten this fall …" — y is fsRun's year count (FY 2027 + y; 0 = already at 90%; -1 = after FY 2067) */
window.kgLine=(y,who)=>{if(y===0||y==null)return '';
  if(y<0||y>12)return `<p class="kg">A child starting kindergarten this fall (class of 2039) will <b>graduate from high school before ${who} reach${/schools|districts/.test(who)?'':'es'} 90% of full funding</b> at today's pace of $350 million a year.</p>`;
  return `<p class="kg">A child starting kindergarten this fall will be in <b>${ord(y)} grade</b> by the time ${who} reach${/schools|districts/.test(who)?'':'es'} 90% of full funding at today's pace of $350 million a year.</p>`;};

/* ---------- cost of waiting: students who pass through before 90% ---------- */
const GSPAN={U:13,E:9,H:4};
let E2ID=null;
const rnd=n=>n>=1000?Math.round(n/100)*100:n>=100?Math.round(n/10)*10:Math.round(n);
function waitN(rows,k){const R=M.rc,{EBF}=X();if(!R||!R.d||!EBF)return null;if(!E2ID){E2ID={};for(const [id,e] of Object.entries(EBF))if(!E2ID[e[0]])E2ID[e[0]]=id;}
  const ie=idx(R,'enr');let n=0,more=false,maxy=0;
  for(const r of rows){const y0=r[k];if(y0===0||y0==null)continue;const y=y0<0?41:y0;if(y0<0)more=true;maxy=Math.max(maxy,y);
    const id=E2ID[r.e[0]],kk=id&&key(R.d,id);const en=kk?R.d[kk][ie]:null;if(!(en>0))continue;const gs=GSPAN[tyOf(r.e)]||13;
    n+=en*(r.w==null?1:r.w)*(1+(y-1)/gs);}
  return n>0?{n,more,maxy}:null;}
window.waitLine=(rows,FXv,who,live)=>{if(!M.ok)return '';const A=waitN(rows,'a');if(!A)return '';const B=FXv>350?waitN(rows,'b'):null;
  const cls=A.more?'more than 40':String(A.maxy);
  let t=`<p class="kg"><b>The cost of waiting:</b> at today's pace, ${A.more?'more than':'about'} <b>${rnd(A.n).toLocaleString()} students</b>${live?` who live here`:''} will go through ${/districts/.test(who)?'the schools in these districts':who.replace(/school district$/,'district')+"'s schools"} before ${/districts/.test(who)?'they reach':'it reaches'} 90% of full funding. That's <b>${cls} classes</b> of students who won't get those years back.`;
  if(B&&B.n<A.n&&!A.more)t+=` At <b>$${FXv>=1000?(FXv/1000)+' billion':FXv+' million'} a year</b>, about <b>${rnd(A.n-B.n).toLocaleString()} fewer students</b> would wait.`;
  return t+`</p>`;};

/* ---------- one school district ---------- */
function progress(id){const eh=M.eh,rh=M.rh;const x=ebfOf(id);if(!eh||!eh.y||!x)return '';
  const k=Object.values(eh.y).map(T=>key(T,id)).find(Boolean);if(!k)return '';
  const ys=Object.keys(eh.y).sort().filter(y=>eh.y[y][k]);if(!ys.length)return '';
  const f=eh.y[ys[0]][k];let tot=0;ys.forEach(y=>{const v=eh.y[y][k][2];if(v>0)tot+=v;});const e=x.e;
  const li=[`State funding level: <b>${Math.round(f[0]*100)}%</b> of adequacy in FY ${ys[0]} → <b>${Math.round(e[6]*100)}%</b> in ${X().FY}.`];
  if(tot>0)li.push(`New state money in the ${ys.length} years ISBE still posts: <b>${money(tot)}</b>. Each year's increase stays in the district's base after that.`);
  if(rh&&rh.y){const ry=Object.keys(rh.y).sort(),ie=idx(rh,'enr'),it=idx(rh,'tfte'),ip=idx(rh,'iepp');const rk=key(rh.y[ry[ry.length-1]],id);
    if(rk){const a=ry.find(y=>rh.y[y][rk]&&rh.y[y][rk][ie]>0&&rh.y[y][rk][it]>0),b=[...ry].reverse().find(y=>rh.y[y][rk]&&rh.y[y][rk][ie]>0&&rh.y[y][rk][it]>0);
      if(a&&b&&a!==b){const pa=rh.y[a][rk][ie]/rh.y[a][rk][it],pb=rh.y[b][rk][ie]/rh.y[b][rk][it];li.push(`Students per teacher: ${pa.toFixed(1)} in ${a} → <b>${pb.toFixed(1)}</b> in ${b}.`);}
      const c=ry.find(y=>rh.y[y][rk]&&rh.y[y][rk][ip]>0),d=[...ry].reverse().find(y=>rh.y[y][rk]&&rh.y[y][rk][ip]>0);
      if(c&&d&&c!==d)li.push(`Classroom (instructional) spending per student: $${N(rh.y[c][rk][ip])} in ${c} → <b>$${N(rh.y[d][rk][ip])}</b> in ${d}.`);}}
  const left=e[7]>0?` It is still <b>${money(e[7])} a year short</b> of what the state's own formula says its students need.`:'';
  return `<div class="moreb"><b>What state funding has done here so far</b><ul>${li.map(s=>`<li>${s}</li>`).join('')}</ul><p>${e[6]>f[0]+0.01?'The new money is making a difference.':'Rising costs have eaten up the yearly increases.'}${left}</p><p class="src">ISBE Evidence-Based Funding full calculations (years ISBE no longer posts are left out of the total); Illinois Report Card. Spending is not adjusted for inflation.</p></div>`;}
function vacancies(id){const U=M.un;const k=key(U&&U.d,id);if(!k)return '';const u=U.d[k];if(!(u.t>0||u.p>0||u.s>0))return '';
  const li=[];if(u.t>0)li.push(`<b>${N(u.t)}</b> teaching position${u.t>=1.5?'s':''}${u.sp>0?`, <b>${N(u.sp)} of them in special education</b>`:''}`);
  if(u.s>0)li.push(`<b>${N(u.s)}</b> school support position${u.s>=1.5?'s':''} (counselors, nurses, psychologists, social workers and others)`);
  if(u.p>0)li.push(`<b>${N(u.p)}</b> paraprofessional position${u.p>=1.5?'s':''}`);
  return `<div class="moreb"><b>Jobs the district couldn't fill</b><p>On Oct. 1 of the ${esc(U.sy||'')} school year this district reported, in full-time equivalents:</p><ul>${li.map(s=>`<li>${s}</li>`).join('')}</ul><p>These are jobs the district budgeted for and couldn't fill. They are separate from any shortfall below recommended staffing levels, which counts positions the district would need but can't afford to create in the first place.</p><p>Unfilled jobs mean larger classes, substitutes and students waiting for services. Competitive pay, which takes adequate funding, is how districts fill them.</p><p class="src"><a href="${esc(U.src||'https://www.isbe.net/Pages/Educator-Supply-and-Demand.aspx')}" target="_blank" rel="noopener">ISBE unfilled positions data</a></p></div>`;}
function employer(id){const s=stOf(id);if(!s||!(s[7]>0))return '';const R=M.rc;const k=key(R&&R.d,id);const sa=k?R.d[k][idx(R,'salt')]:null;
  const sup=[8,9,10,11].reduce((a,i)=>a+(s[i]>0?s[i]:0),0);const pay=sa>0?s[7]*sa:0;
  return `<div class="moreb"><b>A major local employer</b><p>This district employs about <b>${N(s[7])} teachers</b>${sup>=1?` and <b>${N(sup)}</b> counselors, nurses, psychologists and social workers`:''}, plus the support staff who run its buses, kitchens, offices and buildings.${pay?` Teacher salaries alone come to about <b>${money(pay)} a year</b>, paid to people who live, shop and pay taxes in the area.`:''} State school funding is local economic development.</p><p class="src">${X().STAFF?X().STAFF.y:''} Illinois Report Card (teacher FTE${sa?`, average teacher salary $${N(sa)}`:''}).</p></div>`;}
function referenda(id){const F=M.rf,RR=M.rr;const yrs=[];const src=[];
  const k=key(F&&F.d,id);if(k){const p=F.d[k].filter(x=>x[2]==='tax'&&x[4]==='pass');p.forEach(x=>yrs.push(x[0]));if(p.length)src.push(`<a href="${esc(F.src)}" target="_blank" rel="noopener">ISBE referendum results (2006–2016)</a>`);}
  const r=RR&&RR.d&&RR.d[id];if(r){r.forEach(x=>yrs.push(x[0]));[...new Set(r.map(x=>x[2]))].forEach(s=>src.push(`<a href="${esc(RR.src[s])}" target="_blank" rel="noopener">${esc(r.find(x=>x[2]===s)[1])} ${r.find(x=>x[2]===s)[0]} results</a>`));}
  if(!yrs.length)return '';const n=yrs.length,u=[...new Set(yrs)].sort();const yl=u.length>1?u.slice(0,-1).join(', ')+' and '+u[u.length-1]:u[0];
  return `<div class="moreb"><b>Local voters have stepped up for their schools</b><p>Voters in this district approved <b>${n} school tax increase${n>1?'s':''}</b> at the ballot box (${yl}). Residents are willing to pay for good schools. The state should pay its fair share too, so local property taxpayers don't have to carry the load alone.</p><p class="src">${src.join(' · ')}. Results since 2017 come from school board and administrator association roundups of county results.</p></div>`;}
/* ---------- 2024 millionaires tax advisory question, by county ---------- */
const ck=s=>String(s).toLowerCase().replace(/[^a-z]/g,'');
const pc=(y,n)=>Math.round(1000*y/(y+n))/10;
function mtBox(list,where){const T=M.mt;if(!T||!T.c)return '';const w={};let t=0;for(const [c,p] of list){const k=ck(c);if(!T.c[k]||!(p>0))continue;w[k]=(w[k]||0)+p;t+=p;}
  const cs=Object.entries(w).sort((a,b)=>b[1]-a[1]).filter(([k,p])=>p/t>=0.03).map(([k])=>T.c[k]);
  const yes=cs.filter(c=>c[1]>c[2]);
  const st=`In November 2024, Illinois voters said yes, <b>${pc(T.yes,T.no)}% to ${pc(T.no,T.yes)}%</b>, to an advisory question asking whether to add a 3% tax on income over $1 million, with the money dedicated to property tax relief. It won in <b>${T.cy} of Illinois' ${T.cn} counties</b>, urban, suburban and rural.`;
  const loc=yes.length?`<p>${cs.length===1?`Voters in <b>${esc(yes[0][0])} County</b>, where ${where} is, said yes with <b>${pc(yes[0][1],yes[0][2])}%</b>.`:`Counties covering ${where.replace(/^this/,'this')}'s schools that voted yes: ${yes.map(c=>`<b>${esc(c[0])}</b> ${pc(c[1],c[2])}%`).join(' · ')}.`}</p>`:'';
  return `<div class="moreb"><b>Voters back taxing millionaires to ease property taxes</b><p>${st}</p>${loc}<p>A fair tax on the highest incomes is a way to fund schools without putting more of the load on middle-class and working families.</p><p class="src"><a href="${esc(T.src)}" target="_blank" rel="noopener">${esc(T.srcname)}</a></p></div>`;}
/* ---------- hold harmless: districts at or above 90% never lose EBF ---------- */
const HH_SRC=`<p class="src"><a href="https://www.isbe.net/Documents/EBF-FAQ.pdf" target="_blank" rel="noopener">ISBE: EBF frequently asked questions</a> · <a href="https://www.isbe.net/Documents/EBF-Basics.pdf" target="_blank" rel="noopener">ISBE: EBF basics</a> · <a href="https://www.isbe.net/Lists/News/DispForm.aspx?ID=1594" target="_blank" rel="noopener">ISBE: FY 2027 allocations</a></p>`;
const HH_TXT=`Under the Evidence-Based Funding law's hold-harmless provision, the <b>Base Funding Minimum</b>, a district keeps every dollar of state EBF it received the year before, and new money is added on top. Districts at 90% to 100% of adequacy (Tier 3) get 0.9% of each year's new money and districts at 100% or more (Tier 4) get 0.1%. ISBE reports that every Illinois school district received more EBF in FY 2027 than in FY 2026.`;
function holdHarm(id){const x=ebfOf(id);if(!x||x.e[8]<3)return '';const e=x.e,{FY}=X();let slip='';
  const eh=M.eh;if(eh&&eh.y){const ys=Object.keys(eh.y).sort();const first=ys.map(y=>{const k=key(eh.y[y],id);return k?[y,eh.y[y][k]]:null;}).filter(Boolean);
    const pk=first.reduce((a,b)=>b[1][0]>a[1][0]?b:a,first[0]);if(pk&&pk[1][0]-e[6]>=0.01&&e[8]===3)slip=`<p>Rising costs moved this district from <b>${(pk[1][0]*100).toFixed(1)}%</b> of adequacy in FY ${pk[0]} to <b>${(e[6]*100).toFixed(1)}%</b> now, even as its funding grew. If it falls below 90%, it moves into Tier 2 and starts getting a much larger share of new money. A bigger EBF increase helps districts like this one too.</p>`;}
  return `<div class="moreb"><b>EBF never takes money away from this district</b><p>This district is at <b>${(e[6]*100).toFixed(1)}%</b> of adequacy (Tier ${e[8]}) and received <b>${money(e[9])}</b> in new state money in ${esc(FY)}. ${HH_TXT}</p><p class="kg"><b>For lawmakers:</b> voting to increase EBF costs this district nothing. It keeps all of the state money it gets now, receives a share of every increase, and EBF does not require it to raise local taxes. The extra money goes mostly to districts below 90% of adequacy.</p>${slip}${HH_SRC}</div>`;}
function millionaire(id){const x=ebfOf(id);if(!x)return '';return mtBox([[x.e[2],1]],'this district');}
window.moreMTLeg=(c,n)=>{const {LD}=X();const L=LD&&LD[c]&&LD[c][n];if(!L)return '';return mtBox(L.sds.filter(o=>o.x&&o.sd.t!=='S').map(o=>[o.x.e[2],o.p]),'this '+(c==='H'?'House':c==='S'?'Senate':'congressional')+' district');};
/* ---------- affordability: who pays for schools (Illinois Report Card) ---------- */
const tyOf=e=>{const c=String(e&&e[0]||'').slice(9,11);return ['16','17','13','15'].includes(c)?'H':['02','03','04','05'].includes(c)?'E':'U';};
const TYN={U:'unit',E:'elementary',H:'high school'};
let MED=null;
function medians(){if(MED)return MED;const R=M.rc,{EBF}=X();if(!R||!R.d||!EBF)return null;const it=idx(R,'taxr'),ie=idx(R,'eav');const A={};const seen=new Set();
  for(const [id,e] of Object.entries(EBF)){if(seen.has(e[0]))continue;seen.add(e[0]);const k=key(R.d,id);if(!k)continue;const r=R.d[k],t=tyOf(e);const a=A[t]=A[t]||{tx:[],ev:[]};if(r[it]>0)a.tx.push(r[it]);if(r[ie]>0)a.ev.push(r[ie]);}
  const md=v=>{if(!v.length)return null;v.sort((x,y)=>x-y);const m=v.length>>1;return v.length%2?v[m]:(v[m-1]+v[m])/2;};
  MED={};for(const t in A)MED[t]={tx:md(A[t].tx),ev:md(A[t].ev)};return MED;}
const SPLAN='https://www.isbe.net/ebfspendingplan';
const PTRG_TXT=`The formula's <b>Property Tax Relief Grant</b> lets high-tax districts lower their levies, with the state replacing that money so schools don't lose it. Lawmakers paused it in FY 2026 and restored about $47 million in FY 2027. Growing it would help more districts like these.`;
const AFF_SRC=y=>`<p class="src"><a href="https://www.illinoisreportcard.com/" target="_blank" rel="noopener">Illinois Report Card ${esc(y||'')}</a> (tax rate per $100 of equalized assessed value; revenue by source) · <a href="https://www.isbe.net/Documents/PTRG-PA-104-0435-PRP-Report.pdf" target="_blank" rel="noopener">ISBE: Property Tax Relief Grant report (2026)</a> · <a href="https://www.nprillinois.org/illinois/2026-06-01/schools-to-get-funding-increase-but-less-than-some-had-urged" target="_blank" rel="noopener">Capitol News Illinois on the FY 2027 budget</a> · <a href="https://www.nprillinois.org/education-desk/2026-07-09/as-illinois-enters-10th-year-under-evidence-based-funding-model-equity-remains-an-elusive-goal" target="_blank" rel="noopener">Capitol News Illinois tax-rate analysis (2026)</a></p>`;
function planBox(e,title){const P=M.ep;const p=P&&P.d&&e&&P.d[e[0]];const link=`<a href="${esc(P&&P.plan||SPLAN)}" target="_blank" rel="noopener"><b>Open ISBE's EBF Spending Plan dashboard</b></a>`;
  if(!p)return `<p>${link}: every district files a yearly EBF spending plan with ISBE. Choose the district by name in the dashboard to see how it plans to use its EBF money.</p>`;
  const [nm,tier,li,el,sp]=p;const rows=[];if(tier>0)rows.push(`<li>New state money (tier funding): <b>${money(tier)}</b></li>`);if(li>0)rows.push(`<li>For students from low-income families: <b>${money(li)}</b></li>`);if(el>0)rows.push(`<li>For English learners: <b>${money(el)}</b></li>`);if(sp>0)rows.push(`<li>For students with disabilities: <b>${money(sp)}</b></li>`);
  return `<div class="plan">${title?`<p><b>${esc(title)}</b></p>`:''}<p>In ${esc(P.fy)}, ISBE's formula assigned this district's state EBF money as follows:</p><ul style="margin:4px 0 6px 18px;padding:0">${rows.join('')}</ul><p>These are the amounts the formula sets aside for each group of students, not the district's own plan. <b>Check them against how the district says it will spend its EBF money:</b> ${link}, then choose <b>${esc(nm)}</b> (ID ${esc(e[0])}) in the Organizational Unit menu.</p><p><a href="plan-guide.html?id=${encodeURIComponent(e[0])}&n=${encodeURIComponent(nm)}&t=${encodeURIComponent(e[8]||'')}&from=${encodeURIComponent(location.pathname.split('/').pop()+location.hash)}"><b>Not sure how? Follow our step-by-step guide</b></a> (about two minutes).</p><p class="src"><a href="${esc(P.src)}" target="_blank" rel="noopener">${esc(P.srcname)}</a></p></div>`;}
window.moreSPick=(sel)=>{const out=document.getElementById(sel.dataset.out);if(!out)return;const {EBF}=X();const e=Object.values(EBF||{}).find(x=>x[0]===sel.value);out.innerHTML=sel.value&&e?planBox(e,''):'';};
let PSEQ=0;
const ASKK=`<p class="kg"><b>Questions about anything on this page?</b> Contact Kyle Stern, President of the West Suburban Teachers Union, Local 571 (IFT/AFT).</p>`;
function planPicker(L){const s=new Set(),a=[];for(const o of L.sds){const x=o.x;if(!x||s.has(x.e[0]))continue;s.add(x.e[0]);a.push({n:o.sd.name,e:x.e});}if(!a.length)return '';a.sort((p,q)=>p.n.localeCompare(q.n));const id='psel'+(++PSEQ);
  return `<div class="plan"><p><b>How does each school district plan to use its EBF money?</b> Pick one to see what ISBE's formula set aside for its students, with a link to check the district's own spending plan.</p><select data-out="${id}o" onchange="moreSPick(this)" style="max-width:100%;padding:6px;font-size:15px;margin:4px 0"><option value="">Choose a school district…</option>${a.map(r=>`<option value="${esc(r.e[0])}">${esc(r.n)}</option>`).join('')}</select><div id="${id}o"></div></div>`;}
const SPL=who=>`<p><a href="${SPLAN}" target="_blank" rel="noopener"><b>See how ${who} plans to spend its EBF money</b></a>: every district files a yearly EBF spending plan with ISBE. Open the dashboard on that page and choose the district by name.</p>`;
function afford(id){const R=M.rc,x=ebfOf(id),k=key(R&&R.d,id);if(!k||!x)return '';const r=R.d[k];const g=n=>{const i=idx(R,n);return i>=0?r[i]:null;};
  const tx=g('taxr'),ev=g('eav'),lp=g('lptp'),eb=g('ebfp');if(tx==null&&lp==null)return '';const t=tyOf(x.e),Md=(medians()||{})[t]||{};
  const L=[];if(lp!=null&&eb!=null)L.push(`Local property taxes pay <b>${lp.toFixed(1)}%</b> of this district's revenue; the state's EBF formula pays <b>${eb.toFixed(1)}%</b>.`);
  const hiTax=tx>0&&Md.tx&&tx>Md.tx,vHi=hiTax&&tx>=1.15*Md.tx,loW=ev>0&&Md.ev&&ev<Md.ev;
  if(tx>0&&Md.tx)L.push(`School tax rate: <b>$${tx.toFixed(2)}</b> per $100 of assessed value, ${hiTax?`<b>${Math.round(100*(tx/Md.tx-1))}% above</b>`:tx<Md.tx?'below':'equal to'} the median of $${Md.tx.toFixed(2)} for Illinois ${TYN[t]} districts.`);
  if(hiTax&&loW)L.push(`Homeowners here pay a higher rate on less property wealth: <b>${money(ev)}</b> of assessed value per student, compared with a median of ${money(Md.ev)}. Each dollar the schools raise locally costs residents more than it would in a wealthier district.`);
  return `<div class="moreb"><b>${lp>eb?'Property taxpayers carry most of the load here':'Who pays for this district\'s schools'}</b>${L.map(l=>`<p>${l}</p>`).join('')}<p>When the state doesn't pay its share, local boards have to lean on property taxes. Statewide, homeowners in the lowest-wealth districts pay school tax rates about double those in the wealthiest. Fully funding EBF could ease that pressure.</p>${vHi?`<p>${PTRG_TXT.replace('districts like these','districts like this one')}</p>`:''}${planBox(x.e,'How this district\'s EBF money is meant to be used')}${AFF_SRC(R.y)}</div>`;}
function hhList(L){const s=new Set(),a=[];for(const o of L.sds){const x=o.x;if(!x||s.has(x.e[0]))continue;s.add(x.e[0]);if(x.e[8]>=3)a.push({n:o.sd.name,e:x.e});}return a.sort((p,q)=>q.e[6]-p.e[6]);}
function hhLeg(L){const a=hhList(L);if(!a.length)return '';const n=a.length,{FY}=X();const tot=a.reduce((s,r)=>s+(r.e[9]||0),0);
  const li=a.slice(0,12).map(r=>`<li>${esc(r.n)}: ${(r.e[6]*100).toFixed(0)}% of adequacy (Tier ${r.e[8]})</li>`).join('');
  return `<div class="moreb"><b>Well-funded schools here won't lose a dollar</b><p><b>For lawmakers:</b> ${n} school district${n>1?'s':''} serving this district ${n>1?'are':'is'} already at or above 90% of adequacy. Voting to increase EBF costs ${n>1?'them':'it'} nothing. ${HH_TXT} Together ${n>1?'these districts':'it'} received <b>${money(tot)}</b> in new state money in ${esc(FY)}, and EBF does not require any district to raise local taxes.</p><ul style="margin:4px 0 6px 18px;padding:0">${li}</ul>${n>12?`<p class="meta">Plus ${n-12} more.</p>`:''}<p>The increase goes mostly to districts below 90%, including many in suburban Cook and the collar counties. A vote for EBF helps those students without taking anything from yours.</p>${HH_SRC}</div>`;}
window.moreHHPrint=(c,n)=>{const {LD}=X();const L=LD&&LD[c]&&LD[c][n];if(!L)return '';const a=hhList(L);if(!a.length)return '';
  return `<p><b>No school district loses money under EBF.</b> ${a.length} school district${a.length>1?'s':''} here ${a.length>1?'are':'is'} at or above 90% of adequacy. Under the law's hold-harmless rule (the Base Funding Minimum), ${a.length>1?'they keep':'it keeps'} all of last year's state money and still get${a.length>1?'':'s'} a share of every increase. Voting to increase EBF costs ${a.length>1?'them':'it'} nothing.</p>`;};
window.moreAffLeg=(c,n)=>{const {LD,SBY}=X();const L=LD&&LD[c]&&LD[c][n];const R=M.rc;if(!L||!R||!R.d)return '';const Md=medians()||{};
  let wl=0,lp=0,eb=0,cnt=0,hi=0;const il=idx(R,'lptp'),ie=idx(R,'ebfp'),it=idx(R,'taxr');
  let vh=0;for(const o of L.sds){const x=o.x;if(!x)continue;const k=key(R.d,o.sd.id);if(!k)continue;const r=R.d[k];cnt++;const m=(Md[tyOf(x.e)]||{}).tx;if(r[it]>0&&m&&r[it]>m){hi++;if(r[it]>=1.15*m)vh++;}
    if(o.sd.t!=='S'&&r[il]!=null&&r[ie]!=null&&o.p>0){wl+=o.p;lp+=r[il]*o.p;eb+=r[ie]*o.p;}}
  if(!cnt)return '';const who=c==='H'?'House':c==='S'?'Senate':'congressional';
  return `${hhLeg(L)}<div class="moreb"><b>Who pays for schools in this ${who} district</b>${wl?`<p>For the average resident here, local property taxes pay <b>${(lp/wl).toFixed(1)}%</b> of their school district's revenue and the state's EBF formula pays <b>${(eb/wl).toFixed(1)}%</b>.</p>`:''}${hi?`<p><b>${hi} of ${cnt}</b> school districts here have tax rates above the median for their type (unit, elementary or high school).</p>`:''}<p>When the state doesn't pay its share, local boards have to lean on property taxes. Statewide, homeowners in the lowest-wealth districts pay school tax rates about double those in the wealthiest. Fully funding EBF could ease that pressure.</p>${vh?`<p>${PTRG_TXT}</p>`:''}${planPicker(L)}${AFF_SRC(R.y)}</div>`;};
/* ---------- one district: headline staffing tiles ---------- */
function sdTiles(id){const {SBY}=X();const s=stOf(id);let sh=0;
  if(s){try{(staffGap(s)||[]).forEach(g=>{if(g.short>=0.5)sh+=g.short;});const T=teachGap(s,SBY&&SBY[id]||{});if(T&&T.short)sh+=T.short;}catch(e){}}
  const uk=key(M.un&&M.un.d,id),u=uk?M.un.d[uk]:null,un=u?(u.t||0):0,sp=u?(u.sp||0):0;
  if(!(sh>=1)&&!(un>0))return '';
  const box='background:var(--card,var(--bg,#f4f5f7));border-radius:10px;padding:10px 12px;font-size:13px;color:var(--mute,#555);line-height:1.35',big='display:block;font-size:24px;line-height:1.1;font-weight:800;font-variant-numeric:tabular-nums;margin-bottom:2px';
  const t=[];if(sh>=1)t.push(`<div style="${box}"><b style="${big};color:var(--r,#c0392b)">≈${N(sh)}</b>educators short of recommended levels in this district<br><small>positions it can't afford to create</small></div>`);
  t.push(`<div style="${box}"><b style="${big};color:var(--ink,#111)">${un>=1?'≈'+N(un):un>0?'<1':'0'}</b>unfilled teaching positions${sp>=1?`, ${N(sp)} in special education`:''}${u&&(u.p>=1||u.s>=1)?`; plus ${[u.p>=1?N(u.p)+' paraprofessional':'',u.s>=1?N(u.s)+' student support':''].filter(Boolean).join(' and ')} positions`:''}<br><small>budgeted jobs no one was hired for${M.un&&M.un.sy?` (${esc(M.un.sy)})`:''}</small></div>`);
  return `<div style="display:grid;grid-template-columns:1fr 1fr;gap:8px;margin:14px 0 4px">${t.join('')}</div>${sh>=1?`<p class="kg"><b>Why these two numbers are different:</b> "Unfilled positions" are jobs the district budgeted for and posted but couldn't fill. "Short of recommended levels" counts the teachers, counselors, nurses, psychologists and social workers it would need to meet the typical Illinois class load and national staffing guidelines but can't afford with current funding. A district can fill every job it can pay for and still be far short of what students need. Closing that gap takes funding, not just hiring.</p>`:''}`;}
/* ---------- IMRF Tier 1 vs Tier 2 support staff (IMRF FOIA2026-192) ---------- */
let IM0=null;
function imrfTier(id){const I=M.im,R=M.tr,x=ebfOf(id),{EBF}=X();if(!x||!EBF)return '';
  if(!IM0){IM0={};for(const [k,e] of Object.entries(EBF))if(!IM0[e[0]])IM0[e[0]]=k;}
  const k=IM0[x.e[0]],vi=k&&I&&I.d&&I.d[k],vt=k&&R&&R.d&&R.d[k];
  const ok=v=>v&&(v[0]+v[1])>0,pc=v=>Math.round(v[1]/(v[0]+v[1])*100),f=n=>n.toLocaleString();if(!ok(vi)&&!ok(vt))return '';
  const head=[ok(vt)?`${pc(vt)}% of teachers`:'',ok(vi)?`${pc(vi)}% of support staff`:''].filter(Boolean).join(' and ');
  let t='';
  if(ok(vt))t+=`<p><b>Teachers and other licensed staff (TRS):</b> ${f(vt[1])} of ${f(vt[0]+vt[1])} active members (<b>${pc(vt)}%</b>) are in Tier 2, and ${f(vt[0])} are in Tier 1. Statewide: ${pc(R.st)}%.</p>`;
  if(ok(vi))t+=`<p><b>Support staff (IMRF):</b> ${f(vi[1])} of ${f(vi[0]+vi[1])} active members (<b>${pc(vi)}%</b>) are in Tier 2, and ${f(vi[0])} are in Tier 1. Statewide: ${pc(I.tot)}%.</p>`;
  return `<div class="moreb"><b>Pensions: ${head} are in Tier 2</b>${t}<p>Anyone who joined TRS or IMRF since 2011 is in Tier 2. They must wait until 67 for a full pension, and their yearly increases grow by only half of inflation. <a href="pensions.html?s=imrf&for=district&sd=${encodeURIComponent(k)}#trstiers">Compare Tier 1 and Tier 2 →</a></p><p class="src">Sources: Teachers’ Retirement System, response to FOIA request W002721-122226 (active members as of Dec. 1, 2026); Illinois Municipal Retirement Fund, response to FOIA2026-192 (December 2026).</p></div>`;}
/* ---------- Federal special education (IDEA Part B) promise gap ---------- */
const IGM=n=>n>=1e9?'$'+(n/1e9).toFixed(2)+' billion':n>=1e6?'$'+(n/1e6).toFixed(1)+' million':'$'+(Math.round(n/1000)*1000).toLocaleString();
const IG_WHY=`When Congress passed the federal special education law in 1975, it promised to pay 40% of the average cost of educating each student with a disability. Today it pays about 10%. Districts must provide every service a student needs anyway, so the rest falls on state aid and local property taxes.`;
const IG_SRC=`<p class="src">Sources: ISBE, FY 2026 Final IDEA Part B Flow Through allocations (Oct. 28, 2025); Congressional Research Service, <i>The Individuals with Disabilities Education Act (IDEA) Funding: A Primer</i> (R44624, Feb. 2026), which puts federal funding at about 10.2% of the national average per-pupil cost, against the 40% promise. Estimate: Illinois’ grant scaled up to the 40% level, with the added money divided among districts the way federal law divides new IDEA money (85% by enrollment, 15% by low-income students).</p>`;
function igKey(id){const x=ebfOf(id),{EBF}=X();if(!x||!EBF)return null;if(!IM0){IM0={};for(const [k,e] of Object.entries(EBF))if(!IM0[e[0]])IM0[e[0]]=k;}return IM0[x.e[0]];}
const T1_WHY=`Title I is the federal money for schools with many students from low-income families. Congress’s own research service put the Title I shortfall at $35.9 billion for 2024–25, nearly twice the $18.4 billion Congress actually spends.`;
const T1_SRC=`<p class="src">Title I: ISBE, FY 2027 Title I, Part A final allocations; Congressional Research Service estimate of the national Title I funding gap ($35.9 billion for 2024–25), as cited by Sen. Mazie Hirono’s office. Estimate: this district’s allocation scaled up by the same ratio.</p>`;
function fedOf(k){const G=M.ig,T=M.t1;const iv=k&&G&&G.d&&G.d[k],tv=k&&T&&T.d&&T.d[k];return {ia:iv?iv[0]:0,ig:iv?iv[1]:0,ta:tv||0,tg:tv?Math.round(tv*T.ratio):0};}
function ideaBox(id){const k=igKey(id);if(!k)return '';const f=fedOf(k);if(!f.ig&&!f.tg)return '';
  return `<div class="moreb"><b>Washington’s unkept promises: about ${IGM(f.ig+f.tg)} short here each year</b>${f.ig?`<p><b>Special education:</b> ${IG_WHY} This district received <b>${IGM(f.ia)}</b> in federal special education (IDEA Part B) money for 2025–26. If Congress kept its 40% promise, it would receive roughly <b>${IGM(f.ig)} more</b> every year.</p>`:''}${f.tg?`<p><b>Title I:</b> ${T1_WHY} This district receives <b>${IGM(f.ta)}</b> in Title I money for 2026–27. Fully funded, it would receive roughly <b>${IGM(f.tg)} more</b>.</p>`:''}<p class="kg"><b>For members of Congress:</b> the IDEA Full Funding Act and the Keep Our PACT Act would put both programs on a path to full funding.</p>${IG_SRC}${f.tg?T1_SRC:''}</div>`;}
window.ideaCong=(r,SDC,SBY)=>{if(!r)return '';if(!M.ok){window.moreLoad&&window.moreLoad().then(()=>{const el=document.getElementById('ideasec');if(el&&!el.dataset.done){const h=window.ideaCong(r,SDC,SBY);if(h)el.outerHTML=h;}});return '<section class="fsec" id="ideasec"></section>';}if(!M.ig||!M.ig.d)return '';let gi=0,gt=0,list=[];
  if(r.c==='U'){gi=M.ig.lea;gt=M.t1?Math.round(Object.values(M.t1.d).reduce((a,b)=>a+b,0)*M.t1.ratio):0;}
  else{if(!SDC||!SBY)return '';
    for(const [id,a] of Object.entries(SDC)){const x=a.find(([n])=>n===r.n),sd=SBY[id];if(!x||!sd||!sd.pop)continue;const sh=Math.min(1,x[1]/sd.pop);if(sh<0.01)continue;const f=fedOf(igKey(id));if(!f.ig&&!f.tg)continue;gi+=f.ig*sh;gt+=f.tg*sh;list.push([sd.name,(f.ig+f.tg)*sh]);}}
  if(gi+gt<1)return '';list.sort((a,b)=>b[1]-a[1]);
  const top=list.slice(0,5).map(([n,g])=>`<li>${esc(n)}: about ${IGM(g)}</li>`).join('');
  const where=r.c==='U'?'Across Illinois school districts':'In the school districts this member represents';
  return `<section class="fsec" id="ideasec" data-done="1"><h3>Washington’s unkept promises to schools</h3><p class="fhead" style="margin:6px 0 10px">${where}, the federal government is about <b>${IGM(gi+gt)} a year</b> short of what it promised: about ${IGM(gi)} for special education and ${IGM(gt)} for Title I.</p><p><b>Special education:</b> ${IG_WHY}</p><p><b>Title I:</b> ${T1_WHY}</p>${top?`<p style="margin:8px 0 4px"><b>Largest shortfalls in this congressional district</b> (share of each school district’s residents who live here):</p><ul style="margin:0 0 8px">${top}</ul>`:''}<p>Bills that would close the gap: the IDEA Full Funding Act and the Keep Our PACT Act.</p><p><a href="congress-sheet.html?k=${encodeURIComponent(r.k||'')}">Print a one-page summary for this member of Congress →</a></p>${IG_SRC}${T1_SRC}</section>`;};
/* ---------- ISBE Financial Profile history (FY2014-2025) ---------- */
const FPD=v=>v>=3.54?['Financial Recognition','#2f6fb3']:v>=3.08?['Financial Review','#6a8fbf']:v>=2.62?['Financial Early Warning','#d08a2e']:['Financial Watch','#b0412e'];
function fpHist(id){const F=M.fp,x=ebfOf(id),{EBF}=X();if(!F||!F.d||!x||!EBF)return '';
  if(!IM0){IM0={};for(const [k,e] of Object.entries(EBF))if(!IM0[e[0]])IM0[e[0]]=k;}
  const h=F.d[IM0[x.e[0]]];if(!h)return '';const ys=Object.keys(h).sort();if(ys.length<2)return '';
  const last=ys[ys.length-1],L=FPD(h[last]),pre=h['2017'];const nr=ys.filter(y=>h[y]>=3.54).length,low=ys.filter(y=>h[y]<3.08).length;
  const strip=ys.map(y=>{const d=FPD(h[y]);return `<span title="FY ${y}: ${d[0]} (${h[y].toFixed(2)})" style="flex:1;display:flex;flex-direction:column;align-items:center;min-width:0"><span style="width:100%;height:14px;background:${d[1]};border-radius:3px"></span><span style="font-size:10px;color:var(--mute)">${y.slice(2)}</span></span>`;}).join('');
  let t=`<p>ISBE rated this district <b>${L[0]}</b> (${h[last].toFixed(2)} of 4) in FY ${last}`+(pre!=null?`, compared with <b>${FPD(pre)[0]}</b> (${pre.toFixed(2)}) in FY 2017, the year before Evidence-Based Funding began.`:'.')+` It earned the top rating in ${nr} of the ${ys.length} years shown.</p>`;
  if(h[last]<3.08)t+=`<p class="kg"><b>For lawmakers:</b> this district is in one of the state’s two lowest financial ratings. Statewide, the number of districts in those ratings fell from 65 in FY 2017 to 14 in FY 2022 as EBF money grew, then rose to 41 in FY 2025. <a href="why.html#fpwatch">See the trend →</a></p>`;
  return `<div class="moreb"><b>Financial health over time</b><div style="display:flex;gap:2px;margin:8px 0 2px" role="img" aria-label="Financial Profile ratings by fiscal year">${strip}</div><p class="src" style="margin:0"><span style="color:#2f6fb3">■</span> Recognition <span style="color:#6a8fbf">■</span> Review <span style="color:#d08a2e">■</span> Early Warning <span style="color:#b0412e">■</span> Watch</p>${t}<p class="src">Source: Illinois State Board of Education, School District Financial Profile score history, from each district’s audited Annual Financial Report. FY ${last} = the ${+last-1}–${String(last).slice(2)} school year.</p></div>`;}
window.moreSD=id=>{if(!M.ok)return '';const out=[];for(const f of [sdTiles,holdHarm,afford,ideaBox,progress,vacancies,imrfTier,fpHist,employer,referenda,millionaire]){try{out.push(f(id));}catch(e){console.error('more.js',f.name,e);}}return out.join('');};

/* ---------- one legislative district ---------- */
function legAgg(c,n){const {LD,SBY}=X();const L=LD&&LD[c]&&LD[c][n];if(!L)return null;const A={short:0,li:0,un:0,sp:0,tch:0,pay:0,news:0,lowStu:0};
  const R=M.rc,iLi=idx(R,'li'),iSa=idx(R,'salt');
  for(const o of L.sds){const x=o.x;if(!x)continue;const base=x.part&&SBY[x.pid]?SBY[x.pid].pop+o.sd.pop:o.sd.pop;const w=base>0?o.p/base:0;if(!(w>0))continue;
    const id=o.sd.id;const s=stOf(id);
    if(s){const G=staffGap(s)||[];G.forEach(g=>{if(g.short>=0.5)A.short+=g.short*w;});const T=teachGap(s,o.sd);if(T&&T.short)A.short+=T.short*w;if(s[7]>0)A.tch+=s[7]*w;
      const k=key(R&&R.d,id);const sa=k?R.d[k][iSa]:null;if(sa>0&&s[7]>0)A.pay+=s[7]*sa*w;const lp=k?R.d[k][iLi]:null;if(lp>0&&s[12]>0)A.li+=s[12]*lp/100*w;}
    const uk=key(M.un&&M.un.d,id);if(uk){const u=M.un.d[uk];A.un+=(u.t||0)*w;A.sp+=(u.sp||0)*w;}
    if(M.eh&&M.eh.y){for(const y in M.eh.y){const k=key(M.eh.y[y],id);const r=k&&M.eh.y[y][k];if(r&&r[2]>0)A.news+=r[2]*w;}}}
  return A;}
window.moreLeg=(c,n)=>{if(!M.ok)return '';let A;try{A=legAgg(c,n);}catch(e){return '';}if(!A)return '';
  const t=[];if(A.short>=1)t.push(`<div class="tile"><b style="color:var(--r)">≈${N(A.short)}</b>educators short of recommended levels in these schools<br><small>positions they can't afford to create</small></div>`);
  if(A.li>=1)t.push(`<div class="tile"><b>≈${N(A.li)}</b>students from low-income families</div>`);
  if(A.un>=1)t.push(`<div class="tile"><b>≈${N(A.un)}</b>unfilled teaching positions${A.sp>=1?`, ${N(A.sp)} in special education`:''}<br><small>budgeted jobs no one was hired for</small></div>`);
  if(A.tch>=1)t.push(`<div class="tile"><b>≈${N(A.tch)}</b>teachers employed${A.pay?` · ${money(A.pay)} a year in teacher pay, much of it spent locally`:''}</div>`);
  if(A.news>0)t.push(`<div class="tile"><b>${money(A.news)}</b>new state money since FY 2018 (years ISBE still posts) — progress worth continuing</div>`);
  if(!t.length)return moreAffLeg(c,n)+moreMTLeg(c,n)+ASKK;
  return `<h3 style="margin-top:14px">Students and educators in this district</h3><div class="tiles">${t.join('')}</div>${A.short>=1&&A.un>=1?`<p class="kg"><b>Why these two numbers are different:</b> "Unfilled positions" are jobs the school districts budgeted for and posted but couldn't fill. "Short of recommended levels" counts the teachers, counselors, nurses, psychologists and social workers these schools would need to meet the typical Illinois class load and national staffing guidelines but can't afford with current funding. A district can fill every job it can pay for and still be far short of what students need. Closing that gap takes funding, not just hiring.</p>`:''}<p class="meta" style="margin:4px 0 0">Each school district counts in proportion to how many of its residents live in this ${c==='H'?'House':'Senate'} district. Illinois Report Card; ISBE unfilled positions (${esc(M.un&&M.un.sy||'')}); ISBE Evidence-Based Funding.</p>${moreAffLeg(c,n)}${moreMTLeg(c,n)}${ASKK}`;};
window.moreLegPrint=(c,n)=>{if(!M.ok)return '';let A;try{A=legAgg(c,n);}catch(e){return '';}if(!A)return '';const d=[];
  if(A.short>=1)d.push(`<div><b>≈${N(A.short)}</b>educators short of recommended levels (positions schools can't afford to create)</div>`);
  if(A.li>=1)d.push(`<div><b>≈${N(A.li)}</b>students from low-income families</div>`);
  if(A.un>=1)d.push(`<div><b>≈${N(A.un)}</b>unfilled teaching positions (budgeted jobs not filled)${A.sp>=1?` (${N(A.sp)} special ed)`:''}</div>`);
  if(A.tch>=1)d.push(`<div><b>≈${N(A.tch)}</b>teachers${A.pay?` · ${money(A.pay)}/yr teacher pay`:''}</div>`);
  return (d.length?`<h2>Students and educators</h2><div class="ps-stats">${d.join('')}</div>`:'')+moreHHPrint(c,n)+`<p><b>Questions?</b> Contact Kyle Stern, President of the West Suburban Teachers Union, Local 571 (IFT/AFT).</p>`;};

/* ---------- statewide: it's not just Chicago ---------- */
window.moreState=()=>{const {EBF,CH,SBY,FY}=X();if(!EBF||!Object.keys(EBF).length||!CH||!CH.H||!CH.H.rep)return '';
  const seen=new Set(),R={},P={};const add=(T,k,e)=>{const r=T[k]=T[k]||{n:0,b:0,t1:0,gap:0};r.n++;if(e[6]<0.9)r.b++;if(e[8]===1)r.t1++;if(e[7]>0)r.gap+=e[7];};
  for(const [id,e] of Object.entries(EBF)){if(seen.has(e[0]))continue;seen.add(e[0]);const c=e[2];
    const reg=/CITY OF CHICAGO SCHOOL/i.test(e[1])?'Chicago Public Schools':c==='Cook'?'Suburban Cook County':['Dupage','Kane','Lake','Mchenry','Will'].includes(c)?'Collar counties (DuPage, Kane, Lake, McHenry, Will)':'Rest of Illinois (96 counties)';add(R,reg,e);
    const sd=SBY[id];if(sd&&sd.h&&sd.h.length){const h=sd.h.reduce((a,b)=>b[1]>a[1]?b:a)[0];const p=CH.H.rep[h]&&CH.H.rep[h].p;if(p)add(P,p,e);}}
  const order=['Rest of Illinois (96 counties)','Collar counties (DuPage, Kane, Lake, McHenry, Will)','Suburban Cook County','Chicago Public Schools'];
  const row=(k,r)=>`<tr><td>${esc(k)}</td><td class="n">${r.b} of ${r.n}</td><td class="n">${r.t1}</td><td class="n">${money(r.gap)}</td></tr>`;
  const pr=k=>P[k]?`<b>${P[k].b} of ${P[k].n}</b> school districts mostly represented by ${k==='R'?'Republicans':'Democrats'} in the House are below 90% (${P[k].t1} in Tier 1, the furthest behind)`:'';
  return `<div class="moreb njc"><b>Underfunding isn't just a Chicago problem</b><table><thead><tr><th>Region</th><th class="n">Below 90%</th><th class="n">Tier 1</th><th class="n">Adequacy gap</th></tr></thead><tbody>${order.filter(k=>R[k]).map(k=>row(k,R[k])).join('')}</tbody></table>
    <p>${[pr('R'),pr('D')].filter(Boolean).join('; ')}. Full funding helps rural, suburban and city students, in every party's districts. The formula itself was signed in 2017 by a Republican governor, Bruce Rauner, with votes from both parties.</p><p class="src">ISBE ${FY} Evidence-Based Funding. Each school district is counted once, under the House member who represents the most of its residents.</p></div>`;};
/* refresh once the Contract Finder data arrives */
function refresh(){try{if(typeof dynFill==='function')dynFill();const el=document.getElementById('legmore');if(el)el.innerHTML=moreLeg(el.dataset.c,+el.dataset.n);const fx=document.getElementById('fx');if(fx)fx.dispatchEvent(new Event('input'));}catch(e){}}
window.addEventListener('load',()=>moreLoad().then(refresh));
/* property-tax box: home value buttons */
window.hvSet=(v,id)=>{window.HOMEV=v;try{if(typeof fsSDRender==='function')fsSDRender(id);}catch(e){}};
})();
