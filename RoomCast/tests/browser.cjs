const {chromium}=require('playwright-core'),fs=require('fs'),assert=require('assert').strict;
const [web,overlay]=require('./test-ports.json');
const url='http://127.0.0.1:'+web, local='http://127.0.0.1:'+overlay;
(async()=>{
const browser=await chromium.launch({executablePath:'/usr/bin/google-chrome',headless:true,args:['--mute-audio','--disable-dev-shm-usage','--disable-background-networking','--disable-gpu','--no-first-run']});
try{
 const context=await browser.newContext({viewport:{width:1152,height:840}});
 const errors=[];
 context.on('page',page=>{
   page.on('response',r=>{if(r.status()>=400)console.log('STATUS',r.status(),r.url())})
   page.on('pageerror',e=>errors.push(String(e)));
   page.on('console',m=>{if(m.type()==='error'&&!m.text().includes('404'))errors.push(m.text())});
   page.setDefaultTimeout(5000);
 });
 const p=await context.newPage(), t=await context.newPage();
 await t.setViewportSize({width:960,height:540});
 await t.goto(local); await p.goto(url);
 await p.waitForSelector('#voices button:enabled');
 const click=async(selector)=>{await p.locator(selector).click();await p.waitForSelector(selector+'[aria-pressed=true]:enabled')};
 const mode=slide=>click('[data-mode='+slide+']');
 await mode('auto');
 if(await p.locator('#voices button[aria-pressed=true]').textContent()!=='Normal')await click('#voices button:nth-child(1)');
 await p.screenshot({path:'desktop.png',fullPage:true});
 for(const width of [320,375,390,414,540,768,806,850,1024]){
   await p.setViewportSize({width,height:840});
   if(width===390)await p.screenshot({path:'phone.png',fullPage:true});
   const layout=await p.evaluate(()=>[document.body.scrollWidth<=innerWidth,...[...document.querySelectorAll('button,h2, .room')].filter(b=>b.offsetWidth).map(b=>b.scrollWidth<=b.clientWidth+1)]);
   assert.ok(layout.every(Boolean),'overflow at '+width+' '+layout)
 }
 console.log('All 9 responsive widths passed');
 await mode('half');
 await t.waitForSelector('#half:visible');assert.ok(await t.locator('#standby').isHidden());
 await t.screenshot({path:'projected-half.png'});
 await p.reload(); await p.waitForSelector('[data-mode=half][aria-pressed=true]');
 await mode('on');await t.waitForSelector('#standby:visible');assert.ok(await t.locator('#half').isHidden());
 await t.screenshot({path:'projected-full.png'});
 await mode('off');await t.waitForSelector('#standby',{state:'hidden'});assert.ok(await t.locator('#half').isHidden());
 await t.screenshot({path:'projected-live.png',omitBackground:true});
 await mode('auto');await t.waitForSelector('#standby:visible');
 console.log('Title modes, live transparency, stale signal fallback and persistence passed');
 for(let i=2;i<=13;i++)await click('#voices button:nth-child('+i+')');
 await p.locator('#amount').focus();await p.keyboard.press('End');
 await p.waitForFunction(()=>document.getElementById('percent').textContent==='100%'&&!document.getElementById('amount').disabled);
 assert.equal((await (await context.request.get(url+'/state')).json()).voice.strength,100);
 await click('#voices button:nth-child(1)');
 await p.locator('#amount').evaluate(el=>{el.value='65';el.dispatchEvent(new Event('change'));});
 await p.waitForFunction(()=>document.getElementById('percent').textContent==='65%'&&!document.getElementById('amount').disabled);
 assert.ok(await p.locator('#setup').isHidden());
 assert.equal(await p.locator('#receiver').inputValue(),'http://192.168.10.19:8890/screen/');
 console.log('All voice buttons plus keyboard strength passed');
 await p.route('**/state', async route=>route.abort("internetdisconnected"));
 await p.waitForFunction(()=>document.getElementById('status').textContent==='Reconnecting',null,{timeout:8500});
 assert.equal(await p.locator('#slides button:enabled, #voices button:enabled').count(),0);
 await p.unroute('**/state');
 await p.waitForSelector('#voices button:enabled');
 assert.equal(errors.filter(x=>!x.includes('net::ERR_INTERNET_DISCONNECTED')).length,0,errors.join(','));
 console.log('Disconnect, reconnect passed. No browser errors.');
}finally{await browser.close()}
})().catch(e=>{console.error(e.message,e.stack);process.exitCode=1});
