import { Link } from 'react-router'

import type { Frame, TemplateSummary } from '../../../shared/api/adminClient'
import { useAdminApi } from '../../../shared/api/AdminApiContext'
import { framesForSizes, isThemeLayout, layoutLabel, THEME_GROUP, THEME_GROUP_LABEL } from '../frameCatalog'
import controls from './ui/Controls.module.css'
import styles from './PhotoSizesSelector.module.css'

interface PhotoSizesSelectorProps {
  templates: TemplateSummary[]
  /** The frame library, for the counts (undefined while it loads or when it failed). */
  frames: Frame[] | undefined
  /** Chosen photo sizes (layout keys). */
  value: string[]
  onChange: (layouts: string[]) => void
  disabled: boolean
  /** The frame list failed: counts are unknown until the admin retries. */
  loadFailed: boolean
  onRetry: () => void
  /** Frames of the chosen sizes this event does not show (kept in the library for others). */
  hidden?: string[]
  onHiddenChange?: (hidden: string[]) => void
}

/**
 * Which photo sizes participants may use. Every valid frame of a chosen size is offered at the
 * booth, including frames uploaded later; the frames themselves are managed on the Frames page.
 */
export function PhotoSizesSelector({
  templates,
  frames,
  value,
  onChange,
  disabled,
  loadFailed,
  onRetry,
  hidden = [],
  onHiddenChange,
}: PhotoSizesSelectorProps) {
  const api = useAdminApi()
  // One pill per size; every theme layout (e.g. all Christmas designs) shares one pill.
  const themeKeys = templates.filter((t) => isThemeLayout(t.key)).map((t) => t.key)
  const options = [
    ...templates
      .filter((t) => !isThemeLayout(t.key))
      .map((t) => ({ id: t.key, label: layoutLabel(t), keys: [t.key] })),
    ...(themeKeys.length > 0 ? [{ id: THEME_GROUP, label: THEME_GROUP_LABEL, keys: themeKeys }] : []),
  ]
  const toggle = (keys: string[]) => {
    const on = keys.every((k) => value.includes(k))
    const chosen = on ? value.filter((k) => !keys.includes(k)) : [...value, ...keys]
    // Kept in the template order (the order participants see).
    onChange(templates.map((t) => t.key).filter((k) => chosen.includes(k)))
  }
  const ofSizes = frames ? framesForSizes(value, frames, templates) : []
  const offered = frames ? ofSizes.filter((f) => !hidden.includes(f.id)).length : null
  const show = (id: string, on: boolean) =>
    onHiddenChange?.(on ? hidden.filter((h) => h !== id) : [...hidden, id])

  return (
    <section className={styles.section} aria-labelledby="photo-sizes-heading">
      <div className={styles.header}>
        <h2 id="photo-sizes-heading" className={styles.heading}>
          Photo sizes available
        </h2>
        <Link to="/admin/frames" className={styles.manage}>
          Manage all frames
        </Link>
      </div>
      <div className={styles.pills} role="group" aria-label="Photo sizes available">
        {options.map((option) => {
          const on = option.keys.every((k) => value.includes(k))
          const count = frames ? framesForSizes(option.keys, frames, templates).length : null
          const label = option.label
          return (
            <button
              key={option.id}
              type="button"
              className={controls.pill}
              aria-pressed={on}
              disabled={disabled}
              onClick={() => toggle(option.keys)}
              aria-label={count === null ? label : `${label}, ${count} ${count === 1 ? 'frame' : 'frames'}`}
              data-testid="photo-size"
            >
              {label}
              {count !== null && (
                <span className={styles.count} aria-hidden="true">
                  {` · ${count} ${count === 1 ? 'frame' : 'frames'}`}
                </span>
              )}
            </button>
          )
        })}
      </div>
      {onHiddenChange && ofSizes.length > 0 && (
        <fieldset className={styles.frames} disabled={disabled} data-testid="event-frames">
          <legend className={styles.framesLegend}>
            Frames shown at this event{' '}
            <span className={styles.framesHint}>(untick to keep a frame for other events)</span>
          </legend>
          <div className={styles.frameGrid}>
            {ofSizes.map((frame) => {
              const on = !hidden.includes(frame.id)
              return (
                <label key={frame.id} className={styles.frameCard} data-off={on ? undefined : ''}>
                  <input
                    type="checkbox"
                    checked={on}
                    onChange={(event) => show(frame.id, event.target.checked)}
                    aria-label={`Show ${frame.name}`}
                  />
                  <img
                    src={api.frameContentUrl(frame.id, frame.sha256.slice(0, 16))}
                    alt=""
                    loading="lazy"
                    className={styles.frameThumb}
                  />
                  <span className={styles.frameName}>{frame.name}</span>
                </label>
              )
            })}
          </div>
          {ofSizes.length > 0 && offered === 0 && (
            <p role="alert" className={styles.alert}>
              Every frame is hidden. Show at least one, or the profile can not be activated.
            </p>
          )}
        </fieldset>
      )}
      <p className={styles.helper}>
        Participants choose any shown frame of these sizes at the booth. Frames added later appear
        automatically.
        {offered !== null && (
          <span className={styles.summary} data-testid="available-frames-summary" aria-live="polite">
            {' '}
            {offered === 1 ? '1 frame available to participants.' : `${offered} frames available to participants.`}
          </span>
        )}
      </p>
      {loadFailed && frames === undefined && (
        <div role="alert" className={styles.alert}>
          <p className={styles.alertText}>
            The frames could not be loaded, so their counts are not shown. The chosen sizes are
            still saved.
          </p>
          <button type="button" className={controls.pill} onClick={onRetry}>
            Try again
          </button>
        </div>
      )}
      {value.length === 0 && (
        <div role="alert" className={styles.alert}>
          No photo size is chosen. Choose at least one; a profile without photo sizes can not be
          activated.
        </div>
      )}
    </section>
  )
}
