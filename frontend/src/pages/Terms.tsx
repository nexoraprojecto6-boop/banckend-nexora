import { Link } from "react-router-dom";
import { Alert } from "../components/ui";

export function TermsPage() {
  return (
    <div>
      <h1>Termos e condições</h1>
      <Alert kind="warn">Texto provisório. Substitua pelo texto jurídico definitivo (termos, privacidade e regras de uso) revisto por um advogado antes de abrir ao público.</Alert>
      <p>Ao criar uma conta, declara que tem pelo menos 18 anos, que os dados que fornece são verdadeiros e que cumprirá a lei do seu país ao usar o serviço.</p>
      <p>Os depósitos e levantamentos são feitos com parceiros independentes. Mantenha toda a comunicação e pagamentos dentro da app e nunca liberte nem confirme um pagamento que não recebeu.</p>
      <p><Link to="/register">Voltar</Link></p>
    </div>
  );
}
