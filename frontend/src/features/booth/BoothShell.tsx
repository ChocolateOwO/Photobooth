import { useContext, useEffect, useRef, type CSSProperties, type ReactNode } from 'react'
import { QueryClientContext } from '@tanstack/react-query'

import { themeStyle, type ThemeTokens } from '../../shared/eventTheme/theme'
import { useApiClient } from '../../shared/api/ApiClientContext'
import { useEnterImmersive } from '../../shared/ui/immersive'
import { Reconnecting } from './BoothSafety'
import { useBoothZoom } from './boothZoom'
import { useBoothServices } from './boothServices'
import { BackToActivities } from './BackToActivities'
import { BoothFooter, type FooterMark } from './BoothFooter'
import { useActivityToolbarTheme } from './useActivityToolbarTheme'
import { useBackToActivities } from './useBackToActivities'
import { useKioskMode, useServerReachable } from './kiosk'
import styles from './BoothShell.module.css'

/**
 * The booth's own display.
 *
 * Every participant screen sits in this one shell, whether a guest opened `/booth` or an
 * organizer started a test from Admin: it takes the whole viewport (the whole display when the
 * browser grants fullscreen), keeps the page from scrolling, respects the device's safe areas,
 * and puts nothing of the surrounding app on screen. There is no second booth layout.
 *
 * It is also where the booth behaves as a kiosk: no zoom, long-press menus or dragging, the real
 * booth asks for fullscreen again on the next touch after it was left (an organizer's test does
 * not), and when the booth's own server stops answering the screen says so and waits, rather
 * than half-working underneath.
 */
export function BoothShell({ children, tokens, startBackground, withMark = true }: {
  children: ReactNode
  tokens?: ThemeTokens
  startBackground?: string | null
  /** The client's mark at the bottom: from choosing a frame on, not on the start page, which
   * has the large logo already. */
  withMark?: boolean
}) {
  useActivityToolbarTheme()
  useEnterImmersive()
  const { zoom, tall } = useBoothZoom()
  const api = useApiClient()
  const booth = useBoothServices()
  useKioskMode(!booth.isTest)
  // Any check that is not a healthy answer in time is a miss: no answer at all, a proxy in front
  // of a stopped server (it answers 502), or a server whose database does not answer (503).
  const online = useServerReachable(api.health, api.lastContact)
  // The client's mark at the bottom comes with the event: the menu every booth screen has
  // already loaded (read from the cache; the screen itself re-renders when it changes).
  const queries = useContext(QueryClientContext)
  const footer = queries?.getQueryData<{ footer?: FooterMark }>([...booth.key])?.footer

  // While the cover is up, the screen under it stays mounted (the visit, the camera, a photo
  // waiting to be sent) but takes no input at all, not even a key on a focused button; focus
  // goes back where it was once the server answers again (P12-R5).
  // (The browser drops focus from a subtree the moment it turns inert, so the last focus inside
  // the screen is remembered as it happens.)
  const lastFocus = useRef<HTMLElement | null>(null)
  const cover = useRef<HTMLDivElement | null>(null)
  const wasOnline = useRef(true)
  useEffect(() => {
    if (online === wasOnline.current) return
    wasOnline.current = online
    if (!online) {
      cover.current?.focus()
    } else if (lastFocus.current?.isConnected) {
      lastFocus.current.focus()
    }
  }, [online])

  // The way back keeps a strip of its own at the top, so it never covers a screen's title.
  const back = useBackToActivities(!booth.isTest)

  return (
    <div
      className={styles.shell}
      data-testid="booth-shell"
      data-tall-kiosk={tall ? '' : undefined}
      data-themed={tokens ? '' : undefined}
      style={{
        '--pb-booth-zoom': String(zoom),
        ...themeStyle(tokens ?? {}),
        backgroundImage: startBackground
          ? `linear-gradient(180deg, transparent 7%, #111b2d38 33%, #111b2d21 56%, transparent 82%), url("${startBackground}")`
          : undefined,
      } as CSSProperties}
    >
      {back && <div className={styles.backBar}><BackToActivities href={back} /></div>}
      <div
        className={styles.screen}
        inert={!online}
        data-testid="booth-screen"
        onFocus={(event) => {
          if (event.target instanceof HTMLElement) lastFocus.current = event.target
        }}
      >
        {children}
      </div>
      {withMark && <BoothFooter footer={footer} />}
      {!online && <Reconnecting ref={cover} />}
    </div>
  )
}
