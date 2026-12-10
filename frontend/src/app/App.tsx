import { useEffect, useState } from 'react';
import { Navigate, Route, Routes } from 'react-router-dom';
import { TradingLayout } from '../layouts/TradingLayout';
import { DashboardPage } from '../features/dashboard/DashboardPage';
import { OrdersPage } from '../features/orders/OrdersPage';
import { AlertsPage } from '../features/alerts/AlertsPage';
import { OrderDetailModal } from '../features/orders/OrderDetailModal';
import { monitoringStore, useMonitoring } from '../stores/useMonitoring';

export function App() {
  const [dark, setDark] = useState(false);
  const [selected, setSelected] = useState<string | null>(null);
  const snapshotAvailable = useMonitoring(s => s.snapshot !== null);
  const feed = useMonitoring(s => s.feed);
  const sessionId = useMonitoring(s => s.snapshot?.sessionId);
  useEffect(() => { monitoringStore.start(); return () => monitoringStore.stop(); }, []);
  useEffect(() => setSelected(null), [sessionId]);

  return <TradingLayout dark={dark} onTheme={() => setDark(v => !v)}
    onResync={() => { void monitoringStore.resync(); }}>
    {!snapshotAvailable ? <section className="panel" role="status">
      <h2>Waiting for monitoring data</h2>
      <p>{feed === 'stale' ? 'Monitoring backend unavailable. Reconnecting…' : 'Connecting to monitoring backend…'}</p>
      <small>Orders and alerts appear only after a valid backend snapshot is received.</small>
    </section> : <>
      <Routes>
        <Route path="/" element={<DashboardPage onOpen={setSelected}/>} />
        <Route path="/orders" element={<OrdersPage dark={dark} onOpen={setSelected}/>} />
        <Route path="/alerts" element={<AlertsPage onOpen={setSelected}/>} />
        <Route path="*" element={<Navigate to="/" replace/>}/>
      </Routes>
      {selected && <OrderDetailModal key={selected} id={selected} onClose={() => setSelected(null)}/>}
    </>}
  </TradingLayout>;
}
