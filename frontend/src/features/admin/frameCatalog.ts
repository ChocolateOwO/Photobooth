import type { Frame, TemplateSummary } from '../../shared/api/adminClient'
import type { GalleryFrame, GalleryPlan } from '../../shared/eventUi/framePlan'

/** Theme frames (e.g. Christmas) each have their own photo layout, named after the design. */
export function isThemeLayout(key: string): boolean {
  return key.startsWith('xmas_')
}

/** All theme layouts are offered and filtered as one choice, so organizers pick "Christmas" once. */
export const THEME_GROUP = 'christmas'
export const THEME_GROUP_LABEL = 'Christmas'

/** The choice a layout belongs to: its own key, or the theme group for theme layouts. */
export function layoutGroup(key: string): string {
  return isThemeLayout(key) ? THEME_GROUP : key
}

/** "2×6" style label from the template's size in inches; theme layouts add their name. */
export function layoutLabel(
  template: Pick<TemplateSummary, 'key' | 'width_in' | 'height_in'> & Partial<Pick<TemplateSummary, 'name'>>,
): string {
  const size = `${template.width_in}×${template.height_in}`
  if (isThemeLayout(template.key) && template.name) return `${template.name} · ${size}`
  return template.key === 'strip_2x6_single' ? `${size} · 3 shots` : size
}

/** What choosing a frame of this layout means, as the participant screen shows it. */
export function planFromTemplate(template: TemplateSummary): GalleryPlan {
  const outputs = template.outputs_per_session
  const noun = template.key.startsWith('strip') ? 'strips' : 'prints'
  return {
    template_key: template.key,
    layout_label: layoutLabel(template),
    captures: template.captures_per_session,
    output_label: outputs > 1 ? `${outputs} ${noun}` : null,
  }
}

function byLibraryOrder(a: Frame, b: Frame): number {
  // The server's order: built-in frames first, then names (code-point order, like SQLite).
  if (a.builtin !== b.builtin) return a.builtin ? -1 : 1
  return a.name < b.name ? -1 : a.name > b.name ? 1 : 0
}

/**
 * The valid frames of these photo sizes, as the booth offers them: sizes in the given order,
 * then built-in frames first and names A-Z. Frames of unknown layouts are left out.
 */
export function framesForSizes(layouts: string[], frames: Frame[], templates: TemplateSummary[]): Frame[] {
  return layouts.flatMap((key) =>
    templates.some((t) => t.key === key)
      ? frames.filter((f) => f.template_key === key && f.status === 'valid').sort(byLibraryOrder)
      : [],
  )
}

/** What participants see for these sizes, in the participant gallery's shape. */
export function galleryFrames(
  layouts: string[],
  frames: Frame[],
  templates: TemplateSummary[],
  previewUrl: (frame: Frame) => string,
): GalleryFrame[] {
  return framesForSizes(layouts, frames, templates).map((frame) => {
    const template = templates.find((t) => t.key === frame.template_key) as TemplateSummary
    return { id: frame.id, name: frame.name, previewUrl: previewUrl(frame), plan: planFromTemplate(template) }
  })
}

/** Chosen sizes that actually have at least one valid frame (what the booth can offer). */
export function offeredLayouts(layouts: string[], frames: Frame[], templates: TemplateSummary[]): string[] {
  return layouts.filter((key) => framesForSizes([key], frames, templates).length > 0)
}

/** Names for a list of layouts, with every Christmas layout shown once as "Christmas". */
export function groupedLayoutNames(keys: string[], name: (key: string) => string): string[] {
  const names: string[] = []
  for (const key of keys) {
    const label = isThemeLayout(key) ? THEME_GROUP_LABEL : name(key)
    if (!names.includes(label)) names.push(label)
  }
  return names
}
