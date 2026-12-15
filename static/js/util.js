// Általános segédek: DOM, dátum/idő formázás, állapotsor, toast. Nem függ az alkalmazás állapotától.
import {t,locale} from './i18n.js';

export const $=(s,r)=>(r||document).querySelector(s);
export const $$=(s,r)=>[...(r||document).querySelectorAll(s)];

// h('div',{class:'x',onclick:fn},'szöveg',gyerek...) -> elem. Szöveget mindig textNode-ként tesz be (nincs innerHTML).
export function h(tag,attrs,...kids){
  const el=document.createElement(tag);
  if(attrs) for(const [k,v] of Object.entries(attrs)){
    if(v===false||v==null) continue;
    if(k==='class') el.className=v;
    else if(k.startsWith('on')) el.addEventListener(k.slice(2),v);
    else el.setAttribute(k,v===true?'':v);
  }
  for(const kid of kids.flat()){
    if(kid==null||kid===false) continue;
    el.append(kid.nodeType?kid:document.createTextNode(String(kid)));
  }
  return el;
}

/* ---------- dátum, idő ---------- */
export const pad=n=>String(n).padStart(2,'0');
export const dateStr=d=>d.getFullYear()+'-'+pad(d.getMonth()+1)+'-'+pad(d.getDate());   // 2026-11-26
export const todayStr=()=>dateStr(new Date());
export const fmtDay=d=>new Intl.DateTimeFormat(locale(),{year:'numeric',month:'long',day:'numeric',weekday:'long'}).format(d);
export const fmtTime=d=>pad(d.getHours())+':'+pad(d.getMinutes());
export const fmtDate=d=>new Intl.DateTimeFormat(locale(),{year:'numeric',month:'2-digit',day:'2-digit'}).format(d);  // hu: 2026. 11. 26.
export const fmtStamp=d=>fmtDate(d)+' '+fmtTime(d);
export const fmtExp=ms=>{ const d=new Date(ms); return dateStr(d)+' '+fmtTime(d); };

export function fmtDelay(min){
  if(min<60) return t('delay.min',{n:min});
  const hh=Math.floor(min/60), mm=min%60;
  return mm?t('delay.hourMin',{h:hh,m:mm}):t('delay.hour',{h:hh});
}
export function dayLabel(key){
  const d=new Date(key+'T00:00');
  const y=new Date(); y.setDate(y.getDate()-1);
  const base=fmtDay(d);
  return key===todayStr()?t('day.today',{d:base}):key===dateStr(y)?t('day.yesterday',{d:base}):base;
}
// datetime-local mező értéke a mostani helyi időre
export function nowValue(){
  const d=new Date(); d.setSeconds(0,0);
  return new Date(d.getTime()-d.getTimezoneOffset()*60000).toISOString().slice(0,16);
}

/* ---------- állapotsor, toast ---------- */
export function setStatus(t){ const el=$('#status'); el.textContent=t||''; el.hidden=!t; }
let toastTimer;
export function toast(t){
  const el=$('#toast'); el.textContent=t; el.hidden=false;
  clearTimeout(toastTimer); toastTimer=setTimeout(()=>{el.hidden=true},2600);
}
