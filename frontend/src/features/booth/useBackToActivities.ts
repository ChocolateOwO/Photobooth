import { useEffect, useState } from 'react'

function framed(): boolean {
  try {
    return window.self !== window.top
  } catch {
    return true
  }
}

function fullscreenNow(): boolean {
  const doc = document as Document & { webkitFullscreenElement?: Element | null }
  return Boolean(document.fullscreenElement ?? doc.webkitFullscreenElement)
}

/**
 * Where the MICE activities page is, when the booth needs its own way back there; otherwise null.
 *
 * Opened on its own, the booth takes the whole display, so without a button a visitor on a TV or
 * touchscreen cannot leave it. Opened inside the MICE guest page, MICE already shows the way back
 * above the booth; a second one would sit on the booth's title and lead back inside the frame.
 * Only when the booth goes fullscreen there (MICE's bar is then off the screen) does it show its own.
 */
export function useBackToActivities(enabled: boolean): string | null {
  const hub = `http://${window.location.hostname}:8642`
  const [there, setThere] = useState(false)
  const [full, setFull] = useState(fullscreenNow)

  useEffect(() => {
    if (!enabled || typeof fetch !== 'function') return
    let alive = true
    fetch(`${hub}/mice.css`, { mode: 'no-cors', cache: 'no-store' }).then(
      () => alive && setThere(true),
      () => undefined,
    )
    return () => {
      alive = false
    }
  }, [enabled, hub])

  useEffect(() => {
    const changed = () => setFull(fullscreenNow())
    document.addEventListener('fullscreenchange', changed)
    document.addEventListener('webkitfullscreenchange', changed)
    return () => {
      document.removeEventListener('fullscreenchange', changed)
      document.removeEventListener('webkitfullscreenchange', changed)
    }
  }, [])

  if (!enabled || !there) return null
  if (framed() && !full) return null
  return `${hub}/guest/`
}
