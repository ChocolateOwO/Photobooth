import { useState, type FormEvent } from 'react'

import { useAdminApi } from '../../../shared/api/AdminApiContext'
import { StudioMark } from '../../../shared/ui/StudioArtwork'
import {
  BRAND_TEXT_MAX,
  DEFAULT_BRAND,
  publishStudioBrand,
  useStudioBrand,
} from '../../../shared/ui/studioBrand'
import { PillButton } from '../components/ui/Controls'
import styles from './SystemPage.module.css'

/**
 * The studio's own name, shown on the start page, the Admin sign-in and the Admin header.
 * (An event's own logo and words are set in each Event Profile.)
 */
export function BrandPanel() {
  const api = useAdminApi()
  const brand = useStudioBrand()
  // Until the organizer types, the fields show the saved name (also once it has loaded).
  const [draftName, setName] = useState<string | null>(null)
  const [draftTagline, setTagline] = useState<string | null>(null)
  const name = draftName ?? brand.name
  const tagline = draftTagline ?? brand.tagline
  const [state, setState] = useState<'idle' | 'saving' | 'saved' | 'error'>('idle')

  const changed = name.trim() !== brand.name || tagline.trim() !== brand.tagline
  const valid = name.trim().length > 0

  async function save(event: FormEvent) {
    event.preventDefault()
    if (!valid) return
    setState('saving')
    try {
      publishStudioBrand(await api.changeBrand(name.trim(), tagline.trim()))
      setState('saved')
    } catch {
      setState('error')
    }
  }

  return (
    <section className={styles.panel} aria-label="Studio name">
      <h2 className={styles.panelTitle}>ชื่อสตูดิโอ · Studio name</h2>
      <p className={styles.note}>
        แสดงที่หน้าแรก หน้าเข้าสู่ระบบ และหัวหน้า Admin · Shown on the start page, the sign-in and
        the Admin header. An event's own logo is set in its Event Profile.
      </p>
      <form className={styles.form} onSubmit={(e) => void save(e)}>
        <label>
          ชื่อ · Name
          <input
            value={name}
            maxLength={BRAND_TEXT_MAX}
            required
            onChange={(e) => {
              setName(e.target.value)
              setState('idle')
            }}
          />
        </label>
        <label>
          บรรทัดรอง (เว้นว่างได้) · Second line (may be empty)
          <input
            value={tagline}
            maxLength={BRAND_TEXT_MAX}
            onChange={(e) => {
              setTagline(e.target.value)
              setState('idle')
            }}
          />
        </label>
        <p className={styles.note} aria-label="Preview">
          <StudioMark /> <strong>{name.trim() || DEFAULT_BRAND.name}</strong>{' '}
          <small>{tagline.trim()}</small>
        </p>
        {state === 'error' && (
          <p role="alert" className={styles.error}>
            Could not save the name. Try again.
          </p>
        )}
        {state === 'saved' && <p className={styles.note}>Saved.</p>}
        <div className={styles.actions}>
          <PillButton
            type="button"
            disabled={state === 'saving'}
            onClick={() => {
              setName(DEFAULT_BRAND.name)
              setTagline(DEFAULT_BRAND.tagline)
              setState('idle')
            }}
          >
            Use the original
          </PillButton>
          <PillButton
            type="submit"
            tone="primary"
            disabled={!valid || !changed || state === 'saving'}
          >
            {state === 'saving' ? 'Saving…' : 'Save name'}
          </PillButton>
        </div>
      </form>
    </section>
  )
}
