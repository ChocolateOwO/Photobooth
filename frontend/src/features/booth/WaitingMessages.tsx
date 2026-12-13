import { useEffect, useState } from 'react'

import styles from './WaitingMessages.module.css'

/** What the booth is doing while the guest waits for the finished photos, one step at a time,
 *  so the wait reads as progress rather than a spinner that never ends. */
const STEPS = [
  'Placing your photos in the frame…',
  'Adding your stickers and filter…',
  'Making your moving GIF…',
  'Polishing every pixel…',
  'Almost there…',
]
const STEP_MS = 1600

export function WaitingMessages() {
  const [step, setStep] = useState(0)
  useEffect(() => {
    const timer = window.setInterval(
      () => setStep((current) => Math.min(current + 1, STEPS.length - 1)),
      STEP_MS,
    )
    return () => window.clearInterval(timer)
  }, [])
  return (
    <div className={styles.waiting}>
      <p key={step} className={styles.step} aria-live="polite">
        {STEPS[step]}
      </p>
      <div className={styles.bar} aria-hidden="true">
        <span style={{ width: `${((step + 1) / STEPS.length) * 100}%` }} />
      </div>
    </div>
  )
}
