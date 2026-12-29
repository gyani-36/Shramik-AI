import {
  attendanceDistribution,
  attendanceTrend,
  dashboardTotals,
  demoActivity,
  demoComplaints,
  demoInsights,
  demoProjects,
  demoWorkers,
} from '../data/mockData.js'
import { apiRequest, createIdempotencyKey, getAllPages } from './apiClient.js'
import { runServiceOperation } from './serviceMode.js'

const workers = [...demoWorkers]
const complaintStorageKey = 'shramik-admin-demo-complaint-statuses'
const validComplaintStatuses = new Set(['Pending', 'Under Review', 'Resolved'])
let complaints

export { apiClient, setApiAccessToken } from './apiClient.js'

function getStoredComplaints() {
  if (complaints) return complaints

  const storedStatuses = window.localStorage.getItem(complaintStorageKey)
  let statuses = {}
  if (storedStatuses) {
    try {
      statuses = JSON.parse(storedStatuses)
    } catch (error) {
      throw new Error('Saved demonstration complaint statuses could not be read.', { cause: error })
    }

    if (!statuses || Array.isArray(statuses) || typeof statuses !== 'object') {
      throw new Error('Saved demonstration complaint statuses have an invalid format.')
    }
  }

  complaints = demoComplaints.map((item) => {
    const status = statuses[item.id]
    if (status !== undefined && !validComplaintStatuses.has(status)) {
      throw new Error(`Saved status for ${item.id} is invalid.`)
    }
    return { ...item, status: status ?? item.status }
  })
  return complaints
}

function normalizeWorker(worker) {
  return {
    ...worker,
    project: typeof worker.project === 'object' ? worker.project.name : worker.project,
    projectId: worker.projectId ?? (typeof worker.project === 'object' ? worker.project.id : null),
    attendance: worker.attendance ?? 'Not recorded',
    dailyWage: worker.dailyWage ?? (Number.isFinite(worker.dailyWagePaise) ? worker.dailyWagePaise / 100 : null),
    pendingWage: worker.pendingWage ?? (Number.isFinite(worker.amountPendingPaise) ? worker.amountPendingPaise / 100 : null),
  }
}

function normalizeComplaint(complaint) {
  return {
    ...complaint,
    worker: typeof complaint.worker === 'object' ? complaint.worker.name : complaint.worker,
    evidence: complaint.evidence ?? Boolean(complaint.evidenceFiles?.length),
    analysis: complaint.analysis ?? null,
  }
}

function languageCode(value) {
  const knownLanguages = {
    English: 'en-IN',
    Hindi: 'hi-IN',
    Telugu: 'te-IN',
    Marathi: 'mr-IN',
    Gujarati: 'gu-IN',
    Urdu: 'ur-IN',
    Odia: 'or-IN',
  }
  return knownLanguages[value] ?? value
}

async function getApiWorkers() {
  const response = await getAllPages('/workers', { search: '' })
  return response.items.map(normalizeWorker)
}

async function getApiComplaints() {
  const response = await getAllPages('/complaints')
  return response.items.map(normalizeComplaint)
}

export const adminService = {
  async getDashboard() {
    const currentComplaints = getStoredComplaints().map((item) => ({ ...item }))
    return {
      totals: dashboardTotals,
      attendanceTrend,
      attendanceDistribution,
      complaints: currentComplaints,
      projects: demoProjects,
      activity: demoActivity,
      insights: demoInsights,
      source: 'demo',
    }
  },

  async getWorkers() {
    return runServiceOperation({
      service: 'Workers',
      api: async () => ({ items: await getApiWorkers(), source: 'api' }),
      demo: async () => ({ items: workers.map((worker) => ({ ...worker })), source: 'demo' }),
    })
  },

  async addWorker(worker) {
    return runServiceOperation({
      service: 'Workers',
      api: async () => {
        const response = await apiRequest({
          method: 'POST',
          url: '/workers',
          headers: { 'Idempotency-Key': createIdempotencyKey() },
          data: {
            name: worker.name,
            phone: worker.phone,
            project: worker.project,
            projectId: worker.projectId ?? null,
            dailyWage: Number(worker.dailyWage),
            joined: worker.joined,
            language: languageCode(worker.language),
          },
        })
        if (!response.data || typeof response.data !== 'object') {
          throw new Error('The API returned an invalid worker record.')
        }
        return { worker: normalizeWorker(response.data), source: 'api' }
      },
      demo: async () => {
        const record = {
          ...worker,
          registrationStatus: 'Active',
          id: `SHR-${24030 + workers.length - demoWorkers.length}`,
        }
        workers.unshift(record)
        return { worker: { ...record }, source: 'demo' }
      },
    })
  },

  async getProjects() {
    return demoProjects.map((project) => ({ ...project }))
  },

  async getComplaints() {
    return runServiceOperation({
      service: 'Complaints',
      api: getApiComplaints,
      demo: async () => getStoredComplaints().map((item) => ({ ...item })),
    })
  },

  async updateComplaintStatus(id, status) {
    if (!validComplaintStatuses.has(status)) {
      throw new Error(`"${status}" is not a valid complaint status.`)
    }

    return runServiceOperation({
      service: 'Complaints',
      api: async () => {
        const response = await apiRequest({
          method: 'PATCH',
          url: `/complaints/${encodeURIComponent(id)}/status`,
          data: { status, reason: 'Status changed from the Admin Dashboard.' },
        })
        if (!response.data || typeof response.data !== 'object') {
          throw new Error('The API returned an invalid complaint record.')
        }
        return normalizeComplaint(response.data)
      },
      demo: async () => {
        const currentComplaints = getStoredComplaints()
        if (!currentComplaints.some((item) => item.id === id)) {
          throw new Error(`Complaint ${id} was not found.`)
        }

        const updatedComplaints = currentComplaints.map((item) => (
          item.id === id ? { ...item, status } : item
        ))
        const statuses = Object.fromEntries(updatedComplaints.map((item) => [item.id, item.status]))
        try {
          window.localStorage.setItem(complaintStorageKey, JSON.stringify(statuses))
        } catch (error) {
          throw new Error('The demonstration status could not be saved in this browser.', { cause: error })
        }

        complaints = updatedComplaints
        return { ...updatedComplaints.find((item) => item.id === id) }
      },
    })
  },
}
