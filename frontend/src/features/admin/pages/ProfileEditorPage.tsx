import { useEffect, useLayoutEffect, useRef, useState, type FormEvent } from 'react'
import { Link, useLocation, useNavigate, useParams } from 'react-router'

import {
  AdminApiError,
  COUNTDOWN_LIMITS,
  FOOTER_LIMITS,
  INACTIVITY_LIMITS,
  newProfileSettings,
  presetTheme,
  TEXT_LIMITS,
  type EventProfile,
  type EventTheme,
  type ProfileSettings,
  type TemplateSummary,
  type ThemeCatalog,
} from '../../../shared/api/adminClient'
import { useAdminApi } from '../../../shared/api/AdminApiContext'
import { BigButton } from '../../../shared/ui/BigButton'
import {
  useCreateProfile,
  useExtractTheme,
  useFrames,
  useProfile,
  useRetentionPolicies,
  useTemplates,
  useThemeCatalog,
  useUpdateProfile,
} from '../api/hooks'
import { AssetPicker } from '../components/AssetPicker'
import { FooterSettings } from '../components/FooterSettings'
import { CountdownControl } from '../components/CountdownControl'
import { EventPreview } from '../components/EventPreview'
import { PhotoSizesSelector } from '../components/PhotoSizesSelector'
import { ThemeEditor } from '../components/ThemeEditor'
import { PillButton, Switch } from '../components/ui/Controls'
import { MessageDialog } from '../components/ui/MessageDialog'
import { policySummary } from '../retentionText'
import styles from './ProfileEditorPage.module.css'

interface FieldProblem {
  fieldId: string
  message: string
}

/** Everything that blocks saving, in form order, each with the field that fixes it. */
function validateSettings(settings: ProfileSettings): FieldProblem[] {
  const problems: FieldProblem[] = []
  if (!settings.name.trim()) {
    problems.push({ fieldId: 'field-profile-name', message: 'Profile name is required.' })
  }
  if (!settings.title.trim()) {
    problems.push({ fieldId: 'field-title', message: 'Title is required.' })
  }
  if (
    isNaN(settings.inactivity_timeout_s) ||
    settings.inactivity_timeout_s < INACTIVITY_LIMITS.min ||
    settings.inactivity_timeout_s > INACTIVITY_LIMITS.max
  ) {
    problems.push({
      fieldId: 'field-inactivity-timeout',
      message: `Inactivity timeout must be between ${INACTIVITY_LIMITS.min} and ${INACTIVITY_LIMITS.max} seconds.`,
    })
  }
  const countdown = settings.countdown_seconds
  if (
    !Number.isInteger(countdown) ||
    countdown < COUNTDOWN_LIMITS.min ||
    countdown > COUNTDOWN_LIMITS.max
  ) {
    problems.push({
      fieldId: 'field-countdown',
      message: `Countdown must be a whole number from ${COUNTDOWN_LIMITS.min} to ${COUNTDOWN_LIMITS.max} seconds.`,
    })
  }
  const footerHeight = settings.footer_height_pct ?? FOOTER_LIMITS.default
  if (
    !Number.isInteger(footerHeight) ||
    footerHeight < FOOTER_LIMITS.min ||
    footerHeight > FOOTER_LIMITS.max
  ) {
    problems.push({
      fieldId: 'field-footer-height',
      message: `The bottom logo height must be ${FOOTER_LIMITS.min}–${FOOTER_LIMITS.max}% of the screen.`,
    })
  }
  if (settings.footer_mode === 'image' && !settings.footer_logo_asset_id) {
    problems.push({
      fieldId: 'asset-input-footer',
      message: 'Upload the bottom logo picture, or choose words or nothing.',
    })
  }
  const decorate = settings.decorate_seconds
  if (!Number.isInteger(decorate) || decorate < 30 || decorate > 900) {
    problems.push({
      fieldId: 'field-decorate-seconds',
      message: 'Decorating time must be a whole number from 30 to 900 seconds.',
    })
  }
  const retakes = settings.retakes_per_photo
  if (settings.retake_mode !== 'none' && (!Number.isInteger(retakes) || retakes < 1 || retakes > 10)) {
    problems.push({
      fieldId: 'field-retakes-per-photo',
      message: 'Retakes per photo must be a whole number from 1 to 10.',
    })
  }
  return problems
}

/**
 * The retention policy this event's visits keep (P11-9). Each visit freezes the policy's values
 * when it starts, so choosing another one later never changes a visit already made. A new
 * profile shows the booth's default policy, which the server also assigns when none is sent.
 */
