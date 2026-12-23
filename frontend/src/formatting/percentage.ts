// The API supplies percentage points, so 50 means 50%.
export function percentage(value?: number) {
  return value == null || !Number.isFinite(value) ? "" : value.toFixed(1) + "%";
}
