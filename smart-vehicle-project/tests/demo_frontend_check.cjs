const fs=require('node:fs'),assert=require('node:assert/strict'),{JSDOM}=require('jsdom');
const root=require('node:path').join(process.cwd(),'frontend')+'/';
const dom=new JSDOM(fs.readFileSync(root+'index.html','utf8'),{url:'http://127.0.0.1:8000/',runScripts:'outside-only',pretendToBeVisual:true});
const win=dom.window;win.fetch=(path,options)=>fetch(new URL(path,win.location.origin),options);win.scrollTo=()=>{};
win.HTMLDialogElement.prototype.showModal=function(){this.open=true;};win.HTMLDialogElement.prototype.close=function(){this.open=false;};
win.mountedModels=[];
const src=fs.readFileSync(root+'app.js','utf8').replace("import('/viewer.js')","Promise.resolve({mountViewer:async(node,icon,vehicle,config)=>{window.mountedModels.push({id:config?.id,vehicleId:vehicle?.vehicle_id,color:vehicle?.color,asset:config?.asset});return {dispose(){}};}})");
win.eval(src+'\nwindow.qa={state,reload,navigate};');
const pause=ms=>new Promise(r=>setTimeout(r,ms));
async function wait(predicate){for(let i=0;i<150;i++){if(predicate())return;await pause(30);}throw Error('Timed out waiting for frontend state');}
const query=s=>{const el=win.document.querySelector(s);assert(el,'Missing '+s);return el;};
const click=s=>query(s).dispatchEvent(new win.MouseEvent('click',{bubbles:true,cancelable:true}));
(async()=>{
 await wait(()=>win.qa.state.loaded);
 click('[data-action="demo-login"]');await wait(()=>win.qa.state.user?.email==='demo@motorcare.invalid'&&win.qa.state.loaded&&win.location.pathname==='/vehicle');
 assert.equal(win.qa.state.vehicles.length,15);assert.equal(win.document.querySelectorAll('.vehicle-card').length,15);
 for(const config of win.qa.state.catalog){
  const vehicle=win.qa.state.vehicles.find(v=>v.viewer_model===config.id);
  if(win.location.pathname!=='/vehicle'){win.qa.navigate('/vehicle');await wait(()=>win.qa.state.loaded);}
  click(`[data-action="select-route"][data-id="${vehicle.vehicle_id}"][data-route="/"]`);
  await wait(()=>win.qa.state.loaded&&win.mountedModels.at(-1)?.vehicleId===vehicle.vehicle_id);
  assert.equal(win.mountedModels.at(-1).id,config.id);assert.equal(win.mountedModels.at(-1).asset,config.asset);
  assert.match(query('.car-title h2').textContent,new RegExp(config.brand));
 }
 const selected=win.qa.state.selected;
 const input=query('#vehicle-color');input.value='#34a078';input.dispatchEvent(new win.Event('change',{bubbles:true}));
 await wait(()=>win.qa.state.loaded&&win.qa.state.vehicles.find(v=>v.vehicle_id===selected)?.color==='#34a078'&&win.mountedModels.at(-1)?.color==='#34a078');
 const vehicle=await fetch(`http://127.0.0.1:8000/api/vehicles/${selected}`,{headers:{Authorization:'Bearer '+win.qa.state.token}}).then(r=>r.json());
 assert.equal(vehicle.color,'#34a078');
 win.qa.navigate('/vehicle');await wait(()=>win.qa.state.loaded);click('[data-action="demo-seed"]');await pause(200);await wait(()=>win.qa.state.loaded);
 assert.equal(win.qa.state.vehicles.length,15);
 console.log('PASS demo UI: 15 database-backed car cards; five distinct selected asset paths; selected-model heading; colour saved to SQLite and passed to 3D viewer; reseeding does not duplicate vehicles. Renderer substituted, no GPU visual verification.');
 dom.window.close();
})().catch(e=>{console.error(e);dom.window.close();process.exitCode=1;});
