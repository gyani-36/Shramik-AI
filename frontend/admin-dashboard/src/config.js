const configuredApiUrl = (import.meta.env.VITE_API_BASE_URL || '')
  .trim()
  .replace(/\/+$/, '')
const apiOrigin = configuredApiUrl || 'http://localhost:8000'

export const API_BASE_URL = apiOrigin.endsWith('/api/v1')
  ? apiOrigin
  : `${apiOrigin}/api/v1`

export const API_MODE = import.meta.env.VITE_API_MODE || 'demo'
export const API_MODES = Object.freeze(['demo', 'api', 'api-with-demo-fallback'])
export const API_FALLBACK_EVENT = 'shramik:api-demo-fallback'

if (!API_MODES.includes(API_MODE)) {
  throw new Error(`Unsupported VITE_API_MODE "${API_MODE}". Use ${API_MODES.join(', ')}.`)
}
