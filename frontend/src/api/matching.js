import api from './axios'

export const matchCandidates = (jobId, topK = 5, refresh = false) =>
  api.get(`/matching/job/${jobId}`, { params: { top_k: topK, refresh } })

export const getMatchingHealth = () => api.get('/matching/health')

