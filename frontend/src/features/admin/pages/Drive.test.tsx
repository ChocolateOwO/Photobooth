import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'

import { FakeAdminServer } from '../testing/fakeAdminServer'
import { renderAdmin } from '../testing/renderAdmin'

describe('Google Drive panel', () => {
  it('opens a dialog that takes the key file', async () => {
    const server = new FakeAdminServer()
    server.signedIn = true
    renderAdmin('/admin/system', { server })
    const panel = await screen.findByRole('region', { name: 'Google Drive' })
    await userEvent.click(within(panel).getByRole('button', { name: /Connect Google Drive/ }))
    const dialog = screen.getByRole('dialog', { name: 'Connect Google Drive' })
    const connect = within(dialog).getByRole('button', { name: /· Connect$/ })
    expect(connect).toBeDisabled()
    await userEvent.upload(
      within(dialog).getByLabelText(/Key file from Google/),
      new File(['{"installed":{}}'], 'client.json', { type: 'application/json' }),
    )
    expect(connect).toBeEnabled()
  })

  it('offers changing the account once connected', async () => {
    const server = new FakeAdminServer()
    server.signedIn = true
    server.driveStatus = { ...server.driveStatus, state: 'connected', connected: true }
    renderAdmin('/admin/system', { server })
    const panel = await screen.findByRole('region', { name: 'Google Drive' })
    expect(within(panel).getByRole('button', { name: /Change account/ })).toBeEnabled()
    expect(within(panel).getByRole('button', { name: /Disconnect/ })).toBeEnabled()
  })
})
