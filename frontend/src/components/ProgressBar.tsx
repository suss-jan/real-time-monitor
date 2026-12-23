import { percentage } from "@/formatting/percentage";
export function ProgressBar({ value }: { value?: number }) {
  const label = percentage(value);
  if (!label) return null;
  return (
    <div className="progress-bar">
      <progress max={100} value={value} aria-label="Progress" />
      {label}
    </div>
  );
}
