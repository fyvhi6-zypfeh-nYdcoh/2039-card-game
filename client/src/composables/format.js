export function formatBalance(n) {
  if (n == null) return '0'
  const b = Number(n)
  if (b >= 1e8) return (b / 1e8).toFixed(1) + ' 亿'
  if (b >= 1e4) return (b / 1e4).toFixed(1) + ' 万'
  return b.toLocaleString()
}

export function tierLabel(t) {
  const map = { 1: '新兵', 2: '士官', 3: '尉官', 4: '校官', 5: '将官', 6: '大将' }
  return map[t] || '?'
}
