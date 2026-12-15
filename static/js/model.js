// Adatmodell: konstansok, közös állapot, tünet–étkezés kapcsolat és az összesítő számítása.
// Nincs benne DOM-kezelés; a napló, az összesítő és a riport is innen számol.
import {fmtDelay,dateStr,todayStr} from './util.js';
import {t,tv,locale} from './i18n.js';

// Tárolt értékek: magyarul maradnak az adatbázisban (és a csoportnevek is), megjelenítéskor tv() fordítja (i18n.js).
export const TAGS=[
  {g:'Bőr',items:['Csalánkiütés','Kiütés, vörös foltok','Viszketés','Ekcéma fellángolása','Szájkörüli pír']},
  {g:'Emésztés',items:['Hányinger','Hányás','Hasfájás','Hasmenés','Puffadás','Véres vagy nyálkás széklet']},
  {g:'Légutak, szem',items:['Orrfolyás, tüsszögés','Köhögés','Szemviszketés, könnyezés']},
  {g:'Egyéb',items:['Fejfájás','Nyugtalanság, sírás']},
  {g:'Azonnali ellátást igényel',danger:true,items:['Légzési nehézség','Arc-, ajak- vagy nyelvduzzanat','Ismétlődő hányás','Elájulás, nagyon aluszékony']}
];
// Szótárból: SEV[2] -> 'Közepes'; nem létező fokozatra undefined
const labels=(prefix,keys)=>new Proxy({},{get:(_,k)=>keys.includes(String(k))?t(prefix+k):undefined});
export const SEV=labels('sev.',['1','2','3']);
// Bristol-skála. Csak a kóros állag (1–2 székrekedés, 5–7 hasmenés felé) számít tünetnek; a 3–4 normál, csak naplózódik.
export const BRISTOL=labels('bristol.',['1','2','3','4','5','6','7']);
export const bristolAbnormal=b=>!!b&&(b<=2||b>=5);
// A server.py-ban ugyanez a három lista van (ALLERGENS, TRIGGERS, SOURCES): ha itt módosul, ott is kell.
export const ALLERGENS=['Glutén','Rákfélék','Tojás','Hal','Földimogyoró','Szója','Tej','Diófélék','Zeller','Mustár','Szezámmag','Szulfit','Csillagfürt','Puhatestűek'];
export const TRIGGERS=['Hagyma / fokhagyma','Magas hisztamin / hosszú főzés','Zsíros / olajban sült','Tejföl / laktóz','Cukros / édes','Fűszeres / csípős','Savas / paradicsomos','Koffein / kakaó'];
// Az étel eredete (egy választható). Menzán, étteremben az összetevők gyakran ismeretlenek.
export const SOURCES=['Házi','Ipari konyha / étterem','Kényelmi étel (bolti, kész)'];
export const NO_SOURCE='Nincs megadva';   // belső kulcs; megjelenítve: t('sum.noSource')
// Ennyi előfordulás alatt semmit nem emel ki (egy-két eset véletlen is lehet).
export const MIN_N=5;
// Wilson-féle 95%-os alsó határ: a hit/n arány legkisebb még valószínű értéke.
// Kevés esetnél ez jóval az arány alatt van, így a kis minta magától óvatosabb lesz.
export function wilsonLow(hit,n,z=1.96){
  if(!n) return 0;
  const p=hit/n, z2=z*z;
  return (p+z2/(2*n)-z*Math.sqrt(p*(1-p)/n+z2/(4*n*n)))/(1+z2/n);
}

// Megosztó link token (/r/<token>), ha az oldalt így nyitották meg; különben ''.
export const SHARE=(location.pathname.match(/^\/r\/([A-Za-z0-9_-]{43})$/)||[])[1]||'';

