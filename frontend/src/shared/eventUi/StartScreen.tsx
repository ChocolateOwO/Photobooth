import { useState, type CSSProperties } from 'react'

import type { ThemeTokens } from '../eventTheme/theme'
import { EventButton, EventScreen } from './EventUi'
import styles from './StartScreen.module.css'
import clientLogo from '../../assets/a-place-on-earth-logo.png'

// Guest activity label needs consistent contrast over arbitrary event photography.
const activityTitleStyle = {
  '--booth-title-fill': '#111111',
  '--booth-title-outline': '#ffffff',
  '--booth-title-glow': '#ffffffb3',
} as CSSProperties

interface StartScreenProps {
  tokens: ThemeTokens
  backgroundImageUrl?: string | null
  logoUrl?: string | null
  /** The profile's Start button text; "Start" when empty. */
  startText: string
  activityName?: string
  onStart?: () => void
  label?: string
  /** Previews: the button is shown but not in the Tab order. */
  inert?: boolean
}

/** The client's own logo ("a Place on earth ."), used when the event has no logo (or it can not be loaded). */
function DefaultMark() {
  return <img src={clientLogo} alt="a Place on earth ." className={styles.logo} />
}

/**
 * The participant start screen: the event background, an optional activity name, a centred logo and a large Start
 * button. Nothing else belongs here (no text fields, messages or examples).
 */
export function StartScreen({
  tokens,
  backgroundImageUrl,
  logoUrl,
  startText,
  activityName,
  onStart,
  label = 'Start screen',
  inert = false,
}: StartScreenProps) {
  const [failedLogo, setFailedLogo] = useState<string | null>(null)
  const showLogo = Boolean(logoUrl) && failedLogo !== logoUrl
  return (
    <EventScreen
      tokens={tokens}
      backgroundImageUrl={backgroundImageUrl ?? null}
      className={styles.start}
      label={label}
    >
      <div className={styles.center} data-testid="start-screen">
        {activityName && <h1 className={styles.activityName} style={activityTitleStyle}>{activityName}</h1>}
        {showLogo && logoUrl ? (
          <img
            src={logoUrl}
            alt="Event logo"
            className={styles.logo}
            onError={() => setFailedLogo(logoUrl)}
          />
        ) : (
          <DefaultMark />
        )}
        <EventButton
          variant="primary"
          className={styles.startButton}
          onClick={onStart}
          {...(inert ? { tabIndex: -1 } : {})}
        >
          {startText.trim() || 'Start'}
        </EventButton>
      </div>
    </EventScreen>
  )
}
