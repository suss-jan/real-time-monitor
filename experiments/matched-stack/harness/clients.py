"""Lightweight transport consumers used alongside real Chromium clients."""
import asyncio
import json
import websockets
from .backend import snapshot_http
from .clock import now
from .constants import PORT

class Client:
    """Track revisions, receipt times, payload bytes and correctness evidence per session."""
    # Initialize per-client counters and the pre-snapshot delta buffer.
    def __init__(self,stack,shared_evidence=None):
        self.shared_evidence=shared_evidence
        self.stack=stack;self.events=[];self.pending=[];self.rev=None;self.gaps=0;self.duplicates=0;self.error=None;self.wire_bytes=0
    # Record each new revision once; count gaps and duplicates.
    def accept(self,d,at,wire_bytes=0):
        if self.rev is None:self.pending.append((d,at,wire_bytes));return
        if d["revision"]<=self.rev:self.duplicates+=1;return
        if d["revision"]!=self.rev+1:self.gaps+=1
        self.rev=d["revision"]
        evidence=(d["children"],d["alerts"],d["rows"])
        if self.shared_evidence is not None:
            # Reuse only equal decoded evidence across sessions; retain all discrepant payloads.
            canonical=self.shared_evidence.setdefault(self.rev,evidence)
            if evidence==canonical:evidence=canonical
        self.events.append(dict(revision=self.rev,tick=d["tick"],at=at,readAt=d["readAt"],readyAt=d["readyAt"],
                                children=evidence[0],alerts=evidence[1],rows=evidence[2],wireBytes=wire_bytes))
    # Decode native WebSocket or SignalR JSON frames without changing the wire timestamp.
    def frames(self,raw,at):
        self.wire_bytes+=len(raw.encode('utf-8'))
        if self.stack=="dotnet-signalr":
            for frame in raw.split("\x1e"):
                if not frame:continue
                msg=json.loads(frame)
                if msg.get("type")==1 and msg.get("target")=="Delta":self.accept(msg["arguments"][0],at,len(frame.encode("utf-8"))+1)
                if msg.get("type")==7:raise RuntimeError("SignalR closed")
        else:self.accept(json.loads(raw),at,len(raw.encode("utf-8")))
    # Read continuously and retain unexpected connection errors.
    async def read(self):
        try:
            async for raw in self.ws:self.frames(raw,now())
            self.error="closed"
        except asyncio.CancelledError:raise
        except Exception as e:self.error=str(e)
    # Connect, negotiate SignalR if needed, and reconcile buffered deltas with an HTTP snapshot.
    async def start(self):
        path="/hub" if self.stack=="dotnet-signalr" else "/ws"
        self.ws=await websockets.connect(f"ws://127.0.0.1:{PORT}"+path,compression=None,max_size=None)
        if self.stack=="dotnet-signalr":
            await self.ws.send('{"protocol":"json","version":1}\x1e')
            raw=await asyncio.wait_for(self.ws.recv(),5)
            parts=raw.split("\x1e")
            if json.loads(parts[0]).get("error"):raise RuntimeError(raw)
            if len(parts)>1:self.frames("\x1e".join(parts[1:]),now())
        self.task=asyncio.create_task(self.read())
        snap=await asyncio.to_thread(snapshot_http)
        self.rev=self.initial_revision=snap["revision"];self.initial_tick=snap["tick"]
        for d,at,size in self.pending:self.accept(d,at,size)
        self.pending=[]
    # Cancel the reader and close the socket during deliberate teardown.
    async def stop(self):
        if hasattr(self,"task"):
            self.task.cancel();await asyncio.gather(self.task,return_exceptions=True)
        if hasattr(self,"ws"):await self.ws.close()
    # Return the observations consumed by validation and latency aggregation.
    def result(self):
        return dict(events=self.events,gaps=self.gaps,duplicates=self.duplicates,error=self.error,
                    initialRevision=self.initial_revision,initialTick=self.initial_tick,wireBytes=self.wire_bytes)
