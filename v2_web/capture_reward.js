// 截奖励卡组选择页：注入 ready 状态（仅用于展示，不改服务端）
const fs = require('fs'); const http = require('http');
const PORT = 9223, PAGE_URL = 'http://127.0.0.1:5210/index.html';
const OUT = process.argv[2] || 'reward_capture.png';
function getJSON(p){return new Promise((res,rej)=>{http.get({host:'127.0.0.1',port:PORT,path:p},r=>{let d='';r.on('data',c=>d+=c);r.on('end',()=>res(JSON.parse(d)));}).on('error',rej);});}
(async()=>{
  const ts=await getJSON('/json/list'); let page=ts.find(t=>t.type==='page');
  const ws=new WebSocket(page.webSocketDebuggerUrl); let id=0; const w=new Map();
  ws.onmessage=e=>{const m=JSON.parse(e.data);if(m.id&&w.has(m.id)){w.get(m.id)(m);w.delete(m.id);}};
  await new Promise(r=>ws.onopen=r);
  const send=(method,params={})=>new Promise(res=>{const mid=++id;w.set(mid,res);ws.send(JSON.stringify({id:mid,method,params}));});
  const sleep=ms=>new Promise(r=>setTimeout(r,ms));
  await send('Page.enable');await send('Runtime.enable');
  await send('Emulation.setDeviceMetricsOverride',{width:1440,height:900,deviceScaleFactor:1,mobile:false});
  await send('Page.navigate',{url:PAGE_URL}); await sleep(3000);
  const expr=`(async function(){
    try{
      go('lobby'); await loadNewbie();
      NEWBIE.ready=true; NEWBIE.done=false; NEWBIE.step=3;
      NEWBIE.tasks.forEach(t=>t.state='done');
      var nav=document.querySelector('.nav[data-view="newbie"]');
      $$('.nav').forEach(x=>x.classList.remove('active'));
      $$('.view').forEach(x=>x.classList.remove('active'));
      if(nav) nav.classList.add('active');
      document.getElementById('view-newbie').classList.add('active');
      renderNewbie();
      return 'ok reward cards=' + document.querySelectorAll('.starter-card').length;
    }catch(e){return 'ERR '+e.message;}
  })()`;
  const r=await send('Runtime.evaluate',{expression:expr,returnByValue:true,awaitPromise:true});
  console.log('inject:',JSON.stringify(r.result)); await sleep(1200);
  const shot=await send('Page.captureScreenshot',{format:'png',captureBeyondViewport:false});
  fs.writeFileSync(OUT,Buffer.from(shot.result.data,'base64'));
  console.log('saved:',OUT,fs.statSync(OUT).size,'bytes');
  ws.close();process.exit(0);
})().catch(e=>{console.error(e);process.exit(1);});
