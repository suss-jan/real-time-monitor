import { useState } from "react";
import { OrderBlotter } from "@/features/orders/OrderBlotter";
import "@/styles/orders.css";

export function App() {
  const [light, setLight] = useState(false);
  return (
    <div className={light ? "app light" : "app"}>
      <nav>
        <b>
          <i>▥</i> AlgoMonitor
        </b>
        <div className="spacer" />
        <button onClick={() => setLight(!light)}>
          {light ? "☾ Dark" : "☼ Light"}
        </button>
      </nav>
      <OrderBlotter light={light} />
    </div>
  );
}
