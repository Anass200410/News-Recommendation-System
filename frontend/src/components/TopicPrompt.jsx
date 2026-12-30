import { ArrowRight } from 'lucide-react'

export default function TopicPrompt({ onChoose }) {
  return (
    <section className="topic-prompt" aria-label="Personnaliser les recommandations">
      <span className="topic-prompt-mark" aria-hidden="true">+</span>
      <p><strong>Une première visite ?</strong> Choisissez quelques sujets pour commencer.</p>
      <button onClick={onChoose}>Choisir mes sujets <ArrowRight size={14} /></button>
    </section>
  )
}
