import { useState } from "react";
import { OrderBlotter } from "@/features/orders/OrderBlotter";
import "@/styles/orders.css";

export function App() {
  const [light, setLight] = useState(false);
  return (
    <div className={light ? "desk light" : "desk"}>
      <nav>
        <b>
          <i>▥</i> AlgoMonitor
        </b>
        <div className="push" />
        <button onClick={() => setLight(!light)}>
          {light ? "☾ Dark" : "☼ Light"}
        </button>
      </nav>
      <OrderBlotter light={light} />
    </div>
  );
}
