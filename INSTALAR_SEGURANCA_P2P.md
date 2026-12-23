# Admin por variáveis, modo de teste, chat, comprovativos, congelamento e menu do perfil

Extraia na raiz do repositório (substitui ficheiros). Migração nova: `0005_p2p_safety`.

## 1. Variáveis no Render
| Variável | Para quê |
|---|---|
| `ADMIN_EMAIL`, `ADMIN_PASSWORD` | Criam o admin no arranque se ainda não existir (palavra-passe forte: 10+ caracteres, maiúscula, minúscula, dígito). **Remova `ADMIN_PASSWORD` depois do primeiro login** e ative o MFA |
| `ADMIN_RESET_PASSWORD=true` | Só se perder a palavra-passe: repõe-na com o valor de `ADMIN_PASSWORD`. Desligue a seguir |
| `TEST_FEATURES_ENABLED=true` | Liga o crédito de USDC de teste (página "Modo de teste" do admin). Nunca em produção |
| `TEST_CREDIT_MAX_USDC` / `TEST_CREDIT_USER_CAP_USDC` | Limites do crédito de teste (1000 por crédito, 5000 por utilizador) |
| `P2P_CONFIRM_DEADLINE_MINUTES` | Prazo para o parceiro confirmar um pagamento marcado (30). Depois, congelamento automático |
| `P2P_REQUIRE_PROOF` | `true` (defeito): "Já paguei" exige comprovativo |
| `SUPPORT_EMAIL`, `SUPPORT_WHATSAPP` | Contactos mostrados em Suporte (WhatsApp: só dígitos, ex. 244923456789) |

O admin é criado pelo primeiro pedido à API (o health check do Render chega segundos depois do arranque).
Depois entre no painel `administrador` com esse email e palavra-passe.

## 2. Passar ao modo real (checklist)
1. `TEST_FEATURES_ENABLED=false` (ou apague a variável).
2. Remova `ADMIN_PASSWORD` e `ADMIN_RESET_PASSWORD`.
3. `ENVIRONMENT=production`: o arranque recusa-se a correr com fornecedores mock, telefone em modo demo, email na consola ou `ALLOWED_HOSTS=*`. Só mude quando tiver fornecedor de SMS, email (Resend) e `DATA_ENCRYPTION_KEYS`.
4. Com `ENVIRONMENT=production` o crédito de teste fica bloqueado mesmo que a variável esteja ligada.

## 3. Como funcionam as proteções
- **Comprovativo:** "Já paguei" abre a escolha da foto/captura; a app reduz a imagem, envia-a e só então marca como pago. Fica guardada na base de dados (hash SHA-256) e visível para o parceiro e para o admin.
- **Congelamento automático (depósitos):** se o cliente marcou o pagamento e o parceiro não confirma no prazo, a ordem passa a disputa automática e **todo o saldo disponível do parceiro** é congelado (e a conta suspensa). O parceiro não consegue confirmar depois.
- **Libertação:** só o ADMIN, em "Parceiros P2P → Libertar saldo (auditado)", com motivo (10+ caracteres) e depois de resolvidas as disputas abertas. Fica na auditoria com o valor libertado.
- **Chat:** por ordem, só para as duas partes (o admin lê em Disputas). Texto simples, com limite de mensagens por minuto.
- **Reconciliação P2P** (admin): compara o USDC retido com ordens abertas e saldos congelados, confirma os lançamentos e o equilíbrio do razão. O excesso de reserva só se liberta com motivo e auditoria.
- **Menu do perfil** (canto superior): Suporte, Convidar amigos, Ser parceiro P2P, Definições da conta e Sair.

## 4. Passos antes de testar
- Em `core/constants.py` têm de existir `PLATFORM_FEES` (LedgerAccountKind) e `P2P_ESCROW_HOLD`, `P2P_ESCROW_RELEASE`, `P2P_SETTLEMENT` (LedgerTxType). O arranque regista `[BOOTSTRAP] ERRO` nos logs se faltarem e o admin vê o aviso em "Reconciliação P2P".
- Os pedidos de upload do comprovativo ficam abaixo de `MAX_REQUEST_BODY_BYTES` (1 MB): a app reduz as imagens e o servidor aceita até 950 KB.

## Não testado
Compilação Python e TypeScript verificadas; lógica de deteção de tipo de ficheiro testada à parte. Não foi executado contra a base de dados nem no browser.
