import type { ReactNode } from 'react';
import { NavLink } from 'react-router-dom';
import { useMonitoring } from '../stores/useMonitoring';
import { time } from '../shared/ui/format';

export function TradingLayout({ children, dark, onTheme, onResync }: {
  children: ReactNode; dark: boolean; onTheme: () => void; onResync: () => void;
}) {
  const feed = useMonitoring(s => s.feed);
  const asOf = useMonitoring(s => s.snapshot?.sourceAsOf);
  const count = useMonitoring(s => s.snapshot?.dashboard.openAlerts);
  return <div className={dark ? 'app dark' : 'app'}>
    <header className="header">
      <div className="between">
        <div><h1>Algo Monitoring</h1><small>Source as of · {time(asOf)} UTC</small></div>
        <div className="toolbar">
          <span role="status" className={'feed ' + feed}>● {feed === 'live' ? 'Live source' : feed === 'stale' ? 'Stale data' : 'Connecting'}</span>
          {feed === 'stale' && <button onClick={onResync}>Resync</button>}
          <button onClick={onTheme}>{dark ? 'Light mode' : 'Dark mode'}</button>
        </div>
      </div>
      <nav aria-label="Main navigation"><NavLink to="/" end>Dashboard</NavLink><NavLink to="/orders">Orders</NavLink><NavLink to="/alerts">Alerts ({count ?? '—'})</NavLink></nav>
    </header>
    <main>
      {feed === 'stale' && asOf && <p role="alert" className="muted">Connection interrupted. Showing last received snapshot; monitoring values may be stale.</p>}
      {children}
    </main>
    <footer>Independent educational application · synthetic backend source only · read-only</footer>
  </div>;
}
