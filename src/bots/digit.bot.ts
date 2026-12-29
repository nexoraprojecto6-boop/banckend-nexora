// ============================================================
// NEXORA FOREX — DigitBot (entrada por análise de dígitos)
// ============================================================
// Observa os ticks e só compra quando a regra se cumpre. Um contrato
// de cada vez, stake fixa (sem martingale), stop loss e take profit.
//
// Regras (streak = nº de dígitos seguidos, padrão 3):
//   DIGITEVEN  → últimos `streak` ímpares
//   DIGITODD   → últimos `streak` pares
//   DIGITOVER  → últimos `streak` <= barreira
//   DIGITUNDER → últimos `streak` >= barreira
//   DIGITDIFF  → aposta que NÃO sai o dígito menos frequente da janela
//
// ATENÇÃO: os dígitos são aleatórios; a regra não dá vantagem.
// ============================================================

import { AutoRunBot } from './auto-run.bot.js';
import { roundToCurrency } from '@utils/currency.js';

const DIGIT_TYPES = ['DIGITEVEN', 'DIGITODD', 'DIGITOVER', 'DIGITUNDER', 'DIGITDIFF'];

export class DigitBot extends AutoRunBot {
  private digits: number[] = [];
  private busy = false;
  private stopTicks: (() => void) | null = null;

  async start(): Promise<void> {
    if (this.state.status === 'running' || this.state.status === 'paused') return;
    const c = this.state.config;
    if (!DIGIT_TYPES.includes(c.contractType)) throw new Error(`Contrato não suportado: ${c.contractType}`);
    if (!(c.initialStake > 0)) throw new Error('Stake inicial inválido');
    if (!(c.maxLoss >= c.initialStake) || !(c.maxProfit > 0)) {
      throw new Error('Stop loss (>= stake) e take profit são obrigatórios');
    }
    if ((c.contractType === 'DIGITOVER' || c.contractType === 'DIGITUNDER') && c.strategyParams?.barrier === undefined) {
      throw new Error(`${c.contractType} exige barrier`);
    }

    this.resetRun();
    this.digits = [];
    this.busy = false;
    this.subscribe();
    this.log('info', 'A analisar os dígitos…');
    this.emit('bot:started', this.ev('bot:started', {}));
  }

  async stop(reason = 'manual'): Promise<void> {
    if (this.state.status !== 'running' && this.state.status !== 'paused') return;
    this.stopTicks?.();
    this.stopTicks = null;
    this.state.status = 'stopped';
    this.state.stoppedAt = new Date();
    this.log('info', `Bot parado — motivo: ${reason}`);
    this.emit('bot:stopped', this.ev('bot:stopped', { reason }));
  }

  async pause(): Promise<void> {
    if (this.state.status !== 'running') return;
    this.state.status = 'paused';
    this.log('info', 'Bot pausado');
    this.emit('bot:paused', this.ev('bot:paused', {}));
  }

  async resume(): Promise<void> {
    if (this.state.status !== 'paused') return;
    this.state.status = 'running';
    this.log('info', 'Bot retomado');
    this.emit('bot:resumed', this.ev('bot:resumed', {}));
  }

  private subscribe(): void {
    this.stopTicks?.();
    this.stopTicks = this.derivWs.subscribeTicks(
      this.state.config.symbol,
      (digit) => this.onDigit(digit),
      () => {
        // ligação caiu ou erro no stream: recomeça a análise
        this.digits = [];
        setTimeout(() => {
          if (this.state.status === 'running' || this.state.status === 'paused') this.subscribe();
        }, 2_000);
      },
    );
  }

  /** Devolve a barreira a usar ('' se não houver) ou null se não é para entrar. */
  private signal(): string | null {
    const c = this.state.config;
    const p = c.strategyParams ?? {};
    const streak = Math.max(1, Math.floor(p.streak ?? 3));
    const window = Math.max(10, Math.floor(p.window ?? 50));
    const b = Number(p.barrier);
    const last = this.digits.slice(-streak);
    const all = (test: (d: number) => boolean) => last.length === streak && last.every(test);

    switch (c.contractType) {
      case 'DIGITEVEN':  return all((d) => d % 2 === 1) ? '' : null;
      case 'DIGITODD':   return all((d) => d % 2 === 0) ? '' : null;
      case 'DIGITOVER':  return all((d) => d <= b) ? String(b) : null;
      case 'DIGITUNDER': return all((d) => d >= b) ? String(b) : null;
      default: {
        if (this.digits.length < window) return null;
        const count = Array<number>(10).fill(0);
        for (const d of this.digits.slice(-window)) count[d]++;
        return String(count.indexOf(Math.min(...count)));
      }
    }
  }

  private onDigit(digit: number): void {
    this.digits.push(digit);
    if (this.digits.length > 500) this.digits.shift();
    if (this.state.status !== 'running' || this.busy) return;
    const barrier = this.signal();
    if (barrier !== null) void this.trade(barrier);
  }

  private async trade(barrier: string): Promise<void> {
    this.busy = true;
    const c = this.state.config;
    try {
      const { contractId } = await this.derivWs.buyContract({
        symbol: c.symbol, contractType: c.contractType, stake: c.initialStake,
        duration: c.duration, durationUnit: c.durationUnit, currency: c.currency,
        ...(barrier !== '' ? { barrier } : {}),
      });
      this.emit('bot:trade_opened', this.ev('bot:trade_opened', { contractId }));
      const out = await this.derivWs.watchContract(contractId, c.duration * 2_000 + 60_000);
      this.recordTrade(contractId, out);
      this.digits = []; // exige um sinal novo antes da próxima entrada
      await this.checkLimits();
    } catch (err) {
      // resultado ou compra desconhecidos: parar em vez de arriscar repetir
      this.state.lastError = err instanceof Error ? err.message : String(err);
      this.log('error', this.state.lastError);
      this.emit('bot:error', this.ev('bot:error', { error: this.state.lastError }));
      await this.stop('error');
    } finally {
      this.busy = false;
    }
  }

  private async checkLimits(): Promise<void> {
    const c = this.state.config;
    const s = this.state.stats;
    const net = roundToCurrency(s.netPnL, c.currency);
    const reason = net >= c.maxProfit ? 'max_profit_reached'
      // a próxima perda não pode ultrapassar o stop loss
      : roundToCurrency(c.initialStake - net, c.currency) > c.maxLoss ? 'max_loss_reached'
      : c.maxTrades && s.totalTrades >= c.maxTrades ? 'max_trades_reached'
      : null;
    if (!reason) return;
    this.emit('bot:goal_reached', this.ev('bot:goal_reached', { reason }));
    await this.stop(reason);
  }
}
