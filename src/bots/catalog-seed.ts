// ============================================================
// NEXORA FOREX — Bot Catalog Seed v3 (auto_* da Deriv)
// ============================================================
// Estratégias disponíveis (a Deriv corre o ciclo):
//   'martingale' → multiplica o stake após cada perda, reseta no ganho
//   'dalembert'  → +unit após perda, −unit após ganho (nunca abaixo do inicial)
//
// A Deriv EXIGE take_profit (maxProfit) e stop_loss (maxLoss) > 0.
// Não há filtro de entrada: a Deriv compra em ciclo contínuo.
// Dígitos exigem strategyParams.barrier.
//
// ATENÇÃO: nenhuma destas estratégias cria vantagem estatística.
// Recomendado apenas em conta demo.
// ============================================================

import { BotCatalog, CreateCatalogBotDto } from './bot-catalog.js';
import logger from '@utils/logger.js';

const CATALOG_BOTS: CreateCatalogBotDto[] = [
  {
    name: 'SCALPER',
    description: 'DIGITOVER 2 (1 tick) no Volatility 100 (1s) com Martingale x2. Risco elevado. Recomendado apenas em conta demo.',
    strategy: 'martingale',
    tags: ['digitos', 'martingale', 'risco-alto', 'demo'],
    isActive: true,
    createdBy: 'admin',
    defaultConfig: {
      symbol: '1HZ100V', contractType: 'DIGITOVER', duration: 1, durationUnit: 'ticks',
      initialStake: 0.35, currency: 'USD', maxTrades: 0, maxLoss: 5, maxProfit: 3,
      strategyParams: { barrier: 2, multiplier: 2, maxStake: 1.4 },
    },
  },
  {
    name: 'ALFHA',
    description: 'DIGITUNDER 7 (1 tick) no Volatility 100 Index com Martingale x2. Risco elevado. Recomendado apenas em conta demo.',
    strategy: 'martingale',
    tags: ['digitos', 'martingale', 'risco-alto', 'demo'],
    isActive: true,
    createdBy: 'admin',
    defaultConfig: {
      symbol: '1HZ100V', contractType: 'DIGITUNDER', duration: 1, durationUnit: 'ticks',
      initialStake: 0.4, currency: 'USD', maxTrades: 0, maxLoss: 5, maxProfit: 3,
      strategyParams: { barrier: 7, multiplier: 2, maxStake: 1.6 },
    },
  },
  {
    name: 'ETHEREUM',
    description: 'DIGITOVER 1 (1 tick) com D\'Alembert: +$0.50 após perda, −$0.50 após ganho, teto de $2. Recomendado apenas em conta demo.',
    strategy: 'dalembert',
    tags: ['digitos', 'dalembert', 'demo'],
    isActive: true,
    createdBy: 'admin',
    defaultConfig: {
      symbol: '1HZ100V', contractType: 'DIGITOVER', duration: 1, durationUnit: 'ticks',
      initialStake: 0.5, currency: 'USD', maxTrades: 0, maxLoss: 5, maxProfit: 3,
      strategyParams: { barrier: 1, unit: 0.5, maxStake: 2 },
    },
  },
  {
    name: 'LITECOIN',
    description: 'DIGITEVEN (1 tick) com Martingale x2, teto de $2. Recomendado apenas em conta demo.',
    strategy: 'martingale',
    tags: ['digitos', 'par-impar', 'martingale', 'risco-alto', 'demo'],
    isActive: true,
    createdBy: 'admin',
    defaultConfig: {
      symbol: '1HZ100V', contractType: 'DIGITEVEN', duration: 1, durationUnit: 'ticks',
      initialStake: 0.5, currency: 'USD', maxTrades: 0, maxLoss: 5, maxProfit: 3,
      strategyParams: { multiplier: 2, maxStake: 2 },
    },
  },
  {
    name: 'DIGIT PAR',
    description: 'Compra PAR depois de 3 ímpares seguidos. Stake fixa, sem martingale. A análise não garante ganhos. Recomendado em conta demo.',
    strategy: 'digit',
    tags: ['digitos', 'par-impar', 'demo'],
    isActive: true,
    createdBy: 'admin',
    defaultConfig: {
      symbol: '1HZ100V', contractType: 'DIGITEVEN', duration: 1, durationUnit: 'ticks',
      initialStake: 0.5, currency: 'USD', maxTrades: 0, maxLoss: 5, maxProfit: 3,
      strategyParams: { streak: 3 },
    },
  },
  {
    name: 'DIGIT OVER',
    description: 'Compra OVER 2 depois de 2 dígitos seguidos até 2. Stake fixa, sem martingale. A análise não garante ganhos. Recomendado em conta demo.',
    strategy: 'digit',
    tags: ['digitos', 'over-under', 'demo'],
    isActive: true,
    createdBy: 'admin',
    defaultConfig: {
      symbol: '1HZ100V', contractType: 'DIGITOVER', duration: 1, durationUnit: 'ticks',
      initialStake: 0.5, currency: 'USD', maxTrades: 0, maxLoss: 5, maxProfit: 3,
      strategyParams: { barrier: 2, streak: 2 },
    },
  },
  {
    name: 'DIGIT DIFF',
    description: 'Aposta que não sai o dígito menos frequente dos últimos 50. Stake fixa, sem martingale. A análise não garante ganhos. Recomendado em conta demo.',
    strategy: 'digit',
    tags: ['digitos', 'differs', 'demo'],
    isActive: true,
    createdBy: 'admin',
    defaultConfig: {
      symbol: '1HZ100V', contractType: 'DIGITDIFF', duration: 1, durationUnit: 'ticks',
      initialStake: 0.5, currency: 'USD', maxTrades: 0, maxLoss: 5, maxProfit: 3,
      strategyParams: { window: 50 },
    },
  },
];

export async function seedBotCatalog(): Promise<void> {
  const existing = await BotCatalog.listAll();
  if (existing.length > 0) {
    logger.info(`[BotCatalog Seed] Catálogo já tem ${existing.length} bot(s) — seed ignorado.`);
    return;
  }

  logger.info('[BotCatalog Seed] A popular o catálogo de bots...');
  for (const dto of CATALOG_BOTS) await BotCatalog.create(dto);

  const all = await BotCatalog.listAll();
  logger.info(`[BotCatalog Seed] ✅ ${all.length} bot(s) registados:`);
  all.forEach((b) =>
    logger.info(`  • [${b.strategy.padEnd(10)}] ${b.name} — ${b.isActive ? 'activo' : 'inactivo'}`),
  );
}
