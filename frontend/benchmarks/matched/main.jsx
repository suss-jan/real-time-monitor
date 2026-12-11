import React,{useLayoutEffect,useState} from "react";
import {AgGridReact} from "ag-grid-react";
import "ag-grid-community/styles/ag-grid.css";
import "ag-grid-community/styles/ag-theme-quartz.css";
import {createRoot} from "react-dom/client";
import {HubConnectionBuilder,HttpTransportType,LogLevel} from "@microsoft/signalr";

const params=new URLSearchParams(location.search);
const backend=params.get("backend");
const transport=params.get("transport");
// Use browser epoch milliseconds to correlate received messages with backend timestamps.
const now=()=>performance.timeOrigin+performance.now();
const probe=window.probe={ready:false,error:null,events:[],renders:[],frames:[],gaps:0,duplicates:0,initialRevision:null,initialTick:null,signalrWireHookCount:0};
let revision=null,rows=new Map(),pending=[],updateView=null,grid=null,wireAt=0;
const encoder=new TextEncoder();
let wireBytes=0;
class TimedWebSocket extends WebSocket {
    // Capture the raw wire timestamp before SignalR protocol parsing.
    constructor(...args){super(...args);this.addEventListener("message",e=>{wireAt=now();probe.signalrWireHookCount++;wireBytes=typeof e.data==="string"?encoder.encode(e.data).length:0;});}
}
// Buffer until snapshot, check revision order, apply changed rows and record receipt evidence.
function receive(delta,at,size){
    if(revision===null){pending.push([delta,at,size]);return;}
    if(delta.revision<=revision){probe.duplicates++;return;}
    if(delta.revision!==revision+1)probe.gaps++;
    revision=delta.revision;
    const add=[],update=[];
    for(const r of delta.rows){
        (rows.has(r.id)?update:add).push(r);
        rows.set(r.id,r);
    }
    probe.events.push({revision,tick:delta.tick,at,readAt:delta.readAt,readyAt:delta.readyAt,
        children:delta.children,alerts:delta.alerts,rows:delta.rows,wireBytes:size});
    const view={revision,tick:delta.tick,at,count:rows.size,open:[...rows.values()].filter(r=>r.open).length};
    // Same 25 ms async transaction policy as the reference order blotter.
    // A batch can coalesce revisions; only the latest applied revision is eligible.
    grid.applyTransactionAsync({add,update},()=>{
        if(view.revision===revision)updateView(view);
    });
}
// Connect transport before requesting the snapshot to avoid missing startup deltas.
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
        grid.setGridOption("rowData",[...rows.values()]);
        updateView({revision,tick:snap.tick,at:0,count:rows.size,open:[...rows.values()].filter(r=>r.open).length});
        for(const [d,at,size] of pending)receive(d,at,size);
        pending=[];
        probe.ready=true;
    }catch(e){probe.error=String(e);}
}
const columns=[
    {field:"id",headerName:"Target",sort:"asc",sortIndex:1},
    {field:"expected",headerName:"Expected"},
    {field:"generated",headerName:"Generated"},
    {field:"shortfall",headerName:"Shortfall (pp)",valueFormatter:p=>p.value?.toFixed(2)??"—"},
    {field:"open",headerName:"Status",sort:"desc",sortIndex:0,valueFormatter:p=>p.value?"Open":"Normal"}
];
// Explicit display types: inferred boolean cells use a checkbox renderer rather than status text.
const defaults={flex:1,minWidth:90,sortable:true,resizable:true,filter:true,cellDataType:false};
// Stable target identities allow AG Grid to update rows rather than recreate the table.
const getRowId=p=>p.data.id;
// Start the connection only after the grid API is available.
const onGridReady=e=>{grid=e.api;connect();};

// Verify real, currently visible cells, excluding the virtualization buffer.
// A matching React header alone does not prove an AG Grid transaction rendered.
// Validate actual visible DOM cells against the applied row objects; return null if stale.
function visibleRows(view){
    const mismatch=reason=>{probe.lastGridMismatch=reason;return null;};
    if(grid.getDisplayedRowCount()!==view.count)return mismatch("displayed row count");
    const viewport=document.querySelector(".ag-body-viewport");
    if(!viewport||viewport.clientHeight===0)return mismatch("grid viewport unavailable");
    const top=viewport.scrollTop;
    const first=Math.floor(top/34);
    const last=Math.min(view.count-1,Math.ceil((top+viewport.clientHeight)/34)-1);
    const visible=[];
    for(let i=first;i<=last;i++){
        const data=grid.getDisplayedRowAtIndex(i)?.data;
        const row=document.querySelector('.ag-center-cols-container .ag-row[row-index="'+i+'"]');
        if(!data||!row||rows.get(data.id)!==data)return mismatch("row "+i+" absent or stale");
        const expected={id:data.id,expected:String(data.expected),generated:String(data.generated),
            shortfall:data.shortfall?.toFixed(2)??"—",open:data.open?"Open":"Normal"};
        for(const [field,value] of Object.entries(expected)){
            const actual=row.querySelector('[col-id="'+field+'"]')?.textContent.trim();
            if(actual!==value)return mismatch("row "+i+" "+field+": expected "+value+", observed "+actual);
        }
        visible.push({id:data.id,open:data.open});
    }
    probe.lastGridMismatch=null;
    return visible;
}
// Render the shared grid and record only revisions verified in the actual DOM.
function App(){
    const [view,setView]=useState({revision:0,tick:0,at:0,count:0,open:0});
    useLayoutEffect(()=>{updateView=setView;},[]);
    useLayoutEffect(()=>{
        if(!view.at)return;
        let cancelled=false,attempts=0;
        // Retry DOM verification on animation frames; do not count unrendered/coalesced revisions.
        const check=()=>{
            if(cancelled||view.revision!==revision)return;
            const marker=document.getElementById("revision");
            const visible=marker?.textContent===String(view.revision)?visibleRows(view):null;
            if(visible===null){
                if(++attempts<8)requestAnimationFrame(check);
                else probe.error="AG Grid DOM did not match applied revision "+view.revision+": "+(probe.lastGridMismatch??"header revision");
                return;
            }
            const committed=now();
            probe.renders.push({revision:view.revision,tick:view.tick,at:view.at,committed,open:view.open,visible});
            requestAnimationFrame(()=>probe.frames.push({revision:view.revision,tick:view.tick,at:now()}));
        };
        check();
        return ()=>{cancelled=true;};
    },[view]);
    return <><header>Revision <strong id="revision">{view.revision}</strong> · Targets {view.count} · Open alerts <strong>{view.open}</strong></header>
        <div className="ag-theme-quartz grid-host"><AgGridReact columnDefs={columns} defaultColDef={defaults}
            getRowId={getRowId} onGridReady={onGridReady} rowHeight={34} headerHeight={34}
            animateRows={false} asyncTransactionWaitMillis={25}/></div></>;
}
createRoot(document.getElementById("root")).render(<App/>);
