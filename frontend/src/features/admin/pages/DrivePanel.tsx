import { useState, type DragEvent } from 'react'

import { AdminApiError, type DriveStatus } from '../../../shared/api/adminClient'
import { useDriveChange, useDriveStatus, useProfiles } from '../api/hooks'
import { PillButton } from '../components/ui/Controls'
import { Modal } from '../components/ui/Modal'
import styles from './SystemPage.module.css'

/**
 * Google Drive: connect, change the account, and pick the folder each event saves to. It does
 * what CONNECT-GOOGLE-DRIVE.cmd did, with no files to move by hand.
 */

const CONSOLE = 'https://console.cloud.google.com'

const problem = (error: unknown): string =>
  error instanceof AdminApiError ? error.message : 'Something went wrong. Try again.'

function Waiting({ status }: { status: DriveStatus }) {
  return (
    <p className={styles.note} role="status">
      รอการอนุญาตจาก Google · Waiting for Google. Finish in the browser window that opened
      {status.login_url && (
        <>
          , or{' '}
          <a href={status.login_url} target="_blank" rel="noreferrer">
            open the sign-in page
          </a>
        </>
      )}
      .
    </p>
  )
}

function Guide() {
  const link = (path: string, text: string) => (
    <a href={`${CONSOLE}${path}`} target="_blank" rel="noreferrer">
      {text}
    </a>
  )
  return (
    <details>
      <summary>ยังไม่มีไฟล์กุญแจ · I don't have the key file yet</summary>
      <ol>
        <li>
          เปิดใช้ · Enable {link('/apis/library/drive.googleapis.com', 'Drive API')} and{' '}
          {link('/apis/library/picker.googleapis.com', 'Picker API')}
        </li>
        <li>
          ตั้งชื่อแอป เลือก External · Fill in {link('/auth/branding', 'Branding')}
        </li>
        <li>
          เพิ่มอีเมลของคุณ · Add your email in {link('/auth/audience', 'Test users')} (press
          "Publish app" there to stay signed in for more than 7 days)
        </li>
        <li>
          สร้างแบบ Desktop app แล้วดาวน์โหลด JSON · {link('/auth/clients', 'Create client')} →
          Desktop app → download the JSON
        </li>
      </ol>
    </details>
  )
}

function ConnectDialog({ saved, onClose }: { saved: boolean; onClose: () => void }) {
  const [key, setKey] = useState('')
  const [folder, setFolder] = useState('')
  const connect = useDriveChange<null>((api) => api.connectDrive(key, folder))
  const read = async (file: File | undefined) => {
    if (file) setKey(await file.text())
  }
  const drop = (e: DragEvent) => {
    e.preventDefault()
    void read(e.dataTransfer.files[0])
  }
  return (
    <Modal title="Connect Google Drive" onClose={onClose}>
      <div
        className={styles.form}
        onDragOver={(e) => e.preventDefault()}
        onDrop={drop}
        data-testid="drive-drop"
      >
        <label>
          ไฟล์กุญแจ (เลือกหรือลากมาวาง) · Key file from Google (choose or drop it here)
          <input
            type="file"
            accept=".json,application/json"
            onChange={(e) => void read(e.target.files?.[0])}
          />
        </label>
        <label>
          หรือวางข้อความในไฟล์ · …or paste its contents
          <textarea rows={3} value={key} onChange={(e) => setKey(e.target.value)} />
        </label>
        {saved && !key && (
          <p className={styles.note}>
            มีไฟล์กุญแจอยู่แล้ว · A key file is already saved. Just press Connect.
          </p>
        )}
        <label>
          ลิงก์โฟลเดอร์ (ไม่ใส่ก็ได้) · Drive folder link (optional)
          <input
            type="url"
            placeholder="https://drive.google.com/drive/folders/…"
            value={folder}
            onChange={(e) => setFolder(e.target.value)}
          />
        </label>
        <Guide />
        {connect.isError && (
          <p role="alert" className={styles.error}>
            {problem(connect.error)}
          </p>
        )}
        <PillButton
          onClick={() => connect.mutate(null, { onSuccess: onClose })}
          disabled={connect.isPending || (!key && !saved)}
        >
          เชื่อมต่อ · Connect
        </PillButton>
      </div>
    </Modal>
  )
}

