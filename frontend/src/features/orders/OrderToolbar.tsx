type Props = {
  sample: boolean;
  status: string;
  count: number;
  stale: boolean;
  loading: boolean;
  query: string;
  setQuery: (query: string) => void;
  state: string;
  setState: (state: string) => void;
  advanced: boolean;
  setAdvanced: (advanced: boolean) => void;
  refresh: () => void;
};
export function OrderToolbar({
  sample,
  status,
  count,
  stale,
  loading,
  query,
  setQuery,
  state,
  setState,
  advanced,
  setAdvanced,
  refresh,
}: Props) {
  return (
    <div className="toolbar">
      <h1>Orders</h1>
      <span role="status" className={sample ? "demo" : stale ? "warn" : "ok"}>
        {sample ? "Sample" : status} · {count} orders
      </span>
      <div className="push" />
      <input
        type="search"
        placeholder="Search orders…"
        aria-label="Search orders"
        value={query}
        onChange={(e) => setQuery(e.target.value)}
      />
      <select
        aria-label="State"
        value={state}
        onChange={(e) => setState(e.target.value)}
      >
        <option value="">All states</option>
        {["New", "Working", "Filled", "Cancelled", "Rejected"].map((s) => (
          <option key={s}>{s}</option>
        ))}
      </select>
      <label>
        <input
          type="checkbox"
          checked={advanced}
          onChange={(e) => setAdvanced(e.target.checked)}
        />{" "}
        Advanced
      </label>
      {!sample && (
        <button disabled={loading} onClick={refresh}>
          ↻ Refresh
        </button>
      )}
    </div>
  );
}
