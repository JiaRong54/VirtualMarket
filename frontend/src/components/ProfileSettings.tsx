import { useState } from 'react'
import { Icon } from './Icon'
import type { User } from '../lib/accountApi'
import { useWatchlist } from '../lib/watchlist'

const avatars = {
  default: { name: 'Profile', icon: 'profile' },
  star: { name: 'Star', icon: 'watchlist' },
  chart: { name: 'Market chart', icon: 'movements' },
  grid: { name: 'Grid', icon: 'dashboard' },
} as const
type Avatar = keyof typeof avatars

function selectedAvatar(value: string | null): Avatar {
  return value && Object.hasOwn(avatars, value) ? value as Avatar : 'default'
}

export function ProfileSettings({ user }: { user: User }) {
  const { saveProfile, signOut, busy } = useWatchlist()
  const [editing, setEditing] = useState(false)
  const [username, setUsername] = useState(user.username)
  const [icon, setIcon] = useState(selectedAvatar(user.icon))
  const avatar = avatars[editing ? icon : selectedAvatar(user.icon)]
  return <section className="card account-panel">
    <div className="account-identity">
      <div className="account-avatar" role="img" aria-label={avatar.name + ' avatar'}><Icon name={avatar.icon} /></div>
      <div><h2>Hi, {user.username}</h2><p>{user.email}</p></div>
    </div>
    {editing ? <form className="account-form" onSubmit={async event => {
      event.preventDefault()
      if (await saveProfile(username.trim(), icon === 'default' ? null : icon)) setEditing(false)
    }}>
      <label>Username<input required value={username} minLength={3} maxLength={32} pattern="[A-Za-z0-9_.\-]{3,32}"
        title="3-32 letters, numbers, dots, underscores or hyphens" onChange={event => setUsername(event.target.value)} /></label>
      <label>Profile icon<select value={icon} onChange={event => setIcon(event.target.value as Avatar)}>
        {Object.entries(avatars).map(([key, value]) => <option key={key} value={key}>{value.name}</option>)}
      </select></label>
      <div className="profile-actions">
        <button className="watch-btn on" disabled={busy}>Save changes</button>
        <button className="link-btn" type="button" disabled={busy} onClick={() => setEditing(false)}>Cancel</button>
      </div>
    </form> : <div className="profile-actions">
      <button className="watch-btn on" disabled={busy} onClick={() => {
        setUsername(user.username); setIcon(selectedAvatar(user.icon)); setEditing(true)
      }}>Edit profile</button>
      <button className="watch-btn" disabled={busy} onClick={() => void signOut()}>Sign out</button>
    </div>}
  </section>
}
