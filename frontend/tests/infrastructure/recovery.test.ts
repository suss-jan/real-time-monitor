import { afterEach, beforeEach, expect, test, vi } from "vitest";
import { connectOrders } from "@/infrastructure/liveOrders";

// Simulate connection events without opening a socket
const hub = vi.hoisted(() => ({
  state: "Disconnected",
  start: vi.fn(),
  stop: vi.fn(),
  on: vi.fn(),
  onclose: vi.fn(),
  onreconnecting: vi.fn(),
  onreconnected: vi.fn(),
}));

vi.mock("@microsoft/signalr", () => ({
  HubConnectionState: { Disconnected: "Disconnected", Connected: "Connected" },
  HubConnectionBuilder: class {
    withUrl() {
      return this;
    }
    withAutomaticReconnect() {
      return this;
    }
    build() {
      return hub;
    }
  },
}));

const display = vi.fn();
const status = vi.fn();
const snapshot = () =>
  Response.json({ instanceId: "a", version: 1, orders: [] });

beforeEach(() => {
  vi.useFakeTimers();
  vi.resetAllMocks();
  hub.state = "Disconnected";
  hub.start.mockImplementation(async () => {
    hub.state = "Connected";
  });
  vi.stubGlobal(
    "fetch",
    vi.fn(async () => snapshot()),
  );
});

afterEach(() => {
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

test("retry offline startup and repeat the final delay", async () => {
  hub.start
    .mockRejectedValueOnce(Error())
    .mockRejectedValueOnce(Error())
    .mockRejectedValueOnce(Error());
  const feed = connectOrders(display, status, [100, 200]);

  await vi.advanceTimersByTimeAsync(499);
  expect(hub.start).toHaveBeenCalledTimes(3);

  await vi.advanceTimersByTimeAsync(1);
  expect(status).toHaveBeenLastCalledWith("Live");
  feed.close();
});

test("preserve rows until reconnection loads a replacement", async () => {
  const feed = connectOrders(display, status, [100]);
  await vi.advanceTimersByTimeAsync(0);

  hub.state = "Disconnected";
  hub.onclose.mock.calls[0][0]();
  expect(status).toHaveBeenLastCalledWith("Disconnected");
  expect(display).toHaveBeenCalledTimes(1);

  await vi.advanceTimersByTimeAsync(100);
  expect(display).toHaveBeenCalledTimes(2);
  expect(status).toHaveBeenLastCalledWith("Live");
  feed.close();
});

test("retry a failed snapshot on the same connection and cancel retries on cleanup", async () => {
  vi.mocked(fetch).mockRejectedValueOnce(Error());
  const feed = connectOrders(display, status, [100]);
  await vi.advanceTimersByTimeAsync(100);
  expect(hub.start).toHaveBeenCalledTimes(1);
  expect(status).toHaveBeenLastCalledWith("Live");

  hub.state = "Disconnected";
  hub.onclose.mock.calls[0][0]();
  feed.close();
  await vi.advanceTimersByTimeAsync(500);
  expect(hub.start).toHaveBeenCalledTimes(1);
});

test("flag a silent feed and recover on an idle heartbeat", async () => {
  const health = vi.fn();
  const feed = connectOrders(display, status, [100], health);
  await vi.advanceTimersByTimeAsync(0);

  // Confirm polling without changing rows
  const pulse = hub.on.mock.calls.find(
    ([event]) => event === "OrdersHeartbeat",
  )![1];
  pulse({ instanceId: "a", version: 1 });
  expect(health).toHaveBeenLastCalledWith("Fresh");

  // Expire the last successful poll
  await vi.advanceTimersByTimeAsync(15000);
  expect(health).toHaveBeenLastCalledWith("Stale");

  // A manual snapshot alone cannot prove polling resumed
  await feed.refresh();
  expect(health).toHaveBeenLastCalledWith("Stale");
  pulse({ instanceId: "a", version: 1 });
  expect(health).toHaveBeenLastCalledWith("Fresh");
  feed.close();
  expect(vi.getTimerCount()).toBe(0);
});

test("recover a missed final update from a heartbeat during loading", async () => {
  const feed = connectOrders(display, status);
  const pulse = hub.on.mock.calls.find(
    ([event]) => event === "OrdersHeartbeat",
  )![1];
  pulse({ instanceId: "a", version: 2 });
  await vi.advanceTimersByTimeAsync(0);
  expect(fetch).toHaveBeenCalledTimes(2);
  feed.close();
});
