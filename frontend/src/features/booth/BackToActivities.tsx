import { useEffect, useState } from 'react'

/** What the button says, by the language of the browser. */
const WORDS: Record<string, string> = {
  th: '← กลับหน้ากิจกรรม',
  en: '← Back to activities',
  zh: '← 返回活动页面',
  ja: '← アクティビティに戻る',
}

const STYLE = {
  position: 'fixed',
  top: 'calc(8px + env(safe-area-inset-top, 0px))',
  left: 'calc(8px + env(safe-area-inset-left, 0px))',
  zIndex: 1000,
  // The booth stretches its direct children; this one stays its own size.
  width: 'auto',
  height: 'auto',
  padding: '8px 14px',
  borderRadius: 999,
  background: 'rgba(0, 0, 0, 0.6)',
  color: '#fff',
  font: '600 14px system-ui, sans-serif',
  textDecoration: 'none',
} as const

/**
 * The way back to the MICE activities page. The booth takes the whole display, so without this
 * a visitor on a TV or touchscreen cannot leave it. Shown only where MICE answers on this host.
 */
export function BackToActivities() {
  const [there, setThere] = useState(false)
  const hub = `http://${window.location.hostname}:8642`
  useEffect(() => {
    let alive = true
    if (typeof fetch !== 'function') return
    fetch(`${hub}/mice.css`, { mode: 'no-cors', cache: 'no-store' }).then(
      () => alive && setThere(true),
      () => undefined,
    )
    return () => {
      alive = false
    }
  }, [hub])
  if (!there) return null
  const language = (navigator.language || 'en').slice(0, 2)
  return (
    <a href={`${hub}/guest/`} style={STYLE}>
      {WORDS[language] ?? WORDS.en}
    </a>
  )
}