// Az egész alkalmazás közös állapota.
export const S={
  all:[], entries:[], loaded:false, me:'', canWrite:true,   // all: minden bejegyzés; entries: a kiválasztott profilé
  profiles:[], profile:'', childName:'',                     // gyerekprofilok, kiválasztott profil id-je és neve
  allPhases:[], phases:[],                                   // eliminációs/visszavezetési szakaszok (összes / a profilé)
  tab:'naplo', filter:'all',                     // nézet, napló szűrő
  dayOpen:new Map(), allDays:false,              // napló: kézzel nyitott/csukott napok; minden nap nyitva
  period:14, win:6,                              // összesítő: időszak (nap, 0 = mind), időablak (óra)
  exclTreat:true,                                // kezelési szakasz napjai kimaradnak az összesítő számításaiból
  editing:null, mode:'meal', saving:false, relTouched:false, pendingDelete:null,   // űrlap, törlés
};

/* ---------- tünet ↔ étkezés ---------- */
// Bejegyzéstípusok: 'meal' (étkezés), 'symptom' (tünet), 'stool' (széklet, Bristol 1–7).
// Statisztikához: a tünet címkéi; székletnél csak a kóros állag
export const symTags=s=>s.type==='stool'
  ?(bristolAbnormal(s.bristol)?[BRISTOL[s.bristol]]:[])
  :[...(s.tags||[]).map(x=>tv('tag',x)),...(s.other?[s.other]:[])];
// Megjelenítéshez: székletnél a normál állag is
export const showTags=s=>s.type==='stool'?[BRISTOL[s.bristol]||'']:symTags(s);
// Tünetnek számít-e: minden tünet, és a kóros széklet
export const isSymptom=e=>e.type==='symptom'||(e.type==='stool'&&bristolAbnormal(e.bristol));
export const mealById=id=>S.entries.find(e=>e.id===id&&e.type==='meal');
// A tünethez megjelölt étkezés, de csak ha létezik és nem a tünet után volt (az ilyen jelölés elírás, nem ok).
export const validLink=s=>{ const m=s.mealId?mealById(s.mealId):null; return m&&m.at<=s.at?m:null; };

// Percben: a megjelölt étkezés aktuális idejéből számol (utólagos javítás után is helyes);
// ha az étkezést törölték, a mentéskor eltárolt értéket használja.
export function symDelay(s){
  const m=s.mealId?mealById(s.mealId):null;
  if(m) return Math.round((new Date(s.at)-new Date(m.at))/6e4);
  return typeof s.delayMin==='number'?s.delayMin:null;
}
export function delayText(s){
  const dm=symDelay(s);
  if(dm===null) return '';
  if(dm<0) return t('delay.negative');
  return t('delay.after',{d:fmtDelay(dm)});
}
// "kb. 40 perc az evés után (Joghurt)" – a napló és a riport ezt írja ki
export function relText(s){
  const m=s.mealId?mealById(s.mealId):null, dtx=delayText(s);
  return dtx?dtx+(m&&symDelay(s)>=0?' ('+m.food+')':''):'';
}
// A tünet előtti 4 órában evett étkezések (a megjelölt kivételével), időrendben.
export function priorMeals(s,excludeId){
  const st=new Date(s.at).getTime();
  return S.entries.filter(e=>e.type==='meal'&&e.id!==excludeId)
    .filter(m=>{ const diff=st-new Date(m.at).getTime(); return diff>0&&diff<=4*36e5; })
    .sort((a,b)=>a.at.localeCompare(b.at));
}