function EventFolder({ id, name, url }: { id: string; name: string; url: string | undefined }) {
  const [link, setLink] = useState('')
  const save = useDriveChange<string>((api, folderUrl) => api.setDriveEventFolder(id, folderUrl))
  return (
    <div className={styles.eventFolder} role="group" aria-label={name}>
      <strong>{name}</strong>
      {url ? (
        <a href={url} target="_blank" rel="noreferrer">
          โฟลเดอร์ของงานนี้ · This event's folder
        </a>
      ) : (
        <span className={styles.note}>โฟลเดอร์หลัก · Main folder</span>
      )}
      <input
        type="url"
        aria-label={`Drive folder link for ${name}`}
        placeholder="https://drive.google.com/drive/folders/…"
        value={link}
        onChange={(e) => setLink(e.target.value)}
      />
      <PillButton onClick={() => save.mutate(link)} disabled={!link || save.isPending}>
        ใช้โฟลเดอร์นี้ · Use
      </PillButton>
      {url && (
        <PillButton onClick={() => save.mutate('')} disabled={save.isPending}>
          กลับไปโฟลเดอร์หลัก · Use main
        </PillButton>
      )}
      {save.isError && (
        <p role="alert" className={styles.error}>
          {problem(save.error)}
        </p>
      )}
    </div>
  )
}

function EventFolders({ status }: { status: DriveStatus }) {
  const events = useProfiles()
  if (!events.data?.length) return null
  return (
    <>
      <h3>แยกโฟลเดอร์ตามงาน · A folder for each event</h3>
      <p className={styles.note}>
        วางลิงก์โฟลเดอร์ แล้วเลือกโฟลเดอร์เดียวกันในหน้า Google ด้วยบัญชีเดิม · Paste a folder
        link, then pick that same folder on Google's page with the same account.
      </p>
      {events.data.map((event) => (
        <EventFolder
          key={event.id}
          id={event.id}
          name={event.settings.title}
          url={status.event_folders[event.id]}
        />
      ))}
    </>
  )
}

export function DrivePanel() {
  const drive = useDriveStatus()
  const [dialog, setDialog] = useState(false)
  const disconnect = useDriveChange<null>((api) => api.disconnectDrive())
  const status = drive.data
  if (!status) return null
  const remove = (then?: () => void) => {
    if (window.confirm('ตัดการเชื่อมต่อบัญชีนี้? · Disconnect this Google account?'))
      disconnect.mutate(null, then ? { onSuccess: then } : {})
  }
  return (
    <section className={styles.panel} aria-label="Google Drive">
      <h2 className={styles.panelTitle}>Google Drive</h2>
      <p>
        {status.connected
          ? 'เชื่อมแล้ว · Connected. Guests get a QR to their own Drive folder.'
          : 'ยังไม่เชื่อม · Not connected. Guests get the Wi-Fi link.'}
      </p>
      {status.folder_url && (
        <a href={status.folder_url} target="_blank" rel="noreferrer">
          เปิดโฟลเดอร์หลัก · Open the main folder
        </a>
      )}
      {status.state === 'waiting' && <Waiting status={status} />}
      {status.error && (
        <p role="alert" className={styles.error}>
          {status.error}
        </p>
      )}
      <div className={styles.actions}>
        {status.connected ? (
          <>
            <PillButton onClick={() => remove(() => setDialog(true))}>
              เปลี่ยนบัญชี · Change account
            </PillButton>
            <PillButton onClick={() => remove()}>ตัดการเชื่อมต่อ · Disconnect</PillButton>
          </>
        ) : (
          <PillButton onClick={() => setDialog(true)} disabled={status.state === 'waiting'}>
            เชื่อม Google Drive · Connect Google Drive
          </PillButton>
        )}
      </div>
      {status.connected && <EventFolders status={status} />}
      {dialog && <ConnectDialog saved={status.client_saved} onClose={() => setDialog(false)} />}
    </section>
  )
}
