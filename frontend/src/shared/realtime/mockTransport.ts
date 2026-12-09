import type {
  Alert, Coverage, DashboardSummary, DeltaBatch, DemoSettings, GroupSummary,
  MonitoringTransport, Snapshot, TargetDetail, TargetSummary, WorkOrder,
} from '../contracts/monitoring';

const BASE_TIME = Date.UTC(2030, 0, 2, 9, 30);
const at = (minutes: number) => new Date(BASE_TIME + minutes * 60_000).toISOString();
const defaultSettings: DemoSettings = {
  releaseThresholdPp: 10, priceThresholdPct: 2, priceMode: 'absolute',
};
type DemoOrder = {
  id: string; symbol: string; market: string; strategy: string; size: number;
  side: 'Buy' | 'Sell'; price: number; reference: number; detail: TargetDetail;
};

function seed(): DemoOrder[] {
  return Array.from({ length: 24 }, (_, i) => {
    const id = 'T-' + (1000 + i);
    const size = (5 + i % 8) * 1000;
    const schedule = Array.from({ length: 5 }, (_, j) => ({
      scheduleId: id + '-S' + j, expectedAt: at(30 + j * 60),
      expectedQuantity: size / 5,
    }));
    const reference = 20 + i * 3;
    const workOrders: WorkOrder[] = schedule.slice(0, 3).map((s, j) => ({
      workOrderId: id + '-W' + j, scheduleId: s.scheduleId,
      generatedAt: s.expectedAt, quantity: i % 4 === 0 ? s.expectedQuantity / 2 : s.expectedQuantity,
      price: reference, status: 'New',
    }));
    return {
      id, symbol: 'DEMO-' + String.fromCharCode(65 + i % 8),
      market: ['HK', 'JP', 'AU', 'SG'][i % 4],
      strategy: ['VWAP', 'TWAP', 'Participation'][i % 3],
      side: i % 2 ? 'Sell' : 'Buy', size, reference,
      price: reference * (1 + [0.031, -0.024, 0.006, -0.008][i % 4]),
      detail: { targetId: id, workOrders, schedule },
    };
  });
}

function groups(rows: TargetSummary[], key: 'market' | 'strategy'): GroupSummary[] {
  const result = new Map<string, GroupSummary>();
  for (const row of rows) {
    const name = row[key];
    const g = result.get(name) ?? { name, total: 0, late: 0, atRisk: 0, alerts: 0 };
    g.total++;
    g.late += Number(row.monitoringStatus === 'Late');
    g.atRisk += Number(row.monitoringStatus === 'At risk');
    g.alerts += row.openAlertCount;
    result.set(name, g);
  }
  return [...result.values()].sort((a, b) => a.name.localeCompare(b.name));
}

function dashboard(rows: TargetSummary[], coverage: Coverage): DashboardSummary {
  const evaluated = rows.filter(r => r.monitoringStatus !== 'Not evaluated');
  const enriched = coverage === 'enriched';
  return {
    active: enriched ? rows.filter(r => r.parentStatus === 'Working').length : null,
    total: rows.length, openNotionalUsd: null,
    totalNotionalUsd: enriched ? rows.reduce((s, r) => s + (r.totalNotionalUsd ?? 0), 0) : null,
    late: rows.filter(r => r.monitoringStatus === 'Late').length,
    atRisk: enriched ? rows.filter(r => r.monitoringStatus === 'At risk').length : null,
    openAlerts: rows.reduce((s, r) => s + r.openAlertCount, 0), evaluated: evaluated.length,
    onTrackPct: evaluated.length ? 100 * evaluated.filter(r => r.monitoringStatus === 'On track').length / evaluated.length : null,
    markets: groups(rows, 'market'), strategies: groups(rows, 'strategy'),
  };
}

/** Deterministic in-process simulation of a backend; not a trading simulator. */
export class MockTransport implements MonitoringTransport {
  private orders = seed();
  private coverage: Coverage = 'base';
  private settings = { ...defaultSettings };
  private minutes = 150;
  private revision = 0;
  private session = 1;
  private step = 0;
  private previousAlerts = new Map<string, Alert>();
  private listeners = new Set<(delta: DeltaBatch) => void>();
  private resets = new Set<() => void>();
  private snapshot = this.project();

