"use strict";
const $ = id => document.getElementById(id);
const node = (tag, text, cls) => {
  const e = document.createElement(tag);
  if (text !== undefined) e.textContent = text;
  if (cls) e.className = cls;
  return e;
};
const samples = [
 ["Night service", "The last train rolled into the station just before midnight. A whistle. Nobody moved. A fox trotted across the track and vanished under a hedge. We waited for the lights. A porter waved. Doors opened along the platform in a neat row. The train left. The night was quiet again."],
 ["The upper path", "Wind lifted the grass. Wind rattled the gate. Wind pushed the clouds across the valley until the whole hillside seemed to move. Down at the mill two men bent over the wheel that fed the village. We stopped. The wind dropped."],
 ["Market hours", "Rain. A bell. The market opened. The market traders brought baskets of pears to the square. A little later the children came with pennies and paper bags. The bell rang again. Rain returned. We ran home under a newspaper."]
];

// Same six sentences, in two orders. Each long sentence has ten words.
const harbour = [
  "Fog settled.", "Bells sounded.", "Waves rose.",
  "The last ferry crossed the bay before the daylight faded.",
  "A keeper watched the signal from the far harbour wall.",
  "Three small boats returned together as the storm moved east."
];

function rhythm(results) {
  const panel=$("rhythm"), rows=results.filter(r=>r.trace?.length>1);
  panel.replaceChildren();
  panel.hidden=rows.length<2;
  if(panel.hidden)return;
  const peak=Math.max(...rows.map(r=>Math.max(...r.trace)));
  panel.append(node("h3","How much does the pace change?"),
    node("p","Each bar is one sentence. Both axes use the same scale across texts. The number is the average absolute change in word count between neighbours, over the first 72 sentences at most.","note"));
  for(const r of rows){
    const line=node("div",undefined,"rhythmRow");
    const a=r.trace;
    const change=a.slice(1).reduce((sum,n,i)=>sum+Math.abs(n-a[i]),0)/(a.length-1);
    const chart=wave(a,peak);
    chart.setAttribute("viewBox","0 0 "+(Math.max(20,...rows.map(x=>x.trace.length))*12)+" 108");
    chart.setAttribute("preserveAspectRatio","xMinYMid meet");
    line.append(node("strong",r.filename),chart,node("b",fmt(change)+" words"));
    panel.append(line);
  }
}

function wave(lengths,high=Math.max(...lengths,1)) {
  const svg = document.createElementNS("http://www.w3.org/2000/svg","svg");
  svg.setAttribute("viewBox","0 0 "+(lengths.length*12)+" 108");
  svg.setAttribute("class","wave");
  svg.setAttribute("role","img");
  svg.setAttribute("aria-label","Words per sentence in order, "+lengths.join(", "));
  lengths.forEach((n,i)=>{
    const bar=document.createElementNS(svg.namespaceURI,"rect"), h=n/high*100;
    for (const [k,v] of Object.entries({x:12*i+2,y:(108-h)/2,height:h,width:8,rx:4})) bar.setAttribute(k,v);
    const title=document.createElementNS(svg.namespaceURI,"title");
    title.textContent="Sentence "+(i+1)+", "+n+" words";
    bar.append(title); svg.append(bar);
  });
  return svg;
}
const fmt = n => n==null ? "—" : n.toLocaleString("en-GB",{maximumFractionDigits:2});

async function send(path,body) {
  const headers={"X-Cadence":"1"};
  if(typeof body==="string")headers["Content-Type"]="application/json";
  const res=await fetch(path,{method:"POST",headers,body,signal:AbortSignal.timeout(90000)});
  const result=await res.json().catch(()=>null);
  if(!res.ok || !result)throw Error(result?.error || "Server busy. Please try again.");
  return result;
}

function ranked(title,rows) {
  const part=node("section");part.append(node("h3",title));
  if(!rows.length)part.append(node("p","No matching words."));
  for(const [term,count] of rows){
    const e=node("div",undefined,"rank"),meter=node("meter");
    meter.max=rows[0][1];meter.value=count;meter.setAttribute("aria-label",term);
    e.append(node("span",term),meter,node("strong",fmt(count)));part.append(e);
  }
  return part;
}

function selectRow(row,r) {
  for(const other of $("grid").querySelectorAll("tr"))other.classList.toggle("selected",other===row);
  const detail=$("focus");detail.hidden=false;
  detail.replaceChildren(node("h2",r.filename),node("p","SHA-256  "+r.id+" · First analysed "+r.at.substring(0,19).replace("T"," ")+" UTC","note"));
  if(r.trace?.length){
    detail.append(node("h3","Words per sentence"),wave(r.trace),
      node("p","Showing "+r.trace.length+" of "+fmt(r.sentences)+" sentences in reading order. Each bar is scaled to this excerpt’s longest sentence.","note"));
  }
  const pair=node("div",undefined,"duo");
  if(r.words)pair.append(ranked("Frequent words",r.words));
  if(r.openings)pair.append(ranked("Sentence openings",r.openings));
  if(pair.childElementCount)detail.append(pair);
}

