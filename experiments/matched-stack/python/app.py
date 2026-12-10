import asyncio, hmac, json, os, time
from contextlib import asynccontextmanager, suppress
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, Request, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from engine import Engine, Source, epoch_ms

engine=Engine()
clients=set()
queue=asyncio.Queue(maxsize=64)
metrics=[]
failures=0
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
    global snapshot,failures
    last_full=0
    while True:
        try:
            full=time.monotonic()-last_full>=30
            delta,snapshot,sample=await asyncio.to_thread(poll,source,full)
            if full:last_full=time.monotonic()
            await queue.put(delta)
            sample["depth"]=queue.qsize()
            metrics.append(sample)
        except Exception:
            failures+=1
            raise
        await asyncio.sleep(int(os.environ.get("POLL_MS","100"))/1000)

async def publish():
    global failures
    while True:
        delta=await queue.get()
        data=json.dumps(delta,separators=(",",":"),allow_nan=False)
        async def send(ws):
            global failures
            try: await asyncio.wait_for(ws.send_text(data),.5)
            except Exception:
                failures+=1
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
        with open(os.environ["METRICS_PATH"],"w") as f:json.dump(dict(samples=metrics,failures=failures),f)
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
