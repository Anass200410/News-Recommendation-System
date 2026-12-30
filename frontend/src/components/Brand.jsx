import { Newspaper } from 'lucide-react'

export default function Brand({ onClick, compact = false }) {
  return (
    <button type="button" onClick={onClick} className="brand-mark" aria-label="LeBrief, accueil">
      <span className="brand-icon"><Newspaper size={18} strokeWidth={1.8} /></span>
      <span className="brand-name">lebrief<span className="brand-period">.</span></span>
    </button>
  )
}
