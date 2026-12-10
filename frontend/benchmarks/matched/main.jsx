import React,{useLayoutEffect,useState} from "react";
import {createRoot} from "react-dom/client";
import {HubConnectionBuilder,HttpTransportType,LogLevel} from "@microsoft/signalr";

const params=new URLSearchParams(location.search);
const backend=params.get("backend");
const transport=params.get("transport");
const now=()=>performance.timeOrigin+performance.now();
const probe=window.probe={ready:false,error:null,events:[],renders:[],frames:[],gaps:0,duplicates:0,initialRevision:null,initialTick:null,signalrWireHookCount:0};
let revision=null,rows=new Map(),pending=[],updateView=null,wireAt=0;
const encoder=new TextEncoder();
let wireBytes=0;
class TimedWebSocket extends WebSocket {
    constructor(...args){super(...args);this.addEventListener("message",e=>{wireAt=now();probe.signalrWireHookCount++;wireBytes=typeof e.data==="string"?encoder.encode(e.data).length:0;});}
}
function receive(delta,at,size){
    if(revision===null){pending.push([delta,at,size]);return;}
    if(delta.revision<=revision){probe.duplicates++;return;}
    if(delta.revision!==revision+1)probe.gaps++;
    revision=delta.revision;
    for(const r of delta.rows)rows.set(r.id,r);
    probe.events.push({revision,tick:delta.tick,at,readAt:delta.readAt,readyAt:delta.readyAt,
        children:delta.children,alerts:delta.alerts,rows:delta.rows,wireBytes:size});
    // Shared visible view: active alerts first, then stable ID, 30 visible rows.
    const ordered=[...rows.values()].sort((a,b)=>Number(b.open)-Number(a.open)||a.id.localeCompare(b.id));
    updateView({revision,tick:delta.tick,at,visible:ordered.slice(0,30),count:rows.size,open:ordered.filter(r=>r.open).length});
}
async function connect(){
    try{
        if(transport==="signalr"){
            const c=new HubConnectionBuilder().withUrl(backend+"/hub",{
                transport:HttpTransportType.WebSockets,skipNegotiation:true,WebSocket:TimedWebSocket
            }).configureLogging(LogLevel.Error).build();
            c.on("Delta",d=>{if(!wireAt){probe.error="SignalR wire timestamp hook unavailable";return;}receive(d,wireAt,wireBytes);});c.onclose(e=>{probe.error=String(e||"Connection closed");});
            await c.start();
        }else{
            const ws=new WebSocket(backend.replace(/^http/,"ws")+"/ws");
            ws.onmessage=e=>{const at=now();receive(JSON.parse(e.data),at,encoder.encode(e.data).length);};
            ws.onclose=()=>{probe.error="Connection closed";};
            await new Promise((resolve,reject)=>{ws.onopen=resolve;ws.onerror=reject;});
        }
        const response=await fetch(backend+"/snapshot");
        if(!response.ok)throw Error("snapshot unavailable");
        const snap=await response.json();
        revision=snap.revision;probe.initialRevision=revision;probe.initialTick=snap.tick;
        rows=new Map(snap.rows.map(r=>[r.id,r]));
        for(const [d,at,size] of pending)receive(d,at,size);
        pending=[];
        probe.ready=true;
    }catch(e){probe.error=String(e);}
}
function App(){
    const [view,setView]=useState({revision:0,tick:0,at:0,visible:[],count:0,open:0});
    useLayoutEffect(()=>{
        updateView=setView;connect();
    },[]);
    useLayoutEffect(()=>{
        if(!view.at)return;
        const marker=document.getElementById("revision");
        if(marker.textContent!==String(view.revision)){probe.error="DOM revision mismatch";return;}
        const committed=now();
        probe.renders.push({revision:view.revision,tick:view.tick,at:view.at,committed,open:view.open,visible:view.visible.map(r=>({id:r.id,open:r.open}))});
        requestAnimationFrame(()=>probe.frames.push({revision:view.revision,tick:view.tick,at:now()}));
    },[view]);
    return <><header>Revision <strong id="revision">{view.revision}</strong> · Targets {view.count} · Open alerts <strong>{view.open}</strong></header>
        <table><thead><tr><th>Target</th><th>Expected</th><th>Generated</th><th>Shortfall (pp)</th><th>Status</th></tr></thead>
        <tbody>{view.visible.map(r=><tr key={r.id}><td>{r.id}</td><td>{r.expected}</td><td>{r.generated}</td><td>{r.shortfall?.toFixed(2)??"—"}</td><td>{r.open?"Open":"Normal"}</td></tr>)}</tbody></table></>;
}
createRoot(document.getElementById("root")).render(<App/>);
