import { HubConnectionBuilder, HubConnectionState } from "@microsoft/signalr";
import { parseOrders } from "./ordersApi";
import type { OrderRow } from "./orderModels";

type Stamp = { instanceId: string; version: number };
type Message = Stamp & { orders?: OrderRow[] };
export type Status =
  "Connecting" | "Loading" | "Live" | "Disconnected" | "Failed";

export function actionFor(current: Stamp, next: Stamp, reset: boolean) {
  // Validate the backend instance
  if (current.instanceId !== next.instanceId) return "reload";

  // Ignore duplicate or outdated updates
  if (next.version <= current.version) return "ignore";

  // Detect resets and version gaps
  if (reset || next.version !== current.version + 1) return "reload";

  // Apply the next consecutive update
  return "apply";
}

export function connectOrders(
  display: (rows: OrderRow[], replace: boolean) => void,
  status: (state: Status) => void,
) {
  // Build the SignalR connection
  const hub = new HubConnectionBuilder()
    .withUrl("/hubs/orders")
    .withAutomaticReconnect()
    .build();

  // Track the grid version and pending updates
  let current: Stamp | undefined;
  let pending: Message[] = [];
  let loading = false;
  let closed = false;

  // Track the active refresh attempt
  let generation = 0;

  function receive(message: Message) {
    if (closed) return;

    // Buffer updates during snapshot loading
    if (loading) {
      pending.push(message);
      return;
    }
    if (!current) return;

    // Choose how to handle the message
    const action = actionFor(current, message, !message.orders);
    if (action === "ignore") return;
    if (action === "reload") {
      void refresh();
      return;
    }

    // Apply the update and advance the version
    try {
      display(parseOrders(message.orders), false);
      current = { instanceId: message.instanceId, version: message.version };
    } catch {
      void refresh();
    }
  }

  async function refresh() {
    if (closed || loading) return;

    // Prepare the snapshot request
    const attempt = ++generation;
    loading = true;
    pending = [];
    current = undefined;
    try {
      // Connect to SignalR
      if (hub.state === HubConnectionState.Disconnected) {
        status("Connecting");
        await hub.start();
      }
      if (attempt !== generation) return;

      // Fetch the versioned snapshot
      status("Loading");
      const response = await fetch("/api/orders/snapshot", {
        cache: "no-store",
        signal: AbortSignal.timeout(10000),
      });
      if (!response.ok) throw Error("Snapshot unavailable");
      const snapshot: Message = await response.json();
      // Discard outdated responses
      if (attempt !== generation) return;

      if (!snapshot.instanceId || !Number.isSafeInteger(snapshot.version))
        throw Error("Invalid snapshot");

      // Replace the grid rows
      display(parseOrders(snapshot.orders), true);
      current = { instanceId: snapshot.instanceId, version: snapshot.version };

      // Replay buffered updates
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

  // Clear pending work after disconnection
  function disconnect() {
    generation++;
    current = undefined;
    pending = [];
    loading = false;
    if (!closed) status("Disconnected");
  }

  // Register order events
  hub.on("OrdersChanged", receive);
  hub.on("OrdersReset", receive);

  // Handle connection changes
  hub.onreconnecting(disconnect);
  hub.onclose(disconnect);
  hub.onreconnected(() => refresh());

  // Start the initial refresh
  void refresh();
  return {
    refresh,
    // Stop the feed on cleanup
    close() {
      closed = true;
      disconnect();
      void hub.stop();
    },
  };
}