function RetentionChoice({
  value,
  disabled,
  onChange,
}: {
  value: string | null
  disabled: boolean
  onChange: (id: string) => void
}) {
  const policies = useRetentionPolicies()
  const list = policies.data ?? []
  const chosen = list.find((policy) => policy.id === value) ?? list.find((policy) => policy.is_default)
  return (
    <div className={styles.field}>
      <label htmlFor="field-retention-policy" className={styles.label}>
        Retention policy
      </label>
      {policies.isError ? (
        <p className={styles.helperText}>The retention policies could not be loaded.</p>
      ) : (
        <select
          id="field-retention-policy"
          className={styles.input}
          aria-describedby="help-retention-policy"
          value={chosen?.id ?? ''}
          disabled={disabled || !policies.data}
          onChange={(event) => onChange(event.target.value)}
        >
          {list.map((policy) => (
            <option key={policy.id} value={policy.id}>
              {policy.name}
              {policy.is_default ? ' (default)' : ''}
            </option>
          ))}
        </select>
      )}
      <p id="help-retention-policy" className={styles.helperText}>
        {chosen ? `${policySummary(chosen)}. ` : ''}
        Each visit keeps the policy it started with.{' '}
        <Link to="/admin/retention" className={styles.inlineLink}>
          Manage policies
        </Link>
      </p>
    </div>
  )
}

interface ProfileEditorFormProps {
  catalog: ThemeCatalog
  initialSettings: ProfileSettings
  initialRevision: number
  templates: TemplateSummary[]
  profileId?: string
  isNew: boolean
  isDeleted: boolean
  onReloadLatest: () => Promise<EventProfile | undefined>
}

