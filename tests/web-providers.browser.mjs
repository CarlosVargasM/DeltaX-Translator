// Real browser check of the settings panel. Services are simulated; key storage and page are the real ones.
import {createServer} from 'node:http';import {readFile} from 'node:fs/promises';import {createRequire} from 'node:module';import assert from 'node:assert/strict';
const {chromium}=createRequire(import.meta.url)('playwright');
const root=new URL('../',import.meta.url),types={html:'text/html',mjs:'text/javascript',css:'text/css'};
const server=createServer(async(q,r)=>{const name=q.url.slice(1)||'index.html';try{const body=await readFile(new URL(name,root));r.writeHead(200,{'Content-Type':types[name.split('.').pop()]??'application/octet-stream'});r.end(body)}catch{r.writeHead(404);r.end()}});
await new Promise(done=>server.listen(0,done));
const browser=await chromium.launch(),page=await browser.newPage(),errors=[];page.on('pageerror',e=>errors.push(e.message));
const cors={'Access-Control-Allow-Origin':'*','Access-Control-Allow-Headers':'*'};
await page.route(/generativelanguage\.googleapis\.com|api\.openai\.com/,route=>{
  const q=route.request();if(q.method()==='OPTIONS')return route.fulfill({status:204,headers:cors});
  const h=q.headers(),google=q.url().includes('googleapis'),key=h['x-goog-api-key']??h.authorization.slice(7),reply=(status,body)=>route.fulfill({status,headers:cors,contentType:'application/json',body:JSON.stringify(body)});
  if(key==='bad')return reply(google?400:401,{error:{message:'API key not valid'}});
  if(q.method()==='GET')return reply(200,{models:[{name:'models/gemini-flash-latest'}]});
  if(key==='spent')return reply(429,{});
  return reply(200,google?{candidates:[{content:{parts:[{text:'from google'}]}}]}:{status:'completed',output:[{type:'message',content:[{type:'output_text',text:'from openai'}]}]});
});
const text=(id,expected)=>page.waitForFunction(([id,e])=>document.getElementById(id).textContent.includes(e),[id,expected],{timeout:10000});
const save=async(p,value)=>{await page.fill('#'+p+'Key',value);await page.click('#'+p+'Save')};
const translate=async expected=>{await page.fill('#source','Hola');await page.click('#translate');await page.waitForFunction(e=>document.getElementById('target').value===e,expected,{timeout:10000})};
try{
  await page.goto('http://localhost:'+server.address().port+'/');await text('active','Este dispositivo');
  if(process.env.WEB_DEVICE){ // real on-device models, downloaded by the browser
    await page.fill('#source','Buenos días');await page.click('#translate');
    await page.waitForFunction(()=>/morning|day/i.test(document.getElementById('target').value),null,{timeout:400000});
  }
  await page.click('#ia summary');
  await save('google','bad');await text('notice','no es válida');await text('googleState','Clave no válida');
  await save('openai','good-openai');await text('openaiState','Conectado');
  await page.selectOption('#primary','openai');await translate('from openai');
  await page.reload();await text('active','OpenAI');await page.click('#ia summary');await text('openaiState','Clave guardada');await text('googleState','Sin clave');
  assert.equal(await page.inputValue('#openaiKey'),'');
  const stored=await page.evaluate(()=>new Promise(done=>{const r=indexedDB.open('deltax-translator');r.onsuccess=()=>{const g=r.result.transaction('secrets').objectStore('secrets').get('openai');g.onsuccess=()=>done(new TextDecoder().decode(g.result.data))}}));
  assert.ok(!stored.includes('good-openai'),'the key must be stored encrypted');
  await save('google','good-google');await text('googleState','Conectado');await save('openai','spent');await text('openaiState','Conectado');
  await page.selectOption('#secondary','google');
  await page.fill('#source','Hola');await page.click('#translate');await text('status','sin cuota');
  await page.check('#automatic');await translate('from google');await text('active','Google');
  await page.screenshot({path:process.env.SHOT??'web-providers.png',fullPage:true});
  await page.click('#openaiRemove');await text('openaiState','Sin clave');await text('googleState','Conectado');
  assert.deepEqual(errors,[]);console.log('ok: settings without keys, invalid key, persistence, encryption, authorised change, deletion');
}finally{await browser.close();server.close()}
