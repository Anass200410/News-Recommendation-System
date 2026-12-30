import { useCallback, useEffect, useState } from 'react'
import AppHeader from './components/AppHeader.jsx'
import ArticleDialog from './components/ArticleDialog.jsx'
import ExplorePage from './pages/ExplorePage.jsx'
import HomePage from './pages/HomePage.jsx'
import LibraryPage from './pages/LibraryPage.jsx'
import LoginPage from './pages/LoginPage.jsx'
import PreferencesPage from './pages/PreferencesPage.jsx'
import { api } from './services/api.js'

const TOKEN_KEY = 'lebrief-token'

export default function App() {
  const [token, setToken] = useState(() => localStorage.getItem(TOKEN_KEY))
  const [user, setUser] = useState(null)
  const [authChecking, setAuthChecking] = useState(() => Boolean(localStorage.getItem(TOKEN_KEY)))
  const [authBusy, setAuthBusy] = useState(false)
  const [authError, setAuthError] = useState('')
  const [categories, setCategories] = useState([])
  const [page, setPage] = useState('home')
  const [feed, setFeed] = useState({ items: [], mode: 'fallback', reason: '', impression_id: null })
  const [items, setItems] = useState([])
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [selectedCategory, setSelectedCategory] = useState('')
  const [selectedSubcategory, setSelectedSubcategory] = useState('')
  const [search, setSearch] = useState('')
  const [detail, setDetail] = useState(null)
  const [savedIds, setSavedIds] = useState([])
  const [likedIds, setLikedIds] = useState([])
  const [toast, setToast] = useState('')
  const [reloadKey, setReloadKey] = useState(0)
  const [savingPreferences, setSavingPreferences] = useState(false)

  useEffect(() => {
    api('/categories').then(setCategories).catch(() => setCategories([]))
  }, [])

  useEffect(() => {
    let active = true
    if (!token) {
      localStorage.removeItem(TOKEN_KEY)
      setUser(null)
      setAuthChecking(false)
      setSavedIds([])
      setLikedIds([])
      return undefined
    }

    localStorage.setItem(TOKEN_KEY, token)
    setAuthChecking(true)
    Promise.all([
      api('/me', { token }),
      api('/history?kind=saved&limit=100', { token }),
      api('/history?kind=liked&limit=100', { token }),
    ]).then(([profile, saved, liked]) => {
      if (!active) return
      setUser(profile)
      setSavedIds(saved.items.map((item) => item.news_id))
      setLikedIds(liked.items.map((item) => item.news_id))
    }).catch(() => {
      if (!active) return
      localStorage.removeItem(TOKEN_KEY)
      setToken(null)
      setUser(null)
    }).finally(() => { if (active) setAuthChecking(false) })

    return () => { active = false }
  }, [token])

  useEffect(() => {
    if (!token || !user) return undefined
    let active = true
    setLoading(true)
    setError('')

    let request
    if (page === 'home') {
      request = api('/recommendations?limit=7', { token }).then((result) => {
        if (active) setFeed(result)
      })
    } else if (page === 'explore') {
      const params = new URLSearchParams({ offset: '0', limit: '36' })
      if (selectedCategory) params.set('category', selectedCategory)
      if (selectedSubcategory) params.set('subcategory', selectedSubcategory)
      if (search) params.set('q', search)
      request = api(`/articles?${params}`, { token }).then((result) => {
        if (active) setItems(result.items)
      })
    } else if (page === 'saved' || page === 'history') {
      const kind = page === 'saved' ? 'saved' : 'history'
      request = api(`/history?kind=${kind}&limit=80`, { token }).then((result) => {
        if (active) setItems(result.items)
      })
    } else {
      request = Promise.resolve()
    }

    request.catch((reason) => { if (active) setError(reason.message) })
      .finally(() => { if (active) setLoading(false) })
    return () => { active = false }
  }, [token, user?.id, user?.preferences?.join('|'), user?.history_count, page, selectedCategory, selectedSubcategory, search, reloadKey])

  const authenticate = async (mode, payload) => {
    setAuthBusy(true)
    setAuthError('')
    try {
      const result = await api(mode === 'register' ? '/auth/register' : '/auth/login', {
        method: 'POST',
        body: JSON.stringify(payload),
      })
      localStorage.setItem(TOKEN_KEY, result.token)
      setUser(result.user)
      setToken(result.token)
      setPage('home')
    } catch (reason) {
      setAuthError(reason.message)
    } finally {
      setAuthBusy(false)
    }
  }

  const logout = async () => {
    try { await api('/auth/logout', { method: 'POST', token }) } catch { /* The local session is cleared either way. */ }
    localStorage.removeItem(TOKEN_KEY)
    setToken(null)
    setUser(null)
    setPage('home')
    setFeed({ items: [], mode: 'fallback', reason: '', impression_id: null })
  }

  const showToast = (message) => {
    setToast(message)
    window.setTimeout(() => setToast(''), 2400)
  }

  const openArticle = (article) => {
    setDetail(article)
    if (!token || !article?.news_id) return
    api('/interactions', {
      token,
      method: 'POST',
      body: JSON.stringify({
        news_id: article.news_id,
        kind: 'click',
        impression_id: page === 'home' ? feed.impression_id : null,
      }),
    }).then(() => api('/me', { token })).then(setUser).catch(() => {})
  }

  const saveArticle = async (article) => {
    if (savedIds.includes(article.news_id)) {
      showToast('Cet article est déjà dans votre liste.')
      return
    }
    try {
      await api('/interactions', {
        token,
        method: 'POST',
        body: JSON.stringify({ news_id: article.news_id, kind: 'save', impression_id: page === 'home' ? feed.impression_id : null }),
      })
      setSavedIds((current) => [article.news_id, ...current])
      setUser((current) => current ? {
        ...current,
        saved_count: (current.saved_count || 0) + 1,
        history_count: (current.history_count || 0) + 1,
      } : current)
      showToast('Article gardé pour plus tard.')
    } catch (reason) { showToast(reason.message) }
  }

  const likeArticle = async (article) => {
    if (likedIds.includes(article.news_id)) {
      showToast('Vous aimez déjà cet article.')
      return
    }
    try {
      await api('/interactions', {
        token,
        method: 'POST',
        body: JSON.stringify({ news_id: article.news_id, kind: 'like', impression_id: page === 'home' ? feed.impression_id : null }),
      })
      setLikedIds((current) => [article.news_id, ...current])
      api('/me', { token }).then(setUser).catch(() => {})
      showToast('Votre fil en tiendra compte.')
    } catch (reason) { showToast(reason.message) }
  }

  const savePreferences = async (values) => {
    setSavingPreferences(true)
    try {
      const updated = await api('/preferences', { token, method: 'PUT', body: JSON.stringify({ categories: values }) })
      setUser(updated)
      showToast('Vos sujets sont enregistrés.')
      setPage('home')
    } catch (reason) { showToast(reason.message) }
    finally { setSavingPreferences(false) }
  }

  const navigate = useCallback((nextPage) => {
    if (nextPage === 'explore') {
      setSearch('')
      setSelectedCategory('')
      setSelectedSubcategory('')
    }
    setPage(nextPage)
    setError('')
  }, [])

  if (authChecking && !user) {
    return <main className="boot-screen"><div className="boot-note"><span className="loading-mark" />Ouverture de votre espace…</div></main>
  }

  if (!token || !user) return <LoginPage onAuthenticate={authenticate} busy={authBusy} error={authError} />

  return (
    <div className="min-h-screen bg-[#f0f0f2] text-[#28282b]">
      <AppHeader page={page} onNavigate={navigate} onSearch={setSearch} search={search} user={user} onLogout={logout} />
      <div className="app-body md:ml-[248px]">
        {error && <div className="global-error" role="alert"><span>{error}</span><button onClick={() => { setError(''); setReloadKey((value) => value + 1) }}>Réessayer</button></div>}
        {page === 'home' && <HomePage user={user} feed={feed} loading={loading} error="" savedIds={savedIds} likedIds={likedIds} onOpen={openArticle} onSave={saveArticle} onLike={likeArticle} onChooseTopics={() => navigate('preferences')} onRefresh={() => setReloadKey((value) => value + 1)} />}
        {page === 'explore' && <ExplorePage categories={categories} items={items} loading={loading} selectedCategory={selectedCategory} selectedSubcategory={selectedSubcategory} search={search} savedIds={savedIds} likedIds={likedIds} onCategory={(value) => { setSelectedCategory(value); setSelectedSubcategory('') }} onSubcategory={setSelectedSubcategory} onSearch={setSearch} onOpen={openArticle} onSave={saveArticle} onLike={likeArticle} />}
        {(page === 'saved' || page === 'history') && <LibraryPage mode={page} items={items} loading={loading} savedIds={savedIds} likedIds={likedIds} onOpen={openArticle} onSave={saveArticle} onLike={likeArticle} onExplore={() => navigate('explore')} />}
        {page === 'preferences' && <PreferencesPage categories={categories} preferences={user.preferences || []} saving={savingPreferences} onSave={savePreferences} />}
      </div>
      <ArticleDialog article={detail} onClose={() => setDetail(null)} onSave={saveArticle} onLike={likeArticle} saved={detail ? savedIds.includes(detail.news_id) : false} liked={detail ? likedIds.includes(detail.news_id) : false} />
      {toast && <div className="toast-message" role="status">{toast}</div>}
    </div>
  )
}
