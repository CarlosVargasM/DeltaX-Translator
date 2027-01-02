import test from 'node:test';import assert from 'node:assert/strict';
import {createManager,chooseModel} from '../providers.mjs';
// The key decides the case: "bad", "spent", "down" or valid.
function services(seen=[]){
  return async(url,{headers})=>{
    const google=url.includes('generativelanguage'),key=headers['x-goog-api-key']??headers.Authorization.slice(7);seen.push(google?'google':'openai');
    const reply=(status,body)=>new Response(JSON.stringify(body),{status});
    if(key==='down')throw TypeError('network');
    if(key==='bad')return google?reply(400,{error:{details:[{reason:'API_KEY_INVALID'}]}}):reply(401,{});
    if(url.includes('models?')||url.endsWith('/models'))return reply(200,{models:[{name:'models/gemini-9-flash'}]});
    if(key==='spent')return reply(429,{});
    if(google)return reply(200,{candidates:[{content:{parts:[{text:'from google'}]}}]});
    return reply(200,{status:'completed',output:[{type:'message',content:[{type:'output_text',text:'from openai'}]}]});
  };
}
function setup(keys={},prefs={},seen=[]){
  const store={keys:{...keys},prefs,saved:{...keys},async saveKey(p,v){if(v)this.saved[p]=v;else delete this.saved[p]},savePrefs(p){this.prefs=p}};
  return{store,manager:createManager(store,{fetch:services(seen)})};
}
const device=async()=>'from device',run=m=>m.translate('Hola','es','en',device);
test('without keys the page translates on the device and calls no service',async()=>{
  const seen=[],{manager}=setup({},{},seen);assert.equal(await run(manager),'from device');assert.deepEqual(seen,[]);
});
test('one key is enough, with either provider',async()=>{
  for(const p of['google','openai']){const seen=[],{manager}=setup({[p]:'good'},{primary:p},seen);assert.equal(await run(manager),'from '+p);assert.deepEqual([...new Set(seen)],[p]);assert.equal(manager.state(p),'ok')}
});
test('each key is validated, kept and deleted on its own',async()=>{
  const{store,manager}=setup();
  assert.equal(await manager.save('google','bad'),'invalid');assert.equal(await manager.save('openai','bad'),'invalid');assert.deepEqual(store.saved,{});
  assert.equal(await manager.save('google',' good '),'ok');assert.equal(await manager.save('openai','down'),'offline');
  assert.equal(await manager.save('google','bad'),'invalid');assert.equal(store.saved.google,'good');
  await manager.remove('google');assert.deepEqual(store.saved,{openai:'down'});assert.equal(manager.state('google'),'missing');
});
test('a chosen provider without its key asks for it',async()=>{
  const{manager}=setup({},{primary:'google'});await assert.rejects(run(manager),{state:'missing'});
});
test('it changes to the secondary only when authorised',async()=>{
  for(const[first,second]of[['google','openai'],['openai','google'],['openai','device']])for(const[value,state]of[['spent','quota'],['down','offline']]){
    const seen=[],{manager}=setup({[first]:value,[second]:'good'},{primary:first,secondary:second},seen);
    await assert.rejects(run(manager),{state,provider:first});if(second!=='device')assert.ok(!seen.includes(second));
    manager.automatic=true;assert.equal(await run(manager),'from '+second);assert.equal(manager.active,second);assert.equal(manager.state(first),state);
  }
});
test('an invalid key does not change provider, and two exhausted accounts stop',async()=>{
  await assert.rejects(run(setup({openai:'bad',google:'good'},{primary:'openai',secondary:'google',automatic:true}).manager),{state:'invalid'});
  await assert.rejects(run(setup({openai:'spent',google:'spent'},{primary:'openai',secondary:'google',automatic:true}).manager),{state:'quota'});
});
test('the Google model is taken from the account',()=>{
  const m=(...n)=>n.map(name=>({name:'models/'+name}));
  assert.equal(chooseModel(m('gemini-2.5-flash','gemini-3.8-flash','gemini-3.8-flash-lite-tts')),'gemini-3.8-flash');
});
