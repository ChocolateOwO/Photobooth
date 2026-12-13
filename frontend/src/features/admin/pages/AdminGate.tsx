import { useEffect, useState, type FormEvent, type ReactNode } from 'react'

import { AdminApiError } from '../../../shared/api/adminClient'
import { buildInstance } from '../../../shared/config/instance'
import { StudioArtwork, StudioMark } from '../../../shared/ui/StudioArtwork'
import { useStudioBrand } from '../../../shared/ui/studioBrand'
import { BigButton } from '../../../shared/ui/BigButton'
import { useAdminAuth } from '../api/AdminAuthProvider'
import { AdminLayout } from '../components/AdminLayout'
import styles from './AdminGate.module.css'

const PAIR_RETRY_KEY = 'photobooth.adminPairRecovery'

export function AdminGate({ children }: { children: ReactNode }) {
  const { status, username, login, logout, recheck } = useAdminAuth()
  const brand = useStudioBrand()

  const [usernameInput, setUsernameInput] = useState('')
  const [passwordInput, setPasswordInput] = useState('')
  const [isSubmitting, setIsSubmitting] = useState(false)
  const [errorMessage, setErrorMessage] = useState<string | null>(null)
  const [recovering, setRecovering] = useState(false)

  useEffect(() => {
    if (status !== 'not-paired') {
      if (status === 'signed-out' || status === 'signed-in') {
        sessionStorage.removeItem(PAIR_RETRY_KEY)
      }
      return
    }
    if (buildInstance !== 'main') return
    if (Date.now() - Number(sessionStorage.getItem(PAIR_RETRY_KEY)) < 20_000) return
    sessionStorage.setItem(PAIR_RETRY_KEY, String(Date.now()))
    // Shown from the next microtask: setting state while the effect runs would render twice.
    queueMicrotask(() => setRecovering(true))
    void fetch('/kiosk/recover-admin', { method: 'POST', credentials: 'same-origin' })
      .then((response) => {
        if (response.status === 204) window.location.replace('/admin')
        else setRecovering(false)
      })
      .catch(() => setRecovering(false))
  }, [status])

  const handleSignIn = async (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault()
    setErrorMessage(null)
    setIsSubmitting(true)

    // Never keep the password in memory after the attempt, whatever the outcome.
    const password = passwordInput
    setPasswordInput('')
    try {
      await login(usernameInput, password)
    } catch (err: unknown) {
      if (err instanceof AdminApiError) {
        if (err.kind === 'throttled') {
          const seconds = err.retryAfterSeconds ?? 60
          setErrorMessage(`Too many attempts. Try again in ${seconds} seconds.`)
        } else if (err.kind === 'unauthenticated') {
          setErrorMessage('Wrong username or password.')
        } else {
          setErrorMessage(err.messages[0] ?? err.message)
        }
      } else if (err instanceof Error) {
        setErrorMessage(err.message)
      } else {
        setErrorMessage('Sign in failed.')
      }
    } finally {
      setIsSubmitting(false)
    }
  }

  if (status === 'checking') {
    return (
      <div className={styles.centeredContainer}>
        <p className={styles.text}>Checking admin session…</p>
      </div>
    )
  }

  if (status === 'not-paired') {
    return (
      <div className={styles.centeredContainer}>
        <div className={styles.card}>
          <h1 className={styles.heading}>{recovering ? 'กำลังเชื่อมต่อใหม่…' : 'Kiosk not paired'}</h1>
          <p className={styles.text}>
            {buildInstance === 'main'
              ? 'เปิด START-WEB-APP.cmd จากโฟลเดอร์ Photobooth แล้วเข้าหน้าจัดการจากแท็บที่เปิดขึ้น'
              : 'Open this app from the booth computer, then check the connection again.'}
          </p>
          <BigButton type="button" disabled={recovering} onClick={recheck}>
            Check again
          </BigButton>
        </div>
      </div>
    )
  }

  if (status === 'error') {
    return (
      <div className={styles.centeredContainer}>
        <div className={styles.card}>
          <div role="alert" className={styles.alert}>
            The kiosk server could not be reached.
          </div>
          <BigButton type="button" onClick={recheck}>
            Check again
          </BigButton>
        </div>
      </div>
    )
  }

  if (status === 'signed-out' || status === 'expired') {
    return (
      <div className={`${styles.centeredContainer} ${styles.signIn}`}>
        <div className={styles.intro}><a href="/" className={styles.brand}><StudioMark /> {brand.name} {brand.tagline && <span>{brand.tagline}</span>}</a><p className={styles.eyebrow}>BEHIND EVERY GOOD MEMORY</p><h2>พื้นที่เล็ก ๆ<br />สำหรับความทรงจำดี ๆ</h2><p>จัดเตรียมงาน เลือกธีมและกรอบรูป<br />ให้ทุกครั้งที่กดชัตเตอร์เป็นช่วงเวลาพิเศษ</p><StudioArtwork className={styles.art} /></div>
        <div className={styles.card}>
          <p className={styles.eyebrow}>WELCOME TO YOUR STUDIO</p>
          <h1 className={styles.heading}>Admin sign in</h1>
          <p className={styles.text}>เข้าสู่ระบบเพื่อเตรียมงานและจัดการสตูดิโอของคุณ</p>
          {status === 'expired' && (
            <div role="alert" className={styles.alert}>
              Your session expired. Sign in again.
            </div>
          )}
          {errorMessage && (
            <div role="alert" className={styles.alert}>
              {errorMessage}
            </div>
          )}
          <form onSubmit={handleSignIn} className={styles.form}>
            <div className={styles.field}>
              <label htmlFor="admin-username" className={styles.label}>
                Username
              </label>
              <input
                id="admin-username"
                name="username"
                type="text"
                autoComplete="username"
                placeholder="Your admin username"
                value={usernameInput}
                onChange={(e) => setUsernameInput(e.target.value)}
                className={styles.input}
                required
              />
            </div>
            <div className={styles.field}>
              <label htmlFor="admin-password" className={styles.label}>
                Password
              </label>
              <input
                id="admin-password"
                name="password"
                type="password"
                autoComplete="current-password"
                placeholder="Your admin password"
                value={passwordInput}
                onChange={(e) => setPasswordInput(e.target.value)}
                className={styles.input}
                required
              />
            </div>
            <BigButton type="submit" disabled={isSubmitting} className={styles.submitButton}>
              Sign in
            </BigButton>
          </form>
        </div>
      </div>
    )
  }

  return (
    <AdminLayout username={username} onLogout={logout}>
      {children}
    </AdminLayout>
  )
}
