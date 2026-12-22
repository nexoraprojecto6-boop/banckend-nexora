// Saldo em tempo real dos utilizadores do Copy Trade.
// Um WebSocket por utilizador com o painel aberto: 1 POST /otp ao ligar e depois
// o saldo chega sozinho (abertura e fecho de cada operação), sem gastar REST.
import { WebSocket } from 'ws'
import logger from '@utils/logger.js'
import { DerivPat } from './copy.service.js'

const IDLE_MS  = 5 * 60_000   // painel fechado → desliga
const RETRY_MS = 60_000       // mínimo entre ligações (protege o limite de pedidos)
const PING_MS  = 30_000

interface Watch { accountId: string; balance: number | null; ws: WebSocket | null; triedAt: number; seenAt: number }

const watches = new Map<string, Watch>()

function close(w: Watch): void {
  const ws = w.ws
  w.ws = null
  w.balance = null
  if (!ws) return
  ws.removeAllListeners()
  ws.on('error', () => { /* a fechar */ })
  ws.terminate()
}

async function connect(userId: string, w: Watch, token: string): Promise<void> {
  w.triedAt = Date.now()
  try {
    const url = await DerivPat.getOtpUrl(w.accountId, token)
    if (watches.get(userId) !== w) return
    const ws = new WebSocket(url)
    w.ws = ws
    ws.on('open', () => ws.send(JSON.stringify({ balance: 1, subscribe: 1 })))
    ws.on('message', (raw) => {
      try {
        const msg = JSON.parse(raw.toString())
        if (msg.msg_type !== 'balance') return
        if (msg.error) return close(w)
        w.balance = Number(msg.balance.balance)
      } catch { /* ignorar */ }
    })
    ws.on('close', () => close(w))
    ws.on('error', () => close(w))
  } catch (err) {
    logger.warn('[CopyBalance] Falha ao ligar', { userId, err: (err as Error).message })
  }
}

/** Devolve o saldo em tempo real (null enquanto não houver) e liga se preciso. */
export function liveBalance(userId: string, accountId: string, token: string): number | null {
  let w = watches.get(userId)
  if (!w || w.accountId !== accountId) {
    if (w) close(w)
    w = { accountId, balance: null, ws: null, triedAt: 0, seenAt: 0 }
    watches.set(userId, w)
  }
  w.seenAt = Date.now()
  if (!w.ws && Date.now() - w.triedAt > RETRY_MS) void connect(userId, w, token)
  return w.balance
}

setInterval(() => {
  for (const [userId, w] of watches) {
    if (Date.now() - w.seenAt > IDLE_MS) { close(w); watches.delete(userId) }
    else if (w.ws?.readyState === WebSocket.OPEN) w.ws.send(JSON.stringify({ ping: 1 }))
  }
}, PING_MS).unref()
