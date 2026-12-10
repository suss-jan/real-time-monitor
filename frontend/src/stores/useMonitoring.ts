import { useSyncExternalStore } from 'react';
import { LiveTransport } from '../shared/realtime/liveTransport';
import { MonitoringStore, type StoreView } from './monitoringStore';

export const monitoringStore = new MonitoringStore(new LiveTransport());

/** Select referentially stable slices, not newly allocated objects. */
export function useMonitoring<T>(select: (state: StoreView) => T): T {
  return useSyncExternalStore(monitoringStore.subscribe, () => select(monitoringStore.getView()));
}
