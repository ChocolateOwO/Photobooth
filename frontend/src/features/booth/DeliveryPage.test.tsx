import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { act, fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { MemoryRouter, Route, Routes } from 'react-router'

import { ApiClientProvider } from '../../shared/api/ApiClientContext'
import {
  createApiClient,
  type BoothSessionState,
  type DeliveryLink,
  type FrameMenu,
} from '../../shared/api/client'
import { DeliveryPage } from './DeliveryPage'
import { LEAVE_DEADLINE_MS } from './kiosk'

/**
 * The end of a visit: the finished photos (made when the guest confirmed their decorations)
 * beside the take-home QR code; back to the start when the guest is done or walks away. This
 * screen never makes photos: a visit still decorating goes back to decorating.
 */

const SESSION_ID = '33333333-3333-4333-8333-333333333333'
const URL = 'http://192.168.1.20:8113/d/' + 'T'.repeat(43)

const DELIVERED_OUTPUTS: NonNullable<BoothSessionState['outputs']> = [
  { id: 'out-1', output_index: 1, width: 600, height: 1800, version: 'v1' },
  { id: 'out-2', output_index: 2, width: 600, height: 1800, version: 'v2' },
]

function visit(overrides: Partial<BoothSessionState> = {}): BoothSessionState {
  return {
    id: SESSION_ID,
    is_test: false,
    state: 'delivered',
    state_version: 5,
    countdown_seconds: 3,
    mirror: true,
    retake_mode: 'per_photo',
    retakes_per_photo: 4,
    retake_limit: 'per_photo',
    shot_advance: 'auto',
    decorate_seconds: 180,
    inactivity_timeout_s: 60,
    expected_captures: 6,
    taken: 6,
    template_key: 'strip_2x6',
    layout_label: '2×6',
    frame_id: 'fs',
    shots: [],
    outputs: DELIVERED_OUTPUTS,
    ...overrides,
  }
}

const LINK: DeliveryLink = {
  url: URL,
  expires_at: '2026-10-07T07:00:00Z',
  qr_svg: '<svg xmlns="http://www.w3.org/2000/svg" class="qr"><title>QR code</title></svg>',
}

const MENU: FrameMenu = {
  frames: [],
  layouts: [],
  allow_surprise_me: false,
  theme: { background: '#101418', heading: '#FFFFFF', primary_bg: '#AA3311', primary_text: '#FFFFFF' },
  start_screen: { start_button_text: 'Start', logo_url: null, background_url: null },
  countdown_seconds: 3,
  footer: { mode: 'none', text: '', image_url: null, height_pct: 10 },
}

function json(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } })
}

interface Booth {
  renders: number
  links: number
  gaveUp: number
  current: BoothSessionState
}

function server(start: BoothSessionState, failLink = false): {
  booth: Booth
  fetcher: (path: string, init?: RequestInit) => Promise<Response>
} {
  const booth: Booth = { renders: 0, links: 0, gaveUp: 0, current: start }
  const fetcher = async (path: string): Promise<Response> => {
    if (path === '/api/booth/frames') return json(MENU)
    if (path === '/api/booth/sessions/current') return json(booth.current)
    if (path.endsWith('/render')) {
      booth.renders += 1
      return json({ detail: 'this screen never makes photos' }, 500)
    }
    if (path.endsWith('/delivery')) {
      booth.links += 1
      if (failLink) return json({ detail: 'the finished photos are not ready yet' }, 409)
      return json(LINK)
    }
    if (path.endsWith('/give-up')) {
      booth.gaveUp += 1
      booth.current = { ...booth.current, state: 'completed' }
      return json(booth.current)
    }
    return json({ detail: `unexpected ${path}` }, 500)
  }
  return { booth, fetcher }
}

