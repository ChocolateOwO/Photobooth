/** Shares the booth's colours and background with the MICE Hub's activity toolbar when the booth runs embedded. */

import { useEffect } from 'react'

/** The Hub owns the reserved navigation row when it embeds this booth. */
export function useActivityToolbarTheme() {
  useEffect(() => {
    if (window.parent === window || !document.referrer) return
    const hub = new URL(document.referrer)
    if (hub.hostname !== location.hostname || hub.port !== '8642') return

    const publish = () => {
      const page = document.querySelector('[data-event-theme]')
      if (!page) return
      const style = getComputedStyle(page)
      const colors = ['--ev-background', '--ev-body', '--ev-primary-bg', '--ev-primary-text']
        .map((key) => style.getPropertyValue(key).trim())
      const shell = page.closest('[data-testid="booth-shell"]')
      const backdrop = shell ? getComputedStyle(shell).backgroundImage : 'none'
      const image = (backdrop === 'none' ? style.backgroundImage : backdrop)
        .match(/^url\("([^"]+)"\)$/)?.[1]
      window.parent.postMessage({ type: 'mice:toolbar-theme', colors, image }, hub.origin)
    }
    const answer = (event: MessageEvent) => {
      if (event.source === window.parent && event.origin === hub.origin &&
          event.data?.type === 'mice:toolbar-theme-request') publish()
    }
    const observer = new MutationObserver(publish)
    const shell = document.querySelector('[data-testid="booth-shell"]')
    if (shell) observer.observe(shell, {
      subtree: true, childList: true, attributes: true, attributeFilter: ['style'],
    })
    window.addEventListener('message', answer)
    publish()
    return () => {
      observer.disconnect()
      window.removeEventListener('message', answer)
    }
  }, [])
}
