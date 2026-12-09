import { useEffect, useState } from 'react';
import { Navigate, Route, Routes } from 'react-router-dom';
import { TradingLayout } from '../layouts/TradingLayout';
import { DashboardPage } from '../features/dashboard/DashboardPage';
import { OrdersPage } from '../features/orders/OrdersPage';
import { AlertsPage } from '../features/alerts/AlertsPage';
import { OrderDetailModal } from '../features/orders/OrderDetailModal';
import { monitoringStore, transport } from '../stores/useMonitoring';
import type { DemoSettings } from '../shared/contracts/monitoring';

export function App() {
  const [dark, setDark] = useState(false);
  const [playing, setPlaying] = useState(false);
  const [selected, setSelected] = useState<string | null>(null);
  const [settings, setSettings] = useState<DemoSettings>({releaseThresholdPp:10, priceThresholdPct:2, priceMode:'absolute'});
  useEffect(() => { monitoringStore.start(); return () => monitoringStore.stop(); }, []);
  useEffect(() => {
    if (!playing) return;
    const timer = window.setInterval(() => transport.advance(), 1200);
    return () => window.clearInterval(timer);
  }, [playing]);

  return <TradingLayout dark={dark} onTheme={() => setDark(v => !v)} playing={playing}
    onPlay={() => setPlaying(v => !v)} onNext={() => transport.advance()}
    onCoverage={v => { setSelected(null); transport.setCoverage(v); }} onResync={() => { void monitoringStore.resync(); }}>
    <Routes>
      <Route path="/" element={<DashboardPage onOpen={setSelected}/>} />
      <Route path="/orders" element={<OrdersPage dark={dark} onOpen={setSelected}/>} />
      <Route path="/alerts" element={<AlertsPage onOpen={setSelected} settings={settings} onSettings={v => {setSettings(v); transport.setSettings(v);}}/>} />
      <Route path="*" element={<Navigate to="/" replace/>}/>
    </Routes>
    {selected && <OrderDetailModal key={selected} id={selected} onClose={() => setSelected(null)}/>}
  </TradingLayout>;
}
