export function Status({ value }: { value: string | null }) {
  const style = value === 'Late' || value === 'High' ? 'bad' :
    value === 'At risk' || value === 'Review' ? 'warn' : value === 'On track' || value === 'Filled' ? 'good' : '';
  return <span className={'status ' + style}>{value ?? '—'}</span>;
}
