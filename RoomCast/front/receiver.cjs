'use strict';
// LAN receiver page on port 8890. Video only: room sound goes over SonoBus.
const http = require('node:http'), fs = require('node:fs'), path = require('node:path');
const dir=path.join(process.env.XDG_RUNTIME_DIR,'roomcast');
let ip='',server=null;
function permit(req) {
  const remote=req.socket.remoteAddress, origin='http://'+ip+':8890';
  return /^192\.168\.10\.\d{1,3}$/.test(remote) && req.headers.host===ip+':8890' &&
         (!req.headers.origin || req.headers.origin===origin);
}
function httpRequest(req,res){
  const fail=code=>{res.writeHead(code);res.end()};
  if(!permit(req))return fail(403);
  res.setHeader('Cache-Control','no-store');
  res.setHeader('X-Content-Type-Options','nosniff');
  res.setHeader('X-Frame-Options','DENY');
  if(req.method==='GET' && (req.url==='/' || req.url==='/screen/')){
    res.setHeader('Content-Type','text/html; charset=utf-8');
    return res.end(fs.readFileSync(path.join(__dirname,'receiver.html')));
  }
  // Same-origin, fixed-route WHEP signaling. The media goes directly to MediaMTX via ICE.
  if(req.method!=='POST' || req.url!=='/video')return fail(404);
  let body='';
  req.setEncoding('utf8');
  req.on('data',s=>{body+=s;if(body.length>65536)req.destroy()});
  req.on('end',async()=>{
    if(!body.startsWith('v=0') || !ip)return fail(400);
    try{
      const response=await fetch('http://'+ip+':8889/room/whep',{method:'POST',redirect:'error',
        headers:{'Content-Type':'application/sdp','User-Agent':(req.headers['user-agent']||'RoomCast').slice(0,250)},
        body,signal:AbortSignal.timeout(7000)});
      if(!response.ok){await response.body?.cancel();return fail(503)}
      const sdp=await response.text();
      res.writeHead(200,{'Content-Type':'application/sdp'});res.end(sdp);
    }catch{fail(503)}
  });
}
function open(addr){
  ip=addr;
  server=http.createServer({maxHeaderSize:8192,requestTimeout:10000,headersTimeout:7500},httpRequest);
  server.maxConnections=40;
  server.on('error',e=>{console.error(e.message);process.exit(1)});
  server.listen(8890,ip,()=>console.log('Receiver page ready on '+ip));
}
function close(){
  if(server){server.close();server.closeAllConnections()}
  ip='';server=null;
}
// Follow the relay's LAN address. The receiver may start before the relay has one.
function tick(){
  let state={};
  try{state=JSON.parse(fs.readFileSync(path.join(dir,'status.json'),'utf8'))}catch{}
  const addr=state.lan==='192.168.10.0/24' && /^192\.168\.10\.\d+$/.test(state.ip) ? state.ip : '';
  if(addr!==ip){close();if(addr)open(addr)}
}
setInterval(tick,200);tick();
process.on('SIGTERM',()=>{close();process.exit(0)});
