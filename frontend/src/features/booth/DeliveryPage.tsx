import { useCallback, useEffect, useRef, useState } from 'react'

import { ApiError, type BoothSessionState, type DeliveryLink } from '../../shared/api/client'
import { useApiClient } from '../../shared/api/ApiClientContext'
import {
  EventButton,
  EventHeading,
  EventMessage,
  EventScreen,
  EventText,
} from '../../shared/eventUi/EventUi'
import { BoothShell } from './BoothShell'
import { useBoothMenu } from './boothMenu'
import { useBoothServices } from './boothServices'
import { LEAVE_DEADLINE_MS, settleWithin } from './kiosk'
import styles from './DeliveryPage.module.css'
import { FinishDialog } from './FinishDialog'

/**
 * The end of a visit: the finished photos and the QR code that takes them home.
 *
 * The finished photos were made when the guest confirmed their decorations; this screen shows them
 * next to the take-home link. When the guest is done, or walks away, the booth goes back to its start.
 */

/** How often the booth checks whether anybody is still there. */
const IDLE_CHECK_MS = 1000

function until(iso: string): string {
  const moment = new Date(iso)
  // The booth speaks English everywhere, whatever language the machine is set to.
  return moment.toLocaleString('en-GB', {
    day: 'numeric',
    month: 'long',
    hour: '2-digit',
    minute: '2-digit',
  })
}

type Stage = 'loading' | 'ready' | 'failed'

