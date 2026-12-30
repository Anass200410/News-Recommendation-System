import { Search, X } from 'lucide-react'
import { useEffect, useState } from 'react'
import { ArticleRow } from '../components/ArticleRow.jsx'
import { displayCategory, titleCase } from '../services/api.js'

export default function ExplorePage({ categories, items, loading, selectedCategory, selectedSubcategory, search, savedIds, likedIds, onCategory, onSubcategory, onSearch, onOpen, onSave, onLike }) {
  const [query, setQuery] = useState(search)
  const current = categories.find((item) => item.name === selectedCategory)
  useEffect(() => setQuery(search), [search])
  return (
    <main className="page-content page-enter">
      <p className="page-eyebrow">LES RUBRIQUES</p>
      <div className="page-heading-row"><div><h1>Explorer<span className="accent-period">.</span></h1><p className="page-deck">Un autre sujet, un nouveau regard.</p></div><form className="search-box" onSubmit={(event) => { event.preventDefault(); onSearch(query) }}><Search size={15} /><input aria-label="Rechercher un article" value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Rechercher" />{query && <button type="button" aria-label="Effacer la recherche" onClick={() => { setQuery(''); onSearch('') }}><X size={14} /></button>}</form></div>
      <nav className="category-nav" aria-label="Catégories"><button className={!selectedCategory ? 'category-tab is-active' : 'category-tab'} onClick={() => onCategory('')}>Tout</button>{categories.map((item) => <button key={item.name} className={selectedCategory === item.name ? 'category-tab is-active' : 'category-tab'} onClick={() => onCategory(item.name)}>{displayCategory(item.name)}</button>)}</nav>
      {current?.subcategories?.length > 0 && <div className="subcategory-nav"><button className={!selectedSubcategory ? 'subcategory-chip is-active' : 'subcategory-chip'} onClick={() => onSubcategory('')}>Tout {displayCategory(current.name)}</button>{current.subcategories.slice(0, 14).map((item) => <button key={item.name} className={selectedSubcategory === item.name ? 'subcategory-chip is-active' : 'subcategory-chip'} onClick={() => onSubcategory(item.name)}>{titleCase(item.name)}</button>)}</div>}
      <div className="list-heading explore-list-heading"><h2>{selectedSubcategory ? titleCase(selectedSubcategory) : selectedCategory ? displayCategory(selectedCategory) : 'À découvrir'}</h2><span>{items.length} ARTICLES AFFICHÉS</span></div>
      {loading ? <div className="feed-loading"><span /><span /><span /></div> : items.length > 0 ? <section className="recommendation-list">{items.map((article, index) => <ArticleRow key={article.news_id} article={article} index={index + 1} onOpen={onOpen} onSave={onSave} onLike={onLike} saved={savedIds.includes(article.news_id)} liked={likedIds.includes(article.news_id)} />)}</section> : <p className="empty-copy">Aucun article ne correspond à cette sélection.</p>}
    </main>
  )
}
