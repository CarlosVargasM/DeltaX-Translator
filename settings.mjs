// "Proveedor de IA" panel of the page.
import {NAMES,CLOUD,STATES} from './providers.mjs';
const $=id=>document.getElementById(id);
export function settings(manager){
  const options=(select,values,chosen)=>{select.replaceChildren(...values.map(v=>new Option(NAMES[v]??'Ninguno',v)));select.value=chosen};
  function draw(){
    options($('primary'),['device',...CLOUD],manager.primary);
    options($('secondary'),['',...['device',...CLOUD].filter(p=>p!==manager.primary)],manager.secondary);
    $('automatic').checked=manager.automatic;$('automatic').disabled=!manager.secondary;
    for(const p of CLOUD){$(p+'State').textContent=NAMES[p]+' · '+STATES[manager.state(p)];$(p+'Remove').disabled=$(p+'Test').disabled=!manager.hasKey(p)}
    const active=manager.active;
    $('active').textContent='Proveedor activo: '+NAMES[active]+(active==='device'?'':' · '+STATES[manager.state(active)]);
    $('privacy').textContent=manager.order().every(p=>p==='device')?'La traducción se hace en este dispositivo. El texto y la voz no se envían a ningún servidor.'
      :'El texto que traduzcas se envía a '+manager.order().filter(p=>p!=='device').map(p=>NAMES[p]).join(' u ')+' con tu clave. La voz se reconoce en este dispositivo.';
  }
  manager.onChange=draw;
  $('primary').onchange=e=>manager.primary=e.target.value;
  $('secondary').onchange=e=>manager.secondary=e.target.value;
  $('automatic').onchange=e=>manager.automatic=e.target.checked;
  const notice=text=>$('notice').textContent=text;
  for(const p of CLOUD){
    $(p+'Save').onclick=async()=>{
      const value=$(p+'Key').value;if(!value.trim())return;$(p+'Key').value='';notice('Comprobando la clave de '+NAMES[p]+'…');
      try{
        const state=await manager.save(p,value);
        notice(state==='invalid'?'La clave de '+NAMES[p]+' no es válida. No se guardó.':state==='ok'?'Clave de '+NAMES[p]+' guardada y comprobada.':'Clave de '+NAMES[p]+' guardada. No se pudo comprobar: '+STATES[state].toLowerCase()+'.');
      }catch{notice('El navegador no permitió guardar la clave.')}
    };
    $(p+'Test').onclick=async()=>{notice('Comprobando '+NAMES[p]+'…');const state=await manager.test(p);notice(NAMES[p]+': '+STATES[state]+'.')};
    $(p+'Remove').onclick=async()=>{await manager.remove(p);notice('Clave de '+NAMES[p]+' eliminada.')};
  }
  draw();
}
