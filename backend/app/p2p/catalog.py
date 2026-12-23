"""Catálogo INICIAL de métodos de pagamento (ponto de partida: o admin completa/edita).
Cada entrada: (código, nome, país ISO ('ZZ' = global), moeda, categoria, rede).
Só aparece ao utilizador depois de existir um parceiro que o atenda; as taxas de câmbio são definidas pelo admin."""
B, M, E, C = "BANK", "MOBILE_WALLET", "EWALLET", "CRYPTO"

CATALOG: list[tuple[str, str, str, str, str, str | None]] = [
    # Angola
    ("AO_BAI", "Banco BAI", "AO", "AOA", B, None), ("AO_BFA", "Banco de Fomento Angola (BFA)", "AO", "AOA", B, None),
    ("AO_BIC", "Banco BIC", "AO", "AOA", B, None), ("AO_SOL", "Banco Sol", "AO", "AOA", B, None),
    ("AO_STANDARD", "Standard Bank Angola", "AO", "AOA", B, None), ("AO_ATLANTICO", "Banco Millennium Atlântico", "AO", "AOA", B, None),
    ("AO_BNI", "Banco BNI", "AO", "AOA", B, None), ("AO_KEVE", "Banco Keve", "AO", "AOA", B, None),
    ("AO_YETU", "Banco Yetu", "AO", "AOA", B, None), ("AO_ACCESS", "Access Bank Angola", "AO", "AOA", B, None),
    ("AO_UNITEL_MONEY", "Unitel Money", "AO", "AOA", M, None), ("AO_AFRIMONEY", "Afrimoney", "AO", "AOA", M, None),
    ("AO_MULTICAIXA_EXPRESS", "Multicaixa Express", "AO", "AOA", M, None),
    # Moçambique
    ("MZ_BCI", "BCI", "MZ", "MZN", B, None), ("MZ_BIM", "Millennium bim", "MZ", "MZN", B, None),
    ("MZ_STANDARD", "Standard Bank Moçambique", "MZ", "MZN", B, None), ("MZ_ABSA", "Absa Moçambique", "MZ", "MZN", B, None),
    ("MZ_FNB", "FNB Moçambique", "MZ", "MZN", B, None), ("MZ_MOZA", "Moza Banco", "MZ", "MZN", B, None),
    ("MZ_MPESA", "M-Pesa", "MZ", "MZN", M, None), ("MZ_EMOLA", "e-Mola", "MZ", "MZN", M, None),
    ("MZ_MKESH", "mKesh", "MZ", "MZN", M, None),
    # Brasil
    ("BR_PIX", "PIX", "BR", "BRL", E, None), ("BR_NUBANK", "Nubank", "BR", "BRL", B, None),
    ("BR_ITAU", "Itaú", "BR", "BRL", B, None), ("BR_BRADESCO", "Bradesco", "BR", "BRL", B, None),
    ("BR_BB", "Banco do Brasil", "BR", "BRL", B, None), ("BR_CAIXA", "Caixa Econômica Federal", "BR", "BRL", B, None),
    ("BR_SANTANDER", "Santander Brasil", "BR", "BRL", B, None), ("BR_INTER", "Banco Inter", "BR", "BRL", B, None),
    ("BR_C6", "C6 Bank", "BR", "BRL", B, None), ("BR_PICPAY", "PicPay", "BR", "BRL", E, None),
    ("BR_MERCADOPAGO", "Mercado Pago", "BR", "BRL", E, None),
    # Portugal
    ("PT_MILLENNIUM", "Millennium bcp", "PT", "EUR", B, None), ("PT_CGD", "Caixa Geral de Depósitos", "PT", "EUR", B, None),
    ("PT_SANTANDER", "Santander Portugal", "PT", "EUR", B, None), ("PT_NOVOBANCO", "Novo Banco", "PT", "EUR", B, None),
    ("PT_BPI", "Banco BPI", "PT", "EUR", B, None), ("PT_MONTEPIO", "Montepio", "PT", "EUR", B, None),
    ("PT_MBWAY", "MB WAY", "PT", "EUR", M, None),
    # Cabo Verde
    ("CV_BCA", "Banco Comercial do Atlântico", "CV", "CVE", B, None), ("CV_CECV", "Caixa Económica de Cabo Verde", "CV", "CVE", B, None),
    # Carteiras e exchanges (globais)
    ("GL_BINANCE", "Binance", "ZZ", "USDT", E, None), ("GL_BYBIT", "Bybit", "ZZ", "USDT", E, None),
    ("GL_REDOTPAY", "RedotPay", "ZZ", "USDT", E, None),
    # Cripto (stablecoins e redes)
    ("CR_USDT_TRC20", "USDT", "ZZ", "USDT", C, "TRC-20 (TRON)"), ("CR_USDT_BEP20", "USDT", "ZZ", "USDT", C, "BEP-20 (BNB Chain)"),
    ("CR_USDT_ERC20", "USDT", "ZZ", "USDT", C, "ERC-20 (Ethereum)"), ("CR_USDT_POLYGON", "USDT", "ZZ", "USDT", C, "Polygon"),
    ("CR_USDT_SOLANA", "USDT", "ZZ", "USDT", C, "Solana"), ("CR_USDC_POLYGON", "USDC", "ZZ", "USDC", C, "Polygon"),
    ("CR_USDC_ETH", "USDC", "ZZ", "USDC", C, "Ethereum"), ("CR_USDC_BASE", "USDC", "ZZ", "USDC", C, "Base"),
    ("CR_USDC_SOLANA", "USDC", "ZZ", "USDC", C, "Solana"), ("CR_USDC_BEP20", "USDC", "ZZ", "USDC", C, "BEP-20 (BNB Chain)"),
]


def as_dicts() -> list[dict]:
    return [{"code": c, "name": n, "country": co, "currency": cu, "category": cat, "network": net}
            for c, n, co, cu, cat, net in CATALOG]
