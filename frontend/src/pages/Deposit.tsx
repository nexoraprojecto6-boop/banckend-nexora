import { DepositFlow } from "../components/DepositFlow";

export function DepositPage() {
  return (
    <>
      <h1>Depositar</h1>
      <p className="muted">Escolha o valor e o método. Um parceiro verificado entrega o USDC depois de receber o seu pagamento.</p>
      <DepositFlow />
    </>
  );
}
