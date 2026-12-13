import { useApiClient } from '../../shared/api/ApiClientContext'
import { buildInstance } from '../../shared/config/instance'
import { useKioskStatus } from './useSystemStatus'

export function PairingStatus() {
  const api = useApiClient()
  const { data, isPending, isError } = useKioskStatus()
  let text: string
  if (isPending) {
    text = 'Checking kiosk pairing…'
  } else if (isError) {
    text = 'Kiosk pairing unknown'
  } else if (data.paired && api.hasDeviceKey()) {
    text = 'Kiosk paired'
  } else if (buildInstance === 'main') {
    text = 'เปิด START-WEB-APP.cmd เพื่อจับคู่เบราว์เซอร์บนเครื่องนี้'
  } else if (data.paired) {
    text = 'Kiosk needs re-pairing in this browser (run scripts\\run-sandbox.ps1 -PairOnly)'
  } else {
    text = 'Kiosk not paired (open the booth with scripts\\run-sandbox.ps1)'
  }
  return <p data-testid="pairing-status">{text}</p>
}
