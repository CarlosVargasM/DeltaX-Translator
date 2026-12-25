import {evaluate} from './advanced-analysis.mjs';
import {parseCsv,encodeCsv} from './csv.mjs';
const config={"title":"Escenarios de indemnización","note":"Modelo ilustrativo: deducible porcentual de la suma asegurada y límite de pago. No determina derechos ni cobertura contractual; verificar las condiciones de cada póliza.","fields":[["parcela","Parcela"],["periodo","Período"],["referencia_poliza","Referencia de póliza"],["evidencia","Evidencia"],["moneda","Moneda","currency"],["superficie_ha","Superficie (ha)","number"],["rendimiento_base","Rendimiento base (kg/ha)","number"],["rendimiento_observado","Rendimiento observado (kg/ha)","number"],["precio_kg","Precio por kg","number"],["suma_asegurada","Suma asegurada","number"],["deducible_pct_suma","Deducible (% suma asegurada)","pct"],["limite_pago","Límite de pago","number"]],"labels":{"plot":"Parcela","period":"Período","policy":"Póliza","source":"Evidencia","currency":"Moneda","lossKg":"Pérdida (kg)","lossValue":"Pérdida económica","insured":"Suma asegurada","deductibleValue":"Deducible","limit":"Límite de pago","illustrativePayment":"Indemnización ilustrativa","uncoveredLoss":"Pérdida no cubierta"}};
const $=id=>document.getElementById(id),country=$('country'),status=$('advanced-status'),tbody=$('advanced-rows'),headers=$('advanced-head'),download=$('advanced-export');
let inputs=[],results=[],revision=0;
const keys=Object.keys(config.labels);
const columns=['País',...Object.values(config.labels)];
for(const label of columns){const th=document.createElement('th');th.textContent=label;headers.append(th);}
function render(){
 tbody.replaceChildren();
 for(const r of results){const tr=document.createElement('tr');for(const v of [country.value,...keys.map(k=>r[k])]){const td=document.createElement('td');td.textContent=v==null?'Sin dato':typeof v==='number'?v.toLocaleString('es',{maximumFractionDigits:4}):v;tr.append(td);}tbody.append(tr);}
 download.disabled=!results.length;
}
function clear(){revision++;inputs=[];results=[];status.textContent='';render();}
country.addEventListener('change',clear);$('advanced-clear').addEventListener('click',clear);
const form=$('advanced-form');
form.addEventListener('submit',event=>{
 event.preventDefault();
 try{const row=Object.fromEntries(new FormData(form));const next=[...inputs,row];const evaluated=evaluate(next);inputs=next;results=evaluated;render();status.textContent=results.length+' análisis independientes · país: '+country.value+'.';}
 catch(e){status.textContent=e.message;}
});
download.addEventListener('click',()=>{if(!results.length)return;const csv=encodeCsv([columns,...results.map(r=>[country.value,...keys.map(k=>r[k]??'')])]);const u=URL.createObjectURL(new Blob([csv],{type:'text/csv;charset=utf-8'}));const a=document.createElement('a');a.href=u;a.download='DeltaX-Insurance-analisis-avanzado.csv';a.click();setTimeout(()=>URL.revokeObjectURL(u),1000);});
