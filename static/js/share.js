// Megosztó linkek a riport oldalon: létrehozás (link + QR), lista, visszavonás.
// A QR-t a vendor/qrcode.js (globális `qrcode`) rajzolja.
import {$,h,fmtExp,toast} from './util.js';
import {api} from './data.js';
import {S} from './model.js';

async function copyText(text,inp){
  try{ await navigator.clipboard.writeText(text); toast('Link másolva.'); }
  catch(_){ inp.focus(); inp.select(); toast('Jelöld ki és másold ki a linket.'); }
}

function qrBlock(link){
  try{
    const q=qrcode(0,'M'); q.addData(link.url); q.make();
    const box=h('div',{class:'qr'});
    box.innerHTML=q.createSvgTag({cellSize:4,margin:16,scalable:true,alt:'QR-kód a megosztó linkhez'});
    return h('div',null,box,h('p',{class:'note'},'Telefonnal beolvasva ugyanezt a linket nyitja meg. Lejár: '+fmtExp(link.exp)+'.'));
  }catch(_){ return null; }
}

// newLink: {url, exp} közvetlenül létrehozás után; a teljes link csak ekkor ismert (a szerver csak a lenyomatát tárolja)
async function renderShare(newLink){
  const box=$('#shareBox'); let list=[];
  try{ list=(await api('GET','/api/shares')).shares; }
  catch(_){ box.replaceChildren(h('p',{class:'note'},'A linkek nem tölthetők be.')); return; }
  const sel=h('select',{id:'shDays'},h('option',{value:'1'},'1 napig'),h('option',{value:'7',selected:true},'7 napig'),h('option',{value:'30'},'30 napig'));
  const out=[
    h('p',{class:'note'},'A link birtokában bárki megnézheti '+(S.childName?S.childName+' ':'')+'riportját belépés nélkül, de csak olvasásra, és csak ennek a gyereknek az adatait. Egészségügyi adat: csak az orvosnak add át, és a vizit után vond vissza.'),
    h('div',{class:'row'},h('label',{class:'field'},h('span',null,'Érvényes'),sel),
      h('button',{type:'button',class:'btn primary',onclick:async()=>{
        try{ const r=await api('POST','/api/shares',{days:Number(sel.value),profile:S.profile}); renderShare({url:location.origin+'/r/'+r.token,exp:r.exp}); }
        catch(_){ toast('A link létrehozása nem sikerült.'); }
      }},'Új link létrehozása'))
  ];
  if(newLink){
    const inp=h('input',{type:'text',readonly:true,value:newLink.url,'aria-label':'Megosztó link'});
    out.push(h('div',{class:'row'},h('label',{class:'field'},h('span',null,'Az új link (csak most látszik teljes egészében)'),inp),
      h('button',{type:'button',class:'btn',onclick:()=>copyText(newLink.url,inp)},'Másolás')));
    out.push(qrBlock(newLink));
    setTimeout(()=>{ inp.focus(); inp.select(); },0);
  }
  if(list.length){
    out.push(h('ul',null,list.map(x=>h('li',null,
      h('span',null,(x.profileName?x.profileName+' · ':'')+'létrehozva: '+fmtExp(x.created)+' · lejár: '+fmtExp(x.exp)+(x.by?' · '+x.by:'')),
      h('button',{type:'button',class:'btn',onclick:async()=>{
        try{ await api('DELETE','/api/shares/'+x.id); renderShare(newLink); }catch(_){ toast('A visszavonás nem sikerült.'); }
      }},'Visszavonás')))));
  } else out.push(h('p',{class:'note'},'Nincs aktív link.'));
  box.replaceChildren(...out.filter(Boolean));
}

export function toggleShare(){ const box=$('#shareBox'); box.hidden=!box.hidden; if(!box.hidden) renderShare(null); }
