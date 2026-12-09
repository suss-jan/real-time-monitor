/** Public demo transport contract. Null means unavailable, not zero. */
export type Coverage = 'base' | 'enriched';
export type Side = 'Buy' | 'Sell';
export type MonitoringStatus = 'Late' | 'At risk' | 'On track' | 'Not evaluated';
export type ParentStatus = 'Working' | 'Filled' | 'Cancelled' | 'Rejected' | 'Expired';
export type ChildStatus = 'New' | 'Partially Filled' | 'Filled' | 'Cancelled' | 'Rejected';
export interface TargetSummary {
  targetId: string;
  symbol: string;
  market: string;
  currency: string;
  strategy: string;
  side: Side;
  quantity: number;
  createdAt: string;
  startAt: string | null;
  endAt: string | null;
  client: string | null;
  account: string | null;
  flowType: string | null;
  orderType: string | null;
  limitPrice: number | null;
  minParticipationPct: number | null;
  maxParticipationPct: number | null;
  targetParticipationPct: number | null;
  parentStatus: ParentStatus | null;
  expectedQuantity: number | null;
  generatedQuantity: number;
  shortfallPp: number | null;
  childCount: number;
  referencePrice: number | null;
  marketPrice: number | null;
  priceMovePct: number | null;
  adverseMovePct: number | null;
  totalNotionalUsd: number | null;
  monitoringStatus: MonitoringStatus;
  openAlertCount: number;
}
export interface WorkOrder {
  workOrderId: string;
  scheduleId: string;
  generatedAt: string;
  quantity: number;
  price: number;
  status: ChildStatus;
}
export interface SchedulePoint {
  scheduleId: string;
  expectedAt: string;
  expectedQuantity: number;
}
export interface TargetDetail {
  targetId: string;
  workOrders: WorkOrder[];
  schedule: SchedulePoint[];
}
export type RuleId = 'release' | 'price';
export type AlertClearReason = 'Recovered' | 'NoLongerApplicable';
export interface Alert {
  alertId: string;
  targetId: string;
  ruleId: RuleId;
  severity: 'High' | 'Review';
  state: 'Open' | 'Cleared';
  observedValue: number;
  threshold: number;
  unit: 'pp' | '%';
  openedAt: string;
  changedAt: string;
  clearReason?: AlertClearReason | null;
}
export interface GroupSummary {
  name: string;
  total: number;
  late: number;
  atRisk: number;
  alerts: number;
}
export interface DashboardSummary {
  active: number | null;
  total: number;
  openNotionalUsd: number | null;
  totalNotionalUsd: number | null;
  late: number;
  atRisk: number | null;
  openAlerts: number;
  evaluated: number;
  onTrackPct: number | null;
  markets: GroupSummary[];
  strategies: GroupSummary[];
}
export interface Snapshot {
  sessionId: string;
  revision: number;
  sourceAsOf: string;
  coverage: Coverage;
  orders: TargetSummary[];
  details: TargetDetail[];
  alerts: Alert[];
  dashboard: DashboardSummary;
}
export interface DeltaBatch {
  sessionId: string;
  revision: number;
  sourceAsOf: string;
  upserts: TargetSummary[];
  removals: string[];
  details: TargetDetail[];
  alerts: Alert[];
  dashboard: DashboardSummary;
}
export interface DemoSettings {
  releaseThresholdPp: number;
  priceThresholdPct: number;
  priceMode: 'absolute' | 'adverse';
}
export interface MonitoringTransport {
  getSnapshot(): Promise<Snapshot>;
  subscribe(onDelta: (delta: DeltaBatch) => void, onReset: () => void): () => void;
}
