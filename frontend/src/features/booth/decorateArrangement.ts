/**
 * Where the decorating tools go: beside the photos ("side") or under them ("stack").
 *
 * Whichever gives the photos more room on this screen wins, so the layout follows both the
 * frame's shape and the device: a tall strip sits on the left with the tools on its right (also
 * on a portrait TV), and a landscape frame (wider than tall) always sits on top with the tools
 * below it, on every screen. A tall frame on a landscape computer keeps the tools beside it.
 */
export type Arrangement = 'side' | 'stack'

type Size = { width: number; height: number }

/** Share of the width the tools take when beside the photos (never narrower than this). */
export const SIDE_TOOLS_SHARE = 0.18
export const SIDE_TOOLS_MIN_PX = 160
/** Share of the height the tools take when under the photos. */
export const STACK_TOOLS_SHARE = 0.3

/** The photos shown together (side by side), as one picture. */
export function together(outputs: readonly Size[]): Size {
  return {
    width: outputs.reduce((sum, output) => sum + output.width, 0),
    height: outputs.reduce((most, output) => Math.max(most, output.height), 0),
  }
}

function scale(photo: Size, room: Size): number {
  return Math.min(room.width / photo.width, room.height / photo.height)
}

export function arrangement(outputs: readonly Size[], room: Size): Arrangement {
  const photo = together(outputs)
  if (photo.width <= 0 || photo.height <= 0 || room.width <= 0 || room.height <= 0) {
    return room.width >= room.height ? 'side' : 'stack'
  }
  // A landscape frame (wider than tall) always has the tools under it, on every screen.
  if (photo.width > photo.height) return 'stack'
  const tools = Math.max(SIDE_TOOLS_MIN_PX, room.width * SIDE_TOOLS_SHARE)
  const side = scale(photo, { width: room.width - tools, height: room.height })
  const stack = scale(photo, {
    width: room.width,
    height: room.height * (1 - STACK_TOOLS_SHARE),
  })
  return side >= stack ? 'side' : 'stack'
}

/** Most of the width the tools may take beside the photos. */
export const SIDE_TOOLS_MAX_SHARE = 0.45
/**
 * Narrowest a sticker or filter tile may get before the column holds one fewer a row, in layout
 * pixels (the booth is zoomed: on a 4K portrait screen 44 is about 175 screen pixels).
 */
export const TOOL_TILE_MIN_PX = 44
/** The tools' own padding (both sides) and the gap between tiles, as in the page's CSS. */
const TOOLS_PADDING_PX = 16
const TILE_GAP_PX = 6
/** A filter tile also holds its name ("Black & white"), so it needs more width than a sticker. */
export const FILTER_TILE_MIN_PX = 72
/** The gap between the photos and the tools (about the page's own gap). */
const SIDE_GAP_PX = 24

/**
 * Beside the photos the tools take what the photos leave: the photos keep the width they need at
 * the full height, and the tools get the rest (at least the usual share, at most 45 %). Their
 * stickers are then 2, 3 or 4 a row, as many as fit at a comfortable size, and the filters, which
 * also show their names, as many as fit with room for the name.
 */
export function sideTools(
  outputs: readonly Size[],
  room: Size,
): { width: number; columns: number; filterColumns: number } {
  const photo = together(outputs)
  const least = Math.max(SIDE_TOOLS_MIN_PX, room.width * SIDE_TOOLS_SHARE)
  const most = Math.max(least, room.width * SIDE_TOOLS_MAX_SHARE)
  const photoWidth =
    photo.width > 0 && photo.height > 0 ? (photo.width * room.height) / photo.height : room.width
  const width = Math.round(Math.min(most, Math.max(least, room.width - photoWidth - SIDE_GAP_PX)))
  const fit = (tile: number) =>
    Math.min(4, Math.max(2, Math.floor((width - TOOLS_PADDING_PX + TILE_GAP_PX) / (tile + TILE_GAP_PX))))
  return { width, columns: fit(TOOL_TILE_MIN_PX), filterColumns: fit(FILTER_TILE_MIN_PX) }
}
