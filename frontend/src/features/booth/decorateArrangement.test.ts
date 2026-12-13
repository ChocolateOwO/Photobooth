import { describe, expect, it } from 'vitest'

import { arrangement, sideTools, together } from './decorateArrangement'

const portraitTv = { width: 1080, height: 1500 }
const landscapePc = { width: 1600, height: 760 }
const strip = { width: 600, height: 1800 } // 2x6
const print4x6 = { width: 1200, height: 1800 }
const squat = { width: 1500, height: 1200 } // wider than tall
const wide = { width: 1800, height: 900 }

describe('where the decorating tools go', () => {
  it('puts a tall strip on the left and the tools on its right, even on a portrait TV', () => {
    expect(arrangement([strip], portraitTv)).toBe('side')
    expect(arrangement([strip], landscapePc)).toBe('side')
  })

  it('puts a squat or wide frame on top and the tools below on a portrait TV', () => {
    expect(arrangement([squat], portraitTv)).toBe('stack')
    expect(arrangement([wide], portraitTv)).toBe('stack')
  })

  it('keeps the tools beside a tall photo on a landscape computer', () => {
    expect(arrangement([print4x6], landscapePc)).toBe('side')
  })

  it('always puts the tools under a landscape frame, on every screen', () => {
    expect(arrangement([squat], landscapePc)).toBe('stack')
    expect(arrangement([wide], landscapePc)).toBe('stack')
    expect(arrangement([wide], portraitTv)).toBe('stack')
  })

  it('treats two strips shown together as one picture', () => {
    expect(together([strip, strip])).toEqual({ width: 1200, height: 1800 })
  })

  it('falls back to the screen shape before sizes are known', () => {
    expect(arrangement([], portraitTv)).toBe('stack')
    expect(arrangement([], landscapePc)).toBe('side')
  })

  it('gives the tools beside the photos the width the photos leave, with 2 to 4 choices a row', () => {
    // One strip at full height leaves most of the portrait TV: the tools take up to 45 %.
    expect(sideTools([strip], portraitTv)).toEqual({ width: 486, columns: 4, filterColumns: 4 })
    // Two strips need most of the width: the tools keep their usual share.
    expect(sideTools([strip, strip], portraitTv)).toEqual({ width: 194, columns: 3, filterColumns: 2 })
    // A 3x4 print on the 4K portrait booth (its layout size): the narrowest tools, still 3
    // stickers a row, and 2 filters so their names fit.
    expect(sideTools([{ width: 900, height: 1200 }], { width: 544, height: 658 })).toEqual({
      width: 160,
      columns: 3,
      filterColumns: 2,
    })
  })
})
