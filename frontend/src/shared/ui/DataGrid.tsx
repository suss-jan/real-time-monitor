import { useMemo } from 'react';
import { AgGridReact, type AgGridReactProps } from 'ag-grid-react';
import type { ColDef } from 'ag-grid-community';

export function DataGrid<T>({ dark, ...props }: AgGridReactProps<T> & { dark: boolean }) {
  const defaults = useMemo<ColDef<T>>(() => ({
    sortable: true, resizable: true, minWidth: 90, filter: true,
  }), []);
  return <div className={(dark ? 'ag-theme-quartz-dark' : 'ag-theme-quartz') + ' grid-host'}>
    <AgGridReact<T> defaultColDef={defaults} rowHeight={34} headerHeight={34}
      animateRows={false} suppressCellFocus={false} {...props} />
  </div>;
}
