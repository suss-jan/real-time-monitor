# Live updates

## 6.1 · OrderStore changes

Apply returns one change per order whose final state differs from its state before the batch. Previous is null for new orders. Current contains the final accepted state. Stale rows and duplicates produce no changes. Equal timestamps follow arrival order. Replace continues to rebuild the full snapshot.

Run `dotnet test backend/AlgoMonitor.Tests` from the repository root.

Both Apply overloads return the same change list format. The single-order overload delegates to the list overload. Replace and Apply share the single-order ApplyTo helper.

## Progress

- [x] 6.2 Each store has a unique instance ID. Version starts at zero and advances once per changed batch and on every replacement.
- [x] 6.3 GET /api/orders/snapshot returns instanceId, version and orders captured together. GET /api/orders retains its original array response.
- [x] 6.4 Development SignalR hub at /hubs/orders. Test the JSON handshake with dotnet test --filter OrdersHubTests.
- [ ] 6.5 Publish versioned changes and notify clients after reconciliation.
