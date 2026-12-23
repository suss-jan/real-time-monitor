import { useState } from "react";
import { OrderBlotter } from "@/features/orders/OrderBlotter";
import "@/styles/orders.css";

export function App() {
  const [sample, setSample] = useState(false);
  const [light, setLight] = useState(false);
  return (
    <div className={light ? "desk light" : "desk"}>
      <nav>
        <b>
          <i>▥</i> AlgoMonitor
        </b>
        <button aria-pressed={!sample} onClick={() => setSample(false)}>
          Live orders
        </button>
        <button aria-pressed={sample} onClick={() => setSample(true)}>
          Sample layout
        </button>
        <div className="push" />
        <button onClick={() => setLight(!light)}>
          {light ? "☾ Dark" : "☼ Light"}
        </button>
      </nav>
      <OrderBlotter key={String(sample)} sample={sample} light={light} />
    </div>
  );
}
