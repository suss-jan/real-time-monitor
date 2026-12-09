import { describe, expect, it } from 'vitest';
import { MockTransport } from '../src/shared/realtime/mockTransport';
import { MonitoringStore } from '../src/stores/monitoringStore';
import type { DeltaBatch, MonitoringTransport } from '../src/shared/contracts/monitoring';

describe('mock backend contract', () => {
  it('keeps unavailable fields null and child quantities distinct from fills', async () => {
    const transport = new MockTransport();
    const snapshot = await transport.getSnapshot();
    expect(snapshot.orders).toHaveLength(24);
    expect(snapshot.dashboard.active).toBeNull();
    expect(snapshot.orders[0].priceMovePct).toBeNull();
    expect(snapshot.orders[0].generatedQuantity).toBeLessThan(snapshot.orders[0].quantity);
    expect(snapshot.orders[0].monitoringStatus).toBe('Late');
  });
  it('emits contiguous revisions and only changed orders', async () => {
    const transport = new MockTransport();
    const deltas: DeltaBatch[] = [];
    const unsubscribe = transport.subscribe(d => deltas.push(d), () => {});
    transport.advance();
    expect(deltas[0].revision).toBe(1);
    expect(deltas[0].upserts.length).toBeLessThan(24);
    unsubscribe();
    transport.advance();
    expect(deltas).toHaveLength(1);
  });
  it('starts a new session when coverage changes', async () => {
    const transport = new MockTransport();
    const before = await transport.getSnapshot();
    transport.setCoverage('enriched');
    const after = await transport.getSnapshot();
    expect(after.sessionId).not.toBe(before.sessionId);
    expect(after.orders[0].referencePrice).not.toBeNull();
  });
});

describe('monitoring store', () => {
  it('applies row changes and preserves unchanged row identity', async () => {
    const transport = new MockTransport();
    const store = new MonitoringStore(transport);
    store.start();
    await Promise.resolve();
    const row = store.getOrder('T-1002');
    transport.advance();
    expect(store.getView().snapshot?.revision).toBe(1);
    expect(store.getOrder('T-1002')).toBe(row);
    store.stop();
  });
  it('recovers a revision gap with a replacement snapshot', async () => {
    const mock = new MockTransport();
    let emit: (delta: DeltaBatch) => void = () => {};
    const transport: MonitoringTransport = {
      getSnapshot: () => mock.getSnapshot(),
      subscribe: listener => { emit = listener; return () => {}; },
    };
    const store = new MonitoringStore(transport);
    store.start();
    await Promise.resolve();
    mock.advance(); mock.advance();
    const fresh = await mock.getSnapshot();
    emit({ sessionId: fresh.sessionId, revision: 2, sourceAsOf: fresh.sourceAsOf,
      upserts: [], removals: [], details: [], alerts: [], dashboard: fresh.dashboard });
    await Promise.resolve();
    expect(store.getView().snapshot?.revision).toBe(2);
    expect(store.getView().feed).toBe('live');
    store.stop();
  });
});

describe('demo alert lifecycle', () => {
  it('clears and reopens the same alert identity when the rule changes', async () => {
    const transport = new MockTransport();
    const first = (await transport.getSnapshot()).alerts.find(a => a.ruleId === 'release' && a.state === 'Open')!;
    expect(first).toBeDefined();
    transport.setSettings({ releaseThresholdPp: 100, priceThresholdPct: 2, priceMode: 'absolute' });
    const cleared = (await transport.getSnapshot()).alerts.find(a => a.alertId === first.alertId);
    expect(cleared?.state).toBe('Cleared');
    expect(cleared?.clearReason).toBe('Recovered');
    transport.setSettings({ releaseThresholdPp: 10, priceThresholdPct: 2, priceMode: 'absolute' });
    const reopened = (await transport.getSnapshot()).alerts.find(a => a.alertId === first.alertId);
    expect(reopened?.state).toBe('Open');
    expect(reopened?.clearReason).toBeNull();
  });
});
