"""Experimental FastAPI base-mode backend; not a drop-in SignalR replacement."""
import asyncio
from contextlib import asynccontextmanager, suppress
from pathlib import Path
import json
import os
import time
import logging
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, HTTPException
from engine import Engine, Source

log = logging.getLogger("uvicorn.error")
engine = Engine()
queue = asyncio.Queue(maxsize=64)
clients = set()
snapshot = None
last_success = 0.0
metrics = []
metrics_path = os.getenv("PY_MONITOR_METRICS")


def process(source, full):
    started = time.perf_counter()
    session, now, facts, offsets = source.read(full)
    query = (time.perf_counter()-started)*1000
    started = time.perf_counter()
    delta = engine.apply(session, now, facts)
    apply = (time.perf_counter()-started)*1000
    source.accept(session, offsets)
    return delta, engine.snapshot, query, apply, sum(map(len,facts.values()))


async def ingest(source):
    global snapshot, last_success
    last_full = 0
    while True:
        try:
            full = time.monotonic()-last_full >= 30
            delta, snapshot, query, apply, rows = await asyncio.to_thread(process, source, full)
            last_success = time.monotonic()
            if full:
                last_full = last_success
            started = time.perf_counter()
            await queue.put(delta)
            if metrics_path:
                metrics.append(dict(at=time.time()*1000,query=query,apply=apply,rows=rows,
                                    enqueue=(time.perf_counter()-started)*1000,depth=queue.qsize()))
        except Exception:
            log.exception("Source read/apply failed")
            await asyncio.sleep(.5)
        await asyncio.sleep(.1)


async def publish():
    while True:
        delta = await queue.get()
        payload = json.dumps(delta,separators=(",",":"),allow_nan=False)
        async def send(client):
            try:
                await asyncio.wait_for(client.send_text(payload),.5)
            except Exception:
                clients.discard(client)
                with suppress(Exception):
                    await client.close()
                log.warning("Client send failed, reconnect and resnapshot required")
        await asyncio.gather(*(send(c) for c in list(clients)))


@asynccontextmanager
async def lifespan(_):
    source = Source(Path(os.environ["PY_MONITOR_DB"]).resolve())
    tasks = [asyncio.create_task(ingest(source)), asyncio.create_task(publish())]
    try:
        yield
    finally:
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks,return_exceptions=True)
        if metrics_path:
            Path(metrics_path).write_text(json.dumps(metrics))
        source.db.close()


app = FastAPI(lifespan=lifespan)


@app.get("/health/ready")
async def ready():
    if not last_success or time.monotonic()-last_success>=5:
        raise HTTPException(503)
    return {"ready":True}


@app.get("/api/monitoring/snapshot")
async def get_snapshot():
    await ready()
    return snapshot


@app.get("/api/monitoring/orders/{target_id}")
async def get_detail(target_id: str):
    await ready()
    for detail in snapshot["details"]:
        if detail["targetId"]==target_id:
            return detail
    raise HTTPException(404)


@app.websocket("/ws/monitoring")
async def updates(ws: WebSocket):
    await ws.accept()
    clients.add(ws)
    try:
        while True:
            await ws.receive_text()
    except WebSocketDisconnect:
        pass
    finally:
        clients.discard(ws)
