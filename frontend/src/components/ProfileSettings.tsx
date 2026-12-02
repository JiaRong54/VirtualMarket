import { useState } from 'react'
import { Icon } from './Icon'
import type { User } from '../lib/accountApi'
import { useWatchlist } from '../lib/watchlist'

export function ProfileSettings({ user }: { user: User }) {
  const { saveProfile, signOut, busy } = useWatchlist()
  const [editing, setEditing] = useState(false)
  const [username, setUsername] = useState(user.username)
  return <section className="card account-panel">
    <div className="account-identity">
      <div className="profile-avatar-controls">
        <div className="account-avatar" role="img" aria-label="Default profile avatar"><Icon name="profile" /></div>
        {!editing && <button className="watch-btn" type="button" disabled={busy}
          onClick={() => { setUsername(user.username); setEditing(true) }}>Edit</button>}
      </div>
      <div className="profile-details"><h2>Hi, {user.username}</h2><p>{user.email}</p></div>
      {!editing && <button className="watch-btn profile-sign-out" disabled={busy} onClick={() => void signOut()}>Sign out</button>}
    </div>
    {editing && <form className="account-form" onSubmit={async event => {
      event.preventDefault()
      if (await saveProfile(username.trim())) setEditing(false)
    }}>
      <label>Username<input required value={username} minLength={3} maxLength={32} pattern="[A-Za-z0-9_.\-]{3,32}"
        title="3-32 letters, numbers, dots, underscores or hyphens" onChange={event => setUsername(event.target.value)} /></label>
      <div className="profile-actions">
        <button className="watch-btn on" disabled={busy}>Save changes</button>
        <button className="link-btn" type="button" disabled={busy} onClick={() => setEditing(false)}>Cancel</button>
      </div>
    </form>}
  </section>
}
