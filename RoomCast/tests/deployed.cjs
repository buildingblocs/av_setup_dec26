const {chromium}=require("playwright-core"),assert=require('node:assert/strict');
// Explicit opt-in. The other web tests run against a loopback fixture.
const url = process.argv[2];
if (!/^http:\/\/192\.168\.10\.\d{1,3}:8891\/$/.test(url || '')) {
  console.error('Supply the crew controller URL, including the trailing slash.');
  process.exit(2);
}
(async()=>{
 const b=await chromium.launch({executablePath:'/usr/bin/google-chrome',headless:true,args:['--mute-audio','--disable-background-networking','--disable-gpu']});
 try {
  const p=await b.newPage({viewport:{width:390,height:844},isMobile:true,hasTouch:true});
  const bad=[];
  await p.route('**/*',route=>{
   const r=route.request();
   if(r.method()!=='GET'||!r.url().startsWith(url)){bad.push(r.url());return route.abort()}
   return route.continue();
  });
  p.on('pageerror',e=>bad.push(String(e)));
  await p.goto(url,{timeout:7000});
  await p.waitForSelector('button[data-mode="half"]:enabled',{timeout:5000});
  assert.equal(await p.locator('#rooms .room').count(),2);
  assert.equal(await p.locator('#voices button').count(),13);
  assert.equal(await p.locator('#rec').isHidden(),true);
  assert.deepEqual(await p.evaluate(()=>Array.from(document.images).map(i=>i.naturalWidth)),[960,960]);
  await p.screenshot({path:'lan-phone.png',fullPage:true});
  assert.deepEqual(bad,[]);console.log('LAN phone page, thumbnails, 2 live rooms, 13 voices, recording off. GET only.');
 }finally{await b.close()}
})().catch(e=>{console.error(e.message);process.exitCode=1})
