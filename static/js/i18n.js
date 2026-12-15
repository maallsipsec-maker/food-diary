// Többnyelvűség: szótár-alapú fordítás. A szövegek a static/js/lang/<nyelv>.js fájlokban vannak.
//
// Új nyelv hozzáadása:
//   1. static/js/lang/hu.js másolata lang/xx.js néven, a szövegek lefordítása (a kulcsok maradnak).
//      A „v.” kezdetű kulcsokkal a tárolt értékek (allergén, tünet stb.) megjelenített neve fordítható;
//      a magyar szótárban ezek nem kellenek, mert ott a tárolt érték maga a megjelenített név.
//   2. Itt: import xx from './lang/xx.js'; és a DICTS-be: xx, a LANGS-ba: xx:'Nyelv neve'.
//   A hiányzó kulcs magyarul jelenik meg, és a konzolban figyelmeztetés jön.
import hu from './lang/hu.js';
import en from './lang/en.js';
import de from './lang/de.js';
import es from './lang/es.js';
import fr from './lang/fr.js';
import pl from './lang/pl.js';
import pt from './lang/pt.js';
import zh from './lang/zh.js';

const DICTS={hu,en,de,es,fr,pl,pt,zh};
export const LANGS={hu:'Magyar',en:'English',de:'Deutsch',es:'Español',fr:'Français',pl:'Polski',pt:'Português',zh:'中文'};
const KEY='naplo.lang';
const FALLBACK='hu';

function pick(){
  let saved=''; try{ saved=localStorage.getItem(KEY)||''; }catch(_){}
  if(DICTS[saved]) return saved;
  for(const l of navigator.languages||[navigator.language||'']){ const b=String(l).slice(0,2).toLowerCase(); if(DICTS[b]) return b; }
  return FALLBACK;
}
let cur=pick();
document.documentElement.lang=cur;

export const lang=()=>cur;
// Intl-hez (dátum, rendezés)
export const locale=()=>DICTS[cur]._locale||DICTS[FALLBACK]._locale;
export function setLang(l){
  if(!DICTS[l]) return;
  cur=l; document.documentElement.lang=l;
  try{ localStorage.setItem(KEY,l); }catch(_){}
}

const warned=new Set();
// t('kulcs',{n:3}) -> szöveg; a {n} helyére a paraméter kerül.
// Többes szám: a szótárérték objektum is lehet, a nyelv szabályai szerinti alakkal (Intl.PluralRules, az {n} alapján):
//   "log.count.meals": {"one": "{n} meal", "other": "{n} meals"}
export function t(key,params){
  let s=DICTS[cur][key];
  if(s===undefined){
    s=DICTS[FALLBACK][key];
    if(!warned.has(cur+key)){ warned.add(cur+key); console.warn('i18n: hiányzó kulcs ('+cur+'):',key); }
    if(s===undefined) return key;
  }
  if(typeof s==='function') return s(params||{});
  if(s&&typeof s==='object'){
    const n=Number((params||{}).n);
    s=s[new Intl.PluralRules(locale()).select(isNaN(n)?0:n)]??s.other??'';
  }
  return params?s.replace(/\{(\w+)\}/g,(m,k)=>params[k]!==undefined?String(params[k]):m):s;
}
// Tárolt érték megjelenített neve (kind: alg, trig, source, tag, tagGroup, prep, dur). Az adatbázisban
// a magyar név marad (ez a kulcs), így a nyelvváltás nem érinti a meglévő bejegyzéseket.
export function tv(kind,value){
  if(value===undefined||value===null||value==='') return value;
  const s=DICTS[cur]['v.'+kind+'.'+value];
  return s===undefined?value:s;
}

// Nyelvválasztó (<select data-lang-sel>, a fejlécben és a riport eszköztárán): csak akkor látszik, ha egynél
// több szótár van (ha .field-ben van, az egész mező). A kis (.lang-sel) választó kódot mutat, a többi a nyelv nevét.
// Váltáskor újratölt.
export function mountLangSel(sel){
  const codes=Object.keys(LANGS), box=sel.closest('.field')||sel;
  box.hidden=codes.length<2;
  if(box.hidden) return;
  sel.replaceChildren(...codes.map(c=>{ const o=document.createElement('option'); o.value=c; o.textContent=sel.classList.contains('lang-sel')?c.toUpperCase():LANGS[c]; o.title=LANGS[c]; return o; }));
  sel.value=cur;
  sel.addEventListener('change',()=>{ setLang(sel.value); location.reload(); });
}

// HTML: data-i18n="kulcs" -> szöveg; data-i18n-attr="placeholder:kulcs;title:kulcs2" -> attribútumok;
// data-i18n-v="prep" -> tárolt értékű <option>: a value marad, a szöveg tv('prep',value).
export function applyDom(root){
  root=root||document;
  for(const el of root.querySelectorAll('[data-i18n]')) el.textContent=t(el.dataset.i18n);
  root.querySelectorAll('select[data-lang-sel]').forEach(mountLangSel);
  for(const el of root.querySelectorAll('[data-i18n-v]')) el.textContent=tv(el.dataset.i18nV,el.value);
  for(const el of root.querySelectorAll('[data-i18n-attr]'))
    for(const pair of el.dataset.i18nAttr.split(';')){
      const [attr,key]=pair.split(':').map(x=>x.trim());
      if(attr&&key) el.setAttribute(attr,t(key));
    }
}
