import { OrderForm } from "../components/OrderForm";

export function WithdrawalsPage() {
  return (
    <>
      <h1>Levantar</h1>
      <p className="muted">O seu USDC fica retido até o parceiro lhe pagar em moeda local e você confirmar a receção.</p>
      <OrderForm type="SELL_USDC" />
    </>
  );
}
