import { HubConnectionBuilder, HubConnectionState } from "@microsoft/signalr";
import { parseOrders } from "./ordersApi";
import type { OrderRow } from "./orderModels";

type Stamp = { instanceId: string; version: number };
type Message = Stamp & { orders?: OrderRow[] };
export type Status = "Connecting" | "Loading" | "Live" | "Disconnected" | "Failed";

export function actionFor(current: Stamp, next: Stamp, reset: boolean) {
  if (current.instanceId !== next.instanceId) return "reload";
  if (next.version <= current.version) return "ignore";
  return reset || next.version !== current.version + 1 ? "reload" : "apply";
}

export function connectOrders(
  display: (rows: OrderRow[], replace: boolean) => void,
  status: (state: Status) => void,
) {
  const hub = new HubConnectionBuilder().withUrl("/hubs/orders")
    .withAutomaticReconnect().build();
  let current: Stamp | undefined;
  let pending: Message[] = [];
  let loading = false;
  let closed = false;
  let generation = 0;

  function receive(message: Message) {
    if (closed) return;
    if (loading) { pending.push(message); return; }
    if (!current) return;
    const action = actionFor(current, message, !message.orders);
    if (action === "ignore") return;
    if (action === "reload") { void refresh(); return; }
    try {
      display(parseOrders(message.orders), false);
      current = { instanceId: message.instanceId, version: message.version };
    } catch { void refresh(); }
  }

  async function refresh() {
    if (closed || loading) return;
    const attempt = ++generation;
    loading = true;
    pending = [];
    current = undefined;
    try {
      if (hub.state === HubConnectionState.Disconnected) {
        status("Connecting");
        await hub.start();
      }
      if (attempt !== generation) return;
      status("Loading");
      const response = await fetch("/api/orders/snapshot", {
        cache: "no-store", signal: AbortSignal.timeout(10000),
      });
      if (!response.ok) throw Error("Snapshot unavailable");
      const snapshot: Message = await response.json();
      if (attempt !== generation) return;
      if (!snapshot.instanceId || !Number.isSafeInteger(snapshot.version))
        throw Error("Invalid snapshot");
      display(parseOrders(snapshot.orders), true);
      current = { instanceId: snapshot.instanceId, version: snapshot.version };
      const buffered = pending;
      pending = [];
      loading = false;
      for (const message of buffered) {
        receive(message);
        if (attempt !== generation) return;
      }
      status("Live");
    } catch {
      if (attempt !== generation) return;
      loading = false;
      pending = [];
      status("Failed");
    }
  }

  function disconnect() {
    generation++;
    current = undefined;
    pending = [];
    loading = false;
    if (!closed) status("Disconnected");
  }
  hub.on("OrdersChanged", receive);
  hub.on("OrdersReset", receive);
  hub.onreconnecting(disconnect);
  hub.onclose(disconnect);
  hub.onreconnected(() => refresh());
  void refresh();
  return {
    refresh,
    close() { closed = true; disconnect(); void hub.stop(); },
  };
}