  private project(): Snapshot {
    const now = at(this.minutes);
    const enriched = this.coverage === 'enriched';
    const alerts = new Map(this.previousAlerts);
    const rows: TargetSummary[] = this.orders.map((o, i) => {
      const expected = o.detail.schedule.filter(s => s.expectedAt <= now)
        .reduce((sum, s) => sum + s.expectedQuantity, 0);
      const generated = o.detail.workOrders.filter(w => w.generatedAt <= now)
        .reduce((sum, w) => sum + w.quantity, 0);
      const shortfall = expected > 0 ? 100 * (expected - generated) / o.size : null;
      const move = enriched ? 100 * (o.price - o.reference) / o.reference : null;
      const adverse = move === null ? null : o.side === 'Buy' ? move : -move;
      const late = shortfall !== null && shortfall >= this.settings.releaseThresholdPp;
      const risk = move !== null && (this.settings.priceMode === 'absolute' ? Math.abs(move) : (adverse ?? 0)) >= this.settings.priceThresholdPct;
      for (const rule of ['release', 'price'] as const) {
        const id = o.id + ':' + rule;
        const old = alerts.get(id);
        const open = rule === 'release' ? late : risk;
        const observed = rule === 'release' ? shortfall ?? 0 : this.settings.priceMode === 'absolute' ? Math.abs(move ?? 0) : adverse ?? 0;
        if (!open && !old) continue;
        const nextState = open ? 'Open' : 'Cleared';
        const threshold = rule === 'release' ? this.settings.releaseThresholdPp : this.settings.priceThresholdPct;
        // Preserve alert identity and timestamps across unchanged snapshots.
        if (old && old.state === nextState && (!open || old.observedValue === observed && old.threshold === threshold)) continue;
        alerts.set(id, {
          alertId: id, targetId: o.id, ruleId: rule, severity: rule === 'release' ? 'High' : 'Review',
          state: nextState, observedValue: observed, threshold,
          unit: rule === 'release' ? 'pp' : '%',
          openedAt: open && old?.state !== 'Open' ? now : old?.openedAt ?? now,
          changedAt: now,
          clearReason: open ? null : 'Recovered',
        });
      }
      return {
        targetId: o.id, symbol: o.symbol, market: o.market, currency: enriched ? 'USD' : 'Unknown',
        strategy: o.strategy, side: o.side, quantity: o.size, createdAt: at(0),
        startAt: enriched ? at(0) : null, endAt: enriched ? at(300) : null,
        client: enriched ? 'Fictional client ' + (i % 6 + 1) : null,
        account: enriched ? 'DEMO-ACCT-' + (i % 4 + 1) : null,
        flowType: enriched ? 'Agency' : null, orderType: enriched ? 'Limit' : null,
        limitPrice: enriched ? o.reference : null,
        minParticipationPct: enriched ? 5 : null, maxParticipationPct: enriched ? 20 : null,
        targetParticipationPct: enriched ? 10 : null, parentStatus: enriched ? 'Working' : null,
        expectedQuantity: expected, generatedQuantity: generated, shortfallPp: shortfall,
        childCount: o.detail.workOrders.length, referencePrice: enriched ? o.reference : null,
        marketPrice: enriched ? o.price : null, priceMovePct: move, adverseMovePct: adverse,
        totalNotionalUsd: enriched ? o.size * o.price : null,
        monitoringStatus: late ? 'Late' : risk ? 'At risk' : expected > 0 || move !== null ? 'On track' : 'Not evaluated',
        openAlertCount: Number(late) + Number(risk),
      };
    });
    this.previousAlerts = alerts;
    return {
      sessionId: 'demo-' + this.session, revision: this.revision, sourceAsOf: now,
      coverage: this.coverage, orders: rows, details: this.orders.map(o => o.detail),
      alerts: [...alerts.values()], dashboard: dashboard(rows, this.coverage),
    };
  }

  async getSnapshot(): Promise<Snapshot> { return this.snapshot; }
  subscribe(onDelta: (d: DeltaBatch) => void, onReset: () => void): () => void {
    this.listeners.add(onDelta); this.resets.add(onReset);
    return () => { this.listeners.delete(onDelta); this.resets.delete(onReset); };
  }

  setCoverage(coverage: Coverage): void {
    if (coverage === this.coverage) return;
    this.coverage = coverage;
    this.previousAlerts.clear();
    this.session++; this.revision = 0;
    this.snapshot = this.project();
    for (const reset of this.resets) reset();
  }

  setSettings(settings: DemoSettings): void {
    this.settings = { ...settings };
    this.publish();
  }

  advance(): void {
    this.step++;
    this.minutes = Math.min(330, this.minutes + 2);
    const o = this.orders[this.step % this.orders.length];
    const due = o.detail.schedule.find(s => s.expectedAt <= at(this.minutes) &&
      o.detail.workOrders.filter(w => w.scheduleId === s.scheduleId)
        .reduce((sum, w) => sum + w.quantity, 0) < s.expectedQuantity);
    if (due) {
      const remaining = due.expectedQuantity - o.detail.workOrders.filter(w => w.scheduleId === due.scheduleId)
        .reduce((sum, w) => sum + w.quantity, 0);
      o.detail = { ...o.detail, workOrders: [...o.detail.workOrders, {
        workOrderId: o.id + '-STEP-' + this.step, scheduleId: due.scheduleId,
        generatedAt: at(this.minutes), quantity: Math.min(500, remaining), price: o.price, status: 'New',
      }] };
    }
    o.price = o.reference * (1 + Math.sin(this.step / 3) * 0.04);
    this.publish();
  }

  private publish(): void {
    const previous = this.snapshot;
    this.revision++;
    this.snapshot = this.project();
    const oldRows = new Map(previous.orders.map(r => [r.targetId, r]));
    const oldDetails = new Map(previous.details.map(r => [r.targetId, r]));
    const oldAlerts = new Map(previous.alerts.map(r => [r.alertId, r]));
    const delta: DeltaBatch = {
      sessionId: this.snapshot.sessionId, revision: this.revision, sourceAsOf: this.snapshot.sourceAsOf,
      upserts: this.snapshot.orders.filter(r => JSON.stringify(oldRows.get(r.targetId)) !== JSON.stringify(r)),
      removals: [], details: this.snapshot.details.filter(d => oldDetails.get(d.targetId) !== d),
      alerts: this.snapshot.alerts.filter(a => oldAlerts.get(a.alertId) !== a),
      dashboard: this.snapshot.dashboard,
    };
    for (const listener of this.listeners) listener(delta);
  }
}