function renderDone(fetcher: (path: string, init?: RequestInit) => Promise<Response>): void {
  const keys = { get: () => 'k'.repeat(43), set: () => undefined, clear: () => undefined }
  render(
    <QueryClientProvider client={new QueryClient()}>
      <ApiClientProvider client={createApiClient(fetcher, keys)}>
        <MemoryRouter initialEntries={['/booth/done']}>
          <Routes>
            <Route path="/booth/done" element={<DeliveryPage />} />
            <Route path="/booth/capture" element={<p>the camera screen</p>} />
            <Route path="/booth/decorate" element={<p>the decorate screen</p>} />
            <Route path="/booth" element={<p>the start screen</p>} />
          </Routes>
        </MemoryRouter>
      </ApiClientProvider>
    </QueryClientProvider>,
  )
}

beforeEach(() => {
  vi.useFakeTimers({ shouldAdvanceTime: true })
})

afterEach(() => {
  vi.useRealTimers()
})

describe('DeliveryPage (the finished photos)', () => {
  it('shows the finished photos beside the take-home QR code', async () => {
    const { booth, fetcher } = server(visit())
    renderDone(fetcher)
    expect(screen.getByTestId('booth-shell')).toBeInTheDocument()

    const photos = await screen.findByTestId('finished-photos')
    expect(within(photos).getAllByRole('img').map((img) => img.getAttribute('src'))).toEqual([
      `/api/booth/sessions/${SESSION_ID}/outputs/out-1.jpg?v=v1`,
      `/api/booth/sessions/${SESSION_ID}/outputs/out-2.jpg?v=v2`,
    ])
    expect(booth.renders).toBe(0)
    expect(booth.links).toBe(1)

    const qr = screen.getByTestId('delivery-qr')
    expect(qr.getAttribute('src')).toBe(
      `data:image/svg+xml;charset=utf-8,${encodeURIComponent(LINK.qr_svg)}`,
    )
    expect(screen.getByTestId('delivery-url')).toHaveTextContent(URL)
    expect(screen.getByText(/same Wi-Fi as the booth/)).toBeInTheDocument()
    expect(screen.getByText(/The link works until/)).toBeInTheDocument()
  })

  it('sends a visit that is still decorating back to decorating, making nothing', async () => {
    const { booth, fetcher } = server(visit({ state: 'reviewing', outputs: [] }))
    renderDone(fetcher)
    expect(await screen.findByText('the decorate screen')).toBeInTheDocument()
    expect(booth.renders).toBe(0)
    expect(booth.links).toBe(0)
  })

  it('keeps all five downloads available after a Drive error and shows the folder after retry', async () => {
    const { fetcher } = server(visit({
      expected_captures: 3,
      taken: 3,
      shots: [1, 2, 3].map((shot_index) => ({
        shot_index, attempt_no: 1, done: true, capture_id: `capture-${shot_index}`,
      })),
      outputs: DELIVERED_OUTPUTS.slice(0, 1),
    }))
    const driveUrl = 'https://drive.google.com/drive/folders/this-visit'
    let attempts = 0
    renderDone((path) => {
      if (!path.endsWith('/delivery')) return fetcher(path)
      attempts += 1
      return Promise.resolve(attempts === 1
        ? json({ detail: 'Drive unavailable' }, 503)
        : json({ ...LINK, url: driveUrl, expires_at: null }))
    })
    expect(await screen.findByRole('alert')).toHaveTextContent('Google Drive')
    const downloads = within(screen.getByRole('navigation', { name: 'ดาวน์โหลดรูป' }))
    expect(downloads.getAllByRole('link').map((link) => link.getAttribute('download'))).toEqual([
      'photo-1.jpg', 'photo-2.jpg', 'photo-3.jpg', 'framed-1.jpg', 'animation.gif',
    ])
    await userEvent.click(screen.getByRole('button', { name: 'ลองอัปโหลดอีกครั้ง' }))
    expect(await screen.findByTestId('delivery-url')).toHaveAttribute('href', driveUrl)
    expect(screen.getByRole('link', { name: 'บันทึก QR' })).toHaveAttribute('download', 'photobooth-qr.svg')
    expect(attempts).toBe(2)
  })

  it('says so when the photos can not be shown, and starts over', async () => {
    const { booth, fetcher } = server(visit(), true)
    renderDone(fetcher)
    expect(await screen.findByRole('alert')).toHaveTextContent('could not be shown')
    await userEvent.click(screen.getByRole('button', { name: 'Start over' }))
    expect(await screen.findByText('the start screen')).toBeInTheDocument()
    expect(booth.gaveUp).toBe(1) // the visit it knew about is closed, not left behind
  })

  it('leaves a failure screen by itself when nobody is there (P8-006)', async () => {
    const { booth, fetcher } = server(visit({ inactivity_timeout_s: 30 }), true)
    renderDone(fetcher)
    expect(await screen.findByRole('alert')).toHaveTextContent('could not be shown')
    await act(async () => {
      vi.advanceTimersByTime(31_000)
    })
    expect(await screen.findByText('the start screen')).toBeInTheDocument()
    await waitFor(() => expect(booth.gaveUp).toBe(1))
  })
  it('Done ends the visit and the booth is ready for the next guest', async () => {
    const { booth, fetcher } = server(visit())
    renderDone(fetcher)
    await screen.findByTestId('finished-photos')
    await userEvent.click(screen.getByRole('button', { name: 'Done' }))
    // A guest who taps Done by mistake is asked first; "Not yet" keeps the QR code on screen.
    await userEvent.click(await screen.findByRole('button', { name: 'Not yet' }))
    expect(screen.getByTestId('delivery-qr')).toBeInTheDocument()
    expect(booth.gaveUp).toBe(0)
    await userEvent.click(screen.getByRole('button', { name: 'Done' }))
    await userEvent.click(await screen.findByRole('button', { name: "Yes, I'm done" }))
    expect(await screen.findByText('the start screen')).toBeInTheDocument()
    expect(booth.gaveUp).toBe(1)
  })

  it('Done gets the guest to the start even when the server never answers, and asks once (P12-R1)', async () => {
    const { fetcher } = server(visit())
    let gaveUp = 0
    renderDone(async (path, init) => {
      if (path.endsWith('/give-up')) {
        gaveUp += 1
        return new Promise<Response>(() => undefined) // taken, never answered
      }
      return fetcher(path, init)
    })
    await screen.findByTestId('finished-photos')
    fireEvent.click(screen.getByRole('button', { name: 'Done' }))
    const yes = await screen.findByRole('button', { name: "Yes, I'm done" })
    act(() => {
      fireEvent.click(yes)
      fireEvent.click(yes) // the second tap, in the same frame
    })
    await act(async () => {
      vi.advanceTimersByTime(LEAVE_DEADLINE_MS + 100)
    })
    expect(await screen.findByText('the start screen')).toBeInTheDocument()
    expect(gaveUp).toBe(1)
  })

  it('goes back to the start by itself when nobody is there any more', async () => {
    const { booth, fetcher } = server(visit({ inactivity_timeout_s: 30 }))
    renderDone(fetcher)
    await screen.findByTestId('finished-photos')
    await act(async () => {
      vi.advanceTimersByTime(31_000)
    })
    expect(await screen.findByText('the start screen')).toBeInTheDocument()
    await waitFor(() => expect(booth.gaveUp).toBe(1))
  })

  it('sends a visit that is still taking photos back to the camera', async () => {
    const { booth, fetcher } = server(visit({ state: 'capturing', taken: 3 }))
    renderDone(fetcher)
    expect(await screen.findByText('the camera screen')).toBeInTheDocument()
    expect(booth.renders).toBe(0)
  })

  it('wears the event theme', async () => {
    const { fetcher } = server(visit())
    renderDone(fetcher)
    await screen.findByTestId('finished-photos')
    const themed = screen.getByRole('group', { name: 'Your photos' })
    expect(themed.style.getPropertyValue('--ev-primary-bg')).toBe('#AA3311')
  })
})
