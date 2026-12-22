import { HubConnectionBuilder, HubConnectionState } from "@microsoft/signalr";
import { parseOrders } from "./ordersApi";
import type { OrderRow } from "./orderModels";

type Stamp = { instanceId: string; version: number };
type Message = Stamp & { orders?: OrderRow[] };
export type Status =
  "Connecting" | "Loading" | "Live" | "Disconnected" | "Failed";

export function actionFor(current: Stamp, next: Stamp, reset: boolean) {
  // A restarted backend can reuse version numbers. Check the store identity first.
  if (current.instanceId !== next.instanceId) return "reload";

  // A snapshot may already include some messages received while it was loading.
  if (next.version <= current.version) return "ignore";

  // A reset or a missing version means we need a fresh snapshot.
  return reset || next.version !== current.version + 1 ? "reload" : "apply";
}

export function connectOrders(
  display: (rows: OrderRow[], replace: boolean) => void,
  status: (state: Status) => void,
) {
  const hub = new HubConnectionBuilder()
    .withUrl("/hubs/orders")
    .withAutomaticReconnect()
    .build();

  // Track the last version displayed by this grid.
  let current: Stamp | undefined;
  let pending: Message[] = [];
  let loading = false;
  let closed = false;

  // Invalidate unfinished requests when the connection changes.
  let generation = 0;

  function receive(message: Message) {
    if (closed) return;

    // Keep incoming messages in arrival order until the snapshot is ready.
    if (loading) {
      pending.push(message);
      return;
    }
    if (!current) return;

    // OrdersReset carries a version but no orders.
    const action = actionFor(current, message, !message.orders);
    if (action === "ignore") return;
    if (action === "reload") {
      void refresh();
      return;
    }

    // Advance the version only after the grid accepts the rows.
    try {
      display(parseOrders(message.orders), false);
      current = { instanceId: message.instanceId, version: message.version };
    } catch {
      void refresh();
    }
  }

  async function refresh() {
    if (closed || loading) return;

    // Start a new snapshot request with an empty buffer.
    const attempt = ++generation;
    loading = true;
    pending = [];
    current = undefined;
    try {
      // Connect first so changes during the HTTP request reach the buffer.
      if (hub.state === HubConnectionState.Disconnected) {
        status("Connecting");
        await hub.start();
      }
      if (attempt !== generation) return;

      // Fetch the full list and its matching version in one response.
      status("Loading");
      const response = await fetch("/api/orders/snapshot", {
        cache: "no-store",
        signal: AbortSignal.timeout(10000),
      });
      if (!response.ok) throw Error("Snapshot unavailable");
      const snapshot: Message = await response.json();
      // Discard a late response if the connection changed during the request.
      if (attempt !== generation) return;

      if (!snapshot.instanceId || !Number.isSafeInteger(snapshot.version))
        throw Error("Invalid snapshot");

      // Replace all rows, including any removed during reconciliation.
      display(parseOrders(snapshot.orders), true);
      current = { instanceId: snapshot.instanceId, version: snapshot.version };

      // Replay newer messages. A gap starts another refresh and ends this replay.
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

  // Register both handlers before starting the connection.
  hub.on("OrdersChanged", receive);
  hub.on("OrdersReset", receive);

  // After a disconnect, load a fresh snapshot to catch up.
  hub.onreconnecting(disconnect);
  hub.onclose(disconnect);
  hub.onreconnected(() => refresh());

  // Start automatically when the grid is ready.
  void refresh();
  return {
    refresh,
    close() {
      closed = true;
      disconnect();
      void hub.stop();
    },
  };
}
