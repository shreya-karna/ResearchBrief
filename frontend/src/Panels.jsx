import { useEffect, useState } from 'react'
import { api } from './api'

export function Evidence({ items, onView }) {
  return (items || []).map((e, i) => (
    <div className="ev" key={i}>
      <span className="pg">p. {e.page}</span>
      <span className={e.verified ? 'ok' : 'no'}>{e.verified ? '✓ found verbatim on this page' : '⚠ not found verbatim — check the page'}</span>
      <q>“{e.quote}”</q>
      <button onClick={() => onView(e.page, e.quote)}>View in page</button>
    </div>
  ))
}

export function Summary({ doc, onView }) {
  const [s, setS] = useState(null), [err, setErr] = useState('')
  useEffect(() => { setS(null); setErr(''); api(`/documents/${doc.id}/summary`).then(setS).catch(e => setErr(e.message)) }, [doc.id])
  if (err) return <div className="alert">{err}</div>
  if (!s) return <div className="card">Reading the report…</div>
  return <>
    <div className="card"><h3>Overview <span className="badge">{s.mode === 'llm' ? 'AI-written' : 'extractive'}</span></h3>{s.overview}</div>
    <div className="card"><h3>Key findings</h3>{s.findings.map((f, i) => <p key={i}><span className="pg">p. {f.page ?? '?'}</span>{f.text}</p>)}</div>
    <div className="card"><h3>Evidence</h3><Evidence items={s.evidence} onView={onView} /></div>
    <div className="card"><h3>Limitations</h3><ul>{s.limitations.map((l, i) => <li key={i}>{l}</li>)}</ul></div>
  </>
}

export function Ask({ doc, chat, setChat, onView }) {
  const [q, setQ] = useState('')
  async function submit(e) {
    e.preventDefault()
    const question = q.trim(); if (question.length < 3) return
    setQ('')
    setChat(c => [{ q: question, a: null }, ...c])
    let a
    try { a = await api(`/documents/${doc.id}/questions`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ question }) }) }
    catch (err) { a = { answer: err.message, supported: false, evidence: [] } }
    setChat(c => c.map(x => x.q === question && !x.a ? { ...x, a } : x))
  }
  return <>
    <form onSubmit={submit}><input value={q} onChange={e => setQ(e.target.value)} placeholder="Ask about this report…" maxLength={500} /><button className="primary">Ask</button></form>
    {chat.map((c, i) => <div key={i}>
      <div className="msg-q">{c.q}</div>
      <div className="card">{c.a ? <>
        {c.a.supported === false && <p className="warn"><b>Not enough evidence in the document.</b></p>}
        <p>{c.a.answer}</p><Evidence items={c.a.evidence} onView={onView} /></> : 'Searching the document…'}</div>
    </div>)}
  </>
}

export function Verify({ doc, page, setPage, quote }) {
  const [text, setText] = useState(''), [err, setErr] = useState('')
  useEffect(() => { setErr(''); api(`/documents/${doc.id}/pages/${page}`).then(p => setText(p.text)).catch(e => setErr(e.message)) }, [doc.id, page])
  let parts = [text, '', '']
  if (quote && text) {
    const words = quote.trim().split(/\s+/).map(w => w.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'))
    const m = new RegExp(words.join('\\s+'), 'i').exec(text)
    if (m) parts = [text.slice(0, m.index), m[0], text.slice(m.index + m[0].length)]
  }
  return <div className="card">
    <div className="pager">
      <button disabled={page <= 1} onClick={() => setPage(page - 1, '')}>←</button>
      <b>Page {page} of {doc.page_count}</b>
      <button disabled={page >= doc.page_count} onClick={() => setPage(page + 1, '')}>→</button>
      <small>Original extracted text</small>
    </div>
    {err ? <div className="alert">{err}</div> : <div className="pagetext">{parts[0]}{parts[1] && <mark ref={n => n && n.scrollIntoView({ block: 'center' })}>{parts[1]}</mark>}{parts[2]}{!text && <i>No text on this page.</i>}</div>}
  </div>
}