export function DeliveryPage() {
  const api = useApiClient()
  const menu = useBoothMenu()
  const booth = useBoothServices()
  const [session, setSession] = useState<BoothSessionState | null>(null)
  const [link, setLink] = useState<DeliveryLink | null>(null)
  const [stage, setStage] = useState<Stage>('loading')
  const [problem, setProblem] = useState<string | null>(null)
  const [retry, setRetry] = useState(0)
  const [driveFailed, setDriveFailed] = useState(false)
  const [leaving, setLeaving] = useState(false)
  const [askingDone, setAskingDone] = useState(false)
  const leavingNow = useRef(false)
  const activity = useRef(0)

  // ---- the visit, then its link --------------------------------------------------------
  useEffect(() => {
    let alive = true
    void (async () => {
      try {
        const current = await api.currentSession()
        if (!alive) return
        if (!current) {
          booth.go('start', { replace: true })
          return
        }
        if (current.state === 'eligibility_ok') {
          booth.go('frames', { replace: true })
          return
        }
        if (current.state === 'capturing') {
          booth.go('capture', { replace: true })
          return
        }
        if (current.state === 'reviewing') {
          // The finished photos are not made yet: the guest is still choosing decorations.
          booth.go('decorate', { replace: true })
          return
        }
        // Known from here on: whatever happens next, the booth can close this visit and its
        // inactivity time still sends the booth back to the start.
        setSession(current)
        const issued = await api.deliveryLink(current.id)
        if (!alive) return
        setLink(issued)
        setStage('ready')
      } catch (error) {
        if (!alive) return
        setStage('failed')
        const uploadFailed = error instanceof ApiError && error.status === 503
        setDriveFailed(uploadFailed)
        setProblem(uploadFailed
          ? 'ส่งรูปขึ้น Google Drive ยังไม่สำเร็จ รูปยังอยู่ในเครื่อง กรุณาลองอีกครั้ง'
          : 'Sorry, your photos could not be shown. Please start over.')
      }
    })()
    return () => {
      alive = false
    }
  }, [api, booth, retry])

  // ---- leaving --------------------------------------------------------------------------
  const leave = useCallback(
    async (replace: boolean) => {
      if (leaving || leavingNow.current) return
      leavingNow.current = true // at once: a double tap on Done leaves once (Phase 12)
      setLeaving(true)
      // A delivered visit simply completes. Leaving always works for the guest, even when the
      // server does not answer in time: the visit also ends by itself (P12-R1).
      if (session) await settleWithin(api.giveUpSession(session.id), LEAVE_DEADLINE_MS)
      booth.go('start', { replace })
    },
    [api, booth, leaving, session],
  )

  // Nobody at the booth for the event's inactivity time: back to the start for the next guest.
  const seenSomebody = useCallback(() => {
    activity.current = Date.now()
  }, [])
  useEffect(() => {
    const timeout = session?.inactivity_timeout_s
    if (!timeout) return undefined
    const events: (keyof WindowEventMap)[] = ['pointerdown', 'keydown', 'touchstart', 'wheel']
    for (const name of events) window.addEventListener(name, seenSomebody, { passive: true })
    const watch = window.setInterval(() => {
      if (!activity.current) seenSomebody()
      else if (Date.now() - activity.current >= timeout * 1000) void leave(true)
    }, IDLE_CHECK_MS)
    return () => {
      window.clearInterval(watch)
      for (const name of events) window.removeEventListener(name, seenSomebody)
    }
  }, [leave, seenSomebody, session])

  const tokens = menu.isSuccess ? menu.data.theme : {}
  const outputs = session?.outputs ?? []
  const shots = session?.shots ?? []
  const drive = link?.expires_at === null
  const qrImage = link ? `data:image/svg+xml;charset=utf-8,${encodeURIComponent(link.qr_svg)}` : ''

  return (
    <BoothShell tokens={tokens}>
      <EventScreen tokens={tokens} className={styles.screen} label="Your photos">
        {stage === 'loading' && (
          <div className={styles.making} role="status" data-testid="loading-photos">
            <span className={styles.spinner} aria-hidden="true" />
            <EventHeading level={1}>Getting your photos…</EventHeading>
          </div>
        )}

        {stage === 'failed' && (
          <div className={styles.making} role="alert">
            <EventMessage kind="error">{problem}</EventMessage>
            {driveFailed && <EventButton onClick={() => {
              setStage('loading')
              setRetry((attempt) => attempt + 1)
            }}>ลองอัปโหลดอีกครั้ง</EventButton>}
            {!driveFailed && <EventButton onClick={() => void leave(false)}>Start over</EventButton>}
          </div>
        )}

        {(stage === 'ready' || (stage === 'failed' && driveFailed)) && session && (
          <>
            <div className={styles.header}>
              <EventHeading level={1}>Your photos are ready!</EventHeading>
            </div>
            <div className={styles.body}>
              <ul
                className={styles.outputs}
                data-count={outputs.length}
                aria-label="Your finished photos"
                data-testid="finished-photos"
              >
                {outputs.map((output) => (
                  <li key={output.id} className={styles.output}>
                    <img
                      src={api.outputImageUrl(session.id, output.id, output.version)}
                      alt={
                        outputs.length === 1
                          ? 'Your finished photo'
                          : `Finished photo ${output.output_index} of ${outputs.length}`
                      }
                      width={output.width}
                      height={output.height}
                      className={styles.photo}
                    />
                  </li>
                ))}
              </ul>

              {link && <section className={styles.take} aria-labelledby="take-home">
                <h2 id="take-home" className={styles.takeTitle}>
                  {drive ? 'สแกน QR เพื่อรับรูปใน Google Drive' : 'Scan to take them home'}
                </h2>
                <img
                  className={styles.qr}
                  src={qrImage}
                  alt="QR code that opens your photos"
                  data-testid="delivery-qr"
                />
                {drive ? <>
                  <div className={styles.driveActions}>
                    <a href={link.url} target="_blank" rel="noreferrer" data-testid="delivery-url">
                      เปิด Google Drive
                    </a>
                    <a href={qrImage} download="photobooth-qr.svg">บันทึก QR</a>
                  </div>
                </> : <>
                  <EventText>
                    Point your phone camera at the code. Your phone must be on the same Wi-Fi as the booth.
                  </EventText>
                  <p className={styles.url} data-testid="delivery-url">{link.url}</p>
                  {link.expires_at && <EventText muted>The link works until {until(link.expires_at)}.</EventText>}
                </>}
              </section>}
            </div>
            <nav className={styles.downloads} aria-label="ดาวน์โหลดรูป">
              {shots.map((shot) => shot.capture_id && (
                <a key={shot.capture_id} download={`photo-${shot.shot_index}.jpg`}
                  href={api.captureImageUrl(session.id, shot.capture_id, shot.version ?? undefined)}>
                  รูป {shot.shot_index}
                </a>
              ))}
              {outputs.map((output) => (
                <a key={output.id} download={`framed-${output.output_index}.jpg`}
                  href={api.outputImageUrl(session.id, output.id, output.version)}>
                  รูปรวมกรอบ{outputs.length > 1 ? ` ${output.output_index}` : ''}
                </a>
              ))}
              {shots.some((shot) => shot.capture_id) && (
                <a href={api.animationUrl(session.id)} download="animation.gif">GIF</a>
              )}
            </nav>
            <div className={styles.actions}>
              <EventButton
                variant="primary"
                disabled={leaving}
                onClick={() => setAskingDone(true)}
              >
                Done
              </EventButton>
            </div>
            {askingDone && (
              <FinishDialog
                title="Have you got your photos?"
                text="Scan the QR code first. After Done, this screen goes back to the start and the code is gone."
                finishLabel="Yes, I'm done"
                keepLabel="Not yet"
                onKeep={() => setAskingDone(false)}
                onFinish={() => {
                  setAskingDone(false)
                  void leave(false)
                }}
              />
            )}
          </>
        )}
      </EventScreen>
    </BoothShell>
  )
}
