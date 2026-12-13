import type { Lang } from './api'

/** Text as it should be spoken by the device voice (same rules as the server's speech_text.py). */
const OR: Record<Lang, string> = { en: ' or ', hi: ' अथवा ', kn: ' ಅಥವಾ ' }
const MONTHS: Record<Lang, string[]> = {
  en: ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'],
  hi: ['जनवरी', 'फ़रवरी', 'मार्च', 'अप्रैल', 'मई', 'जून', 'जुलाई', 'अगस्त', 'सितंबर', 'अक्टूबर', 'नवंबर', 'दिसंबर'],
  kn: ['ಜನವರಿ', 'ಫೆಬ್ರವರಿ', 'ಮಾರ್ಚ್', 'ಏಪ್ರಿಲ್', 'ಮೇ', 'ಜೂನ್', 'ಜುಲೈ', 'ಆಗಸ್ಟ್', 'ಸೆಪ್ಟೆಂಬರ್', 'ಅಕ್ಟೋಬರ್', 'ನವೆಂಬರ್', 'ಡಿಸೆಂಬರ್'],
}
const EN_ORD = ['', 'first', 'second', 'third', 'fourth', 'fifth', 'sixth', 'seventh', 'eighth', 'ninth', 'tenth', 'eleventh', 'twelfth',
  'thirteenth', 'fourteenth', 'fifteenth', 'sixteenth', 'seventeenth', 'eighteenth', 'nineteenth', 'twentieth', 'twenty-first',
  'twenty-second', 'twenty-third', 'twenty-fourth', 'twenty-fifth', 'twenty-sixth', 'twenty-seventh', 'twenty-eighth', 'twenty-ninth',
  'thirtieth', 'thirty-first']
const HI_ORD: Record<number, string> = { 1: 'पहला', 2: 'दूसरा', 3: 'तीसरा', 4: 'चौथा', 6: 'छठा' }
const CUR: Record<Lang, string> = { en: 'rupees', hi: 'रुपये', kn: 'ರೂಪಾಯಿ' }

const ord = (n: number, l: Lang) => l === 'en' ? (EN_ORD[n] ?? `${n}th`) : l === 'hi' ? (HI_ORD[n] ?? `${n}वाँ`) : `${n}ನೇ`
const date = (d: number, m: number, y: string, l: Lang, raw: string) => (m >= 1 && m <= 12 && d >= 1 && d <= 31) ? `${d} ${MONTHS[l][m - 1]} ${y}` : raw

export function speakable(text: string, lang: Lang): string {
  return (text || '')
    .replace(/\b(\d{4})-(\d{1,2})-(\d{1,2})\b/g, (r, y, m, d) => date(+d, +m, y, lang, r))
    .replace(/\b(\d{1,2})[-/](\d{1,2})[-/](\d{4})\b/g, (r, d, m, y) => date(+d, +m, y, lang, r))
    .replace(/\b(\d{1,2})\s?(st|nd|rd|th)\b/gi, (_r, n) => ord(+n, lang))
    .replace(/(?:\bRs\.?|₹|रु\.?|ರೂ\.?)\s*(\d+(?:,\d{2,3})*(?:\.\d+)?)/g, (_r, n) => `${n} ${CUR[lang]}`)
    .replace(/([^\d\s/:])\s*\/\s*(?=[^\d\s/])/g, (_r, a) => `${a}${OR[lang]}`)
    .replace(/[ \t]{2,}/g, ' ')
}
