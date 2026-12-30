import { Bookmark, Clock3, Compass, House, LogOut, Search, Settings2 } from 'lucide-react'
import Brand from './Brand.jsx'

const links = [
  { id: 'home', label: 'Aujourd’hui', icon: House },
  { id: 'explore', label: 'Explorer', icon: Compass },
  { id: 'saved', label: 'Articles enregistrés', icon: Bookmark },
  { id: 'history', label: 'Historique', icon: Clock3 },
]

export default function AppHeader({ page, onNavigate, onSearch, search, user, onLogout }) {
  const firstName = user.display_name.split(' ')[0]
  return (
    <>
      <aside className="app-sidebar">
        <Brand onClick={() => onNavigate('home')} />
        <label className="sidebar-search">
          <Search size={17} />
          <input value={search} onFocus={() => { if (page !== 'explore') onNavigate('explore') }} onChange={(event) => onSearch(event.target.value)} placeholder="Rechercher" aria-label="Rechercher un article" />
        </label>
        <nav className="sidebar-nav" aria-label="Navigation principale">
          {links.map(({ id, label, icon: Icon }) => (
            <button key={id} onClick={() => onNavigate(id)} className={page === id ? 'sidebar-link is-active' : 'sidebar-link'}>
              <Icon size={18} strokeWidth={1.9} />{label}
            </button>
          ))}
        </nav>
        <div className="sidebar-bottom">
          <button onClick={() => onNavigate('preferences')} className={page === 'preferences' ? 'sidebar-link is-active' : 'sidebar-link'}>
            <Settings2 size={18} strokeWidth={1.9} />Mes sujets
          </button>
          <div className="sidebar-account">
            <span className="account-initial">{firstName.slice(0, 1).toUpperCase()}</span>
            <span className="sidebar-account-name">{firstName}</span>
            <button onClick={onLogout} className="logout-button" title="Se déconnecter" aria-label="Se déconnecter"><LogOut size={16} /></button>
          </div>
        </div>
      </aside>
      <header className="app-topbar">
        <div className="mobile-brand"><Brand onClick={() => onNavigate('home')} compact /></div>
        <div className="topbar-spacer" />
        <button className="mobile-account" onClick={() => onNavigate('preferences')} aria-label="Mes sujets">
          <span className="account-initial">{firstName.slice(0, 1).toUpperCase()}</span>
        </button>
      </header>
      <nav className="mobile-nav" aria-label="Navigation mobile">
        {links.map(({ id, label, icon: Icon }) => (
          <button key={id} onClick={() => onNavigate(id)} className={page === id ? 'mobile-nav-link is-active' : 'mobile-nav-link'}>
            <Icon size={17} strokeWidth={1.8} /><span>{id === 'saved' ? 'À lire' : label}</span>
          </button>
        ))}
      </nav>
    </>
  )
}
