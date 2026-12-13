import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { expect, it } from 'vitest'
import { FakeAdminServer } from '../testing/fakeAdminServer'
import { renderAdmin } from '../testing/renderAdmin'

it('shows the actual active event and preserves the existing editor route', async () => {
  const server=new FakeAdminServer(); server.signedIn=true
  const profile=server.seedProfile({name:'Our café event'},{is_active:true})
  renderAdmin('/admin/overview',{server})
  expect(await screen.findByRole('heading',{name:'Our café event'})).toBeInTheDocument()
  expect(screen.getByRole('link',{name:/ปรับแต่งงานนี้/})).toHaveAttribute('href',`/admin/profiles/${profile.id}`)
  const nav=screen.getByRole('navigation',{name:'Admin navigation'})
  expect(within(nav).getByRole('link',{name:'Overview'})).toHaveAttribute('aria-current','page')
  await userEvent.click(within(nav).getByRole('link',{name:'Frames'}))
  expect(await screen.findByRole('heading',{name:'Frames'})).toBeInTheDocument()
})
it('explains how to prepare a new studio without pretending an event is active',async()=>{
  const server=new FakeAdminServer(); server.signedIn=true
  renderAdmin('/admin/overview',{server})
  expect(await screen.findByRole('link',{name:/เริ่มเตรียมงานแรก/})).toHaveAttribute('href','/admin/profiles/new')
  expect(screen.queryByText('✦ งานที่กำลังใช้งาน')).not.toBeInTheDocument()
  expect(screen.getByRole('link',{name:'History'})).toHaveAttribute('href','/admin/history')
})
