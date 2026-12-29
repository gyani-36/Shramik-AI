import { demoClaims, demoInjuryCases } from '../data/injuryClaimsData.js'
import { apiRequest, createIdempotencyKey, getAllPages } from './apiClient.js'
import { runServiceOperation } from './serviceMode.js'

const claimStatusKey = 'shramik-admin-demo-claim-statuses'
const validClaimStatuses = new Set(['Documents Needed', 'Draft', 'Submitted', 'Under Review', 'Follow-up Required', 'Approved', 'Rejected'])

let claims

function readStatusMap(key) {
  let stored
  try {
    stored = window.localStorage.getItem(key)
  } catch (error) {
    throw new Error('Saved demo claim statuses could not be read from this browser.', { cause: error })
  }
  if (!stored) return {}

  let statusMap
  try {
    statusMap = JSON.parse(stored)
  } catch (error) {
    throw new Error('Saved demo claim statuses contain invalid data.', { cause: error })
  }
  if (!statusMap || Array.isArray(statusMap) || typeof statusMap !== 'object') {
    throw new Error('Saved demo claim statuses have an invalid format.')
  }

  const knownIds = new Set(demoClaims.map((record) => record.id))
  for (const [id, status] of Object.entries(statusMap)) {
    if (!knownIds.has(id) || !validClaimStatuses.has(status)) {
      throw new Error(`Saved demo claim status for ${id} is invalid.`)
    }
  }
  return statusMap
}

function getClaimRecords() {
  if (!claims) {
    const statuses = readStatusMap(claimStatusKey)
    claims = demoClaims.map((item) => ({ ...item, status: statuses[item.id] ?? item.status, documents: [...item.documents] }))
  }
  return claims
}

function saveStatusMap(records) {
  const statuses = Object.fromEntries(records.map((item) => [item.id, item.status]))
  try {
    window.localStorage.setItem(claimStatusKey, JSON.stringify(statuses))
  } catch (error) {
    throw new Error('The demo claim status could not be saved in this browser.', { cause: error })
  }
}

function normalizeCase(record) {
  return {
    ...record,
    worker: typeof record.worker === 'object' ? record.worker.name : record.worker,
    status: record.caseStatus ?? record.status ?? 'Awaiting Verification',
    caseStatus: record.caseStatus ?? record.status ?? 'Awaiting Verification',
    policyDocuments: Array.isArray(record.policyDocuments) ? record.policyDocuments : [],
    potentialRoutes: Array.isArray(record.potentialRoutes) ? record.potentialRoutes : [],
    supportingEvidence: Array.isArray(record.supportingEvidence) ? record.supportingEvidence : [],
    missingDocuments: Array.isArray(record.missingDocuments) ? record.missingDocuments : [],
    preparationSteps: Array.isArray(record.preparationSteps) ? record.preparationSteps : [],
    policyClause: record.policyClause ?? 'No preliminary case note is available for this record.',
    verificationStatus: record.verificationStatus ?? 'Documents pending verification',
  }
}

function normalizeClaim(record) {
  return {
    ...record,
    routeName: record.routeName ?? record.routeId,
    documents: Array.isArray(record.documents) ? record.documents : [],
    status: record.status ?? 'Documents Needed',
    followUp: record.followUp ?? 'Follow-up information is not available.',
  }
}

async function getApiDashboardData() {
  const [caseResponse, claimResponse] = await Promise.all([
    getAllPages('/injury-cases'),
    getAllPages('/insurance-claims'),
  ])
  return {
    cases: caseResponse.items.map(normalizeCase),
    claims: claimResponse.items.map(normalizeClaim),
  }
}

export const injuryClaimsService = {
  async getDashboardData() {
    return runServiceOperation({
      service: 'Injury cases and insurance claims',
      api: async () => ({ ...await getApiDashboardData(), source: 'api' }),
      demo: async () => ({
        cases: demoInjuryCases.map((item) => ({ ...item, status: item.caseStatus })),
        claims: getClaimRecords().map((item) => ({ ...item, documents: [...item.documents] })),
        source: 'demo',
      }),
    })
  },

  async updateClaimStatus(id, status) {
    if (!validClaimStatuses.has(status)) throw new Error(`"${status}" is not a valid claim status.`)

    return runServiceOperation({
      service: 'Insurance claims',
      api: async () => {
        const response = await apiRequest({
          method: 'PATCH',
          url: `/insurance-claims/${encodeURIComponent(id)}/status`,
          data: { status, reason: 'Status changed from the Admin Dashboard.' },
        })
        if (!response.data || typeof response.data !== 'object') {
          throw new Error('The API returned an invalid claim record.')
        }
        return normalizeClaim(response.data)
      },
      demo: async () => {
        const records = getClaimRecords()
        if (!records.some((item) => item.id === id)) throw new Error(`Claim ${id} was not found.`)

        const updated = records.map((item) => item.id === id ? { ...item, status } : item)
        saveStatusMap(updated)
        claims = updated
        const claim = updated.find((item) => item.id === id)
        return { ...claim, documents: [...claim.documents] }
      },
    })
  },

  async createInjuryCase(report) {
    return runServiceOperation({
      service: 'Injury cases',
      api: async () => {
        const response = await apiRequest({
          method: 'POST',
          url: '/injury-cases',
          headers: { 'Idempotency-Key': createIdempotencyKey() },
          data: report,
        })
        return normalizeCase(response.data)
      },
      demo: async () => {
        throw new Error('Injury reporting is not available in the Admin demonstration workflow.')
      },
    })
  },

  async createInsuranceClaim(claim) {
    return runServiceOperation({
      service: 'Insurance claims',
      api: async () => {
        const response = await apiRequest({
          method: 'POST',
          url: '/insurance-claims',
          headers: { 'Idempotency-Key': createIdempotencyKey() },
          data: claim,
        })
        return normalizeClaim(response.data)
      },
      demo: async () => {
        throw new Error('Claim creation is not available in the Admin demonstration workflow.')
      },
    })
  },
}
