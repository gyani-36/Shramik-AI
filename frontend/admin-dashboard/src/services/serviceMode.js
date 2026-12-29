import { API_FALLBACK_EVENT, API_MODE } from '../config.js'
import { ApiError } from './apiClient.js'

export function isApiUnavailable(error) {
  if (!(error instanceof ApiError)) return false
  if (error.status === null) return error.code === 'API_UNAVAILABLE'
  if ([501, 502, 503, 504].includes(error.status)) return true
  return error.status === 404 && !error.code
}

export async function runServiceOperation({ service, api, demo }) {
  if (API_MODE === 'demo') return demo()

  try {
    return await api()
  } catch (error) {
    if (API_MODE !== 'api-with-demo-fallback' || !isApiUnavailable(error)) throw error

    if (typeof window !== 'undefined') {
      window.dispatchEvent(new CustomEvent(API_FALLBACK_EVENT, { detail: { service } }))
    }
    return demo()
  }
}

export function isDemoMode() {
  return API_MODE === 'demo'
}

export function persistenceMessage(action) {
  if (API_MODE === 'demo') return `${action} in this browser only.`
  if (API_MODE === 'api') return `${action} through the configured backend.`
  return `${action} through the configured API/fallback mode; check the workspace notice for the source.`
}