function ProfileEditorForm({
  catalog,
  initialSettings,
  initialRevision,
  templates,
  profileId,
  isNew,
  isDeleted,
  onReloadLatest,
}: ProfileEditorFormProps) {
  const navigate = useNavigate()
  const createMutation = useCreateProfile()
  const updateMutation = useUpdateProfile()
  const framesQuery = useFrames()
  const frames = framesQuery.data

  const [settings, setSettings] = useState<ProfileSettings>(() => initialSettings)
  const [currentRevision, setCurrentRevision] = useState<number>(() => initialRevision)
  const [isSaving, setIsSaving] = useState(false)
  // Saving while an image upload is in flight would store the previous asset id.
  const [uploading, setUploading] = useState({ logo: false, background: false, footer: false })
  const extractMutation = useExtractTheme()
  // Every extraction gets a number; a theme edit or a newer background invalidates older ones, so
  // a late answer never overwrites a newer choice (P5R-002).
  const extractionSeq = useRef(0)
  const [pendingExtraction, setPendingExtraction] = useState<number | null>(null)
  // Saving mid-upload would store the previous asset; mid-extraction, the previous theme.
  const uploadPending =
    uploading.logo || uploading.background || uploading.footer || pendingExtraction !== null
  const [themeHistory, setThemeHistory] = useState<EventTheme[]>([])
  const [extractError, setExtractError] = useState<string | null>(null)
  const themeRef = useRef(initialSettings.theme)
  const location = useLocation()
  // A newly created profile arrives here with its "saved" result to show.
  const [saved, setSaved] = useState(() => (location.state as { saved?: boolean } | null)?.saved === true)
  const [attempted, setAttempted] = useState(false)
  const [showProblems, setShowProblems] = useState(false)
  const [serverErrors, setServerErrors] = useState<string[] | null>(null)
  const [conflictError, setConflictError] = useState<{
    message: string
    serverMessage?: string
  } | null>(null)

  useEffect(() => {
    themeRef.current = settings.theme // read by the extraction handler (an event, after render)
  }, [settings.theme])

  const invalidateExtraction = () => {
    extractionSeq.current += 1
    setPendingExtraction(null)
  }

  // Main colours: the server regenerates every related colour from Button and Text. Each change
  // is numbered; only the newest answer is applied, and any other theme change (Quick Theme,
  // extraction, Reset, Undo, reload) cancels it (P5R5-001).
  const api = useAdminApi()
  const mainSeq = useRef(0)
  const mainTimer = useRef<number | undefined>(undefined)
  const [mainDraft, setMainDraft] = useState<{ button: string; text: string } | null>(null)
  // A refused change stays visible with a retry; the previous colours are kept meanwhile.
  const [mainFailure, setMainFailure] = useState<{ button: string; text: string } | null>(null)
  // Saving before the related colours arrive would store the previous colours.
  const colourPending = mainDraft !== null
  const cancelMainColours = () => {
    mainSeq.current += 1
    window.clearTimeout(mainTimer.current)
    setMainDraft(null)
    setMainFailure(null)
  }
  useEffect(() => () => window.clearTimeout(mainTimer.current), [])
  const changeMainColours = (button: string, text: string) => {
    invalidateExtraction() // the admin's own colours win over a pending extraction
    mainSeq.current += 1
    const seq = mainSeq.current
    setMainDraft({ button, text })
    setMainFailure(null)
    window.clearTimeout(mainTimer.current)
    mainTimer.current = window.setTimeout(() => {
      void (async () => {
        try {
          const derived = await api.mainColours({ ...themeRef.current.tokens }, button, text)
          if (mainSeq.current !== seq) return // a newer choice came first
          setSettings((current) => ({
            ...current,
            theme: { ...current.theme, tokens: derived.tokens, source: 'custom' },
          }))
          setMainDraft(null)
        } catch {
          if (mainSeq.current !== seq) return
          setMainDraft(null)
          setMainFailure({ button, text })
        }
      })()
    }, 120)
  }

  /** Apply a theme made from the background's colours; the previous theme can be restored. */
  const extractFrom = async (assetId: string) => {
    extractionSeq.current += 1
    const seq = extractionSeq.current
    cancelMainColours() // the background's colours replace a pending Button/Text change
    setPendingExtraction(seq)
    setExtractError(null)
    try {
      const extracted = await extractMutation.mutateAsync(assetId)
      if (extractionSeq.current !== seq) return // a newer background or a theme edit came first
      const previous = themeRef.current
      setThemeHistory((history) => [...history, previous])
      setSettings((current) => ({
        ...current,
        theme: {
          ...current.theme,
          tokens: extracted.tokens,
          source: 'extracted',
          preset: null,
          palette: extracted.palette,
        },
      }))
    } catch (err: unknown) {
      if (extractionSeq.current !== seq) return
      setExtractError(
        err instanceof AdminApiError
          ? `Colours could not be taken from the background: ${err.message}`
          : 'Colours could not be taken from the background.',
      )
    } finally {
      setPendingExtraction((pending) => (pending === seq ? null : pending))
    }
  }

  const undoExtraction = () => {
    const previous = themeHistory[themeHistory.length - 1]
    if (!previous) return
    invalidateExtraction()
    cancelMainColours()
    setThemeHistory((history) => history.slice(0, -1))
    setSettings((current) => ({ ...current, theme: previous }))
  }

  // Wide screens: the editor fills the window below the header; the form scrolls in its own
  // column and the preview column stays exactly where it is. The layout's distance from the top
  // of the page (header height) is measured, since it changes when the header wraps.
  const layoutRef = useRef<HTMLDivElement>(null)
  useLayoutEffect(() => {
    const measure = () => {
      const layout = layoutRef.current
      if (!layout) return
      const top = layout.getBoundingClientRect().top + window.scrollY
      layout.style.setProperty('--editor-top', `${Math.round(top)}px`)
    }
    measure()
    window.addEventListener('resize', measure)
    return () => window.removeEventListener('resize', measure)
  }, [])

  // Every problem at once, each tied to the field that fixes it.
  const problems = validateSettings(settings)
  const invalid = new Map(attempted ? problems.map((p) => [p.fieldId, p.message]) : [])
  const fieldProps = (fieldId: string, helpId?: string) => {
    const message = invalid.get(fieldId)
    const describedBy = [helpId, message ? `${fieldId}-error` : undefined].filter(Boolean).join(' ')
    return {
      'aria-invalid': message ? true : undefined,
      'aria-describedby': describedBy || undefined,
      'data-invalid': message ? '' : undefined,
    }
  }
  const fieldError = (fieldId: string) => {
    const message = invalid.get(fieldId)
    return message ? (
      <p id={`${fieldId}-error`} className={styles.fieldError}>
        {message}
      </p>
    ) : null
  }

  /** Moves to a field after a dialog closed (so the dialog's own focus handling is done). */
  const goToField = (fieldId: string | undefined) => {
    if (!fieldId) return
    window.setTimeout(() => {
      const field = document.getElementById(fieldId)
      field?.scrollIntoView?.({ block: 'center' })
      field?.focus({ preventScroll: true })
    }, 0)
  }

  const handleSubmit = async (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault()
    if (uploadPending || colourPending || isSaving) {
      return
    }
    setSaved(false)
    setServerErrors(null)
    setConflictError(null)

    if (problems.length > 0) {
      setAttempted(true)
      setShowProblems(true)
      return
    }

    setIsSaving(true)
    try {
      if (isNew) {
        const created = await createMutation.mutateAsync(settings)
        void navigate(`/admin/profiles/${created.id}`, { state: { saved: true } })
      } else if (profileId) {
        const updated = await updateMutation.mutateAsync({
          id: profileId,
          settings,
          revision: currentRevision,
        })
        setCurrentRevision(updated.revision)
        setSaved(true)
      }
    } catch (err: unknown) {
      // A stale revision offers a reload; other conflicts (a name already in use) are plain
      // save failures with the server's reason.
      const stale =
        err instanceof AdminApiError &&
        err.kind === 'conflict' &&
        err.messages.concat(err.message).some((m) => m.includes('changed elsewhere'))
      if (stale) {
        setConflictError({
          message: 'This profile was changed somewhere else. Reload to get the latest version.',
          serverMessage: err.messages[0] ?? err.message,
        })
      } else if (err instanceof AdminApiError) {
        setServerErrors(err.messages.length > 0 ? err.messages : [err.message])
      } else if (err instanceof Error) {
        setServerErrors([err.message])
      } else {
        setServerErrors(['Save failed.'])
      }
    } finally {
      setIsSaving(false)
    }
  }

  const handleReloadLatest = async () => {
    const fresh = await onReloadLatest()
    if (fresh) {
      invalidateExtraction()
      cancelMainColours()
      setSettings(fresh.settings)
      setCurrentRevision(fresh.revision)
      setConflictError(null)
      setServerErrors(null)
      setAttempted(false)
      setSaved(false)
    }
  }

  return (
    <div className={styles.editorLayout} ref={layoutRef}>
      <form onSubmit={handleSubmit} className={styles.formColumn} noValidate>
        {isDeleted && (
          <div role="alert" className={styles.alert}>
            This profile is deleted. Restore it from the list to edit.
          </div>
        )}

        {/* Profile Section */}
        <section className={styles.formSection}>
          <h2 className={styles.sectionHeading}>Profile</h2>
          <div className={styles.field}>
            <label htmlFor="field-profile-name" className={styles.label}>
              Profile name
            </label>
            <input
              id="field-profile-name"
              type="text"
              maxLength={TEXT_LIMITS.name}
              placeholder="e.g. Chiang Mai Expo 2026"
              {...fieldProps('field-profile-name', 'help-profile-name')}
              value={settings.name}
              onChange={(e) => setSettings((current) => ({ ...current, name: e.target.value }))}
              className={styles.input}
              disabled={isDeleted}
            />
            {fieldError('field-profile-name')}
            <p id="help-profile-name" className={styles.helperText}>
              Only admins see this name. It helps you find the profile later.
            </p>
          </div>
        </section>

        {/* Start screen and booth texts */}
        <section className={styles.formSection}>
          <h2 className={styles.sectionHeading}>Start screen</h2>
          <p className={styles.helperText}>
            The start screen shows only the background, the logo and the Start button. The title and
            subtitle are kept with the profile for the later booth screens.
          </p>
          <div className={styles.field}>
            <label htmlFor="field-title" className={styles.label}>
              Title
            </label>
            <input
              id="field-title"
              type="text"
              maxLength={TEXT_LIMITS.title}
              placeholder="e.g. Get ready for your photo!"
              {...fieldProps('field-title')}
              value={settings.title}
              onChange={(e) => setSettings((current) => ({ ...current, title: e.target.value }))}
              className={styles.input}
              disabled={isDeleted}
            />
            {fieldError('field-title')}
          </div>

          <div className={styles.field}>
            <label htmlFor="field-subtitle" className={styles.label}>
              Subtitle
            </label>
            <textarea
              id="field-subtitle"
              maxLength={TEXT_LIMITS.subtitle}
              placeholder="e.g. Look at the camera and strike a pose."
              value={settings.subtitle}
              onChange={(e) => setSettings((current) => ({ ...current, subtitle: e.target.value }))}
              className={styles.textarea}
              disabled={isDeleted}
            />
          </div>

          <div className={styles.field}>
            <label htmlFor="field-start-button-text" className={styles.label}>
              Start button text
            </label>
            <input
              id="field-start-button-text"
              type="text"
              maxLength={TEXT_LIMITS.startButtonText}
              placeholder="e.g. Start taking photos"
              value={settings.start_button_text}
              onChange={(e) => setSettings((current) => ({ ...current, start_button_text: e.target.value }))}
              className={styles.input}
              disabled={isDeleted}
            />
          </div>
        </section>

        <ThemeEditor
          theme={settings.theme}
          onChange={(theme) => {
            invalidateExtraction() // the admin's own choice wins over a pending extraction
            cancelMainColours()
            setSettings((current) => ({ ...current, theme }))
          }}
          mainColours={
            mainDraft ?? {
              button: settings.theme.tokens.primary_bg ?? '#000000',
              text: settings.theme.tokens.heading ?? '#FFFFFF',
            }
          }
          onMainColours={changeMainColours}
          mainColoursFailure={
            mainFailure && {
              message: 'Your colour change was not applied; the previous colours are kept.',
              retry: () => changeMainColours(mainFailure.button, mainFailure.text),
            }
          }
          catalog={catalog}
          hasBackground={Boolean(settings.background_asset_id)}
          extraction={{
            reextract: () => {
              if (settings.background_asset_id) void extractFrom(settings.background_asset_id)
            },
            undo: undoExtraction,
            canUndo: themeHistory.length > 0,
            pending: pendingExtraction !== null,
            error: extractError,
          }}
          disabled={isDeleted}
        />

        {/* Images Section */}
        <section className={styles.formSection}>
          <h2 className={styles.sectionHeading}>Images</h2>
          <AssetPicker
            kind="logo"
            assetId={settings.logo_asset_id}
            onChange={(id) => setSettings((current) => ({ ...current, logo_asset_id: id }))}
            onUploadingChange={(active) => setUploading((u) => ({ ...u, logo: active }))}
            disabled={isDeleted || isSaving}
          />
          <AssetPicker
            kind="background"
            assetId={settings.background_asset_id}
            onChange={(id) => {
              const changed = id !== null && id !== settings.background_asset_id
              setSettings((current) => ({ ...current, background_asset_id: id }))
              // A new or replaced background proposes its own colours at once; a removed one
              // cancels any pending proposal.
              if (changed) void extractFrom(id)
              else if (id === null) invalidateExtraction()
            }}
            onUploadingChange={(active) => setUploading((u) => ({ ...u, background: active }))}
            disabled={isDeleted || isSaving}
          />
          {uploadPending && (
            <p role="status" className={styles.readOnlyText}>
              Wait for image uploads to finish before saving.
            </p>
          )}
        </section>

        <FooterSettings
          settings={settings}
          onChange={(change) => setSettings((current) => ({ ...current, ...change }))}
          onUploadingChange={(active) => setUploading((u) => ({ ...u, footer: active }))}
          disabled={isDeleted || isSaving}
          heightError={fieldError('field-footer-height')}
        />

        <PhotoSizesSelector
          templates={templates}
          frames={frames}
          value={settings.enabled_layouts}
          onChange={(layouts) => setSettings((current) => ({ ...current, enabled_layouts: layouts }))}
          hidden={settings.hidden_frames ?? []}
          onHiddenChange={(hidden) => setSettings((current) => ({ ...current, hidden_frames: hidden }))}
          disabled={isDeleted}
          loadFailed={framesQuery.isError}
          onRetry={() => {
            void framesQuery.refetch()
          }}
        />
        {/* Booth Behaviour Section */}
        <section className={styles.formSection}>
          <h2 className={styles.sectionHeading}>Booth behaviour</h2>
          <label className={styles.checkboxLabel}>
            <input
              type="checkbox"
              aria-describedby="help-mirror"
              checked={settings.mirror}
              onChange={(e) => setSettings((current) => ({ ...current, mirror: e.target.checked }))}
              disabled={isDeleted}
              className={styles.checkbox}
            />
            Mirror the camera preview
          </label>
          <p id="help-mirror" className={styles.helperText}>
            When on, the live camera preview works like a mirror.
          </p>

          <div className={styles.field}>
            <label htmlFor="field-inactivity-timeout" className={styles.label}>
              Inactivity timeout (seconds)
            </label>
            <input
              id="field-inactivity-timeout"
              type="number"
              min={INACTIVITY_LIMITS.min}
              max={INACTIVITY_LIMITS.max}
              placeholder="e.g. 120"
              {...fieldProps('field-inactivity-timeout', 'help-inactivity')}
              // A cleared field is stored as 0 (still refused by validation) but shown empty so the
              // example placeholder is visible.
              value={settings.inactivity_timeout_s === 0 ? '' : settings.inactivity_timeout_s}
              onChange={(e) => {
                const num = parseInt(e.target.value, 10)
                setSettings((current) => ({
                  ...current,
                  inactivity_timeout_s: isNaN(num) ? 0 : num,
                }))
              }}
              className={styles.input}
              disabled={isDeleted}
            />
            {fieldError('field-inactivity-timeout')}
            <p id="help-inactivity" className={styles.helperText}>
              After this many seconds without a touch, the booth goes back to the start screen (30–900).
            </p>
          </div>

          <div className={styles.field}>
            <label htmlFor="field-countdown" className={styles.label}>
              Countdown before each photo
            </label>
            <CountdownControl
              id="field-countdown"
              value={settings.countdown_seconds}
              onChange={(seconds) => setSettings((current) => ({ ...current, countdown_seconds: seconds }))}
              disabled={isDeleted}
              fieldProps={fieldProps('field-countdown', 'help-countdown')}
            />
            {fieldError('field-countdown')}
            <p id="help-countdown" className={styles.helperText}>
              Seconds counted down before each photo is taken (1–10).
            </p>
          </div>

          <fieldset className={styles.fieldset} disabled={isDeleted} aria-describedby="help-advance">
            <legend className={styles.legend}>How each photo starts</legend>
            <label className={styles.radioLabel}>
              <input
                type="radio"
                name="shot_advance"
                value="auto"
                checked={settings.shot_advance === 'auto'}
                onChange={() => setSettings((current) => ({ ...current, shot_advance: 'auto' }))}
                className={styles.radio}
              />
              By itself (the next countdown starts right after each photo)
            </label>
            <label className={styles.radioLabel}>
              <input
                type="radio"
                name="shot_advance"
                value="tap"
                checked={settings.shot_advance === 'tap'}
                onChange={() => setSettings((current) => ({ ...current, shot_advance: 'tap' }))}
                className={styles.radio}
              />
              The guest presses Start before each photo
            </label>
            <label className={styles.radioLabel}>
              <input
                type="radio"
                name="shot_advance"
                value="first"
                checked={settings.shot_advance === 'first'}
                onChange={() => setSettings((current) => ({ ...current, shot_advance: 'first' }))}
                className={styles.radio}
              />
              The guest presses Start for the first photo; the others start by themselves
            </label>
          </fieldset>
          <p id="help-advance" className={styles.helperText}>
            Pressing Start gives guests time to get ready, or to change pose between photos.
          </p>

          <div className={styles.field}>
            <label htmlFor="field-decorate-seconds" className={styles.label}>
              Decorating time (seconds)
            </label>
            <input
              id="field-decorate-seconds"
              type="number"
              min={30}
              max={900}
              placeholder="180"
              {...fieldProps('field-decorate-seconds', 'help-decorate')}
              value={settings.decorate_seconds === 0 ? '' : settings.decorate_seconds}
              onChange={(e) => {
                const num = parseInt(e.target.value, 10)
                setSettings((current) => ({ ...current, decorate_seconds: isNaN(num) ? 0 : num }))
              }}
              className={styles.input}
              disabled={isDeleted}
            />
            {fieldError('field-decorate-seconds')}
            <p id="help-decorate" className={styles.helperText}>
              Guests see the time left; when it runs out the photos are made as they are (30–900,
              default 300, 5 minutes).
            </p>
          </div>

          <Switch
            checked={settings.allow_surprise_me}
            disabled={isDeleted}
            onChange={(allow) => setSettings((current) => ({ ...current, allow_surprise_me: allow }))}
            describedBy="help-surprise"
          >
            Allow “Surprise me” random frame
          </Switch>
          <p id="help-surprise" className={styles.helperText}>
            Shown to participants only when at least two frames are available; it picks one of them.
          </p>

          <fieldset
            className={styles.fieldset}
            disabled={isDeleted}
            aria-describedby="help-retakes"
          >
            <legend className={styles.legend}>Retakes</legend>
            <label className={styles.radioLabel}>
              <input
                type="radio"
                name="retake_mode"
                value="none"
                checked={settings.retake_mode === 'none'}
                onChange={() => setSettings((current) => ({ ...current, retake_mode: 'none' }))}
                className={styles.radio}
              />
              No retakes
            </label>
            <label className={styles.radioLabel}>
              <input
                type="radio"
                name="retake_mode"
                value="per_photo"
                checked={settings.retake_mode === 'per_photo'}
                onChange={() => setSettings((current) => ({ ...current, retake_mode: 'per_photo' }))}
                className={styles.radio}
              />
              Retake any single photo
            </label>
            <label className={styles.radioLabel}>
              <input
                type="radio"
                name="retake_mode"
                value="all"
                checked={settings.retake_mode === 'all'}
                onChange={() => setSettings((current) => ({ ...current, retake_mode: 'all' }))}
                className={styles.radio}
              />
              Retake all photos
            </label>
          </fieldset>
          <p id="help-retakes" className={styles.helperText}>
            Choose whether guests may redo photos before their result is made.
          </p>
          {settings.retake_mode !== 'none' && (
            <div className={styles.field}>
              <label htmlFor="field-retakes-per-photo" className={styles.label}>
                {settings.retake_limit === 'total' ? 'Retakes allowed per visit' : 'Retakes allowed per photo'}
              </label>
              <input
                id="field-retakes-per-photo"
                type="number"
                min={1}
                max={10}
                {...fieldProps('field-retakes-per-photo', 'help-retakes-count')}
                value={settings.retakes_per_photo === 0 ? '' : settings.retakes_per_photo}
                onChange={(e) => {
                  const num = parseInt(e.target.value, 10)
                  setSettings((current) => ({ ...current, retakes_per_photo: isNaN(num) ? 0 : num }))
                }}
                className={styles.input}
                disabled={isDeleted}
              />
              {fieldError('field-retakes-per-photo')}
              <p id="help-retakes-count" className={styles.helperText}>
                Guests see how many retakes are left (1–10).
              </p>
            </div>
          )}
          {settings.retake_mode !== 'none' && (
            <fieldset
              className={styles.fieldset}
              disabled={isDeleted}
              aria-describedby="help-retake-limit"
            >
              <legend className={styles.legend}>Count retakes</legend>
              <label className={styles.radioLabel}>
                <input
                  type="radio"
                  name="retake_limit"
                  value="per_photo"
                  checked={settings.retake_limit !== 'total'}
                  onChange={() => setSettings((current) => ({ ...current, retake_limit: 'per_photo' }))}
                  className={styles.radio}
                />
                Per photo: each photo may be taken again that many times
              </label>
              <label className={styles.radioLabel}>
                <input
                  type="radio"
                  name="retake_limit"
                  value="total"
                  checked={settings.retake_limit === 'total'}
                  onChange={() => setSettings((current) => ({ ...current, retake_limit: 'total' }))}
                  className={styles.radio}
                />
                For the whole visit: the photos share that many retakes
              </label>
              <p id="help-retake-limit" className={styles.helperText}>
                With 2 retakes per photo, a guest with 4 photos may retake up to 8 times; with 2 for
                the whole visit, 2 times in all.
              </p>
            </fieldset>
          )}

          <RetentionChoice
            value={settings.retention_policy_id ?? null}
            disabled={isDeleted}
            onChange={(id) => setSettings((current) => ({ ...current, retention_policy_id: id }))}
          />

          <p className={styles.readOnlyText}>Delivery: QR code link on the local network</p>
        </section>

        <BigButton
          type="submit"
          disabled={isDeleted || isSaving || uploadPending || colourPending}
          className={styles.saveButton}
        >
          Save profile
        </BigButton>
      </form>

      <div className={styles.previewColumn} data-testid="preview-column">
        <EventPreview settings={settings} templates={templates} frames={frames} />
      </div>

      {showProblems && problems.length > 0 && (
        <MessageDialog
          kind="warning"
          title="Some information is missing or invalid"
          testId="problems-dialog"
          restoreFocus={false}
          onClose={() => {
            setShowProblems(false)
            goToField(problems[0]?.fieldId)
          }}
          actions={
            <PillButton
              tone="primary"
              onClick={() => {
                setShowProblems(false)
                goToField(problems[0]?.fieldId)
              }}
            >
              Go to first problem
            </PillButton>
          }
        >
          <p>Fix {problems.length === 1 ? 'this' : `these ${problems.length} things`} before saving:</p>
          <ul>
            {problems.map((problem) => (
              <li key={problem.fieldId}>{problem.message}</li>
            ))}
          </ul>
        </MessageDialog>
      )}
      {saved && (
        <MessageDialog
          kind="success"
          title="Saved"
          autoCloseMs={2500}
          testId="saved-dialog"
          onClose={() => {
            setSaved(false)
            if (location.state) void navigate('.', { replace: true, state: null })
          }}
        >
          <p>Profile saved successfully.</p>
        </MessageDialog>
      )}
      {serverErrors && serverErrors.length > 0 && (
        <MessageDialog kind="error" title="The profile was not saved" onClose={() => setServerErrors(null)}>
          <ul>
            {serverErrors.map((err) => (
              <li key={err}>{err}</li>
            ))}
          </ul>
        </MessageDialog>
      )}
      {conflictError && (
        <MessageDialog
          kind="warning"
          title="Changed somewhere else"
          onClose={() => setConflictError(null)}
          actions={
            <PillButton
              tone="primary"
              onClick={() => {
                void handleReloadLatest()
              }}
            >
              Reload latest
            </PillButton>
          }
        >
          <p>{conflictError.message}</p>
          {conflictError.serverMessage && <p>{conflictError.serverMessage}</p>}
        </MessageDialog>
      )}
    </div>
  )
}

