import { useNavigate } from 'react-router-dom';
import { useMonitoring } from '../../stores/useMonitoring';
import { money, num, pct } from '../../shared/ui/format';
import type { GroupSummary } from '../../shared/contracts/monitoring';

function SummaryTable({ title, rows, onSelect }: { title: string; rows: GroupSummary[]; onSelect: (name: string) => void }) {
  return <section className="panel"><h3>{title}</h3><div className="scroll"><table>
    <thead><tr><th>Name</th><th>Orders</th><th>Late</th><th>At risk</th><th>Alerts</th></tr></thead>
    <tbody>{rows.map(r => <tr key={r.name}>
      <td><button className="text-button" onClick={() => onSelect(r.name)}>{r.name}</button></td>
      <td>{r.total}</td><td className={r.late ? 'negative' : ''}>{r.late}</td><td>{r.atRisk}</td><td>{r.alerts}</td>
    </tr>)}</tbody>
  </table></div></section>;
}

export function DashboardPage({ onOpen }: { onOpen: (id: string) => void }) {
  const dashboard = useMonitoring(s => s.snapshot?.dashboard);
  const coverage = useMonitoring(s => s.snapshot?.coverage);
  const alerts = useMonitoring(s => s.snapshot?.alerts);
  const navigate = useNavigate();
  if (!dashboard || !alerts) return <p>Loading snapshot…</p>;
  const open = alerts.filter(a => a.state === 'Open');
  const cards = [
    [dashboard.active == null ? 'Pending generation / Total Orders' : 'Active / Total Orders',
      num(dashboard.active ?? dashboard.generationPending) + ' / ' + num(dashboard.total)],
    ['Open / Total Notional USD', money(dashboard.openNotionalUsd) + ' / ' + money(dashboard.totalNotionalUsd)],
    ['Late', num(dashboard.late)], ['At risk', num(dashboard.atRisk)],
    ['Open alerts', num(dashboard.openAlerts)], ['On-track rate', pct(dashboard.onTrackPct)],
  ];
  return <>
    <div className="between page-title"><h2>Order coverage overview</h2><small>Current source session · all markets</small></div>
    <p className="muted coverage">{coverage === 'base' ? 'Base source coverage · pending generation is not actual active status · unavailable fields shown as —' : 'Enriched source coverage · reference and market prices supplied by backend'}</p>
    <div className="kpis">{cards.map(([label, value], i) => <section key={label} className={'metric metric-' + i}>
      <strong>{value}</strong><small>{label}</small>
    </section>)}</div>
    <div className="two">
      <section className="panel"><div className="between"><h3>Needs attention</h3><button onClick={() => navigate('/alerts')}>All alerts</button></div>
        {open.length === 0 ? <p className="empty">No open alerts</p> : open.slice(0, 5).map(a => <button key={a.alertId} className={'attention ' + (a.ruleId === 'price' ? 'warning' : '')} onClick={() => onOpen(a.targetId)}>
          <strong>{a.targetId} · {a.ruleId === 'schedule-shortfall' ? 'Behind expected schedule' : 'Reference price movement'}</strong>
          <small>{num(a.observedValue)} {a.unit} · threshold {num(a.threshold)} {a.unit}</small>
        </button>)}
      </section>
      <section className="panel"><div className="between"><h3>Schedule adherence</h3><button onClick={() => navigate('/orders')}>View orders</button></div>
        <div className="overview"><strong>{pct(dashboard.onTrackPct)}</strong><small>On track among evaluated orders</small>
          <div className="progress"><i style={{ width: (dashboard.onTrackPct ?? 0) + '%' }} /></div>
          <p>{dashboard.evaluated} evaluated · {dashboard.late} late</p>
        </div><small>Order-level progress; no cross-instrument quantity aggregation.</small>
      </section>
      <SummaryTable title="Market-wise summary" rows={dashboard.markets} onSelect={market => navigate('/orders?market=' + encodeURIComponent(market))} />
      <SummaryTable title="Strategy-wise summary" rows={dashboard.strategies} onSelect={strategy => navigate('/orders?strategy=' + encodeURIComponent(strategy))} />
    </div>
  </>;
}