/* ---------- összesítő számítás ---------- */
// Egy étkezéshez tartozó tünet: ha a tünetnél van érvényes (létező, nem későbbi) megjelölt étkezés, csak az;
// ha nincs, minden tünet, ami az étkezés után S.win órán belül jött.
// Minden sorhoz arányt is számol (hit/n), és összeveti az összes étkezés átlagával (base):
// csak az számít gyanúsnak, ami gyakrabban jár tünettel, mint egy átlagos étkezés.
// opt.exclTreat: felülírja S.exclTreat-et (a riport listáihoz a teljes időszak kell, kihagyás nélkül).
export function summaryData(opt={}){
  const excl=opt.exclTreat??S.exclTreat;
  const cutoff=S.period?Date.now()-S.period*864e5:0;
  const inPeriod=S.entries.filter(e=>new Date(e.at).getTime()>=cutoff);
  // Kezelés (pl. antibiotikum) alatt a tünetet a betegség vagy a gyógyszer is okozhatja: az ételek elemzéséből kimarad
  const skipped=excl?new Set(inPeriod.map(e=>e.at.slice(0,10)).filter(inTreat)):new Set();
  const es=inPeriod.filter(e=>!skipped.has(e.at.slice(0,10)));
  const meals=es.filter(e=>e.type==='meal'), syms=es.filter(isSymptom);
  const stools=es.filter(e=>e.type==='stool');
  const winMs=S.win*36e5;
  const foods=new Map(), algs=new Map(), trigs=new Map(), sources=new Map();
  const noAlg={name:t('sum.noAlg'),n:0,hit:0,control:true};
  let hitMeals=0;
  const count=(map,name,hit)=>{ let x=map.get(name); if(!x){ x={name,n:0,hit:0}; map.set(name,x); } x.n++; if(hit) x.hit++; };
  for(const m of meals){
    const key=m.food.trim().toLowerCase();
    let f=foods.get(key);
    if(!f){ f={name:m.food.trim(),n:0,hit:0,tags:new Map()}; foods.set(key,f); }
    f.n++;
    const mt=new Date(m.at).getTime();
    const linked=syms.filter(s=>{
      const lm=validLink(s);
      if(lm) return lm.id===m.id;
      const st=new Date(s.at).getTime();
      return st>=mt&&st-mt<=winMs;
    });
    const hit=linked.length>0;
    if(hit) hitMeals++;
    if(!(m.allergens||[]).length){ noAlg.n++; if(hit) noAlg.hit++; }
    for(const a of (m.allergens||[])) count(algs,a,hit);
    for(const tr of (m.triggers||[])) count(trigs,tr,hit);
    count(sources,m.source||NO_SOURCE,hit);
    if(linked.length){ f.hit++; for(const s of linked) for(const t of symTags(s)) f.tags.set(t,(f.tags.get(t)||0)+1); }
  }
  const base=meals.length?hitMeals/meals.length:0;
  // flag („érdemes figyelni”): legalább MIN_N eset, és a bizonytalansággal együtt is az átlag fölött van
  // (a Wilson-alsóhatár nagyobb az átlagnál). Ez feltevés, nem bizonyíték: sok tételt vet össze,
  // az összetevők együtt járnak, és az időablak a napszakot is méri.
  const rated=x=>{ x.rate=x.n?x.hit/x.n:0; x.lo=wilsonLow(x.hit,x.n); x.few=x.n<MIN_N; x.flag=!x.few&&x.lo>base; return x; };
  // Sorrend: előbb a legalább MIN_N esetes tételek az alsó határ szerint, utána a ritkák (1/1, 2/2) darabszám szerint
  const byHit=(a,b)=>((b.n>=MIN_N)-(a.n>=MIN_N))||(a.n>=MIN_N?b.lo-a.lo:b.n-a.n)||b.n-a.n||a.name.localeCompare(b.name,locale());
  // kind: a tárolt érték (x.value) megjelenített nevét a szótárból veszi (x.name)
  const list=(map,kind)=>[...map.values()].map(x=>{ x.value=x.name; if(kind) x.name=tv(kind,x.name); return rated(x); }).sort(byHit);
  const tagMap=new Map();
  for(const s of syms) for(const t of symTags(s)) tagMap.set(t,(tagMap.get(t)||0)+1);
  const bristolDist=[1,2,3,4,5,6,7].map(b=>stools.filter(s=>s.bristol===b).length);
  return {es,meals,syms,stools,bristolDist,base,hitMeals,skippedDays:skipped.size,excl,
    foodList:list(foods), algList:list(algs,'alg'), trigList:list(trigs,'trig'),
    sourceList:list(sources,'source').map(x=>{ if(x.value===NO_SOURCE){ x.control=true; x.name=t('sum.noSource'); } return x; }),
    algControl:noAlg.n?rated(noAlg):null,
    tagList:[...tagMap.entries()].sort((a,b)=>b[1]-a[1]),
    days:new Set(es.map(e=>e.at.slice(0,10))).size,
    symDays:new Set(syms.map(e=>e.at.slice(0,10))).size};
}
// Egy étel leggyakoribb 3 tünete, vesszővel
export const topTags=f=>[...f.tags.entries()].sort((a,b)=>b[1]-a[1]).slice(0,3).map(x=>x[0]).join(', ');

