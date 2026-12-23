// Retry delays in milliseconds. Repeat the final delay until recovery.
export const retryDelaysMs = [1000, 2000, 5000, 10000] as const;

// Allow three quiet heartbeat intervals
export const staleAfterMs = 15000;
