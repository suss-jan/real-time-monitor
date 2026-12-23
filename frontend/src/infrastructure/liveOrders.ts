import { retryDelaysMs, staleAfterMs } from "./connectionConfig";
import { HubConnectionBuilder, HubConnectionState } from "@microsoft/signalr";
import { parseOrders } from "./ordersApi";
import type { OrderRow } from "@/features/orders/orderModels";

export type PollHealth = "Checking" | "Fresh" | "Stale";

type Stamp = { instanceId: string; version: number };
type Message = Stamp & { orders?: OrderRow[] };
export type Status =
  | "Connecting"
  | "Loading"
  | "Live"
  | "Disconnected"
  | "Reconnecting"
  | "Failed";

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
  delays: readonly number[] = retryDelaysMs,
  health: (value: PollHealth) => void = () => {},
) {
  // Validate the retry schedule
  if (
    !delays.length ||
    delays.some((ms) => !Number.isSafeInteger(ms) || ms < 1 || ms > 2147483647)
  )
    throw Error("Invalid retry delays");

  // Build the SignalR connection
  const hub = new HubConnectionBuilder().withUrl("/hubs/orders").build();

  // Track the grid version and pending updates
  let current: Stamp | undefined;
  let pending: Message[] = [];
  let loading = false;
  let closed = false;

  // Track the active refresh attempt
  let generation = 0;

  // Share one retry timer across connection and snapshot failures
  let failures = 0;
  let retryTimer: ReturnType<typeof setTimeout> | undefined;

  function cancelRetry() {
    clearTimeout(retryTimer);
    retryTimer = undefined;
  }

  function scheduleRetry() {
    if (closed || retryTimer !== undefined) return;

    // Repeat the last delay during longer outages
    const delay = delays[Math.min(failures, delays.length - 1)];
    failures++;
    retryTimer = setTimeout(() => void refresh(), delay);
  }

  // Track the last successful poll signal
  let expiry: ReturnType<typeof setTimeout> | undefined;

  function watchPolling(value: PollHealth) {
    clearTimeout(expiry);
    health(value);
    expiry = setTimeout(() => health("Stale"), staleAfterMs);
  }

  function receive(message: Message) {
    if (closed) return;

    // Count deltas, resets and idle heartbeats as successful polls
    watchPolling("Fresh");

    processMessage(message);
  }

  function processMessage(message: Message) {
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

    // Let manual refresh take over any scheduled retry
    cancelRetry();

    // Prepare the snapshot request
    const attempt = ++generation;
    loading = true;
    pending = [];
    current = undefined;
    try {
      // Connect to SignalR
      if (hub.state === HubConnectionState.Disconnected) {
        status(failures ? "Reconnecting" : "Connecting");
        await hub.start();

        // Start the watchdog even if polling never succeeds
        if (attempt === generation && expiry === undefined)
          watchPolling("Checking");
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
        processMessage(message);
        if (attempt !== generation) return;
      }

      // Reset the delay after a complete recovery
      failures = 0;
      status("Live");
    } catch {
      if (attempt !== generation) return;
      loading = false;
      pending = [];
      status(
        hub.state === HubConnectionState.Disconnected
          ? "Disconnected"
          : "Failed",
      );
      scheduleRetry();
    }
  }

  // Clear pending work after disconnection
  function disconnect() {
    clearTimeout(expiry);
    expiry = undefined;
    generation++;
    current = undefined;
    pending = [];
    loading = false;
    if (closed) return;

    health("Checking");
    status("Disconnected");
    scheduleRetry();
  }

  // Register order events
  hub.on("OrdersChanged", receive);
  hub.on("OrdersReset", receive);

  // Reload if the server reports a newer version without sending the rows
  hub.on("OrdersHeartbeat", receive);

  // Handle connection changes
  hub.onclose(disconnect);

  // Start the initial refresh
  void refresh();
  return {
    refresh,
    // Stop the feed on cleanup
    close() {
      closed = true;
      cancelRetry();
      disconnect();
      void hub.stop();
    },
  };
}
