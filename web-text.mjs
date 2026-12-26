// Sentence split of translator/translation.py: titles, initials and abbreviations stay with their sentence.
const TITLES=new Set('ee sr sra srta dr dra mr mrs ms prof ing lic st av'.split(' ')),ABBREVIATIONS=new Set('a p m uu ud uds etc núm pág vs approx'.split(' '));
export function sentences(text){
  const parts=[];let start=0;
  for(const m of text.matchAll(/[.!?…]+["'»”’)\]]*\s+|\n+/g)){
    const word=text.slice(start,m.index).match(/([\p{L}\p{N}_]+)$/u)?.[1]??'',end=m.index+m[0].length,next=text[end]??'';
    if(m[0].trim()==='.'&&(TITLES.has(word.toLowerCase())||(word.length===1&&word!==word.toLowerCase())||(ABBREVIATIONS.has(word.toLowerCase())&&next!==next.toUpperCase())))continue;
    parts.push(text.slice(start,end).trim());start=end;
  }
  parts.push(text.slice(start).trim());return parts.filter(Boolean);
}
// Whisper expects 16 kHz mono; the browser gives the sample rate of the microphone.
export function resample(input,rate,target=16000){
  if(rate===target)return input;
  const ratio=rate/target,out=new Float32Array(Math.floor(input.length/ratio));
  for(let i=0;i<out.length;i++){const a=Math.floor(i*ratio),b=Math.min(input.length,Math.max(a+1,Math.floor((i+1)*ratio)));let sum=0;for(let j=a;j<b;j++)sum+=input[j];out[i]=sum/(b-a)}
  return out;
}
export const loudness=samples=>{let sum=0;for(const v of samples)sum+=v*v;return Math.sqrt(sum/(samples.length||1))};
