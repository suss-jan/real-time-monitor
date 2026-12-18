import { OrderBlotter } from "./OrderBlotter";

export function App() {
  return (
    <>
      <header>
        <b>
          <i>▥</i> AlgoMonitor
        </b>
        <strong>Orders</strong>
        <small>Development</small>
      </header>
      <OrderBlotter />
    </>
  );
}
