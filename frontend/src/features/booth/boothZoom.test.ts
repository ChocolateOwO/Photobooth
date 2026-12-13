import { describe, expect, it } from 'vitest'

import { boothZoom, isTallKiosk } from './boothZoom'

describe('boothZoom', () => {
  it('lays a tall kiosk out like a large phone, 600 pixels wide', () => {
    expect(boothZoom(2160, 3840)).toBe(3.6) // 4K on its side
    expect(boothZoom(1080, 1920)).toBe(1.8) // full HD on its side
  })

  it('keeps the booth as it is on every other screen, 4K landscape included', () => {
    expect(boothZoom(3840, 2160)).toBe(1)
    expect(boothZoom(2560, 1440)).toBe(1)
    expect(boothZoom(1920, 1080)).toBe(1)
    expect(boothZoom(1280, 800)).toBe(1)
    expect(boothZoom(390, 844)).toBe(1)
    expect(boothZoom(768, 1024)).toBe(1)
  })
})

describe('isTallKiosk', () => {
  it('is a large screen on its side, not a phone, tablet or landscape screen', () => {
    expect(isTallKiosk(2160, 3840)).toBe(true)
    expect(isTallKiosk(1080, 1920)).toBe(true)
    expect(isTallKiosk(390, 844)).toBe(false)
    expect(isTallKiosk(768, 1024)).toBe(false)
    expect(isTallKiosk(1600, 2000)).toBe(false)
    expect(isTallKiosk(3840, 2160)).toBe(false)
  })
})
