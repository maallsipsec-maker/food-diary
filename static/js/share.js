// Megosztó linkek a riport oldalon: létrehozás (link + QR), lista, visszavonás.
// A QR-t a vendor/qrcode.js (globális `qrcode`) rajzolja.
import {$,h,fmtExp,toast} from './util.js';
import {api} from './data.js';
import {S} from './model.js';
import {t} from './i18n.js';

async function copyText(text,inp){
  try{ await navigator.clipboard.writeText(text); toast(t('share.copied')); }
  catch(_){ inp.focus(); inp.select(); toast(t('share.copyManual')); }
}

function qrBlock(link){
  try{
    const q=qrcode(0,'M'); q.addData(link.url); q.make();
    const box=h('div',{class:'qr'});
    box.innerHTML=q.createSvgTag({cellSize:4,margin:16,scalable:true,alt:t('share.qrAlt')});
    return h('div',null,box,h('p',{class:'note'},t('share.qrNote',{exp:fmtExp(link.exp)})));
  }catch(_){ return null; }
}

// newLink: {url, exp} közvetlenül létrehozás után; a teljes link csak ekkor ismert (a szerver csak a lenyomatát tárolja)
async function renderShare(newLink){
  const box=$('#shareBox'); let list=[];
  try{ list=(await api('GET','/api/shares')).shares; }
  catch(_){ box.replaceChildren(h('p',{class:'note'},t('share.loadFailed'))); return; }
  const sel=h('select',{id:'shDays'},h('option',{value:'1'},t('share.days1')),h('option',{value:'7',selected:true},t('share.days7')),h('option',{value:'30'},t('share.days30')));
  const out=[
    h('p',{class:'note'},S.childName?t('share.warnNamed',{child:S.childName}):t('share.warn')),
    h('div',{class:'row'},h('label',{class:'field'},h('span',null,t('share.valid')),sel),
      h('button',{type:'button',class:'btn primary',onclick:async()=>{
        try{ const r=await api('POST','/api/shares',{days:Number(sel.value),profile:S.profile}); renderShare({url:location.origin+'/r/'+r.token,exp:r.exp}); }
        catch(_){ toast(t('share.createFailed')); }
      }},t('share.create')))
  ];
  if(newLink){
    const inp=h('input',{type:'text',readonly:true,value:newLink.url,'aria-label':t('share.linkLabel')});
    out.push(h('div',{class:'row'},h('label',{class:'field'},h('span',null,t('share.newLink')),inp),
      h('button',{type:'button',class:'btn',onclick:()=>copyText(newLink.url,inp)},t('share.copy'))));
    out.push(qrBlock(newLink));
    setTimeout(()=>{ inp.focus(); inp.select(); },0);
  }
  if(list.length){
    out.push(h('ul',null,list.map(x=>h('li',null,
      h('span',null,(x.profileName?x.profileName+' · ':'')+t('share.item',{created:fmtExp(x.created),exp:fmtExp(x.exp)})+(x.by?' · '+x.by:'')),
      h('button',{type:'button',class:'btn',onclick:async()=>{
        try{ await api('DELETE','/api/shares/'+x.id); renderShare(newLink); }catch(_){ toast(t('share.revokeFailed')); }
      }},t('share.revoke'))))));
  } else out.push(h('p',{class:'note'},t('share.none')));
  box.replaceChildren(...out.filter(Boolean));
}

export function toggleShare(){ const box=$('#shareBox'); box.hidden=!box.hidden; if(!box.hidden) renderShare(null); }
