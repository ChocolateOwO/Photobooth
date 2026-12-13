import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router'

import photoStrips from '../../assets/studio-photo-strips.webp'
import { useApiClient } from '../../shared/api/ApiClientContext'
import type { InstanceName } from '../../shared/config/instance'
import { StudioMark } from '../../shared/ui/StudioArtwork'
import { useStudioBrand } from '../../shared/ui/studioBrand'
import { HealthStatus } from './HealthStatus'
import { PairingStatus } from './PairingStatus'
import styles from './SystemHomePage.module.css'

function Version() {
  const api = useApiClient()
  const version = useQuery({ queryKey: ['system', 'version'], queryFn: api.version, retry: false })
  if (!version.data) return null
  const v = version.data
  return (
    <p data-testid="version" className={styles.version}>
      Version {v.app_version} · API {v.api_version} · database {v.schema_revision ?? 'unknown'} · code {v.git_commit?.slice(0, 12) ?? 'unknown'}
    </p>
  )
}

export function SystemHomePage({ instance }: { instance: InstanceName }) {
  const brand = useStudioBrand()
  return (
    <div className={styles.page} lang="th">
      <header className={styles.header}>
        <Link to="/" className={styles.brand}>
          <span className={styles.brandIcon}><StudioMark /></span>
          <span>{brand.name}{brand.tagline && <small>{brand.tagline}</small>}</span>
        </Link>
        <Link to="/admin" className={styles.adminLink}>
          หน้าจัดการ <span aria-hidden="true">↗</span>
        </Link>
      </header>
      <main className={styles.main}>
        <section className={styles.hero} aria-labelledby="home-title">
          <div className={styles.heroCopy}>
            <h1 id="home-title">เก็บรอยยิ้ม<span>ไว้ในรูปถ่าย</span></h1>
            <p className={styles.description}>ถ่ายเดี่ยว ถ่ายคู่ หรือชวนเพื่อนเข้ากล้อง แล้วเก็บรูปกลับไปด้วยกัน</p>
            <Link to="/booth" className={styles.startLink}>
              <StudioMark /> เริ่มถ่ายรูป <span aria-hidden="true">→</span>
            </Link>
          </div>
          <div className={styles.visual}>
            <img src={photoStrips} alt="" width="1120" height="1120" fetchPriority="high" />
          </div>
        </section>
        <ol className={styles.steps} aria-label="วิธีถ่ายรูป">
          <li><strong>เลือกกรอบ</strong><span>เลือกลายและขนาดที่ชอบ</span></li>
          <li><strong>ถ่ายและตกแต่ง</strong><span>เติมฟิลเตอร์หรือสติกเกอร์ได้</span></li>
          <li><strong>รับรูปผ่าน QR</strong><span>สแกนเพื่อดาวน์โหลดลงมือถือ</span></li>
        </ol>
        {instance === 'sandbox' && (
          <section className={styles.status} aria-label="สถานะเครื่อง">
            <div><h2>สถานะเครื่อง</h2><PairingStatus /><Version /></div>
            <HealthStatus expectedInstance={instance} />
          </section>
        )}
      </main>
    </div>
  )
}
