const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const source = fs.readFileSync(path.join(__dirname, '..', 'main.js'), 'utf8');
const STATE_KEY = 'ych_matching_conditions';

function makePage(storage = new Map()) {
  const typeInputs = ['獨棟住宅', '連棟住宅', '農舍', '不限'].map(value => ({name:'type', value, checked:false}));
  const spaces = ['庭院', '停車空間', '露臺', '神明廳'].map(value => ({name:'space', value, checked:false}));
  const features = ['採光佳', '通風良好', '視野開闊', '室內外連結'].map(value => ({name:'feature', value, checked:false}));
  const defaults = {city:'',town:'',type:'獨棟住宅', family:'不限',areaBand:'',floors:'',style:'', spaces:[], features:[]};
  const family = {value:'三代同住（6人以上）'};
  const elements = {
    matchForm:{listeners:{}, addEventListener(name,fn){this.listeners[name]=fn;}},
    matchResultsContainer:{innerHTML:''},
    selectedConditions:{textContent:''},
    resultSummary:{textContent:''},
    matchFloors:{value:''},matchArea:{value:''},matchStyle:{value:''},
    clearMatchBtn:{addEventListener(name,fn){this.listeners??={};this.listeners[name]=fn;}}
  };
  const doc = {cookie:"",
    listeners:{},
    addEventListener(name,fn){this.listeners[name]=fn;},
    getElementById(id){if(id==='familySelect')return family;return elements[id]||null;},
    querySelector(selector){
      if(selector==='input[name="type"]:checked') return typeInputs.find(x=>x.checked)||null;
      return null;
    },
    querySelectorAll(selector){
      if(selector==='input[name="type"]')return typeInputs;
      if(selector==='input[name="space"]')return spaces;
      if(selector==='input[name="feature"]')return features;
      if(selector==='input[name="space"]:checked')return spaces.filter(x=>x.checked);
      if(selector==='input[name="feature"]:checked')return features.filter(x=>x.checked);
      return [];
    }
  };
  const calls=[];
  const context={
    document:doc, window:{YCH_API_BASE:'http://test.local/api'}, location:{protocol:'http:',hostname:'test.local'},
    sessionStorage:{getItem:key=>storage.get(key)||null,setItem:(key,value)=>storage.set(key,value),removeItem:key=>storage.delete(key)},
    fetch:async(url,options)=>{calls.push({url,options,body:options.body?JSON.parse(options.body):null});return {status:200,ok:true,json:async()=>[]};},
    alert(){}, URLSearchParams, encodeURIComponent, decodeURIComponent, console
  };
  vm.runInNewContext(source,context,{filename:'main.js'});
  for(const x of typeInputs)x.checked=x.value===defaults.type;
  for(const x of spaces)x.checked=defaults.spaces.includes(x.value);
  for(const x of features)x.checked=defaults.features.includes(x.value);
  family.value=defaults.family;
  return {context,doc,elements,typeInputs,spaces,features,family,calls,storage,defaults};
}
async function start(page){page.doc.listeners.DOMContentLoaded();await new Promise(resolve=>setImmediate(resolve));}
function snapshot(page){return {city:'',town:'',type:page.typeInputs.find(x=>x.checked)?.value,family:page.family.value,areaBand:'',floors:'',style:'',spaces:page.spaces.filter(x=>x.checked).map(x=>x.value),features:page.features.filter(x=>x.checked).map(x=>x.value)}}

test('首次進入只套用指定的三個預設條件，Request Body 一致',async()=>{
  const page=makePage();await start(page);
  assert.deepEqual(snapshot(page),page.defaults);
  assert.equal(page.calls.at(-1).url,'http://test.local/api/matching/recommend');
  assert.equal(page.calls.at(-1).options.method,'POST');
  assert.deepEqual(page.calls.at(-1).body,{city:null,town:null,kind:'獨棟住宅',area_band:null,floors:null,style:null,qualities:[],spaces:[],member:null});
});

test('使用者變更條件後立即保存並依變更條件媒合',async()=>{
  const page=makePage();await start(page);
  page.typeInputs.find(x=>x.value==='農舍').checked=true;
  page.typeInputs.find(x=>x.value==='獨棟住宅').checked=false;
  page.family.value='核心家庭（3-5人）';
  page.spaces.find(x=>x.value==='庭院').checked=false;
  page.spaces.find(x=>x.value==='露臺').checked=true;
  page.features.find(x=>x.value==='採光佳').checked=false;
  page.features.find(x=>x.value==='通風良好').checked=true;
  await page.elements.matchForm.listeners.change();
  assert.deepEqual(JSON.parse(page.storage.get(STATE_KEY)),snapshot(page));
  assert.deepEqual(page.calls.at(-1).body,{city:null,town:null,kind:'農舍',area_band:null,floors:null,style:null,qualities:['通風'],spaces:['露臺'],member:'親子家庭'});
});

test('返回媒合頁重新載入時還原所有已保存條件',async()=>{
  const storage=new Map([[STATE_KEY,JSON.stringify({city:'',town:'',type:'連棟住宅',family:'核心家庭（3-5人）',areaBand:'',floors:'',style:'',spaces:['停車空間','露臺'],features:['視野開闊']})]]);
  const page=makePage(storage);await start(page);
  assert.deepEqual(snapshot(page),{city:'',town:'',type:'連棟住宅',family:'核心家庭（3-5人）',areaBand:'',floors:'',style:'',spaces:['停車空間','露臺'],features:['視野開闊']});
  assert.deepEqual(page.calls.at(-1).body,{city:null,town:null,kind:'連棟透天',area_band:null,floors:null,style:null,qualities:['景觀視野'],spaces:['停車空間','露臺'],member:'親子家庭'});
});

test('一鍵清除恢復預設條件並以相同條件送出媒合',async()=>{
  const storage=new Map([[STATE_KEY,JSON.stringify({city:'',town:'',type:'農舍',family:'核心家庭（3-5人）',areaBand:'',floors:'',style:'',spaces:['露臺'],features:['通風良好']})]]);
  const page=makePage(storage);await start(page);
  await page.elements.clearMatchBtn.listeners.click();
  assert.deepEqual(snapshot(page),page.defaults);
  assert.deepEqual(JSON.parse(page.storage.get(STATE_KEY)),page.defaults);
  assert.deepEqual(page.calls.at(-1).body,{city:null,town:null,kind:'獨棟住宅',area_band:null,floors:null,style:null,qualities:[],spaces:[],member:null});
});

test('6 層以上作為樓層下限送到後端，不會當成恰好 6 層',async()=>{
  const page=makePage();await start(page);
  page.elements.matchFloors.value='6+';
  await page.elements.matchForm.listeners.change();
  assert.equal(page.calls.at(-1).body.floors,null);
  assert.equal(page.calls.at(-1).body.floors_min,6);
});


