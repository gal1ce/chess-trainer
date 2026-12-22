export const CLS_LABEL: Record<string, string> = {
  brilliant: 'Brilliant', great: 'Great', book: 'Book move', forced: 'Only move',
  best: 'Best', excellent: 'Excellent', good: 'Good', miss: 'Miss', imprecise: 'Imprecise', inaccuracy: 'Inaccuracy', mistake: 'Mistake', blunder: 'Blunder',
}
export const CLS_SYMBOL: Record<string, string> = {
  brilliant: '!!', great: '!',
  best: '★', excellent: '', good: '', miss: '✗', imprecise: '?!', inaccuracy: '?!', mistake: '?', blunder: '??',
}

export function evalText(cp: number | null | undefined, mate?: number | null): string {
  if (cp == null) return ''
  if (Math.abs(cp) >= 9000) {
    const n = 10000 - Math.abs(cp)
    return (cp > 0 ? '#' : '#-') + n
  }
  const v = cp / 100
  return (v > 0 ? '+' : '') + v.toFixed(1)
}

export function timeAgo(unix: number | null): string {
  if (!unix) return ''
  const d = Date.now() / 1000 - unix
  if (d < 60) return 'just now'
  if (d < 3600) return Math.round(d / 60) + ' min ago'
  if (d < 86400) return Math.round(d / 3600) + ' h ago'
  if (d < 86400 * 14) return Math.round(d / 86400) + ' d ago'
  return new Date(unix * 1000).toLocaleDateString()
}

export function secs(s: number | null | undefined): string {
  if (s == null) return ''
  if (s < 60) return s.toFixed(s < 10 ? 1 : 0) + 's'
  return Math.floor(s / 60) + 'm ' + Math.round(s % 60) + 's'
}

export function resultLabel(r: string) {
  return r === 'win' ? 'Won' : r === 'loss' ? 'Lost' : 'Draw'
}

const FIG: Record<string, string> = { K: '♔', Q: '♕', R: '♖', B: '♗', N: '♘' }
/** SAN in letters or figurines, following the appearance setting */
export function fmtSan(san: string, notation: 'letters' | 'figurines' = 'letters'): string {
  if (notation !== 'figurines' || !san) return san
  return san.replace(/^[KQRBN]/, c => FIG[c]).replace(/=([QRBN])/, (_, c) => '=' + FIG[c])
}

/** White's win% for a centipawn score (Lichess formula) */
export function wpWhite(cp: number): number {
  cp = Math.max(-10000, Math.min(10000, cp))
  return 50 + 50 * (2 / (1 + Math.exp(-0.00368208 * cp)) - 1)
}
