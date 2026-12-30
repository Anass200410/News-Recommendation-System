import { RefreshCw } from 'lucide-react'
import { ArticleFeature, ArticleTile } from '../components/ArticleRow.jsx'
import TopicPrompt from '../components/TopicPrompt.jsx'

export default function HomePage({ user, feed, loading, error, savedIds, likedIds, onOpen, onSave, onLike, onChooseTopics, onRefresh }) {
  const items = feed?.items || []
  const today = new Intl.DateTimeFormat('fr-FR', { day: 'numeric', month: 'long' }).format(new Date())
  return (
    <main className="page-content page-enter">
      <div className="home-heading">
        <div>
          <p className="home-date">{today}</p>
          <h1>Aujourd’hui</h1>
        </div>
        <button className="refresh-button" onClick={onRefresh} aria-label="Actualiser les recommandations"><RefreshCw size={14} /><span>Actualiser</span></button>
      </div>

      {!user.history_count && !user.preferences?.length && <TopicPrompt onChoose={onChooseTopics} />}

      {error && <p className="inline-error" role="alert">{error}</p>}
      {loading && <div className="feed-loading" aria-label="Chargement des recommandations"><span /><span /><span /></div>}
      {!loading && items.length > 0 && (
        <>
          <h2 className="home-section-title">À la une</h2>
          <section className="lead-story-grid" aria-label="Articles principaux">
            {items.slice(0, 2).map((article, index) => <ArticleFeature key={article.news_id} article={article} index={index + 1} onOpen={onOpen} onSave={onSave} saved={savedIds.includes(article.news_id)} />)}
          </section>
          {items.length > 2 && <section className="article-tile-grid" aria-label="Autres articles recommandés">
            {items.slice(2, 7).map((article) => <ArticleTile key={article.news_id} article={article} onOpen={onOpen} onSave={onSave} onLike={onLike} saved={savedIds.includes(article.news_id)} liked={likedIds.includes(article.news_id)} />)}
          </section>}
        </>
      )}
      {!loading && items.length === 0 && <div className="empty-feed"><span>+</span><h2>Votre fil se prépare.</h2><p>Explorez les rubriques ou choisissez quelques sujets pour commencer.</p><button className="text-link" onClick={onChooseTopics}>Choisir mes sujets <span>→</span></button></div>}
    </main>
  )
}
