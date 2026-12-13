import { useEffect, useSyncExternalStore } from 'react'

/**
 * The studio's own name (not an event's branding): shown on the start page and in Admin, and
 * changed in Admin → System. Read once from the public `/api/brand`; until it answers (or when
 * the server is unreachable) the original name is shown.
 */
export type StudioBrand = { name: string; tagline: string }

export const DEFAULT_BRAND: StudioBrand = { name: 'APOE', tagline: 'PHOTOBOOTH' }
export const BRAND_TEXT_MAX = 40

let current: StudioBrand = DEFAULT_BRAND
let requested = false
const listeners = new Set<() => void>()

export function publishStudioBrand(brand: StudioBrand): void {
  current = brand
  for (const listener of listeners) listener()
}

function load(): void {
  if (requested || typeof fetch !== 'function' || typeof window === 'undefined') return
  requested = true
  let url: URL
  try {
    url = new URL('/api/brand', window.location.origin)
  } catch {
    return
  }
  fetch(url, { credentials: 'same-origin', headers: { Accept: 'application/json' } })
    .then((response) => (response.ok ? response.json() : null))
    .then((body: unknown) => {
      const brand = body as Partial<StudioBrand> | null
      if (brand && typeof brand.name === 'string' && typeof brand.tagline === 'string') {
        publishStudioBrand({ name: brand.name, tagline: brand.tagline })
      }
    })
    .catch(() => undefined)
}

function subscribe(listener: () => void): () => void {
  listeners.add(listener)
  return () => listeners.delete(listener)
}

export function useStudioBrand(): StudioBrand {
  useEffect(load, [])
  return useSyncExternalStore(subscribe, () => current, () => current)
}
