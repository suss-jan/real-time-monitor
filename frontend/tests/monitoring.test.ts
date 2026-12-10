import { describe, expect, it } from 'vitest';
import { MonitoringStore } from '../src/stores/monitoringStore';
import { parseDelta, parseSnapshot } from '../src/shared/realtime/liveTransport';
import { clearReasonLabel } from '../src/shared/ui/format';
import type { Alert, DeltaBatch, MonitoringTransport, Snapshot, TargetSummary } from '../src/shared/contracts/monitoring';

const at = '2030-01-02T10:00:00.000Z';
const target: TargetSummary = {
  targetId:'TEST-A', symbol:'FICTION-A', market:'HK', currency:'Unknown', strategy:'VWAP', side:'Buy',
  quantity:1000, createdAt:at, startAt:null, endAt:null, client:null, account:null, flowType:null,
  orderType:null, limitPrice:null, minParticipationPct:null, maxParticipationPct:null,
  targetParticipationPct:null, parentStatus:null, expectedQuantity:500, generatedQuantity:200,
  shortfallPp:30, childCount:1, referencePrice:null, marketPrice:null, priceMovePct:null, adverseMovePct:null,
  totalNotionalUsd:null, monitoringStatus:'Late', openAlertCount:1,
};
const alert: Alert = {alertId:'TEST-A:schedule-shortfall', targetId:'TEST-A', ruleId:'schedule-shortfall', severity:'High',
  state:'Open', observedValue:30, threshold:10, unit:'pp', openedAt:at, changedAt:at};
const dashboard: Snapshot['dashboard'] = {active:null,total:2,openNotionalUsd:null,totalNotionalUsd:null,
  late:1,atRisk:null,openAlerts:1,evaluated:1,onTrackPct:0,markets:[],strategies:[]};
function snapshot(revision = 0): Snapshot {
  return {sessionId:'test-session', revision, sourceAsOf:at, coverage:'base',
    orders:[target,{...target,targetId:'TEST-B',monitoringStatus:'Not evaluated',openAlertCount:0}],
    details:[], alerts:[alert], dashboard};
}
function delta(revision: number, changes: Partial<DeltaBatch> = {}): DeltaBatch {
  return {sessionId:'test-session',revision,sourceAsOf:at,upserts:[],removals:[],details:[],alerts:[],dashboard,...changes};
}
// Test-only transport delivers explicit contract fixtures. No rules or data generation run in the browser bundle.
class TestTransport implements MonitoringTransport {
  current = snapshot();
  unavailable = false;
  private listener?: (d: DeltaBatch) => void;
  async getSnapshot() {
    if (this.unavailable) throw new Error('Unavailable');
    return this.current;
  }
  subscribe(listener: (d: DeltaBatch) => void) {
    this.listener = listener;
    return () => { this.listener = undefined; };
  }
  emit(d: DeltaBatch) { this.listener?.(d); }
}

describe('monitoring contract', () => {
  it('preserves unavailable values and rejects invalid revision envelopes', () => {
    expect(parseSnapshot(snapshot()).orders[0].marketPrice).toBeNull();
    expect(() => parseSnapshot({...snapshot(), revision:-1})).toThrow();
    expect(() => parseDelta({...delta(1), removals:[3]})).toThrow();
  });
  it('keeps clear reason distinct from recovery', () => {
    expect(clearReasonLabel('Recovered')).toBe('Recovered');
    expect(clearReasonLabel('NoLongerApplicable')).toBe('No longer applicable');
    expect(clearReasonLabel(null)).toBe('—');
  });
});
describe('monitoring store', () => {
  it('starts empty and remains unavailable if the backend fails', async () => {
    const transport = new TestTransport();
    transport.unavailable = true;
    const store = new MonitoringStore(transport);
    store.start();
    await Promise.resolve();
    expect(store.getView()).toEqual({feed:'stale', snapshot:null});
    expect(store.getRows()).toEqual([]);
    store.stop();
  });
  it('applies changed rows, preserves unaffected identity and ignores old revisions', async () => {
    const transport = new TestTransport();
    const store = new MonitoringStore(transport);
    store.start();
    await Promise.resolve();
    const untouched = store.getOrder('TEST-B');
    transport.emit(delta(1,{upserts:[{...target, generatedQuantity:300}]}));
    transport.emit(delta(1,{upserts:[{...target, generatedQuantity:900}]}));
    expect(store.getView().snapshot?.revision).toBe(1);
    expect(store.getOrder('TEST-A')?.generatedQuantity).toBe(300);
    expect(store.getOrder('TEST-B')).toBe(untouched);
    store.stop();
  });
  it('recovers a revision gap from a replacement snapshot', async () => {
    const transport = new TestTransport();
    const store = new MonitoringStore(transport);
    store.start();
    await Promise.resolve();
    transport.current = snapshot(3);
    transport.emit(delta(3));
    await Promise.resolve();
    expect(store.getView().snapshot?.revision).toBe(3);
    expect(store.getView().feed).toBe('live');
    store.stop();
  });
  it('replaces the session on a new session revision', async () => {
    const transport = new TestTransport();
    const store = new MonitoringStore(transport);
    store.start();
    await Promise.resolve();
    transport.current = {...snapshot(1),sessionId:'next-session',orders:[],alerts:[]};
    transport.emit(delta(1,{sessionId:'next-session'}));
    await Promise.resolve();
    expect(store.getView().snapshot?.sessionId).toBe('next-session');
    expect(store.getRows()).toEqual([]);
    expect(store.getView().snapshot?.alerts).toEqual([]);
    store.stop();
  });
  it('applies server-owned alert transitions without calculating them locally', async () => {
    const transport = new TestTransport();
    const store = new MonitoringStore(transport);
    store.start();
    await Promise.resolve();
    transport.emit(delta(1,{alerts:[{...alert,state:'Cleared',clearReason:'NoLongerApplicable'}]}));
    expect(store.getView().snapshot?.alerts[0].clearReason).toBe('NoLongerApplicable');
    transport.emit(delta(2,{alerts:[{...alert,state:'Open',clearReason:null}]}));
    expect(store.getView().snapshot?.alerts).toHaveLength(1);
    expect(store.getView().snapshot?.alerts[0].state).toBe('Open');
    store.stop();
  });
});
