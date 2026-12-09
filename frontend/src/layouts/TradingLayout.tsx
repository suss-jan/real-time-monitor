import type { ReactNode } from 'react';
import { NavLink } from 'react-router-dom';
import { useMonitoring } from '../stores/useMonitoring';
import type { Coverage } from '../shared/contracts/monitoring';
import { time } from '../shared/ui/format';

export function TradingLayout({ children, demo, dark, onTheme, playing, onPlay, onNext, onCoverage, onResync }: {
  children: ReactNode; demo: boolean; dark: boolean; onTheme: () => void; playing: boolean; onPlay: () => void;
  onNext: () => void; onCoverage: (value: Coverage) => void; onResync: () => void;
}) {
  const feed = useMonitoring(s => s.feed);
  const coverage = useMonitoring(s => s.snapshot?.coverage ?? 'base');
  const asOf = useMonitoring(s => s.snapshot?.sourceAsOf);
  const count = useMonitoring(s => s.snapshot?.dashboard.openAlerts ?? 0);
  return <div className={dark ? 'app dark' : 'app'}>
    <header className="header">
      <div className="between">
        <div><h1>Algo Monitoring <span className="demo-label">{demo ? 'SYNTHETIC DEMO' : 'SYNTHETIC LIVE'}</span></h1><small>Simulated session · {time(asOf)} UTC</small></div>
        <div className="toolbar">
          <span role="status" className={'feed ' + feed}>● {feed === 'live' ? demo ? playing ? 'Demo running' : 'Demo paused' : 'Live source' : feed}</span>
          {feed === 'stale' && <button onClick={onResync}>Resync</button>}
          {demo && <><select aria-label="Data coverage" value={coverage} onChange={e => onCoverage(e.target.value === 'enriched' ? 'enriched' : 'base')}>
            <option value="base">Existing three-table model</option><option value="enriched">Proposed enriched feeds</option>
          </select>
          <button onClick={onNext}>Next demo event</button><button onClick={onPlay}>{playing ? 'Pause demo' : 'Play demo'}</button></>}
          <button onClick={onTheme}>{dark ? 'Light mode' : 'Dark mode'}</button>
        </div>
      </div>
      <nav aria-label="Main navigation"><NavLink to="/" end>Dashboard</NavLink><NavLink to="/orders">Orders</NavLink><NavLink to="/alerts">Alerts ({count})</NavLink></nav>
    </header>
    <main>{children}</main>
    <footer>Independent educational demo · fictional instruments and records · no order execution</footer>
  </div>;
}
