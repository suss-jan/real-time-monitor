import asyncio, hmac, json, os, time
from contextlib import asynccontextmanager, suppress
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, Request, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from engine import Engine, Source, epoch_ms
from failure import failure_event
from starlette.websockets import WebSocketState

engine=Engine()
clients=set()
queue=asyncio.Queue(maxsize=64)
metrics=[]
failure_events=[]
tearing_down=False

def record_failure(operation,revision,exc,disconnected=False):
    failure_events.append(failure_event(operation,revision,exc,tearing_down,disconnected))
snapshot=engine.snapshot
server=None

def poll(source,full):
    started_at=epoch_ms()
    start=time.perf_counter_ns()
    tick,tables,offsets=source.read(full)
    read_at=epoch_ms()
    query=(time.perf_counter_ns()-start)/1e6
    start=time.perf_counter_ns()
    delta=engine.apply(tick,tables)
    apply=(time.perf_counter_ns()-start)/1e6
    ready_at=epoch_ms()
    source.offsets=offsets
    delta.update(readAt=read_at,readyAt=ready_at)
    sample=dict(tick=tick,revision=delta['revision'],startedAt=started_at,readAt=read_at,readyAt=ready_at,query=query,apply=apply,full=full,parents=len(tables[0]),schedules=len(tables[1]),children=len(tables[2]),changedRows=len(delta['rows']),alerts=len(delta['alerts']))
    return delta,engine.snapshot,sample

async def ingest(source):
    global snapshot
    last_full=0
    while True:
        try:
            full=time.monotonic()-last_full>=30
            delta,snapshot,sample=await asyncio.to_thread(poll,source,full)
            if full:last_full=time.monotonic()
            await queue.put(delta)
            sample["depth"]=queue.qsize()
            metrics.append(sample)
        except Exception as exc:
            record_failure("ingestion",engine.revision,exc)
            if server is not None:server.should_exit=True
            raise
        await asyncio.sleep(int(os.environ.get("POLL_MS","100"))/1000)

async def publish():
    while True:
        delta=await queue.get()
        try:data=json.dumps(delta,separators=(",",":"),allow_nan=False)
        except Exception as exc:
            record_failure("serialization",delta["revision"],exc)
            if server is not None:server.should_exit=True
            raise
        async def send(ws):
            try: await asyncio.wait_for(ws.send_text(data),.5)
            except Exception as exc:
                closed=ws not in clients or ws.client_state==WebSocketState.DISCONNECTED or ws.application_state==WebSocketState.DISCONNECTED
                disconnected=closed and isinstance(exc,(WebSocketDisconnect,OSError,RuntimeError)) and not isinstance(exc,TimeoutError)
                record_failure("publication",delta["revision"],exc,disconnected)
                clients.discard(ws)
                with suppress(Exception): await ws.close()
        await asyncio.gather(*(send(c) for c in list(clients)))

@asynccontextmanager
async def lifespan(app):
    source=Source(os.environ["SOURCE_DB"])
    tasks=[asyncio.create_task(ingest(source)),asyncio.create_task(publish())]
    try: yield
    finally:
        for task in tasks: task.cancel()
        await asyncio.gather(*tasks,return_exceptions=True)
        with open(os.environ["METRICS_PATH"],"w") as f:json.dump(dict(samples=metrics,failures=sum(not e["expected"] for e in failure_events),failure_events=failure_events),f)
        source.db.close()

app=FastAPI(lifespan=lifespan)
app.add_middleware(CORSMiddleware,allow_origins=["*"],allow_methods=["GET"],allow_headers=["*"])

@app.get("/health")
def health(): return {"ready":engine.revision>0}

@app.get("/snapshot")
def get_snapshot(): return snapshot

@app.websocket("/ws")
async def ws_endpoint(ws:WebSocket):
    await ws.accept()
    clients.add(ws)
    try:
        while True: await ws.receive_text()
    except WebSocketDisconnect: pass
    finally: clients.discard(ws)

@app.post("/_benchmark/teardown")
async def begin_teardown(request:Request):
    global tearing_down
    token=os.environ.get("BENCHMARK_STOP_TOKEN","")
    if not token or not hmac.compare_digest(request.headers.get("X-Benchmark-Token",""),token):
        raise HTTPException(status_code=403)
    tearing_down=True
    return {"teardown":True}

@app.post("/_benchmark/stop")
async def stop_benchmark(request:Request):
    token=os.environ.get("BENCHMARK_STOP_TOKEN","")
    if not token or not hmac.compare_digest(request.headers.get("X-Benchmark-Token",""),token) or server is None:
        raise HTTPException(status_code=403)
    server.should_exit=True
    return {"stopping":True}

if __name__=="__main__":
    import uvicorn
    server=uvicorn.Server(uvicorn.Config(app,host="127.0.0.1",port=int(os.environ.get("BENCHMARK_PORT","5080")),access_log=False))
    server.run()
