import axios from 'axios'

const api = axios.create({ baseURL: '/api' })

export const projectsApi = {
  list: () => api.get('/projects'),
  create: (d: any) => api.post('/projects', d),
  get: (id: number) => api.get(`/projects/${id}`),
  update: (id: number, d: any) => api.put(`/projects/${id}`, d),
  delete: (id: number) => api.delete(`/projects/${id}`),
  gitPull: (id: number) => api.post(`/projects/${id}/git-pull`),
}

export const executionsApi = {
  list: (p?: any) => api.get('/executions', { params: p }),
  run: (pid: number, m = '') => api.post(`/executions/${pid}/run?marker=${m}`),
  retry: (id: number) => api.post(`/executions/${id}/retry`),
  get: (id: number) => api.get(`/executions/${id}`),
  streamUrl: (id: number) => `/api/executions/${id}/log/stream`,
  reportUrl: (id: number) => api.get(`/reports/${id}/health`),
}

export const schedulesApi = {
  list: () => api.get('/schedules'),
  create: (d: any) => api.post('/schedules', d),
  update: (id: number, d: any) => api.put(`/schedules/${id}`, d),
  delete: (id: number) => api.delete(`/schedules/${id}`),
}

export const dashboardApi = {
  today: () => api.get('/dashboard/today'),
  weekly: () => api.get('/dashboard/weekly'),
  topFailures: () => api.get('/dashboard/top-failures'),
}
