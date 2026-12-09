import type { ColDef, ICellRendererParams, ValueFormatterParams } from 'ag-grid-community';
import type { TargetSummary } from '../../shared/contracts/monitoring';
import { num, pct, time } from '../../shared/ui/format';
import { Status } from '../../shared/ui/Status';

const numeric = (p: ValueFormatterParams<TargetSummary, number | null>) => num(p.value);
const percentage = (p: ValueFormatterParams<TargetSummary, number | null>) => pct(p.value);
const clock = (p: ValueFormatterParams<TargetSummary, string | null>) => time(p.value);
const nullable = (p: ValueFormatterParams<TargetSummary>) => p.value == null ? '—' : String(p.value);
const renderStatus = (p: ICellRendererParams<TargetSummary>) => <Status value={p.value == null ? null : String(p.value)} />;

/** Column definitions are module-level constants to preserve grid state during updates. */
export const orderColumns: ColDef<TargetSummary>[] = [
  { field: 'targetId', headerName: 'Order ID', pinned: 'left', width: 118 },
  { field: 'symbol', headerName: 'Sym', pinned: 'left', width: 112 },
  { field: 'quantity', headerName: 'Size', valueFormatter: numeric, width: 112 },
  { field: 'orderType', headerName: 'Order Type', valueFormatter: nullable },
  { field: 'limitPrice', headerName: 'Limit', valueFormatter: numeric },
  { field: 'strategy', headerName: 'Strategy', width: 132 },
  { field: 'account', valueFormatter: nullable },
  { field: 'startAt', headerName: 'Start Time', valueFormatter: clock },
  { field: 'endAt', headerName: 'End Time', valueFormatter: clock },
  { field: 'market', width: 100 },
  { field: 'minParticipationPct', headerName: 'Min %', valueFormatter: percentage },
  { field: 'maxParticipationPct', headerName: 'Max %', valueFormatter: percentage },
  { field: 'targetParticipationPct', headerName: 'Target %', valueFormatter: percentage },
  { field: 'flowType', headerName: 'Flow Type', valueFormatter: nullable },
  { field: 'client', valueFormatter: nullable },
  { field: 'parentStatus', headerName: 'Status', cellRenderer: renderStatus },
  { field: 'side', width: 90 },
  { field: 'expectedQuantity', headerName: 'Expected', valueFormatter: numeric },
  { field: 'generatedQuantity', headerName: 'Generated', valueFormatter: numeric },
  { field: 'shortfallPp', headerName: 'Shortfall pp', valueFormatter: numeric, sort: 'desc',
    cellClassRules: { negative: p => p.data?.monitoringStatus === 'Late' } },
  { field: 'priceMovePct', headerName: 'Ref. move %', valueFormatter: percentage },
  { field: 'monitoringStatus', headerName: 'Monitor', cellRenderer: renderStatus, width: 125 },
  { field: 'openAlertCount', headerName: 'Alerts', width: 90 },
];
