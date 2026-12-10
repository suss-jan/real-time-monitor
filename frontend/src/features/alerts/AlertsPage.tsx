import { useState } from 'react';
import { useMonitoring } from '../../stores/useMonitoring';
import { num, time, clearReasonLabel } from '../../shared/ui/format';
import { Status } from '../../shared/ui/Status';

export function AlertsPage({ onOpen }: { onOpen: (id: string) => void }) {
  const alerts = useMonitoring(s => s.snapshot?.alerts);
  const [rule, setRule] = useState('');
  const [state, setState] = useState('Open');
  const rows = (alerts ?? []).filter(a => (!rule || a.ruleId === rule) && (!state || a.state === state));
  return <>
    <div className="between page-title"><h2>Alerts</h2><small>Automatic open / clear · manual acknowledgement deferred</small></div>
    <div className="toolbar">
      <select aria-label="Alert rule" value={rule} onChange={e => setRule(e.target.value)}><option value="">All rules</option><option value="schedule-shortfall">Schedule shortfall</option><option value="price">Reference price movement</option></select>
      <select aria-label="Alert state" value={state} onChange={e => setState(e.target.value)}><option value="">All states</option><option>Open</option><option>Cleared</option></select>
    </div>
    <section className="panel scroll"><table><thead><tr><th scope="col">Order ID</th><th scope="col">Rule</th><th scope="col">Severity</th><th scope="col">Observed</th><th scope="col">Threshold</th><th scope="col">State</th><th scope="col">Clear reason</th><th scope="col">Opened</th><th scope="col">Changed</th></tr></thead>
      <tbody>{rows.map(a => <tr key={a.alertId}><td><button className="text-button" onClick={() => onOpen(a.targetId)}>{a.targetId}</button></td>
        <td>{a.ruleId === 'schedule-shortfall' ? 'Schedule shortfall' : 'Reference price movement'}</td><td><Status value={a.severity}/></td>
        <td>{num(a.observedValue)} {a.unit}</td><td>{num(a.threshold)} {a.unit}</td><td>{a.state}</td><td>{clearReasonLabel(a.clearReason)}</td><td>{time(a.openedAt)}</td><td>{time(a.changedAt)}</td></tr>)}</tbody>
      </table>{rows.length === 0 && <p className="empty">No matching alerts</p>}</section>
    <p className="muted coverage">Rule settings are read-only here; configured in the backend. No production trading or alert acknowledgement actions.</p>
  </>;
}
