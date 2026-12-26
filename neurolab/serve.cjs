// Node 22. Serve only the lab, and run the shared FlyWire worker on the host.
const http=require('node:http'),fs=require('node:fs'),path=require('node:path')
global.self=global
global.importScripts=()=>require('./reader.js')
let resolve,loading,runResult
global.postMessage=d=>{
 if(d.error){if(resolve)resolve(false); console.error(d.error);return}
 if(d.ready&&d.n===138639)resolve(true)
 if(d.events)runResult=d
}
require('./engine.js')
async function simulate(mode){
 if(!loading){
  loading=new Promise(r=>resolve=r)
  global.onmessage({data:{load:true}})
 }
 if(!await loading){loading=null;throw Error('Network download failed')}
 runResult=null
 await global.onmessage({data:{mode,hz:200}})
 if(!runResult)throw Error('Missing simulation')
 return runResult
}
http.createServer(async(req,res)=>{
 let url=new URL(req.url,'http://localhost'),file=url.pathname.slice(1)||'flight.html'
 if(req.method!=='GET')return res.writeHead(405).end()
 if(file==='trial'){
  let mode=Number(url.searchParams.get('mode'))
  if(![0,1,2].includes(mode))return res.writeHead(400).end()
  try{let result=await simulate(mode);res.writeHead(200,{'Content-Type':'application/json','Cache-Control':'no-store'});res.end(JSON.stringify(result))}
  catch(e){console.error(e);res.writeHead(503).end()}
  return
 }
 if(!/^(flight|normal|index|world)\.html$|^(reader|engine|quiet)\.js$|^(body[0-5]|flygym-license|flybody-license)\.txt$/.test(file))return res.writeHead(404).end()
 fs.readFile(path.join(__dirname,file),(err,buf)=>{
  if(err)return res.writeHead(404).end()
  const type={html:'text/html',js:'text/javascript',txt:'text/plain'}[file.split('.').pop()]
  res.writeHead(200,{'Content-Type':type+'; charset=utf-8'})
  res.end(file==='flight.html'?buf.toString().replace('const remote=false','const remote=true').replace('The first trial loads about 104 MB.','The server loads 104 MB on its first trial.'):buf)
 })
}).listen(8788,'127.0.0.1',()=>console.log('NeuroLab ready on port 8788'))
