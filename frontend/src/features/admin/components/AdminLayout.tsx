import { useState, type ReactNode } from 'react'
import { Link, useLocation } from 'react-router'
import { useImmersive } from '../../../shared/ui/immersive'
import { StudioMark } from '../../../shared/ui/StudioArtwork'
import { useStudioBrand } from '../../../shared/ui/studioBrand'
import styles from './AdminLayout.module.css'

const menu = [
  { path:'/admin/overview', label:'Overview', thai:'ภาพรวม', mark:'◈', group:'YOUR STUDIO' },
  { path:'/admin', label:'Event Profiles', thai:'จัดการงานและธีม', mark:'✦' },
  { path:'/admin/frames', label:'Frames', thai:'กรอบรูป', mark:'▧' },
  { path:'/admin/test', label:'Test booth', thai:'ทดสอบถ่ายรูป', mark:'◎' },
  { path:'/admin/history', label:'History', thai:'รูปและประวัติ', mark:'▤', group:'INSIGHTS' },
  { path:'/admin/statistics', label:'Statistics', thai:'สถิติการใช้งาน', mark:'▥' },
  { path:'/admin/activity', label:'Activity log', thai:'บันทึกกิจกรรม', mark:'≡' },
  { path:'/admin/camera', label:'Camera and guest devices', thai:'กล้องและอุปกรณ์ผู้ร่วมงาน', mark:'◉', group:'SETTINGS' },
  { path:'/admin/retention', label:'Retention', thai:'การเก็บรักษารูป', mark:'◷' },
  { path:'/admin/system', label:'System', thai:'ระบบและอุปกรณ์', mark:'⚙' },
]
export function AdminLayout({ username, onLogout, children }: {
  username:string|null; onLogout:()=>Promise<void>; children:ReactNode
}) {
  const [signingOut,setSigningOut] = useState(false)
  const brand = useStudioBrand()
  const [logoutFailed,setLogoutFailed] = useState(false)
  const immersive = useImmersive()
  const { pathname } = useLocation()
  const active = (path:string) => path === '/admin' ? pathname === '/admin' || pathname.startsWith('/admin/profiles/') : pathname === path
  const current = menu.find(item=>active(item.path))
  const handleLogout = async () => {
    setSigningOut(true); setLogoutFailed(false)
    try { await onLogout() } catch { setLogoutFailed(true) } finally { setSigningOut(false) }
  }
  return <div className={styles.layout} data-admin-shell="" data-immersive={immersive?'':undefined}>
    {!immersive && <>
      <aside className={styles.sidebar}>
        <Link to="/admin/overview" className={styles.brand} aria-label={`${brand.name} overview`}><span className={styles.brandMark}><StudioMark /></span><span>{brand.name}<span className={styles.brandSmall}>{`${brand.tagline} STUDIO`.trim()}</span></span></Link>
        <nav className={styles.nav} aria-label="Admin navigation">
          {menu.map(item=><div key={item.path}>
            {item.group && <p className={styles.group}>{item.group}</p>}
            <Link to={item.path} className={styles.navLink} aria-label={item.label} aria-current={active(item.path)?'page':undefined}><span className={styles.navIcon} aria-hidden="true">{item.mark}</span><span><strong>{item.thai}</strong><small>{item.label}</small></span></Link>
          </div>)}
        </nav>
        <a href="/help/index.html" target="_blank" rel="noreferrer" className={styles.help} aria-label="Help">คู่มือการใช้งาน <span aria-hidden="true">↗</span></a>
        <div className={styles.userSection}><span className={styles.avatar} aria-hidden="true">{(username||'A').slice(0,1).toUpperCase()}</span><div><strong>Signed in as {username??''}</strong><small>Studio administrator</small></div><button type="button" aria-label={logoutFailed?'Try sign out again':'Sign out'} disabled={signingOut} onClick={()=>{void handleLogout()}} className={styles.signOutButton}>↗</button></div>
      </aside>
      <header className={styles.header}><div><span className={styles.breadcrumb}>STUDIO / </span><span>{current?.thai||'จัดการงาน'}</span></div><Link to="/booth" className={styles.openBooth}>เปิดหน้าถ่ายรูป <span aria-hidden="true">↗</span></Link></header>
    </>}
    <main className={styles.main}>{logoutFailed?<div role="alert" className={styles.logoutAlert}>Sign-out did not finish, so this admin session may still be active. Check the kiosk server, then press Try sign out again.</div>:children}</main>
  </div>
}
