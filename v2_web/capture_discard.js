// 截弃牌堆弹层：注入带弃牌的对局 state，切战斗屏，点我方弃牌按钮
const fs = require('fs'); const http = require('http');
const PORT=9223, PAGE_URL='http://127.0.0.1:5210/index.html';
const STATE=JSON.parse(fs.readFileSync('discard_state.json','utf-8'));
const OUT=process.argv[2]||'discard_capture.png';
function getJSON(p){return new Promise((res,rej)=>{http.get({host:'127.0.0.1',port:PORT,path:p},r=>{let d='';r.on('data',c=>d+=c);r.on('end',()=>res(JSON.parse(d)));}).on('error',rej);});}
(async()=>{
  const ts=await getJSON('/json/list');let page=ts.find(t=>t.type==='page');
  const ws=new WebSocket(page.webSocketDebuggerUrl);let id=0;const w=new Map();
  ws.onmessage=e=>{const m=JSON.parse(e.data);if(m.id&&w.has(m.id)){w.get(m.id)(m);w.delete(m.id);}};
  await new Promise(r=>ws.onopen=r);
  const send=(m,p={})=>new Promise(res=>{const mid=++id;w.set(mid,res);ws.send(JSON.stringify({id:mid,method:m,params:p}));});
  const sleep=ms=>new Promise(r=>setTimeout(r,ms));
  await send('Page.enable');await send('Runtime.enable');
  await send('Emulation.setDeviceMetricsOverride',{width:1440,height:900,deviceScaleFactor:1,mobile:false});
  await send('Page.navigate',{url:PAGE_URL});await sleep(3000);
  // 先单独注入 STATE（避免大对象嵌套进模板字符串）
  await send('Runtime.evaluate',{expression:'STATE='+JSON.stringify(STATE)+"; BID='x'; SEL=null;"});
  const expr=`(function(){
    try{
      go('battle');
      renderBoard();
      var b=document.getElementById('btnMeDiscard');
      if(!b) return 'ERR no btn';
      b.click();
      var rows=document.querySelectorAll('.discard-row').length;
      return 'ok modalHidden='+document.getElementById('discardModal').hidden+' rows='+rows;
    }catch(e){return 'ERR '+e.message}
  })()`;
  const r=await send('Runtime.evaluate',{expression:expr,returnByValue:true});
  console.log('inject:',JSON.stringify(r.result));await sleep(1000);
  const shot=await send('Page.captureScreenshot',{format:'png',captureBeyondViewport:false});
  fs.writeFileSync(OUT,Buffer.from(shot.result.data,'base64'));
  console.log('saved:',OUT,fs.statSync(OUT).size,'bytes');
  ws.close();process.exit(0);
})().catch(e=>{console.error(e);process.exit(1);});
