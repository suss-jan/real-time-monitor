import type { TargetDetail } from '../../shared/contracts/monitoring';
import { num, time } from '../../shared/ui/format';

export function ScheduleChart({ detail, asOf, quantity }: { detail: TargetDetail; asOf: string; quantity: number }) {
  const dates = [...detail.schedule.map(s => s.expectedAt), ...detail.workOrders.map(w => w.generatedAt), asOf].sort();
  const start = Date.parse(dates[0]);
  const end = Math.max(start + 1, Date.parse(dates[dates.length - 1]));
  const x = (t: string) => 52 + 610 * (Date.parse(t) - start) / (end - start);
  const max = Math.max(1, quantity,
    detail.schedule.reduce((s, p) => s + p.expectedQuantity, 0),
    detail.workOrders.reduce((s, w) => s + w.quantity, 0));
  const y = (q: number) => 170 - 150 * q / max;
  function line(points: { t: string; q: number }[], until: string) {
    let total = 0;
    return 'M 52 170 ' + points.sort((a,b) => a.t.localeCompare(b.t)).map(p => {
      total += p.q; return 'H ' + x(p.t) + ' V ' + y(total);
    }).join(' ') + ' H ' + x(until);
  }
  return <figure className="chart">
    <svg role="img" aria-label="Cumulative expected and generated quantity chart" viewBox="0 0 700 205">
      {[0, .25, .5, .75, 1].map(v => <g key={v}><line x1="52" x2="662" y1={y(max*v)} y2={y(max*v)} stroke="currentColor" opacity=".12"/>
        <text x="46" y={y(max*v)+4} textAnchor="end" fontSize="10" fill="currentColor">{num(max*v)}</text></g>)}
      <path d={line(detail.schedule.map(s => ({t:s.expectedAt,q:s.expectedQuantity})), dates[dates.length-1])} fill="none" stroke="#8796a2" strokeWidth="2" strokeDasharray="5 4"/>
      <path d={line(detail.workOrders.filter(w => w.generatedAt <= asOf).map(w => ({t:w.generatedAt,q:w.quantity})), asOf)} fill="none" stroke="#168b78" strokeWidth="2.5"/>
      <line x1={x(asOf)} x2={x(asOf)} y1="12" y2="170" stroke="currentColor" strokeDasharray="3 3" opacity=".5"/>
      <text x={x(asOf)} y="10" textAnchor="middle" fontSize="10" fill="currentColor">As of</text>
      <text x="52" y="190" fontSize="10" fill="currentColor">{time(dates[0])}</text>
      <text x="662" y="190" textAnchor="end" fontSize="10" fill="currentColor">{time(dates[dates.length-1])}</text>
    </svg>
    <figcaption>Dashed: expected · Teal: gross generated · Per-point synthetic schedule</figcaption>
  </figure>;
}
