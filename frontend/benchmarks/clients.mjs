// Real SignalR clients, no synthetic frontend transport. Times share the local host clock.
import { HubConnectionBuilder, HttpTransportType, LogLevel } from '@microsoft/signalr';
import { writeFile } from 'node:fs/promises';
import process from 'node:process';
import { Buffer } from 'node:buffer';
import { setTimeout } from 'node:timers';

const [output, countArg, warmArg, secondsArg, drainArg] = process.argv.slice(2);
const count = Number(countArg), warm = Number(warmArg), seconds = Number(secondsArg), drain = Number(drainArg);
const url = 'http://127.0.0.1:5080';
const sleep = ms => new Promise(resolve => setTimeout(resolve, ms));
const clients = [];
let start = 0, end = 0;

async function connect(index) {
  const connection = new HubConnectionBuilder().withUrl(url + '/hubs/monitoring', {
    transport: HttpTransportType.WebSockets, skipNegotiation: true,
  }).configureLogging(LogLevel.Warning).build();
  const client = { index, connection, seen: new Set(), first: {}, pending: [],
    revision: null, session: null, gaps: 0, duplicates: 0, messages: 0, payloadBytes: 0,
    closed: false, alerts: 0 };
  clients.push(client);
  function apply(delta, received) {
    if (delta.sessionId !== client.session) { client.gaps++; return; }
    if (delta.revision <= client.revision) { client.duplicates++; return; }
    if (delta.revision !== client.revision + 1) client.gaps++;
    client.revision = delta.revision;
    if (start && received >= start && received <= end) {
      client.messages++;
      client.payloadBytes += Buffer.byteLength(JSON.stringify(delta));
      client.alerts += delta.alerts.length;
    }
    for (const detail of delta.details) for (const order of detail.workOrders) {
      if (!client.seen.has(order.workOrderId)) {
        client.seen.add(order.workOrderId);
        if (start && received >= start) client.first[order.workOrderId] = received;
      }
    }
  }
  connection.on('MonitoringDelta', delta => {
    const received = Date.now();
    if (client.revision === null) client.pending.push([delta, received]);
    else apply(delta, received);
  });
  connection.onclose(() => { client.closed = true; });
  await connection.start();
  const response = await globalThis.fetch(url + '/api/monitoring/snapshot', {signal: globalThis.AbortSignal.timeout(10000)});
  if (!response.ok) throw new Error('Snapshot unavailable: ' + response.status);
  const snapshot = await response.json();
  client.session = snapshot.sessionId;
  client.revision = snapshot.revision;
  for (const detail of snapshot.details) for (const order of detail.workOrders) client.seen.add(order.workOrderId);
  for (const [delta, received] of client.pending) if (delta.revision > client.revision) apply(delta, received);
  client.pending = [];
}
try {
  await Promise.all(Array.from({length:count}, (_,i) => connect(i)));
  await sleep(warm * 1000);
  start = Date.now();
  end = start + seconds*1000;
  await sleep((seconds+drain)*1000);
  await writeFile(output, JSON.stringify({start,end,clients:clients.map(c => ({
    index:c.index,session:c.session,revision:c.revision,gaps:c.gaps,duplicates:c.duplicates,
    closed:c.closed,messages:c.messages,payloadBytes:c.payloadBytes,alertUpdates:c.alerts,first:c.first,
  }))}));
} finally {
  await Promise.allSettled(clients.map(c => c.connection.stop()));
}
