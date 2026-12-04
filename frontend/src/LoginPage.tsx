import { useState, type FormEvent } from 'react'
import { Activity, Eye, EyeOff, LogIn } from 'lucide-react'
import { useAuth } from './auth-context'
import { ApiError } from './api'

export function LoginPage() {
  const { signIn } = useAuth()
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [visible, setVisible] = useState(false)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setLoading(true)
    setError('')
    try { await signIn(username, password) }
    catch (failure) { setError(failure instanceof ApiError && failure.status === 401 ? 'Invalid username or password.' : 'Unable to sign in. Please try again.') }
    finally { setPassword(''); setLoading(false) }
  }
  return <main className="login-screen">
    <div className="login-wrap">
      <div className="login-brand"><span><Activity size={24} /></span><div><strong>NetPulse</strong><small>NETWORK OPERATIONS</small></div></div>
      <div className="login-heading"><span>SECURE ACCESS</span><h1>Sign in</h1><p>Access your network workspace.</p></div>
      <form className="login-form" onSubmit={submit}>
        <label>Username<input autoComplete="username" required value={username} onChange={(event) => setUsername(event.target.value)} /></label>
        <div className="login-password"><label htmlFor="login-password">Password</label><div className="password-field"><input id="login-password" autoComplete="current-password" required type={visible ? 'text' : 'password'} value={password} onChange={(event) => setPassword(event.target.value)} /><button type="button" onClick={() => setVisible(!visible)} aria-label={visible ? 'Hide password' : 'Show password'} title={visible ? 'Hide password' : 'Show password'}>{visible ? <EyeOff size={18} /> : <Eye size={18} />}</button></div></div>
        {error && <p className="login-error" role="alert">{error}</p>}
        <button className="login-submit" disabled={loading} type="submit"><LogIn size={17} />{loading ? 'Signing in...' : 'Sign in'}</button>
      </form>
      <div className="login-footer">NETPULSE MONITORING <span> / </span> OPERATIONS</div>
    </div>
  </main>
}