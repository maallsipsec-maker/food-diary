// Riport nézet (#riport és a megosztó link): nyomtatható, orvosnak szánt dokumentum.
import {$,h,fmtDay,fmtTime,fmtDate,fmtStamp,fmtDelay,todayStr} from './util.js';
import {S,SEV,BRISTOL,showTags,phaseLabel,phaseStats,mealById,symDelay,delayText,relText,priorMeals,summaryData,topTags,hasTreat} from './model.js';
import {pct,ratio,FLAG,statRows} from './summary.js';
import {t,tv} from './i18n.js';

const tvs=(kind,list)=>(list||[]).map(x=>tv(kind,x)).join(', ');

function rtable(heads,rows,num,cls){
  num=num||[];
  return h('div',{class:'tablewrap'},h('table',{class:'rt '+(cls||'')},
    h('thead',null,h('tr',null,heads.map((x,i)=>h('th',{class:num.includes(i)?'n':null},x)))),
    h('tbody',null,rows.map(r=>h('tr',null,r.map((c,i)=>h('td',{class:num.includes(i)?'n':null},c)))))));
}
const priorText=priors=>(priors||[]).map(p=>fmtTime(new Date(p.at))+' '+p.food).join(', ');

// Tünet-események tábla "Étel" cellája
function mealDesc(m,priors){
  const al=tvs('alg',m.allergens), tr=tvs('alg',m.traces), tg=tvs('trig',m.triggers);
  const pTxt=priorText(priors);
  return [m.food,
    (al||tg||tr)?h('div',{class:'sm'},[al?t('rep.alg',{v:al}):'',tg?t('rep.trig',{v:tg}):'',tr?t('rep.trace',{v:tr}):''].filter(Boolean).join(' · ')):null,
    pTxt?h('div',{class:'sm'},t('rep.prior',{v:pTxt})):null];
}
// Teljes napló tábla egy sora
function logDesc(e){
  const note=e.notes?h('div',{class:'sm'},t('rep.note',{v:e.notes})):null;
  if(e.type==='stool') return [h('div',null,h('b',null,t('rep.stool')),showTags(e).join(', ')),note];
  if(e.type==='meal'){
    const al=tvs('alg',e.allergens), tr=tvs('alg',e.traces), tg=tvs('trig',e.triggers);
    return [
      h('div',null,h('b',null,t('rep.meal')),e.food,e.firstTime?t('rep.firstTime'):''),
      e.brand?h('div',{class:'sm'},t('rep.brand',{v:e.brand})):null,
      (e.amount||e.prep)?h('div',{class:'sm'},t('rep.amountPrep',{v:[e.amount,tv('prep',e.prep)].filter(Boolean).join(', ')})):null,
      al?h('div',{class:'sm'},t('rep.algs',{v:al})):null,
      e.source?h('div',{class:'sm'},t('rep.source',{v:tv('source',e.source)})):null,
      tg?h('div',{class:'sm'},t('rep.trigs',{v:tg})):null,
      tr?h('div',{class:'sm'},t('rep.trace',{v:tr})):null,
      note];
  }
  const rel=relText(e);
  return [
    h('div',null,h('b',null,t('rep.symptom',{sev:(SEV[e.severity]||'').toLowerCase()})),showTags(e).join(', ')),
    rel?h('div',{class:'sm'},rel):null,
    e.duration?h('div',{class:'sm'},t('rep.duration',{v:tv('dur',e.duration)})):null,
    e.action?h('div',{class:'sm'},t('rep.action',{v:e.action})):null,
    note];
}

const sec=(title,...kids)=>h('section',{class:'rep-sec'},h('h2',null,title),...kids);

