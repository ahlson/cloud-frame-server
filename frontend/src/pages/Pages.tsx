import { useEffect, useState } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import { api, post, del } from '../api'

const fmt = (v: any) => v ? new Date(v).toLocaleString('zh-CN') : '—'
const bytes = (n: number) => n > 1048576 ? (n/1048576).toFixed(1)+' MB' : (n/1024).toFixed(0)+' KB'

export function Dashboard() {
  const [d, setD] = useState<any>(null)
  const [err, setErr] = useState('')
  useEffect(() => { api('/api/admin/dashboard').then(setD).catch(e=>setErr(e.message)) }, [])
  return <div>
    <div className="topbar"><h2>仪表盘</h2><span style={{color:'var(--muted)'}}>系统概览</span></div>
    {err && <div className="msg" style={{color:'var(--danger)'}}>{err}</div>}
    {d && <>
      <div className="cards">
        <div className="card"><div className="num">{d.total_photos}</div><div className="label">照片总数</div></div>
        <div className="card"><div className="num">{d.total_albums}</div><div className="label">相册数量</div></div>
        <div className="card"><div className="num">{d.online_devices}/{d.total_devices}</div><div className="label">在线设备</div></div>
        <div className="card"><div className="num">{d.pending_commands}</div><div className="label">待执行指令</div></div>
        <div className="card"><div className="num">{bytes(d.storage_bytes||0)}</div><div className="label">照片占用</div></div>
      </div>
      <div className="panel">
        <h3 style={{marginBottom:10}}>快速开始</h3>
        <p style={{color:'var(--muted)',lineHeight:1.8}}>
          1. 在「设备管理」确认真实 ESP32-S3 已注册并在线。<br/>
          2. 在「照片管理」上传照片。<br/>
          3. 在「播放控制」向设备下发 SET_PHOTO / NEXT / PREVIOUS / PAUSE / RESUME 指令。<br/>
          4. 设备通过轮询获取指令、下载照片并上报执行结果。
        </p>
      </div>
    </>}
  </div>
}

export function Photos() {
  const [photos, setPhotos] = useState<any[]>([])
  const [albums, setAlbums] = useState<any[]>([])
  const [busy, setBusy] = useState(false)
  const [msg, setMsg] = useState('')
  const load = () => { api<any[]>('/api/admin/photos').then(setPhotos); api<any[]>('/api/admin/albums').then(setAlbums) }
  useEffect(() => { load() }, [])
  async function upload(e: React.ChangeEvent<HTMLInputElement>) {
    const files = Array.from(e.target.files || [])
    setBusy(true); setMsg('')
    for (const f of files) {
      const fd = new FormData(); fd.append('file', f)
      try { const r = await post('/api/admin/photos/upload', undefined); void r } catch {}
      try {
        const resp = await fetch('/api/admin/photos/upload', {
          method: 'POST',
          headers: { Authorization: `Bearer ${localStorage.getItem('frame-admin-token')}` },
          body: fd,
        })
        const j = await resp.json()
        if (!resp.ok) throw new Error(j.detail)
      } catch (err: any) { setMsg('上传失败: ' + err.message) }
    }
    setBusy(false); load(); e.target.value = ''
  }
  async function addTo(photoId: string, albumId: string) {
    if (!albumId) return
    await post(`/api/admin/albums/${albumId}/photos`, { photo_id: photoId }); load()
  }
  return <div>
    <div className="topbar"><h2>照片管理</h2>
      <label style={{margin:0}} className="row">{busy ? '上传中…' : ''}
        <input type="file" accept="image/*" multiple onChange={upload} style={{width:'auto',maxWidth:'260px'}} />
      </label>
    </div>
    {msg && <div className="msg" style={{color:'var(--danger)'}}>{msg}</div>}
    {photos.length === 0 ? <div className="panel msg">暂无照片，请上传 JPG / PNG / WebP / GIF（单张 ≤ 20MB）。</div> :
      <div className="grid">{photos.map(p => <div className="card" key={p.photo_id} style={{padding:10}}>
        <img className="thumb" src={p.thumbnail_url} alt={p.filename} />
        <div style={{fontSize:12,marginTop:8,overflow:'hidden',textOverflow:'ellipsis'}}>{p.filename}</div>
        <div className="row" style={{marginTop:8}}>
          <select defaultValue="" onChange={e=>addTo(p.photo_id,e.target.value)} style={{fontSize:12,padding:'5px'}}>
            <option value="">加入相册…</option>
            {albums.map(a=><option key={a.album_id} value={a.album_id}>{a.name}</option>)}
          </select>
          <button className="danger" style={{padding:'5px 9px',fontSize:12}} onClick={async()=>{await del('/api/admin/photos/'+p.photo_id);load()}}>删除</button>
        </div>
      </div>)}</div>}
  </div>
}

