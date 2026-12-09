import { useSyncExternalStore } from 'react';
import { MockTransport } from '../shared/realtime/mockTransport';
import { MonitoringStore, type StoreView } from './monitoringStore';

export const transport = new MockTransport();
export const monitoringStore = new MonitoringStore(transport);

/** Select referentially stable slices, not newly allocated objects. */
export function useMonitoring<T>(select: (state: StoreView) => T): T {
  return useSyncExternalStore(monitoringStore.subscribe, () => select(monitoringStore.getView()));
}
