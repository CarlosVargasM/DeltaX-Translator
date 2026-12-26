// Real models in the browser: the OPUS-MT models of translator/translation.py and Whisper, in ONNX format.
import {pipeline} from 'https://cdn.jsdelivr.net/npm/@huggingface/transformers@4.3.2';
import {sentences} from './web-text.mjs';
const MODELS={'es-en':['translation','Xenova/opus-mt-es-en'],'en-es':['translation','Xenova/opus-mt-en-es'],speech:['automatic-speech-recognition','Xenova/whisper-base']},ready=new Map();
function load(key){
  if(!ready.has(key)){
    const files=new Map(),[task,name]=MODELS[key];
    const progress=p=>{if(p.status!=='progress'||!p.total)return;files.set(p.file,[p.loaded,p.total]);let a=0,b=0;for(const [x,y] of files.values()){a+=x;b+=y}postMessage({type:'progress',key,loaded:a,total:b})};
    ready.set(key,pipeline(task,name,{dtype:'q8',device:'wasm',progress_callback:progress}).catch(e=>{ready.delete(key);throw e}));
  }
  return ready.get(key);
}
async function translate(text,from,to){
  const engine=await load(from+'-'+to),out=[];
  for(const part of sentences(text)){const [r]=await engine(part,{max_new_tokens:400});out.push(r.translation_text)}
  return out.join(' ');
}
async function transcribe(audio,language){const r=await (await load('speech'))(audio,{language:language==='es'?'spanish':'english',task:'transcribe',chunk_length_s:30});return r.text.trim()}
let queue=Promise.resolve();
onmessage=({data})=>{queue=queue.then(async()=>{
  try{postMessage({type:'done',id:data.id,text:data.kind==='speech'?await transcribe(data.audio,data.from):await translate(data.text,data.from,data.to)})}
  catch(e){postMessage({type:'error',id:data.id,message:e.message})}
})};