export function Albums() {
  const [albums, setAlbums] = useState<any[]>([])
  const [name, setName] = useState('')
  const [desc, setDesc] = useState('')
  const load = () => api<any[]>('/api/admin/albums').then(setAlbums)
  useEffect(() => { load() }, [])
  return <div>
    <div className="topbar"><h2>相册管理</h2></div>
    <div className="panel">
      <div className="row">
        <input placeholder="相册名称" value={name} onChange={e=>setName(e.target.value)} style={{maxWidth:260}} />
        <input placeholder="描述（可选）" value={desc} onChange={e=>setDesc(e.target.value)} style={{maxWidth:300}} />
        <button onClick={async()=>{if(!name)return;await post('/api/admin/albums',{name,description:desc});setName('');setDesc('');load()}}>创建相册</button>
      </div>
    </div>
    <div className="panel">
      {albums.length===0 ? <div className="msg">暂无相册。</div> : <table>
        <thead><tr><th>名称</th><th>描述</th><th>照片数</th><th>创建时间</th><th>删除</th></tr></thead>
        <tbody>{albums.map(a=><tr key={a.album_id}>
          <td>{a.name}</td><td>{a.description||'—'}</td><td>{a.photo_count}</td><td>{fmt(a.created_at)}</td>
          <td><button className="danger" onClick={async()=>{await del('/api/admin/albums/'+a.album_id);load()}}>删除</button></td>
        </tr>)}</tbody>
      </table>}
    </div>
  </div>
}

export function Devices() {
  const nav = useNavigate()
  const [devices, setDevices] = useState<any[]>([])
  const [id, setId] = useState('')
  const load = () => api<any[]>('/api/admin/devices').then(setDevices)
  useEffect(() => { load(); const t = setInterval(load, 10000); return () => clearInterval(t) }, [])
  return <div>
    <div className="topbar"><h2>设备管理</h2>
      <div className="row"><input placeholder="新设备 ID" value={id} onChange={e=>setId(e.target.value)} style={{maxWidth:220}} />
      <button className="ghost" onClick={async()=>{if(!id)return;await post('/api/device/register',{device_id:id,device_name:id,chip_model:'ESP32-S3',firmware_version:'1.0.0'});setId('');load()}}>预注册</button></div>
    </div>
    <div className="panel">
      {devices.length===0 ? <div className="msg">暂无设备。ESP32 上电后会自动注册。</div> : <table>
        <thead><tr><th>设备名称</th><th>设备 ID</th><th>状态</th><th>当前照片</th><th>RSSI</th><th>最后心跳</th><th>操作</th></tr></thead>
        <tbody>{devices.map(d=><tr key={d.device_id}>
          <td>{d.device_name}</td><td style={{fontSize:11}}>{d.device_id}</td>
          <td><span className={'badge '+(d.online?'online':'offline')}>{d.online?'在线':'离线'}</span></td>
          <td style={{fontSize:11}}>{d.current_photo_id?.slice(0,10)||'—'}</td>
          <td>{d.wifi_rssi ?? '—'}</td><td>{fmt(d.last_heartbeat)}</td>
          <td><button className="ghost" onClick={()=>nav('/devices/'+d.device_id)}>详情</button></td>
        </tr>)}</tbody>
      </table>}
    </div>
  </div>
}

export function DeviceDetail() {
  const { id } = useParams()
  const [data, setData] = useState<any>(null)
  useEffect(() => { api('/api/admin/devices/'+id).then(setData).catch(()=>{}) }, [id])
  if (!data) return <div className="msg">加载中…</div>
  const d = data.device
  return <div>
    <div className="topbar"><h2>设备详情</h2></div>
    <div className="cards">
      <div className="card"><div className="num">{d.online?'在线':'离线'}</div><div className="label">状态</div></div>
      <div className="card"><div className="num">{d.wifi_rssi??'—'}</div><div className="label">Wi-Fi RSSI</div></div>
      <div className="card"><div className="num">{bytes(d.free_heap||0)}</div><div className="label">可用内存</div></div>
      <div className="card"><div className="num">{Math.round((d.uptime||0)/60)} 分</div><div className="label">运行时间</div></div>
    </div>
    <div className="panel">
      <h3 style={{marginBottom:10}}>基本信息</h3>
      <p style={{color:'var(--muted)',lineHeight:2}}>
        设备 ID：{d.device_id}<br/>型号：{d.chip_model} · 固件 {d.firmware_version}<br/>
        MAC：{d.mac_address}<br/>当前照片：{d.current_photo_id||'—'}<br/>
        播放状态：{d.playback_status}<br/>最后心跳：{fmt(d.last_heartbeat)}
      </p>
    </div>
    <div className="panel"><h3 style={{marginBottom:10}}>最近指令</h3>
      {data.commands.length===0?<div className="msg">暂无指令记录。</div>:<table>
        <thead><tr><th>指令类型</th><th>状态</th><th>创建时间</th><th>完成时间</th><th>错误</th></tr></thead>
        <tbody>{data.commands.map((c:any)=><tr key={c.command_id}>
          <td>{c.command_type}</td><td>{c.status}</td><td>{fmt(c.created_at)}</td><td>{fmt(c.completed_at)}</td><td>{c.error_message||'—'}</td>
        </tr>)}</tbody>
      </table>}
    </div>
  </div>
}

