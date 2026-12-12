import axios from 'axios'

const api = axios.create({ baseURL: '/api', timeout: 8000 })

let _token = localStorage.getItem('token') || ''
if (_token) api.defaults.headers.common['Authorization'] = `Bearer ${_token}`

export function setToken(t) {
  _token = t
  api.defaults.headers.common['Authorization'] = `Bearer ${t}`
  if (t) localStorage.setItem('token', t)
  else localStorage.removeItem('token')
}
export function getToken() { return _token }

// ─── 拦截 ─────────
api.interceptors.response.use(
  r => r,
  err => {
    if (err.response?.status === 401) {
      setToken('')
      window.location.hash = '#/'
    }
    return Promise.reject(err)
  }
)

// ─── Auth ─────────
export const authAPI = {
  login: (username, password) => api.post('/login', { username, password }),
  sync:  () => api.get('/game/sync'),
}

// ─── Cards ────────
export const cardAPI = {
  list:   () => api.get('/cards'),
  buyPack: (tier) => api.post('/pack/buy', { tier }),
}

// ─── Deck ─────────
export const deckAPI = {
  get:    () => api.get('/deck'),
  save:   (cards) => api.post('/deck', { cards }),
}

// ─── Match ────────
export const matchAPI = {
  enterQueue: () => api.post('/match/enter_queue'),
  poll:       () => api.get('/match/poll'),
  result:     (data) => api.post('/match/result', data),
  leaderboard: (alignment, limit) =>
    api.get('/match/leaderboard', { params: { alignment, limit } }),
}

// ─── Battle ───────
export const battleAPI = {
  start:  (opponent_id) => api.post('/battle/start', { opponent_id }),
  round:  (matchId, action) => api.post(`/battle/round`, { match_id: matchId, action }),
  result: (matchId) => api.get(`/battle/result/${matchId}`),
}

// ─── Tasks ────────
export const taskAPI = {
  list:  () => api.get('/tasks'),
  claim: (id) => api.post('/tasks/claim', { task_id: id }),
}

export default api
