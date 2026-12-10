import { useCallback, useEffect, useRef, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import type { GridApi, GridReadyEvent, GetRowIdParams, RowDoubleClickedEvent, CellKeyDownEvent } from 'ag-grid-community';
import type { TargetSummary } from '../../shared/contracts/monitoring';
import { DataGrid } from '../../shared/ui/DataGrid';
import { monitoringStore, useMonitoring } from '../../stores/useMonitoring';
import { orderColumns } from './orderColumns';

const getRowId = (p: GetRowIdParams<TargetSummary>) => p.data.targetId;

export function OrdersPage({ dark, onOpen }: { dark: boolean; onOpen: (id: string) => void }) {
  const [params, setParams] = useSearchParams();
  const markets = useMonitoring(s => s.snapshot?.dashboard.markets);
  const strategies = useMonitoring(s => s.snapshot?.dashboard.strategies);
  const [search, setSearch] = useState('');
  const [liveSort, setLiveSort] = useState(true);
  const [displayed, setDisplayed] = useState(0);
  const [total, setTotal] = useState(0);
  const api = useRef<GridApi<TargetSummary> | null>(null);
  const market = params.get('market') ?? '';
  const strategy = params.get('strategy') ?? '';
  const status = params.get('status') ?? '';
  const filter = useRef({ search, market, strategy, status });
  const externalPresent = useCallback(() => true, []);
  const externalPass = useCallback((node: { data?: TargetSummary }) => {
    const row = node.data;
    if (!row) return false;
    const f = filter.current;
    return (!f.search || [row.targetId, row.symbol, row.client ?? ''].some(v => v.toLowerCase().includes(f.search.toLowerCase()))) &&
      (!f.market || row.market === f.market) && (!f.strategy || row.strategy === f.strategy) &&
      (!f.status || row.monitoringStatus === f.status);
  }, []);

  const onGridReady = useCallback((e: GridReadyEvent<TargetSummary>) => {
    api.current = e.api;
    e.api.setGridOption('rowData', monitoringStore.getRows());
    setTotal(monitoringStore.getRows().length);
  }, []);

  useEffect(() => monitoringStore.subscribeRows(change => {
    const grid = api.current;
    if (!grid) return;
    // Reset is reserved for new sessions/recovery; normal updates are transactions.
    if (change.reset) {
      grid.flushAsyncTransactions();
      grid.setGridOption('rowData', change.reset);
    } else {
      grid.applyTransactionAsync({ add: change.add, update: change.update, remove: change.remove });
    }
    setTotal(monitoringStore.getRows().length);
  }), []);

  useEffect(() => {
    filter.current = { search, market, strategy, status };
    api.current?.onFilterChanged();
  }, [search, market, strategy, status]);

  useEffect(() => {
    const grid = api.current;
    if (!grid) return;
    grid.setGridOption('suppressModelUpdateAfterUpdateTransaction', !liveSort);
    if (liveSort) {
      grid.flushAsyncTransactions();
      grid.refreshClientSideRowModel('filter');
    }
  }, [liveSort]);

  const setFilter = (key: string, value: string) => {
    const next = new URLSearchParams(params);
    if (value) next.set(key, value); else next.delete(key);
    setParams(next);
  };
  const openRow = (e: RowDoubleClickedEvent<TargetSummary>) => { if (e.data) onOpen(e.data.targetId); };
  const keyDown = (e: CellKeyDownEvent<TargetSummary>) => {
    if (e.event instanceof KeyboardEvent && e.event.key === 'Enter' && e.data) {
      e.event.preventDefault(); onOpen(e.data.targetId);
    }
  };

  return <>
    <div className="between page-title"><h2>Orders · parent Targets</h2><small>Double-click or press Enter to investigate</small></div>
    <div className="toolbar">
      <input aria-label="Search orders" placeholder="Search ID, symbol or client" value={search} onChange={e => setSearch(e.target.value)} />
      <select aria-label="Market" value={market} onChange={e => setFilter('market', e.target.value)}>
        <option value="">All markets</option>{markets?.map(v => <option key={v.name}>{v.name}</option>)}
      </select>
      <select aria-label="Strategy" value={strategy} onChange={e => setFilter('strategy', e.target.value)}>
        <option value="">All strategies</option>{strategies?.map(v => <option key={v.name}>{v.name}</option>)}
      </select>
      <select aria-label="Monitoring status" value={status} onChange={e => setFilter('status', e.target.value)}>
        <option value="">All monitoring states</option>{['Late','At risk','On track','Not evaluated'].map(v => <option key={v}>{v}</option>)}
      </select>
      <label><input type="checkbox" checked={liveSort} onChange={e => setLiveSort(e.target.checked)} /> Live re-sort</label>
      <button onClick={() => { setSearch(''); setParams({}); }}>Clear filters</button>
    </div>
    <section className="panel">
      <div className="between"><h3>Order blotter</h3><small>{displayed} of {total} orders</small></div>
      <DataGrid<TargetSummary> dark={dark} columnDefs={orderColumns} getRowId={getRowId}
        onGridReady={onGridReady} onRowDoubleClicked={openRow} onCellKeyDown={keyDown}
        isExternalFilterPresent={externalPresent} doesExternalFilterPass={externalPass}
        onModelUpdated={e => setDisplayed(e.api.getDisplayedRowCount())}
        asyncTransactionWaitMillis={25} suppressModelUpdateAfterUpdateTransaction={!liveSort} />
      <small>Generated quantity is not a fill. Unavailable fields show —. Freezing sort applies to updates; insertions/removals may reposition rows.</small>
    </section>
  </>;
}