export function Playback() {
  const [devices, setDevices] = useState<any[]>([])
  const [deviceId, setDeviceId] = useState('')
  const [photos, setPhotos] = useState<any[]>([])
  const [photoId, setPhotoId] = useState('')
  const [msg, setMsg] = useState('')
  useEffect(() => {
    api<any[]>('/api/admin/devices').then(d=>{setDevices(d);if(d.length&&!deviceId)setDeviceId(d[0].device_id)})
    api<any[]>('/api/admin/photos').then(p=>{setPhotos(p);if(p.length&&!photoId)setPhotoId(p[0].photo_id)})
  }, [])
  async function send(type: string) {
    setMsg('')
    if (!deviceId) { setMsg('请先选择设备'); return }
    if (type === 'SET_PHOTO' && !photoId) { setMsg('请先选择照片'); return }
    try {
      const r = await post('/api/admin/commands', { device_id: deviceId, command_type: type, photo_id: type==='SET_PHOTO'?photoId:undefined })
      setMsg(`指令已下发：${type} (${r.command_id})`)
    } catch (e:any) { setMsg('失败：'+e.message) }
  }
  return <div>
    <div className="topbar"><h2>播放控制</h2></div>
    <div className="panel">
      <label>目标设备</label>
      <select value={deviceId} onChange={e=>setDeviceId(e.target.value)}>
        <option value="">— 请选择 —</option>
        {devices.map(d=><option key={d.device_id} value={d.device_id}>{d.device_name} ({d.online?'在线':'离线'})</option>)}
      </select>
      <label>照片（用于 SET_PHOTO）</label>
      <select value={photoId} onChange={e=>setPhotoId(e.target.value)}>
        <option value="">— 请选择 —</option>
        {photos.map(p=><option key={p.photo_id} value={p.photo_id}>{p.filename}</option>)}
      </select>
      {msg && <div className="msg">{msg}</div>}
      <div className="row" style={{marginTop:18}}>
        <button onClick={()=>send('SET_PHOTO')}>切换到该照片</button>
        <button onClick={()=>send('NEXT')}>下一张</button>
        <button onClick={()=>send('PREVIOUS')}>上一张</button>
        <button className="ghost" onClick={()=>send('PAUSE')}>暂停</button>
        <button className="ghost" onClick={()=>send('RESUME')}>恢复播放</button>
        <button className="ghost" onClick={()=>send('SYNC_PLAYLIST')}>同步播放列表</button>
      </div>
    </div>
  </div>
}

export function Settings() {
  const [s, setS] = useState<any>(null)
  const [msg, setMsg] = useState('')
  useEffect(() => { api('/api/admin/settings').then(setS).catch(()=>{}) }, [])
  return <div>
    <div className="topbar"><h2>系统设置</h2></div>
    <div className="panel">
      <h3 style={{marginBottom:12}}>服务信息</h3>
      {s && <p style={{color:'var(--muted)',lineHeight:2}}>
        管理账号：{s.admin_user}<br/>
        设备离线判定：{s.offline_timeout_seconds} 秒<br/>
        上传大小上限：{bytes(s.max_upload_bytes)}<br/>
        允许类型：{s.allowed_mime.join(', ')}<br/>
        API 文档：<a href="/docs" target="_blank" rel="noreferrer">/docs</a>
      </p>}
      {msg && <div className="msg">{msg}</div>}
      <button className="ghost" onClick={async()=>{try{await post('/api/admin/backup');setMsg('数据库备份已创建')}catch(e:any){setMsg(e.message)}}}>创建数据库备份</button>
    </div>
  </div>
}
