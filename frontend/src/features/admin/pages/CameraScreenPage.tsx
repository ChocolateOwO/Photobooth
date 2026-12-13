import { useCallback, useEffect, useState } from 'react'

import type { PcCamera, ScreenDetails, TvCode } from '../../../shared/api/adminClient'
import { useAdminApi } from '../../../shared/api/AdminApiContext'
import styles from './BoothTestPage.module.css'

/**
 * Camera and guest devices settings for the participant booth.
 *
 * The organizer picks which of this PC's cameras the TV booth uses (a still of each tells them
 * apart) and shows a six-digit code to type on the TV. Admin itself never opens on the TV.
 */
export function CameraScreenPage() {
  const admin = useAdminApi()
  const [screen, setScreen] = useState<ScreenDetails | null>(null)
  const [cameras, setCameras] = useState<PcCamera[] | null>(null)
  const [problem, setProblem] = useState<string | null>(null)
  const [code, setCode] = useState<TvCode | null>(null)
  const [secondsLeft, setSecondsLeft] = useState(0)
  const [stillAt, setStillAt] = useState(() => Date.now())

  useEffect(() => {
    let alive = true
    void (async () => {
      try {
        const [details, found] = await Promise.all([admin.screen(), admin.pcCameras()])
        if (!alive) return
        setScreen(details)
        setCameras(found)
      } catch {
        if (alive) setProblem('The guest device settings could not be loaded. Reload the page.')
      }
    })()
    return () => {
      alive = false
    }
  }, [admin])

  // The code counts down on screen; at zero it is gone (the server forgets it too).
  useEffect(() => {
    if (!code) return
    const ends = Date.now() + code.expires_in_seconds * 1000
    const tick = () => {
      const left = Math.max(0, Math.round((ends - Date.now()) / 1000))
      setSecondsLeft(left)
      if (left === 0) setCode(null)
    }
    tick()
    const timer = window.setInterval(tick, 1000)
    return () => window.clearInterval(timer)
  }, [code])

  const choose = useCallback(
    async (index: number | null) => {
      try {
        setScreen(await admin.choosePcCamera(index))
        setStillAt(Date.now())
        setProblem(null)
      } catch {
        setProblem('The camera could not be changed. Try again.')
      }
    },
    [admin],
  )

  const showCode = async () => {
    try {
      setCode(await admin.tvCode())
      setProblem(null)
    } catch {
      setProblem('A pairing code could not be made. Try again.')
    }
  }

  const chosen = screen?.camera_index ?? null
  const shown = chosen ?? 0
  const loading = screen === null && problem === null

  return (
    <section className={styles.page} aria-labelledby="camera-screen-heading">
      <h1 id="camera-screen-heading" className={styles.heading}>Camera and guest devices</h1>
      <p className={styles.intro}>
        Choose the camera and photo resolution, or connect a phone, tablet, computer or TV on the same network.
      </p>

      {loading && <p className={styles.hint}>Loading…</p>}
      {problem && (
        <p className={styles.problem} role="alert">
          {problem}
        </p>
      )}

      {screen && !screen.tv_url && (
        <p className={styles.hint}>
          Guest device access is switched off for this booth. Add PHOTOBOOTH_SCREEN_PORT to its settings
          file and start the booth again.
        </p>
      )}

      {screen && (
        <>
          <label className={styles.field}>
            <span className={styles.label}>Booth PC camera</span>
            <select
              className={styles.select}
              value={chosen === null ? '' : String(chosen)}
              onChange={(event) =>
                void choose(event.target.value === '' ? null : Number(event.target.value))
              }
            >
              <option value="">This PC&apos;s first camera</option>
              {(cameras ?? []).map((camera) => (
                <option key={camera.index} value={camera.index}>
                  {camera.label}
                </option>
              ))}
            </select>
          </label>
          <label className={styles.field}>
            <span className={styles.label}>Photo resolution</span>
            <select
              className={styles.select}
              value={screen.capture_width ?? 3840}
              onChange={async (event) => {
                try {
                  setScreen(await admin.chooseCaptureWidth(Number(event.target.value)))
                  setProblem(null)
                } catch {
                  setProblem('The photo resolution could not be saved. Try again.')
                }
              }}
            >
              <option value={1920}>1080p (Full HD)</option>
              <option value={2048}>2K (2048 px)</option>
              <option value={2560}>1440p (QHD)</option>
              <option value={3840}>2160p (4K)</option>
            </select>
            <span className={styles.hint}>Applies to the next photo session. Actual size depends on the camera.</span>
          </label>
          {cameras !== null && cameras.length === 0 && (
            <p className={styles.hint}>No camera answered. Plug one in, then reload this page.</p>
          )}
          <figure className={styles.still}>
            <img
              src={`/api/admin/screen/cameras/${shown}.jpg?at=${stillAt}`}
              alt={`What camera ${shown + 1} sees now`}
              width={320}
              height={240}
            />
            <figcaption className={styles.hint}>
              What the chosen camera sees.{' '}
              <button
                type="button"
                className={styles.link}
                onClick={() => setStillAt(Date.now())}
              >
                Refresh
              </button>
            </figcaption>
          </figure>

          {screen.tv_url && (
            <div className={styles.field}>
              <h2 className={styles.subheading}>Connect a guest device</h2>
              <p className={styles.hint}>
                On the guest device, open <strong className={styles.address}>{screen.tv_url}</strong> and
                type the code.
              </p>
              {code ? (
                <p className={styles.code} aria-live="polite">
                  <span data-testid="tv-code">{code.code}</span>
                  <span className={styles.hint}>valid for {secondsLeft} s</span>
                </p>
              ) : null}
              <button type="button" className={styles.start} onClick={() => void showCode()}>
                {code ? 'Show a new pairing code' : 'Show pairing code'}
              </button>
            </div>
          )}
        </>
      )}
    </section>
  )
}
