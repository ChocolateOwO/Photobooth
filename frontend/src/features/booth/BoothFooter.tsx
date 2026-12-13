import type { CSSProperties } from 'react'

import styles from './BoothFooter.module.css'

export type FooterMark = {
  mode: 'text' | 'image' | 'none'
  text: string
  image_url: string | null
  height_pct: number
}

/** Largest share of the screen height the mark may take (the band under the raised controls). */
export const FOOTER_BAND_PCT = 16

/**
 * The client's mark in the band at the bottom of every booth screen: its words drawn as a
 * wordmark, or its own picture fitted inside the band (never cropped or stretched), or nothing.
 * Each Event Profile chooses it, so every client gets its own.
 */
export function BoothFooter({ footer }: { footer: FooterMark | undefined }) {
  if (!footer || footer.mode === 'none') return null
  const height = Math.min(Math.max(footer.height_pct, 1), FOOTER_BAND_PCT)
  const style = { '--pb-footer-h': String(height) } as CSSProperties
  if (footer.mode === 'image' && footer.image_url) {
    return (
      <div className={styles.footer} style={style} data-testid="booth-footer">
        <img className={styles.image} src={footer.image_url} alt={footer.text || 'Event logo'} />
      </div>
    )
  }
  if (!footer.text.trim()) return null
  return (
    <div className={styles.footer} style={style} data-testid="booth-footer">
      <Wordmark text={footer.text} />
    </div>
  )
}

/**
 * The words as the client writes them, in the heavy geometric letters of their logo ("a Place" /
 * "on earth ."): a small single-storey "a", a capital "P". Nothing is changed to capitals.
 */
export function Wordmark({ text }: { text: string }) {
  return <span className={styles.wordmark}>{text.trim()}</span>
}
