import { useEffect, useState } from 'react'

/**
 * A tall kiosk (a full HD or 4K screen turned on its side, standing on the floor) is used by
 * people standing in front of it, like a very large phone: the booth is laid out as on a screen
 * this many pixels wide, so its buttons, text and stickers are large and easy to reach.
 */
const KIOSK_WIDTH = 600

/** A portrait screen at least 1000 pixels wide and 1.5 times as tall: not a phone, not a tablet. */
export function isTallKiosk(width: number, height: number): boolean {
  return width >= 1000 && height >= width * 1.5
}

/**
 * How much the booth is enlarged on this screen: on a tall kiosk enough to be laid out
 * KIOSK_WIDTH pixels wide (3.6 on a 4K screen on its side); any other screen keeps the booth's
 * own layout, unenlarged.
 */
export function boothZoom(width: number, height: number): number {
  return isTallKiosk(width, height) ? Math.round((width / KIOSK_WIDTH) * 100) / 100 : 1
}

interface BoothScreen {
  zoom: number
  tall: boolean
}

const screenNow = (): BoothScreen => ({
  zoom: boothZoom(window.innerWidth, window.innerHeight),
  tall: isTallKiosk(window.innerWidth, window.innerHeight),
})

export function useBoothZoom(): BoothScreen {
  const [screen, setScreen] = useState(screenNow)
  useEffect(() => {
    const update = () =>
      setScreen((was) => {
        const now = screenNow()
        return now.zoom === was.zoom && now.tall === was.tall ? was : now
      })
    window.addEventListener('resize', update)
    return () => window.removeEventListener('resize', update)
  }, [])
  return screen
}
