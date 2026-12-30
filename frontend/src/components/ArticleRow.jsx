import { ArrowUpRight, Bookmark, Heart } from 'lucide-react'
import { displayCategory } from '../services/api.js'
import { getCategoryImageUrl } from '../services/categoryImages.js'

export function CategoryLabel({ children }) {
  return <span className="category-label">{displayCategory(String(children || 'Actualités'))}</span>
}

export function ArticleRow({ article, index, onOpen, onSave, onLike, saved, liked, showScore = false }) {
  return (
    <article className="article-row">
      <button className="article-row-main" onClick={() => onOpen(article)}>
        <span className="article-index">{String(index).padStart(2, '0')}</span>
        <span className="article-copy">
          <span className="article-kicker"><CategoryLabel>{article.subcategory || article.category}</CategoryLabel><span>{article.source || 'LeBrief'}</span></span>
          <span className="article-title">{article.title}</span>
          {article.abstract && <span className="article-abstract">{article.abstract}</span>}
        </span>
        {showScore && article.score != null && <span className="article-score">{Number(article.score).toFixed(3)}</span>}
        <ArrowUpRight className="article-arrow" size={17} strokeWidth={1.5} />
      </button>
      <div className="article-actions">
        <button onClick={() => onLike(article)} className={liked ? 'quiet-action is-liked' : 'quiet-action'} aria-label={liked ? 'Article aimé' : 'Aimer l’article'}><Heart size={15} fill={liked ? 'currentColor' : 'none'} /></button>
        <button onClick={() => onSave(article)} className={saved ? 'quiet-action is-saved' : 'quiet-action'} aria-label={saved ? 'Article enregistré' : 'Enregistrer l’article'}><Bookmark size={15} fill={saved ? 'currentColor' : 'none'} /></button>
      </div>
    </article>
  )
}

function ArticleCategoryImage({ article, className = '' }) {
  const category = displayCategory(article.category || 'News')
  const subcategory = displayCategory(article.subcategory || '')
  return (
    <span className={`category-story-image ${className}`}>
      <img src={getCategoryImageUrl(article)} alt={`Visuel de ${category}${subcategory ? `, ${subcategory}` : ''}`} loading="lazy" />
    </span>
  )
}

export function ArticleFeature({ article, index = 1, onOpen, onSave, saved }) {
  if (!article) return null
  return (
    <article className="feature-story">
      <button onClick={() => onOpen(article)} className="feature-image-button" aria-label={`Lire ${article.title}`}>
        <ArticleCategoryImage article={article} />
      </button>
      <div className="feature-story-body">
        <div className="feature-meta"><span className="feature-index">{String(index).padStart(2, '0')}</span><CategoryLabel>{article.subcategory || article.category}</CategoryLabel><span>{article.source || 'LeBrief'}</span></div>
        <button onClick={() => onOpen(article)} className="feature-title">{article.title}</button>
        <p className="feature-abstract">{article.abstract || 'Un sujet sélectionné à partir des actualités disponibles.'}</p>
        <div className="feature-footer"><button onClick={() => onOpen(article)} className="text-link">Lire l’article <ArrowUpRight size={15} /></button><button onClick={() => onSave(article)} className={saved ? 'save-link is-saved' : 'save-link'}><Bookmark size={14} fill={saved ? 'currentColor' : 'none'} />{saved ? 'Enregistré' : 'Garder pour plus tard'}</button></div>
      </div>
    </article>
  )
}

export function ArticleTile({ article, onOpen, onSave, onLike, saved, liked }) {
  return (
    <article className="article-tile">
      <button className="article-tile-main" onClick={() => onOpen(article)}>
        <span className="article-tile-copy">
          <span className="article-kicker"><CategoryLabel>{article.subcategory || article.category}</CategoryLabel><span>{article.source || 'LeBrief'}</span></span>
          <span className="article-tile-title">{article.title}</span>
          {article.abstract && <span className="article-tile-abstract">{article.abstract}</span>}
        </span>
        <span className="article-tile-visual"><ArticleCategoryImage article={article} /></span>
      </button>
      <div className="article-tile-actions">
        <button onClick={() => onLike(article)} className={liked ? 'quiet-action is-liked' : 'quiet-action'} aria-label={liked ? 'Article aimé' : 'Aimer l’article'}><Heart size={15} fill={liked ? 'currentColor' : 'none'} /></button>
        <button onClick={() => onSave(article)} className={saved ? 'quiet-action is-saved' : 'quiet-action'} aria-label={saved ? 'Article enregistré' : 'Enregistrer l’article'}><Bookmark size={15} fill={saved ? 'currentColor' : 'none'} /></button>
      </div>
    </article>
  )
}
