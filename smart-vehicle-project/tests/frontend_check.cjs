const fs=require('node:fs');
const assert=require('node:assert/strict');
const {JSDOM}=require('jsdom');
const root=require('node:path').resolve(__dirname,'../frontend')+'/';
const dom=new JSDOM(fs.readFileSync(root+'index.html','utf8'),{url:'http://127.0.0.1:8000/',runScripts:'outside-only',pretendToBeVisual:true});
const win=dom.window;
win.fetch=(path,options)=>fetch(new URL(path,win.location.origin),options);
win.scrollTo=()=>{};
win.HTMLDialogElement.prototype.showModal=function(){this.open=true;};
win.HTMLDialogElement.prototype.close=function(){this.open=false;};
const src=fs.readFileSync(root+'app.js','utf8').replace("import('/viewer.js')","Promise.resolve({mountViewer:async()=>({dispose(){}})})");
win.eval(src+'\nwindow.qa={state,reload,navigate};');
const pause=ms=>new Promise(r=>setTimeout(r,ms));
async function wait(predicate){for(let i=0;i<100;i++){if(predicate())return;await pause(30);}throw Error('Timed out waiting for frontend state');}
const query=s=>{const el=win.document.querySelector(s);assert(el,'Missing '+s);return el;};
const click=s=>query(s).dispatchEvent(new win.MouseEvent('click',{bubbles:true,cancelable:true}));
function values(fields){for(const [name,value] of Object.entries(fields))query('#modal [name="'+name+'"]').value=value;}
async function submit(){const form=query('#modal-form');assert(form.checkValidity(),'HTML form is invalid');form.dispatchEvent(new win.Event('submit',{bubbles:true,cancelable:true}));await wait(()=>!query('#modal').open||query('.form-error').textContent);assert.equal(query('.form-error').textContent,'');await wait(()=>win.qa.state.loaded);}
(async()=>{
 await wait(()=>win.qa.state.loaded);
 assert.match(query('h1').textContent,/Good to go/);
 assert.equal(query('.callout.fuel').getAttribute('href'),'/fuel');
 click('.callout.fuel');await wait(()=>win.qa.state.loaded);
 assert.equal(win.location.pathname,'/fuel');assert.match(query('h1').textContent,/Every refill/);
 click('[data-action="login"]');click('#modal [data-action="register"]');
 const email='qa-'+Date.now()+'@example.com';
 values({name:'QA Test',email,password:'LocalTestPassword123'});await submit();
 assert(win.qa.state.token);assert.equal(win.qa.state.user.name,'QA Test');
 click('[data-action="vehicle-add"]');values({registration_number:'QA'+Date.now(),brand:'Honda',model:'City',current_odometer:'1000'});await submit();
 assert.equal(win.qa.state.vehicles.length,1);
 for(const [odometer,litres,full] of [[1000,30,true],[1100,5,false],[1300,15,true]]){
  click('[data-action="fuel-add"]');values({odometer:String(odometer),litres:String(litres),price_per_litre:'100'});
  query('#modal [name="is_full_tank"]').checked=full;
  await submit();
 }
 assert.equal(win.qa.state.summary.efficiency.average_km_per_litre,15);
 assert.equal(query('tbody').children.length,3);
 assert.match(query('.content').textContent,/5,000/);
 click('.nav a[href="/maintenance"]');await wait(()=>win.qa.state.loaded);
 click('[data-action="schedule-add"]');values({service_type:'Oil change',due_odometer:'1300'});await submit();
 assert.equal(win.qa.state.summary.due_services,1);
 assert(win.qa.state.notifications.some(n=>n.kind==='due'));
 click('[data-action="complete"]');values({cost:'500'});await submit();
 assert.equal(win.qa.state.summary.due_services,0);
 assert.equal(win.qa.state.schedules[0].status,'completed');
 click('.nav a[href="/reports"]');await wait(()=>win.qa.state.loaded);
 assert.equal(win.qa.state.report.annual_total_cost,'5500.00');
 assert.equal(query('.report-bars').children.length,12);
 click('[data-action="theme"]');assert.equal(win.document.documentElement.dataset.theme,'dark');
 click('[data-action="theme"]');assert.equal(win.document.documentElement.dataset.theme,'light');
 click('.nav a[href="/notifications"]');await wait(()=>win.qa.state.loaded);
 assert(query('.notification-text').textContent.includes('Oil change'));
 click('.nav a[href="/"]');await wait(()=>win.qa.state.loaded);
 click('.callout.vehicle');await wait(()=>win.qa.state.loaded);assert.equal(win.location.pathname,'/vehicle');
 click('[data-action="account"]');click('[data-action="logout"]');await wait(()=>!win.qa.state.token&&win.qa.state.loaded);
 assert.equal(win.sessionStorage.getItem('motorcare_token'),null);
 console.log('PASS: signed-out navigation, registration, vehicle creation, full and partial refills, 15 km/L result, due reminder, service completion, 12-month expenses, dark/light modes, notifications, vehicle route and logout.');
 dom.window.close();
})().catch(e=>{console.error(e);dom.window.close();process.exitCode=1;});
