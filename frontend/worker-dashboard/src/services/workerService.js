import axios from 'axios'
import { API_BASE_URL } from '../config'

export const workerApi = axios.create({
  baseURL: API_BASE_URL,
  timeout: 10000,
})

export class WorkerIntegrationUnavailableError extends Error {
  constructor(feature) {
    super(`${feature} is not connected. The backend currently exposes only its health check; no worker ${feature.toLowerCase()} API is defined.`)
    this.name = 'WorkerIntegrationUnavailableError'
  }
}

export const workerService = {
  async getBackendHealth({ signal } = {}) {
    const response = await workerApi.get('/health', { signal })
    return response.data
  },

  async submitComplaint() {
    throw new WorkerIntegrationUnavailableError('complaint')
  },
}
