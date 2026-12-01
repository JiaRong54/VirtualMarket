import { useState } from 'react'
import type { FormEvent } from 'react'
import { useWatchlist } from '../lib/watchlist'
import { Watchlist } from './Watchlist'
import { ProfileSettings } from '../components/ProfileSettings'

export function Profile() {
  const { user, busy, signIn } = useWatchlist()
  const [register, setRegister] = useState(false)
  const [email, setEmail] = useState('')
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [confirm, setConfirm] = useState('')
  const [validation, setValidation] = useState('')

  async function onSubmit(event: FormEvent) {
    event.preventDefault()
    setValidation('')
    const length = Array.from(password).length
    if (register && (length < 10 || length > 20)) {
      setValidation('Use 10-20 characters for your password.')
      return
    }
    if (register && password !== confirm) { setValidation('Passwords do not match.'); return }
    if (register && !/^[A-Za-z0-9_.-]{3,32}$/.test(username.trim())) {
      setValidation('Username must be 3-32 letters, numbers, dots, underscores or hyphens.')
      return
    }
    if (await signIn(email, password, register, username.trim())) { setPassword(''); setConfirm('') }
  }

  if (user) return <>
    <ProfileSettings key={user.id} user={user} />
    <Watchlist />
  </>

  return <section className="card account-panel">
    <h2>{register ? 'Create an account' : 'Sign in'}</h2>
    <p>Sign in to save your watchlist and access it on another browser or device.</p>
    <form className="account-form" onSubmit={onSubmit}>
      {register && <label>Username<input type="text" autoComplete="nickname" minLength={3} maxLength={32} required value={username} onChange={event => setUsername(event.target.value)} aria-describedby="username-hint" /><small id="username-hint">3-32 letters, numbers, dots, underscores or hyphens.</small></label>}
      <label>Email<input type="email" autoComplete="email" maxLength={254} required value={email} onChange={event => setEmail(event.target.value)} /></label>
      <label>Password<input type="password" autoComplete={register ? 'new-password' : 'current-password'} required value={password} onChange={event => setPassword(event.target.value)} /></label>
      {register && <><span className="muted">Use 10-20 characters.</span><label>Confirm password<input type="password" autoComplete="new-password" required value={confirm} onChange={event => setConfirm(event.target.value)} /></label></>}
      {validation && <p role="alert">{validation}</p>}
      <button className="watch-btn on" disabled={busy} type="submit">{register ? 'Create account and sign in' : 'Sign in'}</button>
      <button className="link-btn" disabled={busy} type="button" onClick={() => { setRegister(!register); setValidation(''); setPassword(''); setConfirm('') }}>
        {register ? 'Already registered? Sign in' : 'New here? Create an account'}
      </button>
    </form>
  </section>
}
