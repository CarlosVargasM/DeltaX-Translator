import {resample,loudness} from './web-text.mjs';
import {createManager,NAMES as PROVIDER} from './providers.mjs';
import {loadStore} from './keystore.mjs';
import {settings} from './settings.mjs';
const $=id=>document.getElementById(id),NAME={es:'Español',en:'Inglés'},SIZE={speech:'reconocimiento de voz'};
let from='es',to='en',next=0,recorder=null;const waiting=new Map(),worker=new Worker('worker.mjs',{type:'module'});
function say(text,error=false){$('status').textContent=text;$('status').className=error?'error':''}
worker.onmessage=({data})=>{
  if(data.type==='progress'){const p=$('progress');p.hidden=data.loaded>=data.total;p.value=data.loaded/data.total;say('Descargando el modelo de '+(SIZE[data.key]??'traducción')+' por primera vez: '+Math.round(data.loaded/1e6)+' de '+Math.round(data.total/1e6)+' MB');return}
  const w=waiting.get(data.id);waiting.delete(data.id);if(data.type==='error')w?.reject(Error(data.message));else w?.resolve(data.text);
};
worker.onerror=e=>{for(const w of waiting.values())w.reject(Error(e.message||'El motor no se pudo iniciar'));waiting.clear()};
const ask=(message,transfer=[])=>new Promise((resolve,reject)=>{const id=++next;waiting.set(id,{resolve,reject});worker.postMessage({id,from,to,...message},transfer)});
// Without storage (some private windows) the page keeps working; keys last until it is closed.
const providers=loadStore().catch(()=>({keys:{},prefs:{},saveKey:async()=>{},savePrefs:async()=>{}})).then(store=>{const manager=createManager(store);settings(manager);return manager});
function busy(on){for(const id of ['translate','swap'])$(id).disabled=on}
function result(text){$('target').value=text;$('listen').disabled=!text||!('speechSynthesis' in window);$('copy').disabled=!text}
async function translate(){
  const text=$('source').value.trim();if(!text){say('Escribe o habla algo para traducir.');return false}
  busy(true);say('Traduciendo…');
  try{
    const manager=await providers,t=performance.now();result(await manager.translate(text,from,to,text=>ask({text})));$('progress').hidden=true;
    say('Traducido en '+((performance.now()-t)/1000).toLocaleString('es-CL',{maximumFractionDigits:1})+' s'+(manager.active==='device'?'':' · '+PROVIDER[manager.active]));return true}
  catch(e){say('No se pudo traducir: '+e.message,true);return false}finally{busy(false)}
}
function speak(){const u=new SpeechSynthesisUtterance($('target').value);u.lang=to==='es'?'es-419':'en-US';const v=speechSynthesis.getVoices().find(v=>v.lang.startsWith(to));if(v)u.voice=v;speechSynthesis.cancel();speechSynthesis.speak(u)}
async function start(){
  const stream=await navigator.mediaDevices.getUserMedia({audio:{echoCancellation:true,noiseSuppression:true}}),chunks=[],media=new MediaRecorder(stream);
  media.ondataavailable=e=>chunks.push(e.data);
  media.onstop=async()=>{
    stream.getTracks().forEach(t=>t.stop());$('talk').setAttribute('aria-pressed','false');$('talk').textContent='Hablar';recorder=null;
    try{
      const context=new AudioContext(),decoded=await context.decodeAudioData(await new Blob(chunks,{type:media.mimeType}).arrayBuffer());await context.close();
      const audio=resample(decoded.getChannelData(0),decoded.sampleRate);if(loudness(audio)<.002){say('No se escuchó ninguna voz. Revisa el micrófono.',true);return}
      say('Reconociendo la voz…');$('source').value=await ask({kind:'speech',audio});if(await translate()&&$('auto').checked)speak();
    }catch(e){say('No se pudo reconocer la voz: '+e.message,true)}
  };
  media.start();recorder=media;$('talk').setAttribute('aria-pressed','true');$('talk').textContent='Terminar';say('Escuchando en '+NAME[from].toLowerCase()+'…');
}
$('talk').onclick=()=>{if(recorder){recorder.stop();return}start().catch(e=>say(e.name==='NotAllowedError'?'El navegador no tiene permiso para usar el micrófono.':'Micrófono no disponible: '+e.message,true))};
$('translate').onclick=translate;$('listen').onclick=speak;
$('copy').onclick=()=>navigator.clipboard.writeText($('target').value).then(()=>say('Copiado'),()=>say('El navegador no permitió copiar.',true));
$('swap').onclick=()=>{[from,to]=[to,from];const old=$('target').value;$('fromName').textContent=NAME[from];$('toName').textContent=NAME[to];$('source').lang=from;$('target').lang=to;$('source').value=old;result('');say('')};
