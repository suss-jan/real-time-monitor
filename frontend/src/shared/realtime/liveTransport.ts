import { HubConnectionBuilder, HubConnectionState, type HubConnection } from '@microsoft/signalr';
import type { DeltaBatch, MonitoringTransport, Snapshot } from '../contracts/monitoring';

const HEARTBEAT_TIMEOUT_MS = 3000;
type ActiveSubscription = { connection: HubConnection; ready: Promise<void>; stop: () => void };

/** Minimal envelope checks; reject corrupt or incompatible revisions at the boundary. */
function record(value: unknown): value is Record<string, unknown> {
  return value !== null && typeof value === 'object';
}
function envelope(value: unknown): value is Record<string, unknown> {
  return record(value) && typeof value.sessionId === 'string' &&
    typeof value.revision === 'number' && Number.isSafeInteger(value.revision) &&
    value.revision >= 0 && typeof value.sourceAsOf === 'string' &&
    Number.isFinite(Date.parse(value.sourceAsOf)) && record(value.dashboard);
}
function validRecords(values: unknown, id: string): boolean {
  return Array.isArray(values) && values.every(v => record(v) && typeof v[id] === 'string');
}
export function parseSnapshot(value: unknown): Snapshot {
  if (!envelope(value) || (value.coverage !== 'base' && value.coverage !== 'enriched') ||
      !validRecords(value.orders, 'targetId') || !validRecords(value.details, 'targetId') ||
      !validRecords(value.alerts, 'alertId')) throw new Error('Invalid snapshot envelope');
  return value as unknown as Snapshot;
}
export function parseDelta(value: unknown): DeltaBatch {
  if (!envelope(value) || !validRecords(value.upserts, 'targetId') ||
      !Array.isArray(value.removals) || !value.removals.every(id => typeof id === 'string') ||
      !validRecords(value.details, 'targetId') || !validRecords(value.alerts, 'alertId'))
    throw new Error('Invalid delta envelope');
  return value as unknown as DeltaBatch;
}

/** Same-origin HTTP and SignalR adapter for the local independent backend. */
export class LiveTransport implements MonitoringTransport {
  private current: ActiveSubscription | null = null;

  async getSnapshot(): Promise<Snapshot> {
    const active = this.current;
    if (!active) throw new Error('No active monitoring connection');
    // Register delta handler and connect before the snapshot request to close the startup race.
    await active.ready;
    if (active !== this.current || active.connection.state !== HubConnectionState.Connected)
      throw new Error('Monitoring connection is unavailable');
    const response = await fetch('/api/monitoring/snapshot', {
      cache: 'no-store', signal: AbortSignal.timeout(5000),
    });
    if (!response.ok) throw new Error('Snapshot unavailable: ' + response.status);
    return parseSnapshot(await response.json());
  }

  subscribe(onDelta: (delta: DeltaBatch) => void, onReset: () => void): () => void {
    this.current?.stop();
    const connection = new HubConnectionBuilder()
      .withUrl('/hubs/monitoring')
      .withAutomaticReconnect([0, 1000, 3000, 5000])
      .build();
    let disposed = false;
    let starting = false;
    let lastReceived = performance.now();
    let retry: ReturnType<typeof setTimeout> | undefined;
    let resolveReady!: () => void;
    const ready = new Promise<void>(resolve => { resolveReady = resolve; });

    const connect = async () => {
      if (disposed || starting) return;
      starting = true;
      try {
        await connection.start();
        if (disposed) { await connection.stop(); return; }
        lastReceived = performance.now();
        resolveReady();
        onReset();
      } catch {
        if (!disposed) retry = setTimeout(() => { void connect(); }, 1000);
      } finally { starting = false; }
    };

    connection.on('MonitoringDelta', (payload: unknown) => {
      if (disposed) return;
      try {
        const delta = parseDelta(payload);
        lastReceived = performance.now();
        onDelta(delta);
      } catch { onReset(); }
    });
    connection.onreconnecting(() => { if (!disposed) onReset(); });
    connection.onreconnected(() => {
      if (!disposed) { lastReceived = performance.now(); onReset(); }
    });
    connection.onclose(() => {
      if (!disposed) { onReset(); retry = setTimeout(() => { void connect(); }, 1000); }
    });
    const watchdog = setInterval(() => {
      if (!disposed && connection.state === HubConnectionState.Connected &&
          performance.now() - lastReceived > HEARTBEAT_TIMEOUT_MS) onReset();
    }, HEARTBEAT_TIMEOUT_MS);

    const active: ActiveSubscription = {
      connection, ready,
      stop: () => {
        if (disposed) return;
        disposed = true; resolveReady();
        clearTimeout(retry); clearInterval(watchdog);
        connection.off('MonitoringDelta');
        void connection.stop().catch(() => {});
        if (this.current === active) this.current = null;
      },
    };
    this.current = active;
    void connect();
    return active.stop;
  }
}
