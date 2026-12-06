import api from './axios'

export const getDashboard = () => api.get('/dashboard/')
export const resyncNeo4jGraph = () => api.post('/admin/graph/resync')

