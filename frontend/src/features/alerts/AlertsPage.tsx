import { useState } from 'react';
import type { DemoSettings } from '../../shared/contracts/monitoring';
import { useMonitoring } from '../../stores/useMonitoring';
import { num, time, clearReasonLabel } from '../../shared/ui/format';
import { Status } from '../../shared/ui/Status';

export function AlertsPage({ demo, onOpen, settings, onSettings }: {
  demo: boolean; onOpen: (id: string) => void; settings: DemoSettings; onSettings: (s: DemoSettings) => void;
}) {
  const alerts = useMonitoring(s => s.snapshot?.alerts);
  const [rule, setRule] = useState('');
  const [state, setState] = useState('Open');
  const rows = (alerts ?? []).filter(a => (!rule || a.ruleId === rule) && (!state || a.state === state));
  return <>
    <div className="between page-title"><h2>Alerts</h2><small>Automatic open / clear · manual acknowledgement deferred</small></div>
    <div className="toolbar">
      <select aria-label="Alert rule" value={rule} onChange={e => setRule(e.target.value)}><option value="">All rules</option><option value="release">Release shortfall</option><option value="price">Reference price movement</option></select>
      <select aria-label="Alert state" value={state} onChange={e => setState(e.target.value)}><option value="">All states</option><option>Open</option><option>Cleared</option></select>
      {demo && <><label>Release tolerance <input aria-label="Release tolerance" type="number" min="0.1" max="100" step=".1" value={settings.releaseThresholdPp}
        onChange={e => { const v = Number(e.target.value); if (v >= .1 && v <= 100) onSettings({...settings,releaseThresholdPp:v}); }} /> pp</label>
      <label>Price tolerance <input aria-label="Price tolerance" type="number" min="0.1" max="100" step=".1" value={settings.priceThresholdPct}
        onChange={e => { const v = Number(e.target.value); if (v >= .1 && v <= 100) onSettings({...settings,priceThresholdPct:v}); }} /> %</label>
      <select aria-label="Price rule mode" value={settings.priceMode} onChange={e => onSettings({...settings,priceMode:e.target.value === 'adverse' ? 'adverse' : 'absolute'})}>
        <option value="absolute">Absolute movement</option><option value="adverse">Adverse only</option>
      </select></>}
    </div>
    <section className="panel scroll"><table><thead><tr><th>Order ID</th><th>Rule</th><th>Severity</th><th>Observed</th><th>Threshold</th><th>State</th><th>Clear reason</th><th>Opened</th><th>Changed</th></tr></thead>
      <tbody>{rows.map(a => <tr key={a.alertId}><td><button className="text-button" onClick={() => onOpen(a.targetId)}>{a.targetId}</button></td>
        <td>{a.ruleId === 'release' ? 'Release shortfall' : 'Reference price movement'}</td><td><Status value={a.severity}/></td>
        <td>{num(a.observedValue)} {a.unit}</td><td>{num(a.threshold)} {a.unit}</td><td>{a.state}</td><td>{clearReasonLabel(a.clearReason)}</td><td>{time(a.openedAt)}</td><td>{time(a.changedAt)}</td></tr>)}</tbody>
      </table>{rows.length === 0 && <p className="empty">No matching alerts</p>}</section>
    <p className="muted coverage">{demo ? 'Demo settings only.' : 'Rule settings are read-only here; configured in the backend.'} No production trading or alert acknowledgement actions.</p>
  </>;
}
