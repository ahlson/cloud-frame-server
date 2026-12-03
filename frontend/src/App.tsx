import { useEffect, useState } from 'react'
import { Routes, Route, NavLink, Navigate, useNavigate } from 'react-router-dom'
import { getToken, clearToken, api, post, del } from './api'
import { Dashboard, Photos, Albums, Devices, DeviceDetail, Playback, Settings } from './pages/Pages'

function Login() {
  const nav = useNavigate()
  const [username, setU] = useState('admin')
  const [password, setP] = useState('')
  const [err, setErr] = useState('')
  const [busy, setBusy] = useState(false)
  async function submit(e: React.FormEvent) {
    e.preventDefault(); setBusy(true); setErr('')
    try {
      const r = await post('/api/admin/auth/login', { username, password })
      localStorage.setItem('frame-admin-token', r.access_token)
      nav('/')
    } catch (e: any) { setErr(e.message) } finally { setBusy(false) }
  }
  return <div className="login-wrap"><form className="login-box" onSubmit={submit}>
    <h1>云端电子相框</h1>
    <p style={{color:'var(--muted)',marginBottom:20}}>管理后台登录 · 真实 ESP32-S3 设备</p>
    <label>用户名</label><input value={username} onChange={e=>setU(e.target.value)} />
    <label>密码</label><input type="password" value={password} onChange={e=>setP(e.target.value)} />
    {err && <div className="msg" style={{color:'var(--danger)'}}>{err}</div>}
    <button style={{width:'100%',marginTop:20}} disabled={busy}>{busy?'登录中…':'登录'}</button>
  </form></div>
}

function Layout({ children }: { children: React.ReactNode }) {
  const nav = useNavigate()
  const links = [
    ['/', '仪表盘'], ['/photos', '照片管理'], ['/albums', '相册管理'],
    ['/devices', '设备管理'], ['/playback', '播放控制'], ['/settings', '系统设置'],
  ]
  return <div className="app">
    <aside className="sidebar">
      <h1>▣ 云端电子相框</h1>
      <nav>{links.map(([p,n]) => <NavLink key={p} to={p} end={p==='/'}>{n}</NavLink>)}</nav>
      <button className="ghost" style={{width:'100%',marginTop:24}} onClick={()=>{clearToken();nav('/login')}}>退出登录</button>
    </aside>
    <main className="main">{children}</main>
  </div>
}

function Protected({ children }: { children: React.ReactNode }) {
  return getToken() ? <Layout>{children}</Layout> : <Navigate to="/login" replace />
}

export default function App() {
  return <Routes>
    <Route path="/login" element={<Login />} />
    <Route path="/" element={<Protected><Dashboard /></Protected>} />
    <Route path="/photos" element={<Protected><Photos /></Protected>} />
    <Route path="/albums" element={<Protected><Albums /></Protected>} />
    <Route path="/devices" element={<Protected><Devices /></Protected>} />
    <Route path="/devices/:id" element={<Protected><DeviceDetail /></Protected>} />
    <Route path="/playback" element={<Protected><Playback /></Protected>} />
    <Route path="/settings" element={<Protected><Settings /></Protected>} />
    <Route path="*" element={<Navigate to="/" replace />} />
  </Routes>
}
