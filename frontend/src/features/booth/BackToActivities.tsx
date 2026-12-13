/** What the button says, by the language of the browser. */
const WORDS: Record<string, string> = {
  th: '← กลับหน้ากิจกรรม',
  en: '← Back to activities',
  zh: '← 返回活动页面',
  ja: '← アクティビティに戻る',
}

import styles from './BoothShell.module.css'

const STYLE = {
  display: 'inline-block',
  maxWidth: '100%',
  boxSizing: 'border-box',
  padding: '8px 14px',
  borderRadius: 999,
  font: '600 14px system-ui, sans-serif',
  lineHeight: '18px',
  textDecoration: 'none',
} as const

/**
 * The way back to the MICE activities page. It always leaves the whole tab (target _top), so it
 * never opens the activities page inside the booth's frame.
 */
export function BackToActivities({ href }: { href: string }) {
  const language = (navigator.language || 'en').slice(0, 2)
  return (
    <a href={href} target="_top" rel="noopener" style={STYLE} className={styles.backLink} data-testid="back-to-activities">
      {WORDS[language] ?? WORDS.en}
    </a>
  )
}
