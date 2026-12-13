import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import { BoothFooter } from './BoothFooter'

describe('the client mark at the bottom of the booth', () => {
  it('writes the words exactly as the client does: "a Place on earth ."', () => {
    render(
      <BoothFooter
        footer={{ mode: 'text', text: 'a Place on earth .', image_url: null, height_pct: 10 }}
      />,
    )
    const footer = screen.getByTestId('booth-footer')
    expect(footer.style.getPropertyValue('--pb-footer-h')).toBe('10')
    expect(footer.textContent).toBe('a Place on earth .')
  })

  it('shows the uploaded picture, and never more than the band allows', () => {
    render(
      <BoothFooter
        footer={{ mode: 'image', text: '', image_url: '/api/booth/start/footer?v=1', height_pct: 40 }}
      />,
    )
    expect(screen.getByRole('img', { name: 'Event logo' })).toHaveAttribute(
      'src',
      '/api/booth/start/footer?v=1',
    )
    expect(screen.getByTestId('booth-footer').style.getPropertyValue('--pb-footer-h')).toBe('16')
  })

  it('shows nothing when the event chose nothing', () => {
    render(<BoothFooter footer={{ mode: 'none', text: 'x', image_url: null, height_pct: 10 }} />)
    expect(screen.queryByTestId('booth-footer')).toBeNull()
  })
})
