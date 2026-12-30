import { ArticleRow } from '../components/ArticleRow.jsx'

export default function LibraryPage({ mode, items, loading, savedIds, likedIds, onOpen, onSave, onLike, onExplore }) {
  const isSaved = mode === 'saved'
  return (
    <main className="page-content page-enter">
      <p className="page-eyebrow">VOTRE ESPACE</p>
      <h1>{isSaved ? 'À lire' : 'Historique'}<span className="accent-period">.</span></h1>
      <p className="page-deck">{isSaved ? 'Les articles gardés pour plus tard.' : 'Vos lectures récentes, au fil des jours.'}</p>
      {loading ? <div className="feed-loading"><span /><span /><span /></div> : items.length ? <section className="recommendation-list library-list">{items.map((article, index) => <ArticleRow key={`${article.news_id}-${article.read_at || ''}`} article={article} index={index + 1} onOpen={onOpen} onSave={onSave} onLike={onLike} saved={savedIds.includes(article.news_id)} liked={likedIds.includes(article.news_id)} />)}</section> : <section className="empty-feed"><span>{isSaved ? '↗' : '—'}</span><h2>{isSaved ? 'Rien de gardé pour le moment.' : 'Votre historique est vierge.'}</h2><p>{isSaved ? 'Utilisez le signet sur un article pour le retrouver ici.' : 'Vos lectures aideront à affiner les recommandations.'}</p><button className="text-link" onClick={onExplore}>Explorer les articles <span>→</span></button></section>}
    </main>
  )
}
