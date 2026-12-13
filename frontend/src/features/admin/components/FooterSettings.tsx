import type { CSSProperties, ReactNode } from 'react'

import { FOOTER_LIMITS, type ProfileSettings } from '../../../shared/api/adminClient'
import { useAdminApi } from '../../../shared/api/AdminApiContext'
import { Wordmark } from '../../booth/BoothFooter'
import { AssetPicker } from './AssetPicker'
import page from '../pages/ProfileEditorPage.module.css'
import styles from './FooterSettings.module.css'

type FooterFields = Pick<
  ProfileSettings,
  'footer_mode' | 'footer_text' | 'footer_logo_asset_id' | 'footer_height_pct'
>

/**
 * The client's mark in the band at the bottom of the booth (the space under the raised
 * controls): its words, its own picture, or nothing; and how tall it is, as a share of the
 * screen. Every event has its own, so each client sees theirs.
 */
export function FooterSettings({
  settings,
  onChange,
  onUploadingChange,
  disabled,
  heightError,
}: {
  settings: FooterFields
  onChange: (change: Partial<FooterFields>) => void
  onUploadingChange: (active: boolean) => void
  disabled: boolean
  heightError?: ReactNode
}) {
  const api = useAdminApi()
  const mode = settings.footer_mode ?? 'text'
  const text = settings.footer_text ?? FOOTER_LIMITS.defaultText
  const height = settings.footer_height_pct ?? FOOTER_LIMITS.default
  const picture = settings.footer_logo_asset_id
    ? api.assetContentUrl(settings.footer_logo_asset_id)
    : null

  return (
    <section className={page.formSection} aria-labelledby="footer-heading">
      <h2 id="footer-heading" className={page.sectionHeading}>
        Logo at the bottom of the booth
      </h2>
      <p className={page.helperText}>
        From choosing a frame on, every booth screen keeps a band free at the bottom (16% of the
        screen), and the client’s mark sits in the middle of it. The start page shows its own
        large logo instead.
      </p>

      <div className={styles.layout}>
        <div className={styles.controls}>
          <fieldset className={page.fieldset} disabled={disabled}>
            <legend className={page.legend}>Show</legend>
            {(
              [
                ['text', 'Words (a wordmark)'],
                ['image', 'A logo picture'],
                ['none', 'Nothing'],
              ] as const
            ).map(([value, label]) => (
              <label key={value} className={page.radioLabel}>
                <input
                  type="radio"
                  name="footer_mode"
                  value={value}
                  checked={mode === value}
                  onChange={() => onChange({ footer_mode: value })}
                  className={page.radio}
                />
                {label}
              </label>
            ))}
          </fieldset>

          {mode === 'text' && (
            <div className={page.field}>
              <label htmlFor="field-footer-text" className={page.label}>
                Words
              </label>
              <input
                id="field-footer-text"
                type="text"
                maxLength={FOOTER_LIMITS.textMax}
                value={text}
                onChange={(e) => onChange({ footer_text: e.target.value })}
                className={page.input}
                disabled={disabled}
                aria-describedby="help-footer-text"
              />
              <p id="help-footer-text" className={page.helperText}>
                Up to {FOOTER_LIMITS.textMax} characters, shown exactly as typed (capitals and
                small letters as you write them), in heavy Century Gothic letters.
              </p>
            </div>
          )}

          {mode === 'image' && (
            <AssetPicker
              kind="logo"
              name="footer"
              label="Bottom logo picture"
              help={
                'Transparent PNG, wide rather than tall: about 5:1, for example 1500 × 300 px ' +
                '(at least 600 px wide). Any file size works; a bigger or higher picture ' +
                'is fine and is fitted inside the band automatically, never cropped or stretched.'
              }
              assetId={settings.footer_logo_asset_id}
              onChange={(id) => onChange({ footer_logo_asset_id: id })}
              onUploadingChange={onUploadingChange}
              disabled={disabled}
            />
          )}

          {mode !== 'none' && (
            <div className={page.field}>
              <label htmlFor="field-footer-height" className={page.label}>
                Height: {height}% of the screen
              </label>
              <input
                id="field-footer-height"
                type="range"
                min={FOOTER_LIMITS.min}
                max={FOOTER_LIMITS.max}
                step={1}
                value={height}
                onChange={(e) => onChange({ footer_height_pct: Number(e.target.value) })}
                disabled={disabled}
                aria-describedby="help-footer-height"
                className={styles.range}
              />
              {heightError}
              <p id="help-footer-height" className={page.helperText}>
                {FOOTER_LIMITS.min}–{FOOTER_LIMITS.max}% (default {FOOTER_LIMITS.default}%). On a
                1080 × 1920 screen, 10% is 192 px. The width follows the picture’s shape, up to
                the screen width.
              </p>
            </div>
          )}
        </div>

        <figure className={styles.preview} aria-label="Preview of the bottom logo">
          <div className={styles.screen}>
            <span className={styles.screenNote}>Booth screen</span>
            <div className={styles.band}>
              {mode !== 'none' && (
                <div
                  className={styles.mark}
                  style={{ '--footer-h': String(height) } as CSSProperties}
                  data-testid="footer-preview"
                >
                  {mode === 'image' ? (
                    picture ? (
                      <img src={picture} alt="Bottom logo preview" className={styles.picture} />
                    ) : (
                      <span className={styles.missing}>No picture yet</span>
                    )
                  ) : (
                    <Wordmark text={text || ' '} />
                  )}
                </div>
              )}
            </div>
          </div>
          <figcaption className={page.helperText}>
            The dashed band is the 16% kept free at the bottom.
          </figcaption>
        </figure>
      </div>
    </section>
  )
}
