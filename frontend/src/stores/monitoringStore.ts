import type { Alert, DeltaBatch, MonitoringTransport, Snapshot, TargetDetail, TargetSummary } from '../shared/contracts/monitoring';

export type FeedState = 'connecting' | 'live' | 'stale';
export interface StoreView {
  feed: FeedState;
  snapshot: Snapshot | null;
}
export interface RowChange {
  reset?: TargetSummary[];
  add: TargetSummary[];
  update: TargetSummary[];
  remove: TargetSummary[];
}
const MAX_BUFFER = 1024;

function mergeById<T>(old: T[], changes: T[], key: (value: T) => string): T[] {
  if (!changes.length) return old;
  const map = new Map(old.map(x => [key(x), x]));
  for (const value of changes) map.set(key(value), value);
  return [...map.values()];
}

/** Owns session/revision consistency; transport and UI never mutate snapshots. */
export class MonitoringStore {
  private view: StoreView = { feed: 'connecting', snapshot: null };
  private listeners = new Set<() => void>();
  private rowListeners = new Set<(change: RowChange) => void>();
  private generation = 0;
  private buffering = false;
  private buffer: DeltaBatch[] = [];
  private unsubscribe: (() => void) | null = null;
  private rows = new Map<string, TargetSummary>();
  private details = new Map<string, TargetDetail>();

  constructor(private readonly transport: MonitoringTransport) {}
  getView = (): StoreView => this.view;
  getRows = (): TargetSummary[] => [...this.rows.values()];
  getOrder = (id: string): TargetSummary | undefined => this.rows.get(id);
  getDetail = (id: string): TargetDetail | undefined => this.details.get(id);
  subscribe = (listener: () => void): (() => void) => {
    this.listeners.add(listener);
    return () => { this.listeners.delete(listener); };
  };
  subscribeRows = (listener: (change: RowChange) => void): (() => void) => {
    this.rowListeners.add(listener);
    return () => { this.rowListeners.delete(listener); };
  };

  start(): void {
    if (this.unsubscribe) return;
    this.buffering = true;
    this.unsubscribe = this.transport.subscribe(d => this.receive(d), () => { void this.resync(); });
    void this.resync();
  }
  stop(): void {
    this.generation++;
    this.unsubscribe?.();
    this.unsubscribe = null;
    this.buffer = []; this.buffering = false;
    this.setView({ ...this.view, feed: 'stale' });
  }
  private setView(view: StoreView): void {
    this.view = view;
    for (const listener of this.listeners) listener();
  }
  private emitRows(change: RowChange): void {
    for (const listener of this.rowListeners) listener(change);
  }
  private receive(delta: DeltaBatch): void {
    if (this.buffering) {
      if (this.buffer.length >= MAX_BUFFER) { void this.resync(); return; }
      this.buffer.push(delta);
    } else if (!this.apply(delta)) {
      void this.resync();
    }
  }
  async resync(): Promise<void> {
    const generation = ++this.generation;
    this.buffering = true; this.buffer = [];
    this.setView({ ...this.view, feed: this.view.snapshot ? 'stale' : 'connecting' });
    try {
      const snapshot = await this.transport.getSnapshot();
      if (generation !== this.generation) return;
      this.rows = new Map(snapshot.orders.map(r => [r.targetId, r]));
      this.details = new Map(snapshot.details.map(r => [r.targetId, r]));
      this.setView({ snapshot, feed: 'live' });
      this.emitRows({ reset: snapshot.orders, add: [], update: [], remove: [] });
      const buffered = this.buffer;
      this.buffer = []; this.buffering = false;
      for (const delta of buffered) {
        if (!this.apply(delta)) {
          this.setView({ ...this.view, feed: 'stale' });
          // Retry only on a new incoming delta or explicit reconnect; avoid unbounded retry loops.
          break;
        }
      }
    } catch {
      if (generation !== this.generation) return;
      this.buffering = false; this.buffer = [];
      this.setView({ ...this.view, feed: 'stale' });
    }
  }

  private apply(delta: DeltaBatch): boolean {
    const snapshot = this.view.snapshot;
    if (!snapshot || delta.sessionId !== snapshot.sessionId) return false;
    if (delta.revision <= snapshot.revision) return true;
    if (delta.revision !== snapshot.revision + 1 || this.view.feed !== 'live') return false;
    const change: RowChange = { add: [], update: [], remove: [] };
    for (const id of delta.removals) {
      const old = this.rows.get(id);
      if (old) change.remove.push(old);
      this.rows.delete(id); this.details.delete(id);
    }
    for (const row of delta.upserts) {
      (this.rows.has(row.targetId) ? change.update : change.add).push(row);
      this.rows.set(row.targetId, row);
    }
    for (const detail of delta.details) this.details.set(detail.targetId, detail);
    const alerts = mergeById<Alert>(snapshot.alerts, delta.alerts, a => a.alertId);
    this.setView({ feed: 'live', snapshot: {
      ...snapshot, revision: delta.revision, sourceAsOf: delta.sourceAsOf,
      orders: change.add.length || change.update.length || change.remove.length ? this.getRows() : snapshot.orders,
      details: delta.details.length || delta.removals.length ? [...this.details.values()] : snapshot.details,
      alerts, dashboard: delta.dashboard,
    } });
    if (change.add.length || change.update.length || change.remove.length) this.emitRows(change);
    return true;
  }
}