export function ProfileEditorPage() {
  const { profileId } = useParams<{ profileId?: string }>()
  const isNew = !profileId

  const { data: templates, isLoading: isTemplatesLoading } = useTemplates()
  const catalogQuery = useThemeCatalog()
  const catalog = catalogQuery.data

  const {
    data: profile,
    isLoading: isProfileLoading,
    error: profileError,
    refetch: refetchProfile,
  } = useProfile(profileId)

  if (
    isTemplatesLoading ||
    catalogQuery.isLoading ||
    (!isNew && isProfileLoading)
  ) {
    return (
      <div className={styles.container}>
        <div className={styles.headerRow}>
          <h1 className={styles.heading}>{isNew ? 'New Event Profile' : 'Edit Event Profile'}</h1>
          <div className={styles.headerLinks}>
            <Link to="/admin/frames" className={styles.backLink}>
              Frames
            </Link>
            <Link to="/admin" className={styles.backLink}>
              Back to profiles
            </Link>
          </div>
        </div>
        <p>Loading…</p>
      </div>
    )
  }

  if (!templates || !catalog) {
    return (
      <div className={styles.container}>
        <div className={styles.headerRow}>
          <h1 className={styles.heading}>{isNew ? 'New Event Profile' : 'Edit Event Profile'}</h1>
          <div className={styles.headerLinks}>
            <Link to="/admin/frames" className={styles.backLink}>
              Frames
            </Link>
            <Link to="/admin" className={styles.backLink}>
              Back to profiles
            </Link>
          </div>
        </div>
        <div role="alert" className={styles.alert}>
          {templates ? 'Unable to load the event themes.' : 'Unable to load templates.'}
          <button
            type="button"
            onClick={() => {
              void catalogQuery.refetch()
            }}
          >
            Try again
          </button>
        </div>
      </div>
    )
  }

  if (!isNew && (profileError !== null || profile === undefined)) {
    return (
      <div className={styles.container}>
        <div className={styles.headerRow}>
          <h1 className={styles.heading}>Edit Event Profile</h1>
          <div className={styles.headerLinks}>
            <Link to="/admin/frames" className={styles.backLink}>
              Frames
            </Link>
            <Link to="/admin" className={styles.backLink}>
              Back to profiles
            </Link>
          </div>
        </div>
        <div role="alert" className={styles.alert}>
          Profile not found or could not be loaded.
        </div>
      </div>
    )
  }

  // Narrowed above: an existing profile is loaded whenever this is not a new one.
  const loaded = isNew ? undefined : profile
  const defaultPreset =
    catalog.presets.find((p) => p.id === catalog.default_preset) ?? catalog.presets[0]
  // A new profile offers every photo size, so every frame (also later uploads) is offered.
  const allSizes = templates.map((t) => t.key)
  const initialSettings =
    loaded?.settings ??
    newProfileSettings(
      defaultPreset
        ? presetTheme(defaultPreset)
        : { tokens: {}, source: 'custom', preset: null, palette: [] },
      allSizes,
    )
  const initialRevision = loaded?.revision ?? 1
  const isDeleted = loaded !== undefined && loaded.deleted_at !== null

  const handleReloadLatest = async (): Promise<EventProfile | undefined> => {
    const res = await refetchProfile()
    return res.data
  }

  return (
    <div className={styles.container}>
      <div className={styles.headerRow}>
        <h1 className={styles.heading}>{isNew ? 'New Event Profile' : 'Edit Event Profile'}</h1>
        <div className={styles.headerLinks}>
          <Link to="/admin/frames" className={styles.backLink}>
            Frames
          </Link>
          <Link to="/admin" className={styles.backLink}>
            Back to profiles
          </Link>
        </div>
      </div>

      <ProfileEditorForm
        key={loaded?.id ?? 'new'}
        catalog={catalog}
        initialSettings={initialSettings}
        initialRevision={initialRevision}
        templates={templates}
        {...(loaded ? { profileId: loaded.id } : {})}
        isNew={isNew}
        isDeleted={isDeleted}
        onReloadLatest={handleReloadLatest}
      />
    </div>
  )
}
