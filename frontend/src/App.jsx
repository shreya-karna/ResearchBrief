import { useEffect, useRef, useState } from 'react'
import { api, getToken, setToken } from './api'
import Auth from './Auth'
import Landing from './Landing'
import { Summary, Ask, Verify } from './Panels'

export default function App() {
  const [view, setView] = useState('landing')
  const [docs, setDocs] = useState([]), [cur, setCur] = useState(null)
  const [tab, setTab] = useState('summary'), [chats, setChats] = useState({})
  const [target, setTarget] = useState({ page: 1, quote: '' })
  const [err, setErr] = useState(''), [busy, setBusy] = useState(false), [llm, setLlm] = useState(false), [over, setOver] = useState(false)
  const file = useRef()
  const [token, setTok] = useState(getToken())

  const load = () => api('/documents').then(setDocs).catch(e => setErr(e.message))
  useEffect(() => { if (!token) return; load(); api('/status').then(s => setLlm(s.llm)).catch(() => {}) }, [token])

  function open(d) { setCur(d); setTab('summary'); setTarget({ page: 1, quote: '' }); setErr('') }
  async function upload(f) {
    if (!f) return
    setErr(''); setBusy(true)
    const fd = new FormData(); fd.append('file', f)
    try { open(await api('/documents', { method: 'POST', body: fd })); await load() }
    catch (e) { setErr(e.message) }
    setBusy(false)
  }
  async function remove(id) {
    await api('/documents/' + id, { method: 'DELETE' })
    if (cur?.id === id) setCur(null)
    load()
  }
  const view_ = (page, quote) => { setTarget({ page, quote }); setTab('verify') }
  const setChat = fn => setChats(c => ({ ...c, [cur.id]: fn(c[cur.id] || []) }))

  if (view === 'landing') return <Landing onStart={() => setView('app')} />
  if (!token) return <Auth onAuth={t => { setToken(t); setTok(t) }} />
  return (
    <div className="app">
      <aside>
        <div><button className="brand" onClick={() => setView('landing')}>ResearchBrief</button><small>Answers you can verify</small></div>
        <div className={'drop' + (over ? ' over' : '')} tabIndex={0} role="button"
          onClick={() => file.current.click()} onKeyDown={e => e.key === 'Enter' && file.current.click()}
          onDragOver={e => { e.preventDefault(); setOver(true) }} onDragLeave={() => setOver(false)}
          onDrop={e => { e.preventDefault(); setOver(false); upload(e.dataTransfer.files[0]) }}>
          {busy ? 'Extracting text…' : <>Drop a PDF, DOCX or TXT<br />or click to upload</>}
          <input ref={file} type="file" accept=".pdf,.docx,.txt" hidden onChange={e => upload(e.target.files[0])} />
        </div>
        <div>{docs.map(d => <div key={d.id} className={'doc' + (cur?.id === d.id ? ' active' : '')} onClick={() => open(d)}>
          <span>{d.filename}<br /><small>{d.page_count} pages</small></span>
          <button aria-label={`Delete ${d.filename}`} onClick={e => { e.stopPropagation(); remove(d.id) }}>✕</button></div>)}</div>
        <small>{llm ? 'AI mode: on' : 'AI mode: off (extractive). Set ANTHROPIC_API_KEY.'}</small>
        <button onClick={() => { setToken(''); setTok(''); setDocs([]); setCur(null) }}>Log out</button>
      </aside>
      <main>
        {err && <div className="alert" role="alert">{err}</div>}
        {!cur ? <div className="empty">Upload a report to get a structured summary, grounded answers, and page-level evidence.</div> : <>
          <h2>{cur.filename}</h2><small>{cur.page_count} pages</small>
          <div className="tabs">{[['summary', 'Summary'], ['ask', 'Ask'], ['verify', 'Verify']].map(([k, l]) =>
            <button key={k} className={tab === k ? 'on' : ''} onClick={() => setTab(k)}>{l}</button>)}</div>
          {tab === 'summary' && <Summary doc={cur} onView={view_} />}
          {tab === 'ask' && <Ask doc={cur} chat={chats[cur.id] || []} setChat={setChat} onView={view_} />}
          {tab === 'verify' && <Verify doc={cur} page={target.page} quote={target.quote} setPage={(page, quote) => setTarget({ page, quote })} />}
        </>}
      </main>
    </div>
  )
}
