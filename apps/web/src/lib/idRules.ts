/** Same plausibility rules as the server (engine/answers.py ID_RULES): a hint while typing, the server still decides. */
const RULES: Record<string, { digits: [number, number]; alnum: [number, number] | null }> = {
  account_id: { digits: [10, 10], alnum: [5, 15] },
  ration_card_number: { digits: [10, 15], alnum: null },
  epid: { digits: [8, 14], alnum: [6, 18] },
}
export function idProblem(field: string | null | undefined, raw: string): { got: number; want: string } | null {
  const rule = field ? RULES[field] : undefined
  const v = raw.replace(/[\s/-]/g, '').toUpperCase()
  if (!rule || !v) return null
  const want = (r: [number, number]) => (r[0] === r[1] ? `${r[0]}` : `${r[0]}–${r[1]}`)
  if (/^\d+$/.test(v)) return v.length >= rule.digits[0] && v.length <= rule.digits[1] ? null : { got: v.length, want: want(rule.digits) }
  if (rule.alnum && /^[A-Z0-9]+$/.test(v) && /\d/.test(v)) return v.length >= rule.alnum[0] && v.length <= rule.alnum[1] ? null : { got: v.length, want: want(rule.digits) }
  return null  // words: a sentence, not a bare number; the server reads it
}
