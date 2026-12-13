import { Link } from 'react-router'
import { StudioArtwork } from '../../../shared/ui/StudioArtwork'
import { useFrames, useProfiles } from '../api/hooks'
import styles from './OverviewPage.module.css'

export function OverviewPage() {
  const profiles=useProfiles(), frames=useFrames()
  const active=profiles.data?.find(profile=>profile.is_active)
  return <div className={styles.page}>
    <div className={styles.heading}><div><p className={styles.eyebrow}>A PLACE FOR GOOD MEMORIES</p><h1>วันนี้ จะเก็บความทรงจำอะไรดี?</h1><p>เตรียมสตูดิโอให้พร้อม แล้วปล่อยให้รอยยิ้มทำหน้าที่ของมัน</p></div><Link to="/admin/profiles/new" className={styles.action}>+ สร้างงานใหม่</Link></div>
    <section className={styles.hero}><div><span className={styles.pill}>{active?'✦ งานที่กำลังใช้งาน':'✦ YOUR NEXT LITTLE CELEBRATION'}</span><h2>{active?.settings.name || 'ทุกงาน มีเรื่องราวของตัวเอง'}</h2><p>{active?'ธีมและกรอบที่เลือกไว้พร้อมสำหรับหน้าถ่ายรูป ปรับรายละเอียดหรือทดสอบก่อนเปิดให้ผู้ร่วมงานได้เลย':'เริ่มจากสร้างงาน เลือกธีมและกรอบที่เข้ากัน แล้วทดสอบกล้องก่อนให้ผู้ร่วมงานเริ่มถ่ายรูป'}</p><div className={styles.heroActions}><Link to={active?`/admin/profiles/${active.id}`:'/admin/profiles/new'} className={styles.action}>{active?'ปรับแต่งงานนี้':'เริ่มเตรียมงานแรก'} <span aria-hidden="true">↗</span></Link><Link to="/admin/test" className={styles.quiet}>ทดสอบถ่ายรูป →</Link></div></div><StudioArtwork className={styles.art} /></section>
    <section className={styles.stats} aria-label="Studio summary"><Link to="/admin"><small>EVENT PROFILES</small><strong>{profiles.data?profiles.data.length:'—'}<span>งานที่บันทึกไว้</span></strong><span>จัดการงานและธีม →</span></Link><Link to="/admin/frames"><small>FRAME COLLECTION</small><strong>{frames.data?frames.data.length:'—'}<span>กรอบรูปในคลัง</span></strong><span>เปิดคลังกรอบรูป →</span></Link><Link to="/admin/history"><small>YOUR LITTLE MEMORIES</small><strong className={styles.textStat}>คลังรูป<span>และประวัติการใช้งาน</span></strong><span>ดูรูปและรายละเอียด →</span></Link></section>
    {(profiles.error||frames.error)&&<p role="alert" className={styles.error}>ยังโหลดข้อมูลบางส่วนไม่ได้ ลองเปิดหน้างานหรือคลังกรอบรูปอีกครั้งเพื่อตรวจสอบการเชื่อมต่อ</p>}
    <div className={styles.sectionTitle}><div><p className={styles.eyebrow}>A FEW LITTLE STEPS</p><h2>พร้อมใช้งาน ใน 3 ขั้นตอน</h2></div><span>เตรียมครั้งเดียว ใช้ได้ตลอดงาน</span></div>
    <section className={styles.steps} aria-label="Prepare your event">{([
      ['/admin','01','เลือกงานและธีม','ชื่อ โลโก้ สี และหน้าตาของงาน จัดให้เป็นสไตล์ของคุณ'],
      ['/admin/frames','02','เตรียมกรอบรูป','เลือกจากคลังเดิม หรือเพิ่มกรอบที่ออกแบบสำหรับงานนี้'],
      ['/admin/test','03','ทดลอง แล้วเริ่มงาน','เช็กกล้อง ลองถ่ายจริง แล้วเปิดหน้าถ่ายรูปให้ผู้ร่วมงาน'],
    ] as const).map(([path,n,title,description])=><Link key={path} to={path} className={styles.step}><span>{n}</span><h3>{title}</h3><p>{description}</p><b aria-hidden="true">↗</b></Link>)}</section>
  </div>
}
