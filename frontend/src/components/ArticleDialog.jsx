import { ArrowUpRight, Bookmark, Heart, X } from 'lucide-react'
import { CategoryLabel } from './ArticleRow.jsx'

export default function ArticleDialog({ article, onClose, onSave, onLike, saved, liked }) {
  if (!article) return null
  return (
    <div className="dialog-backdrop" onMouseDown={(event) => event.currentTarget === event.target && onClose()}>
      <article className="article-dialog" role="dialog" aria-modal="true" aria-labelledby="dialog-title">
        <button className="dialog-close" onClick={onClose} aria-label="Fermer"><X size={17} /></button>
        <div className="dialog-eyebrow"><CategoryLabel>{article.subcategory || article.category}</CategoryLabel><span>{article.source || 'LeBrief'}</span></div>
        <h2 id="dialog-title">{article.title}</h2>
        {article.abstract && <p className="dialog-abstract">{article.abstract}</p>}
        <div className="dialog-footer">
          <div className="dialog-actions">
            <button onClick={() => onLike(article)} className={liked ? 'dialog-action is-liked' : 'dialog-action'}><Heart size={15} fill={liked ? 'currentColor' : 'none'} />{liked ? 'Aimé' : 'J’aime'}</button>
            <button onClick={() => onSave(article)} className={saved ? 'dialog-action is-saved' : 'dialog-action'}><Bookmark size={15} fill={saved ? 'currentColor' : 'none'} />{saved ? 'Enregistré' : 'À lire'}</button>
          </div>
          {article.url && <a href={article.url} target="_blank" rel="noreferrer" className="source-link">Lire sur {article.source || 'la source'} <ArrowUpRight size={15} /></a>}
        </div>
      </article>
    </div>
  )
}
