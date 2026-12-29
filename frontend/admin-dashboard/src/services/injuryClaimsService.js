import { demoClaims, demoInjuryCases } from '../data/injuryClaimsData.js'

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

export const injuryClaimsService = {
  async getDashboardData() {
    return {
      cases: demoInjuryCases.map((item) => ({ ...item, status: item.caseStatus })),
      claims: getClaimRecords().map((item) => ({ ...item, documents: [...item.documents] })),
    }
  },

  async updateClaimStatus(id, status) {
    if (!validClaimStatuses.has(status)) throw new Error(`"${status}" is not a valid claim status.`)
    const records = getClaimRecords()
    if (!records.some((item) => item.id === id)) throw new Error(`Claim ${id} was not found.`)

    const updated = records.map((item) => item.id === id ? { ...item, status } : item)
    saveStatusMap(updated)
    claims = updated
    const claim = updated.find((item) => item.id === id)
    return { ...claim, documents: [...claim.documents] }
  },
}