function header(d){
  const dates=d.es.map(e=>new Date(e.at)).sort((a,b)=>a-b);
  const range=dates.length?fmtDate(dates[0])+' – '+fmtDate(dates[dates.length-1]):t('rep.noData');
  return [
    h('header',null,
      h('h1',null,t('rep.title')),
      h('p',{class:'rep-sub'},t('rep.sub')+(S.childName?' · '+S.childName:'')),
      h('dl',{class:'rep-meta'},
        h('div',null,h('dt',null,t('rep.period')),h('dd',null,range+(S.period?t('rep.period.last',{n:S.period}):t('rep.period.all')))),
        h('div',null,h('dt',null,t('rep.made')),h('dd',null,fmtDate(new Date()))),
        h('div',null,h('dt',null,t('rep.window')),h('dd',null,t('rep.windowVal',{h:S.win}))))),
    h('dl',{class:'rep-stats'},statRows(d)
      .map(([k,v])=>h('div',null,h('dt',null,k),h('dd',null,v))))];
}
function symptomEvents(d){
  const ev=[...d.syms].reverse().map(s=>{
    const m=s.mealId?mealById(s.mealId):null;
    const priors=priorMeals(s,m?m.id:null);
    const dm=symDelay(s), rel=dm===null?'—':dm<0?delayText(s):t('rep.since',{d:fmtDelay(dm)});
    const mealCell=m?mealDesc(m,priors):(priors.length?[h('div',{class:'sm'},t('rep.prior',{v:priorText(priors)}))]:'—');
    return [fmtStamp(new Date(s.at)),showTags(s).join(', '),SEV[s.severity]||'—',mealCell,rel,tv('dur',s.duration)||'—',
      [s.action,s.notes].filter(Boolean).join(' · ')||'—'];
  });
  return sec(t('rep.ev.title'),ev.length
    ?rtable(['at','sym','sev','food','since','dur','notes'].map(k=>t('rep.ev.'+k)),ev,[],'ev')
    :h('p',null,t('rep.ev.empty')));
}
// Szakaszok: mindegyik, a riport időszakától függetlenül (kevés van, és az összevetéshez kell az előzmény is)
function phaseSection(){
  if(!S.phases.length) return null;
  const fk=k=>fmtDate(new Date(k+'T00:00'));
  const rows=[], warns=[];
  for(const ph of [...S.phases].reverse()){
    const st=phaseStats(ph);
    rows.push([phaseLabel(ph),fk(ph.start)+' – '+(ph.end?fk(ph.end):t('phase.ongoing')),String(st.days),
      st.during.symDays+' / '+st.days+(st.during.syms?t('rep.ph.symCount',{n:st.during.syms}):''),
      st.before.symDays+' / '+st.days+(st.before.logged<st.days?t('rep.ph.fewLogged',{n:st.before.logged}):''),
      ph.notes||'—']);
    if(ph.kind==='elim'&&st.exposures.length) warns.push(h('p',{class:'sm'},t('rep.ph.exposures',{label:phaseLabel(ph),n:st.exposures.length,
      list:st.exposures.map(m=>fmtDate(new Date(m.at))+' '+m.food).join(', ')})));
  }
  return sec(t('rep.ph.title'),
    rtable(['phase','range','days','during','before','notes'].map(k=>t('rep.ph.col.'+k)),rows,[2]),
    ...warns,
    h('p',{class:'sm'},t('rep.ph.note')));
}
function stoolSection(d){
  if(!d.stools.length) return null;
  const dist=rtable(d.bristolDist.map((_,i)=>String(i+1)),[d.bristolDist.map(n=>n+'×')],[0,1,2,3,4,5,6],'bristol');
  const rows=[...d.stools].reverse().map(s=>[fmtStamp(new Date(s.at)),String(BRISTOL[s.bristol]).replace(/^\D*(?=\d)/,''),
    s.notes||'—']);
  return sec(t('rep.stool.title'),
    h('p',{class:'sm'},t('rep.stool.note')),
    dist, rtable(['at','form','notes'].map(k=>t('rep.stool.col.'+k)),rows));
}
function fullLog(d){
  const byDay=new Map();
  for(const e of [...d.es].reverse()){ const k=e.at.slice(0,10); if(!byDay.has(k)) byDay.set(k,[]); byDay.get(k).push(e); }
  const kids=[];
  for(const [k,es] of byDay) kids.push(h('h3',null,fmtDay(new Date(k+'T00:00'))),
    rtable([t('rep.log.col.time'),t('rep.log.col.entry')],es.map(e=>[fmtTime(new Date(e.at)),logDesc(e)]),[],'log'));
  return sec(t('rep.log.title'),...(kids.length?kids:[h('p',null,t('rep.log.empty'))]));
}

export function renderReport(){
  const root=$('#repDoc'); if(!root) return;
  root.replaceChildren();
  if(!S.loaded){ root.append(h('p',null,t('rep.loading'))); return; }
  const d=summaryData(), dAll=summaryData({exclTreat:false});   // dAll: listákhoz, kezelés napjaival együtt
  const tw=$('#rExclWrap'); if(tw) tw.hidden=!hasTreat();
  root.append(...header(d));
  const phases=phaseSection(); if(phases) root.append(phases);
  root.append(symptomEvents(dAll));
  if(d.skippedDays) root.append(h('p',{class:'sm'},t('rep.skipped',{n:d.skippedDays})));
  const baseNote=h('p',{class:'sm'},t('rep.baseNote',{p:pct(d.base),flag:FLAG()}));
  const row=x=>[x.control?h('i',null,x.name):x.name,ratio(x),x.flag?FLAG():''];
  const heads=col=>[t(col),t('rep.ratio'),''];
  root.append(sec(t('rep.alg.title'),d.algList.length
    ?rtable(heads('col.alg'),[...d.algList,...(d.algControl?[d.algControl]:[])].map(row),[1])
    :h('p',null,t('rep.alg.empty')),
    h('p',{class:'sm'},t('rep.alg.note')),baseNote));
  if(d.sourceList.length){
    root.append(sec(t('rep.src.title'),
      rtable(heads('col.source'),d.sourceList.map(row),[1])));
  }
  if(d.trigList.length){
    root.append(sec(t('rep.trig.title'),
      rtable(heads('col.trig'),d.trigList.map(row),[1])));
  }
  root.append(sec(t('rep.food.title'),d.foodList.length
    ?rtable(heads('col.food'),d.foodList.map(f=>{
      const top=topTags(f), r=row(f);
      r[0]=[f.name,top?h('div',{class:'sm'},top):null];
      return r;
    }),[1])
    :h('p',null,t('sum.emptyMeals'))));
  const stool=stoolSection(dAll); if(stool) root.append(stool);
  root.append(fullLog(dAll));
  root.append(h('p',{class:'rep-note'},t('rep.footer')));
}

export function printReport(){
  const old=document.title;
  document.title=t('rep.printTitle',{d:todayStr()});
  window.addEventListener('afterprint',()=>{ document.title=old; },{once:true});
  window.print();
}
