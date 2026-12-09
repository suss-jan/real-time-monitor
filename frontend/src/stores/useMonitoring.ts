import { useSyncExternalStore } from 'react';
import { MockTransport } from '../shared/realtime/mockTransport';
import { LiveTransport } from '../shared/realtime/liveTransport';
import type { MonitoringTransport } from '../shared/contracts/monitoring';
import { MonitoringStore, type StoreView } from './monitoringStore';

export const demoTransport = import.meta.env.VITE_MONITOR_MODE === 'live' ? null : new MockTransport();
export const transport: MonitoringTransport = demoTransport ?? new LiveTransport();
export const monitoringStore = new MonitoringStore(transport);

/** Select referentially stable slices, not newly allocated objects. */
export function useMonitoring<T>(select: (state: StoreView) => T): T {
  return useSyncExternalStore(monitoringStore.subscribe, () => select(monitoringStore.getView()));
}
