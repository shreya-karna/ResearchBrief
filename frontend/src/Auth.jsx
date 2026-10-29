import { useState } from 'react'
import { api } from './api'

export default function Auth({ onAuth }) {
  const [mode, setMode] = useState('login'), [name, setName] = useState(''), [pw, setPw] = useState(''), [err, setErr] = useState('')
  async function submit(e) {
    e.preventDefault(); setErr('')
    const opts = { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ name, password: pw }) }
    try {
      if (mode === 'register') await api('/auth/register', opts)
      onAuth((await api('/auth/login', opts)).token)
    } catch (x) { setErr(x.message) }
  }
  return (
    <div className="authbox">
      <form className="card" onSubmit={submit}>
        <h2>{mode === 'login' ? 'Log in' : 'Create account'}</h2>
        {err && <div className="alert">{err}</div>}
        <input value={name} onChange={e => setName(e.target.value)} placeholder="Username (3+ characters)" required minLength={3} autoComplete="username" />
        <input type="password" value={pw} onChange={e => setPw(e.target.value)} placeholder="Password (8+ characters)" required minLength={8} autoComplete={mode === 'login' ? 'current-password' : 'new-password'} />
        <button className="primary">{mode === 'login' ? 'Log in' : 'Register'}</button>
        <button type="button" onClick={() => setMode(mode === 'login' ? 'register' : 'login')}>{mode === 'login' ? 'Need an account?' : 'Have an account?'}</button>
      </form>
    </div>
  )
}
