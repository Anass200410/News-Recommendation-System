import { useState } from 'react'
import { ArrowRight } from 'lucide-react'
import Brand from '../components/Brand.jsx'

export default function LoginPage({ onAuthenticate, busy, error }) {
  const [mode, setMode] = useState('login')
  const [name, setName] = useState('')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')

  async function submit(event) {
    event.preventDefault()
    await onAuthenticate(mode, { email, password, display_name: name, preferences: [] })
  }

  return (
    <main className="login-page">
      <div className="login-topline"><Brand compact /></div>
      <section className="login-panel">
        <h1>{mode === 'login' ? 'Content de vous revoir.' : 'Créer un compte.'}</h1>
        <p className="login-intro">{mode === 'login' ? 'Connectez-vous pour retrouver vos recommandations.' : 'Vos lectures guideront vos recommandations.'}</p>
        <form onSubmit={submit} className="login-form">
          {mode === 'register' && <label><span>Nom</span><input required minLength={2} value={name} onChange={(event) => setName(event.target.value)} autoComplete="name" placeholder="Camille Martin" /></label>}
          <label><span>Adresse e-mail</span><input required type="email" value={email} onChange={(event) => setEmail(event.target.value)} autoComplete="email" placeholder="vous@exemple.fr" /></label>
          <label><span>Mot de passe</span><input required minLength={6} type="password" value={password} onChange={(event) => setPassword(event.target.value)} autoComplete={mode === 'login' ? 'current-password' : 'new-password'} placeholder="6 caractères minimum" /></label>
          {error && <p className="form-error" role="alert">{error}</p>}
          <button className="primary-button" disabled={busy}>{busy ? 'Un instant…' : mode === 'login' ? 'Se connecter' : 'Créer mon compte'} <ArrowRight size={15} /></button>
        </form>
        <p className="login-switch">{mode === 'login' ? 'Pas encore de compte ?' : 'Déjà inscrit ?'} <button onClick={() => setMode(mode === 'login' ? 'register' : 'login')}>{mode === 'login' ? 'Créer un compte' : 'Se connecter'}</button></p>
      </section>
    </main>
  )
}