/* ---------- eliminációs / visszavezetési szakaszok ---------- */
// szakasz: {id, kind:'elim'|'reintro'|'treat', subject:'Tej', start:'2026-12-01', end:'' (= folyamatban), notes}
const KINDS=['elim','reintro','treat'];
export const phaseLabel=ph=>KINDS.includes(ph.kind)?t('phase.label.'+ph.kind,{s:ph.subject}):ph.subject;
export const phaseEnd=ph=>ph.end||todayStr();
const addDays=(key,n)=>{ const d=new Date(key+'T00:00'); d.setDate(d.getDate()+n); return dateStr(d); };
const dayDiff=(a,b)=>Math.round((new Date(b+'T00:00')-new Date(a+'T00:00'))/864e5);
// hányadik napja (1-től) a szakasznak az adott nap
export const phaseDay=(ph,key)=>dayDiff(ph.start,key)+1;
export const phasesOn=key=>S.phases.filter(ph=>ph.start<=key&&key<=phaseEnd(ph));
export const hasTreat=()=>S.phases.some(ph=>ph.kind==='treat');
// Az adott nap (YYYY-MM-DD) kezelési szakaszba esik-e
export function inTreat(key){ return S.phases.some(ph=>ph.kind==='treat'&&ph.start<=key&&key<=phaseEnd(ph)); }

function windowStats(from,to){
  const es=S.entries.filter(e=>{ const k=e.at.slice(0,10); return k>=from&&k<=to; });
  const syms=es.filter(isSymptom);
  return {logged:new Set(es.map(e=>e.at.slice(0,10))).size, symDays:new Set(syms.map(e=>e.at.slice(0,10))).size, syms:syms.length};
}
// Egy szakasz számai, összevetve az előtte lévő ugyanolyan hosszú időszakkal.
// Eliminációnál a "kihágás": a szakasz alatt olyan étkezés, amely tartalmazza (vagy nyomokban) a kerülendőt.
export function phaseStats(ph){
  const end=phaseEnd(ph), days=dayDiff(ph.start,end)+1;
  const during=windowStats(ph.start,end), before=windowStats(addDays(ph.start,-days),addDays(ph.start,-1));
  const subj=ph.subject.trim().toLowerCase();
  // allergén/nyomokban pontos egyezéssel; ételnév és összetevők szövegrészlettel (pl. „halszósz”)
  const hits=m=>(m.allergens||[]).some(a=>a.toLowerCase()===subj)||(m.traces||[]).some(a=>a.toLowerCase()===subj)
    ||m.food.toLowerCase().includes(subj)||(m.brand||'').toLowerCase().includes(subj);
  const exposures=S.entries.filter(e=>e.type==='meal'&&e.at.slice(0,10)>=ph.start&&e.at.slice(0,10)<=end&&hits(e))
    .sort((a,b)=>a.at.localeCompare(b.at));
  return {days,during,before,exposures,ongoing:!ph.end||ph.end>=todayStr()};
}
