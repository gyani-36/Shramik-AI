import axios from 'axios'
import { API_BASE_URL } from '../config.js'

let accessToken = null

function createUniqueId(prefix) {
  const value = globalThis.crypto?.randomUUID?.()
    ?? `${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 10)}`
  return `${prefix}-${value}`
}

export class ApiError extends Error {
  constructor(message, { status = null, code = null, details = null, cause } = {}) {
    super(message, { cause })
    this.name = 'ApiError'
    this.status = status
    this.code = code
    this.details = details
  }
}

export const apiClient = axios.create({
  baseURL: API_BASE_URL,
  timeout: 10000,
  headers: {
    Accept: 'application/json',
    'Accept-Language': 'en-IN',
  },
})

apiClient.interceptors.request.use((request) => {
  request.headers['X-Request-Id'] = createUniqueId('admin')
  if (request.data && !(typeof FormData !== 'undefined' && request.data instanceof FormData)) {
    request.headers['Content-Type'] = 'application/json'
  }
  if (accessToken) request.headers.Authorization = `Bearer ${accessToken}`
  return request
})

export function setApiAccessToken(token) {
  accessToken = token ? String(token) : null
}

export function createIdempotencyKey() {
  return createUniqueId('idem')
}

function normalizeError(error) {
  if (error instanceof ApiError) return error

  const response = error.response
  if (!response) {
    const message = error.code === 'ECONNABORTED'
      ? 'The API request timed out.'
      : 'The API server could not be reached.'
    return new ApiError(message, { code: 'API_UNAVAILABLE', cause: error })
  }

  const body = response.data
  const contractError = body?.error
  const message = contractError?.message
    || (typeof body?.detail === 'string' ? body.detail : null)
    || `The API request failed with status ${response.status}.`
  return new ApiError(message, {
    status: response.status,
    code: contractError?.code ?? null,
    details: contractError?.details ?? null,
    cause: error,
  })
}

export async function apiRequest(config) {
  try {
    const response = await apiClient.request(config)
    const payload = response.data
    if (payload && typeof payload === 'object' && Object.hasOwn(payload, 'data')) {
      return {
        data: payload.data,
        meta: payload.meta ?? null,
        status: response.status,
      }
    }

    return { data: payload, meta: null, status: response.status }
  } catch (error) {
    throw normalizeError(error)
  }
}

export async function getAllPages(path, params = {}) {
  const pageSize = 100
  const maxPages = 100
  const items = []
  let page = 1
  let pagination = null

  do {
    const response = await apiRequest({
      method: 'GET',
      url: path,
      params: { ...params, page, pageSize },
    })
    const pageItems = Array.isArray(response.data)
      ? response.data
      : Array.isArray(response.data?.items)
        ? response.data.items
        : null
    if (!pageItems) throw new ApiError(`The API returned an invalid list for ${path}.`, { code: 'INVALID_RESPONSE' })

    items.push(...pageItems)
    pagination = response.meta
    const hasMore = pagination?.hasMore
      ?? (Number.isFinite(pagination?.total) ? items.length < pagination.total : false)
    if (!hasMore) return { items, meta: pagination }
    page += 1
  } while (page <= maxPages)

  throw new ApiError(`The API returned more than ${maxPages} pages for ${path}.`, { code: 'PAGINATION_LIMIT' })
}
