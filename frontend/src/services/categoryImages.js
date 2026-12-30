const API_ROOT = import.meta.env.VITE_API_URL || 'http://127.0.0.1:8000/api'
const CATEGORY_IMAGE_REVISION = '2'

const categoryCovers = {
  news: 'news/cover.jpg',
  sports: 'sports/cover.jpg',
  finance: 'finance/cover.jpg',
  foodanddrink: 'foodanddrink/cover.jpg',
  lifestyle: 'lifestyle/cover.jpg',
  travel: 'travel/cover.jpg',
  video: 'video/cover.jpg',
  weather: 'weather/cover.jpg',
  health: 'health/cover.jpg',
  autos: 'autos/cover.jpg',
  tv: 'tv/cover.jpg',
  music: 'music/cover.jpg',
  movies: 'movies/cover.jpg',
  entertainment: 'entertainment/cover.jpg',
  kids: 'kids/cover.jpg',
  middleeast: 'middleeast/cover.jpg',
  northamerica: 'northamerica/cover.jpg',
}

const subcategoryCovers = {
  health: {
    fitness: 'health/fitness.jpg',
    weightloss: 'health/weightloss.jpg',
  },
}

const normalize = (value = '') => String(value).toLowerCase().replace(/[^a-z0-9]/g, '')

export function getCategoryImageUrl(article) {
  const category = normalize(article?.category)
  const subcategory = normalize(article?.subcategory)
  const imagePath = subcategoryCovers[category]?.[subcategory] || categoryCovers[category] || categoryCovers.news
  const encodedPath = imagePath.split('/').map(encodeURIComponent).join('/')
  return `${API_ROOT}/category-images/${encodedPath}?v=${CATEGORY_IMAGE_REVISION}`
}
