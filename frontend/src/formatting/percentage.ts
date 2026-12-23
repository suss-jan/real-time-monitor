// Format percentage points while preserving missing values
export function percentage(value?: number): string {
  if (value == null || !Number.isFinite(value)) {
    return "";
  }

  return `${value.toFixed(1)}%`;
}
