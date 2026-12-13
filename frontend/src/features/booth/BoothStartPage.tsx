
import { StartScreen } from '../../shared/eventUi/StartScreen'
import { BoothLoadState } from './BoothLoadState'
import { BoothShell } from './BoothShell'
import { useBoothMenu } from './boothMenu'
import { useBoothServices } from './boothServices'
import styles from './BoothStartPage.module.css'

/**
 * The real participant start screen (/booth): the same StartScreen component the admin preview
 * draws, fed by the participant API. Start goes to the frame choice; capture is a later phase.
 */
export function BoothStartPage() {
  const menu = useBoothMenu()
  const booth = useBoothServices()

  if (menu.isPending) {
    return (
      <BoothShell withMark={false}>
        <p className={styles.loading}>Loading…</p>
      </BoothShell>
    )
  }
  if (menu.isError) {
    return (
      <BoothShell withMark={false}>
        <BoothLoadState error={menu.error} onRetry={() => void menu.refetch()} />
      </BoothShell>
    )
  }

  const screen = menu.data.start_screen
  return (
    <BoothShell tokens={menu.data.theme} startBackground={screen.background_url} withMark={false}>
      <StartScreen
        tokens={menu.data.theme}
        logoUrl={screen.logo_url}
        startText={screen.start_button_text}
        // START SCREEN ONLY: remove this prop to hide the activity name.
        activityName="Photobooth"
        onStart={() => booth.go('frames')}
      />
    </BoothShell>
  )
}
