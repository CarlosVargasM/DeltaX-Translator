// Keys are stored encrypted in IndexedDB with an AES key that the browser does not let anyone export.
const DB='deltax-translator',STORE='secrets';
const done=request=>new Promise((resolve,reject)=>{request.onsuccess=()=>resolve(request.result);request.onerror=()=>reject(request.error)});
function open(){const r=indexedDB.open(DB,1);r.onupgradeneeded=()=>r.result.createObjectStore(STORE);return done(r)}
export async function loadStore(){
  const db=await open(),at=mode=>db.transaction(STORE,mode).objectStore(STORE);
  let master=await done(at('readonly').get('master'));
  if(!master){master=await crypto.subtle.generateKey({name:'AES-GCM',length:256},false,['encrypt','decrypt']);await done(at('readwrite').put(master,'master'))}
  const keys={};
  for(const provider of['google','openai']){
    const saved=await done(at('readonly').get(provider));if(!saved)continue;
    try{keys[provider]=new TextDecoder().decode(await crypto.subtle.decrypt({name:'AES-GCM',iv:saved.iv},master,saved.data))}catch{}
  }
  return{
    keys,prefs:await done(at('readonly').get('prefs'))??{},
    async saveKey(provider,value){
      if(!value){await done(at('readwrite').delete(provider));return}
      const iv=crypto.getRandomValues(new Uint8Array(12)),data=await crypto.subtle.encrypt({name:'AES-GCM',iv},master,new TextEncoder().encode(value));
      await done(at('readwrite').put({iv,data},provider));
    },
    savePrefs:prefs=>done(at('readwrite').put(prefs,'prefs')),
  };
}
