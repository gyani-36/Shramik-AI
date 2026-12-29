import { demoInjuryCases } from '../data/injuryClaimsData.js'
import { demoPolicyDocuments } from '../data/policyKnowledgeData.js'

const uploadsStorageKey = 'shramik-admin-demo-policy-uploads'
const caseReviewsStorageKey = 'shramik-admin-demo-policy-case-reviews'
const knownPolicyIds = new Set(demoPolicyDocuments.map((item) => item.id))
const knownCaseIds = new Set(demoInjuryCases.map((item) => item.id))

function readStorage(key, label, fallback) {
  let stored
  try {
    stored = window.localStorage.getItem(key)
  } catch (error) {
    throw new Error(`Saved ${label} could not be read from this browser.`, { cause: error })
  }
  if (!stored) return fallback

  try {
    return JSON.parse(stored)
  } catch (error) {
    throw new Error(`Saved ${label} contains invalid data.`, { cause: error })
  }
}

function getUploads() {
  const uploads = readStorage(uploadsStorageKey, 'policy upload metadata', [])
  if (!Array.isArray(uploads) || uploads.some((item) => (
    !item || typeof item !== 'object' || typeof item.id !== 'string' || typeof item.title !== 'string'
  ))) {
    throw new Error('Saved policy upload metadata has an invalid format.')
  }
  return uploads
}

function getReviews() {
  const reviews = readStorage(caseReviewsStorageKey, 'case policy reviews', {})
  if (!reviews || Array.isArray(reviews) || typeof reviews !== 'object') {
    throw new Error('Saved case policy reviews have an invalid format.')
  }
  for (const [key, value] of Object.entries(reviews)) {
    if (typeof key !== 'string' || !value || typeof value.reviewedAt !== 'string') {
      throw new Error('Saved case policy review metadata has an invalid format.')
    }
  }
  return reviews
}

function saveStorage(key, value, label) {
  try {
    window.localStorage.setItem(key, JSON.stringify(value))
  } catch (error) {
    throw new Error(`The ${label} could not be saved in this browser.`, { cause: error })
  }
}

function clonePolicy(policy) {
  return { ...policy, workerCategories: [...policy.workerCategories], relatedRoutes: [...policy.relatedRoutes] }
}

function validateSource(source) {
  const value = String(source ?? '').trim()
  if (!value) throw new Error('Add a source URL or source reference.')

  if (/^https?:\/\//i.test(value)) {
    let url
    try {
      url = new URL(value)
    } catch (error) {
      throw new Error('The source URL is invalid.', { cause: error })
    }
    if (!['http:', 'https:'].includes(url.protocol)) throw new Error('Only HTTP and HTTPS source links are allowed.')
    return { sourceLabel: value, sourceUrl: url.href }
  }

  return { sourceLabel: value, sourceUrl: '' }
}

export const policyKnowledgeService = {
  async getPolicyDocuments() {
    const uploads = getUploads()
    return [...demoPolicyDocuments.map(clonePolicy), ...uploads.map(clonePolicy)]
  },

  async getCaseReviews() {
    return { ...getReviews() }
  },

  async addPolicyUpload(details) {
    const title = String(details.title ?? '').trim()
    const issuer = String(details.issuer ?? '').trim()
    const policyType = String(details.policyType ?? '').trim()
    const workerCategory = String(details.workerCategory ?? '').trim()
    const source = validateSource(details.source)
    if (!title || !issuer || !policyType || !workerCategory || !details.fileName) {
      throw new Error('Choose a PDF and complete the required document metadata.')
    }
    if (details.expiryDate && details.effectiveDate && details.expiryDate < details.effectiveDate) {
      throw new Error('The expiry date cannot be earlier than the effective date.')
    }

    const now = new Date().toISOString()
    const policy = {
      id: `upload-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 7)}`,
      title,
      issuer,
      category: details.category === 'government' ? 'government' : 'private',
      policyType,
      workerCategories: [workerCategory],
      effectiveDate: details.effectiveDate || null,
      expiryDate: details.expiryDate || null,
      lastVerifiedAt: null,
      sourceCheckedAt: null,
      sourceUrl: source.sourceUrl,
      sourceLabel: source.sourceLabel,
      sourceType: 'Administrator upload · demo metadata only',
      verificationStatus: 'Pending verification',
      version: 'Upload v1 · pending review',
      employer: String(details.employer ?? '').trim(),
      overview: 'Administrator-uploaded demo metadata. The PDF itself is not uploaded to a backend, retained, or indexed in this workflow.',
      eligibility: 'Not assessed. Review the source document and current worker records before making any eligibility statement.',
      benefits: 'Not extracted. Review the original policy document; this demo stores metadata only.',
      exclusions: 'Not extracted. Review the complete original policy wording.',
      claimProcedure: 'Not extracted. Confirm the current process from the issuing authority or insurer.',
      requiredDocuments: 'Not extracted. Confirm requirements from the source document or insurer.',
      clauses: 'No clauses are indexed or stored in this demo workflow.',
      fileName: String(details.fileName),
      fileSize: Number(details.fileSize) || 0,
      isDemoUpload: true,
      reviewedAt: null,
      indexedAt: null,
      updatedAt: now.slice(0, 10),
      relatedRoutes: [],
    }
    const uploads = getUploads()
    uploads.unshift(policy)
    saveStorage(uploadsStorageKey, uploads, 'demo policy metadata')
    return clonePolicy(policy)
  },

  async markUploadReviewed(id) {
    const uploads = getUploads()
    const current = uploads.find((item) => item.id === id && item.isDemoUpload)
    if (!current) throw new Error('This uploaded demo document could not be found.')

    const updated = { ...current, verificationStatus: 'Admin review recorded · demo', reviewedAt: new Date().toISOString() }
    saveStorage(uploadsStorageKey, uploads.map((item) => item.id === id ? updated : item), 'demo policy review')
    return clonePolicy(updated)
  },

  async markCaseAssessmentReviewed(caseId, policyId) {
    const injuryCase = demoInjuryCases.find((item) => item.id === caseId)
    if (!knownCaseIds.has(caseId) || !knownPolicyIds.has(policyId) || !injuryCase?.potentialRoutes.includes(policyId)) {
      throw new Error('This policy is not linked to the selected demonstration injury case.')
    }

    const key = `${caseId}:${policyId}`
    const reviews = getReviews()
    const review = { caseId, policyId, reviewedAt: new Date().toISOString(), status: 'Admin review recorded · demo' }
    saveStorage(caseReviewsStorageKey, { ...reviews, [key]: review }, 'case policy review')
    return { ...review }
  },
}
