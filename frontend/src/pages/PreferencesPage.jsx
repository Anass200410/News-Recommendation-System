import { Check } from 'lucide-react'
import { useEffect, useState } from 'react'
import { displayCategory } from '../services/api.js'

export default function PreferencesPage({ categories, preferences, saving, onSave }) {
  const [selected, setSelected] = useState(preferences || [])
  useEffect(() => setSelected(preferences || []), [preferences.join('|')])
  function toggle(name) {
    setSelected((current) => current.includes(name) ? current.filter((item) => item !== name) : [...current, name])
  }
  return (
    <main className="page-content page-enter">
      <p className="page-eyebrow">VOTRE POINT DE DÉPART</p>
      <h1>Vos sujets<span className="accent-period">.</span></h1>
      <p className="page-deck">Choisissez ce qui vous intéresse. Le fil apprendra ensuite de vos lectures.</p>
      <div className="preference-list">{categories.map((category) => { const active = selected.includes(category.name); return <button key={category.name} className={active ? 'preference-row is-selected' : 'preference-row'} onClick={() => toggle(category.name)}><span>{displayCategory(category.name)}</span><span className="preference-count">{category.count.toLocaleString('fr-FR')} articles</span><span className="preference-check">{active && <Check size={14} />}</span></button> })}</div>
      <div className="preference-footer"><span>{selected.length} sujet{selected.length === 1 ? '' : 's'} choisi{selected.length === 1 ? '' : 's'}</span><button className="primary-button" onClick={() => onSave(selected)} disabled={saving}>{saving ? 'Enregistrement…' : 'Enregistrer'} <span>→</span></button></div>
    </main>
  )
}
