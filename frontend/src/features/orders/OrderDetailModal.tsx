import { useState } from 'react';
import { useMonitoring } from '../../stores/useMonitoring';
import { Modal } from '../../shared/ui/Modal';
import { Status } from '../../shared/ui/Status';
import { num, pct, time, clearReasonLabel } from '../../shared/ui/format';
import { ScheduleChart } from './ScheduleChart';

export function OrderDetailModal({ id, onClose }: { id: string; onClose: () => void }) {
  const row = useMonitoring(s => s.snapshot?.orders.find(r => r.targetId === id));
  const detail = useMonitoring(s => s.snapshot?.details.find(d => d.targetId === id));
  const alerts = useMonitoring(s => s.snapshot?.alerts);
  const asOf = useMonitoring(s => s.snapshot?.sourceAsOf);
  const [tab, setTab] = useState<'WorkOrders' | 'Schedule' | 'Alerts'>('WorkOrders');
  return <Modal title={id + (row ? ' · ' + row.symbol : '')} onClose={onClose}>
    {!row || !detail || !asOf ? <p>Order is unavailable in this session.</p> : <>
      <div className="between">
        <div className="toolbar"><Status value={row.monitoringStatus}/><small>{row.strategy} · {row.side} · {row.market} · {num(row.quantity)} units</small></div>
        <button disabled title="External order management link is not configured">Open in order management ↗</button>
      </div>
      <div className="detail-kpis">
        {[['Expected by now',num(row.expectedQuantity)],['Gross generated',num(row.generatedQuantity)],
          ['Shortfall (pp)',num(row.shortfallPp)],['Reference price move',pct(row.priceMovePct)]].map(([label,value]) =>
          <div key={label}><small>{label}</small><strong>{value}</strong></div>)}
      </div>
      <section className="panel"><h3>Expected versus generated</h3><ScheduleChart detail={detail} asOf={asOf} quantity={row.quantity}/></section>
      <div className="toolbar detail-tabs">{(['WorkOrders','Schedule','Alerts'] as const).map(t => <button key={t} type="button" aria-pressed={tab === t} className={tab === t ? 'selected' : ''} onClick={() => setTab(t)}>{t}</button>)}</div>
      <div className="scroll detail-table">
        {tab === 'WorkOrders' && <table><thead><tr><th scope="col">Child ID</th><th scope="col">Schedule</th><th scope="col">Generated at</th><th scope="col">Qty</th><th scope="col">Price</th><th scope="col">Status</th></tr></thead>
          <tbody>{detail.workOrders.map(w => <tr key={w.workOrderId}><td>{w.workOrderId}</td><td>{w.scheduleId}</td><td>{time(w.generatedAt)}</td><td>{num(w.quantity)}</td><td>{num(w.price)}</td><td><Status value={w.status}/></td></tr>)}</tbody></table>}
        {tab === 'Schedule' && <table><thead><tr><th scope="col">Schedule ID</th><th scope="col">Expected time</th><th scope="col">Per-point quantity</th></tr></thead>
          <tbody>{detail.schedule.map(s => <tr key={s.scheduleId}><td>{s.scheduleId}</td><td>{time(s.expectedAt)}</td><td>{num(s.expectedQuantity)}</td></tr>)}</tbody></table>}
        {tab === 'Alerts' && <table><thead><tr><th scope="col">Rule</th><th scope="col">State</th><th scope="col">Clear reason</th><th scope="col">Value</th><th scope="col">Threshold</th><th scope="col">Changed</th></tr></thead>
          <tbody>{alerts?.filter(a => a.targetId === id).map(a => <tr key={a.alertId}><td>{a.ruleId === 'schedule-shortfall' ? 'Schedule shortfall' : 'Reference price movement'}</td><td>{a.state}</td><td>{clearReasonLabel(a.clearReason)}</td><td>{num(a.observedValue)} {a.unit}</td><td>{num(a.threshold)}</td><td>{time(a.changedAt)}</td></tr>)}</tbody></table>}
      </div>
    </>}
  </Modal>;
}
