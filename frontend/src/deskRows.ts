import type { OrderRow } from "./orderModels";

export type DeskRow = OrderRow & {
  symbol?: string;
  side?: string;
  strategy?: string;
  client?: string;
  market?: string;
  filledPct?: number;
};

// Only the explicitly selected layout preview uses synthetic enrichment.
export function sampleRows(): DeskRow[] {
  const symbols = [
    "NVDA",
    "0700.HK",
    "RELIANCE",
    "AAPL",
    "HSBA",
    "7203.T",
    "BHP",
  ];
  const markets = ["US", "HK", "IN", "US", "UK", "JP", "AU"];
  return Array.from({ length: 35 }, (_, i) => {
    const index = i % symbols.length;
    const filledPct = [64, 0, 38, 100, 82, 19, 45, 100, 56][i % 9];
    return {
      serverId: 1 + (i % 3),
      targetId: 100701 + i,
      tradingDate: "2026-01-05",
      sourceTime: "10:24:" + (58 - i) + ".032",
      symbol: symbols[index],
      market: markets[index],
      state: filledPct === 100 ? "Filled" : filledPct ? "Working" : "New",
      side: [0, 3, 5].includes(i % 7) ? "Sell" : "Buy",
      strategy: ["VWAP", "TWAP", "DMA", "POV"][i % 4],
      client: [
        "Cobalt Funds",
        "Delta Asset Mgmt",
        "Aurora Capital",
        "Northstar",
        "Aster Partners",
      ][i % 5],
      filledPct,
    };
  });
}