function show(results,options) {
  const t=node("table"),head=t.createTHead().insertRow(),body=t.createTBody();
  const labels=["Text","Source","Server ms","Words","Sentences"];
  if(options.includes("length"))labels.push("Mean","Median","SD");
  if(options.includes("words"))labels.push("Top word");
  if(options.includes("openings"))labels.push("Opening");
  labels.forEach(l=>head.append(node("th",l)));
  $("grid").replaceChildren(t); $("output").hidden=false; $("focus").hidden=true;
  for (const r of results){
    const row=body.insertRow();
    if(r.error){
      row.insertCell().textContent=r.filename;
      const cell=row.insertCell();cell.className="error";cell.colSpan=labels.length-1;
      cell.textContent=r.error;continue;
    }
    const link=node("button",r.filename,"link");
    link.onclick=()=>selectRow(row,r);row.insertCell().append(link);
    const c=row.insertCell();c.className=r.reused?"hit":"miss";c.textContent=r.reused?"Cached":"New";
    let values=[r.ms,r.tokens,r.sentences];
    if(r.length)values.push(r.length.mean,r.length.median,r.length.sd);
    for(const n of values)row.insertCell().textContent=fmt(n);
    for(const k of ["words","openings"])if(r[k])row.insertCell().textContent=r[k][0]?.[0]||"—";
    if($("focus").hidden)selectRow(row,r);
  }
  rhythm(results);
  const ticket=results.find(r=>r.receipt);
  const pub=$("publish");
  pub.hidden=!ticket;pub.disabled=false;
  $("notice").textContent=ticket?"Publish the pending results now or wait for the scheduled refresh.":"";
  pub.onclick=async()=>{
    pub.disabled=true;
    try{
      const run=await send("/publish",JSON.stringify({id:ticket.id,receipt:ticket.receipt}));
      pub.hidden=true;
      const link=node("a","View collection");link.href="/collection";
      $("notice").replaceChildren(node("strong",run.added+" added · "+run.total+" distinct texts"),link);
    }catch(err){$("notice").textContent=err.message;pub.disabled=false;}
  };
  $("output").scrollIntoView({block:"start"});
}

if($("studio")){
  const illustration=samples.flatMap(s=>s[1].split(/[.!?]+/).filter(x=>x.trim()).map(x=>x.trim().split(/\s+/).length));
  $("motif").append(wave(illustration));
  let queue=[],busy=false;
  function load(files){
    if(busy)return;
    if(files.length>20){$("status").textContent="Choose up to 20 files.";return;}
    queue=Array.from(files);$("output").hidden=true;
    $("files").hidden=!files.length;$("files").replaceChildren();
    queue.forEach((file,i)=>{
      const tag=node("button",file.name+"  ×");tag.type="button";tag.setAttribute("aria-label","Remove "+file.name);
      tag.onclick=()=>load(queue.filter((_,j)=>i!==j));$("files").append(tag);
    });
    $("status").textContent=queue.length?queue.length+" selected":"No files selected";
  }
  $("choose").onclick=()=>$("picker").click();
  $("picker").onchange=e=>{load(e.target.files);e.target.value="";};
  $("samples").onclick=()=>load(samples.map(([name,body])=>new File([body],name+".txt",{type:"text/plain"})));
  $("pair").onclick=()=>{
    const orders=[[0,1,2,3,4,5],[0,3,1,4,2,5]];
    document.querySelector('input[value="length"]').checked=true;
    load(orders.map((order,i)=>new File([order.map(n=>harbour[n]).join(" ")],
      i?"Harbour alternating.txt":"Harbour grouped.txt",{type:"text/plain"})));
    $("status").textContent="Same six sentences, two orders. Select Analyse texts.";
  };
  const zone=$("drop");
  zone.ondragover=e=>{e.preventDefault();zone.classList.add("over");};
  zone.ondragleave=()=>zone.classList.remove("over");
  zone.ondrop=e=>{e.preventDefault();zone.classList.remove("over");load(e.dataTransfer.files);};
  $("studio").onsubmit=async e=>{
    e.preventDefault(); if(busy)return;
    const metrics=new FormData(e.target).getAll("metric");
    if(!metrics.length || !queue.length){$("status").textContent="Choose a file and a measure first.";return;}
    busy=true;
    const controls=e.target.querySelectorAll("input,button");
    controls.forEach(c=>c.disabled=true);$("output").hidden=true;
    const results=[],start=performance.now();
    let next=0,done=0;
    $("status").textContent="Analysing…";
    async function take(){
      while(next<queue.length){
        const i=next++,file=queue[i],data=new FormData();
        data.append("text",file);
        metrics.forEach(m=>data.append("metric",m));
        try{
          if(file.size>4194304)throw Error("The limit is 4 MiB.");
          results[i]=await send("/measure",data);
        }catch(err){results[i]={filename:file.name,error:err.message};}
        $("status").textContent=(++done)+" of "+queue.length+" finished";
      }
    }
    try{
      await Promise.all(Array.from({length:Math.min(4,queue.length)},take));
      $("status").textContent=results.filter(x=>!x.error).length+" of "+queue.length+" analysed in "+fmt((performance.now()-start)/1000)+" s";
      show(results,metrics);
    }finally{busy=false;controls.forEach(c=>c.disabled=false);}
  };
}
