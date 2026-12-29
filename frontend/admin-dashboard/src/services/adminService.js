import axios from 'axios'
import { API_BASE_URL } from '../config.js'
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

const workers = [...demoWorkers]
const complaintStorageKey = 'shramik-admin-demo-complaint-statuses'
const validComplaintStatuses = new Set(['Pending', 'Under Review', 'Resolved'])
let complaints

export const apiClient = axios.create({
  baseURL: API_BASE_URL,
  timeout: 10000,
})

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
    }
  },
  async getWorkers() {
    return [...workers]
  },
  async addWorker(worker) {
    const record = {
      ...worker,
      id: `SHR-${24030 + workers.length - demoWorkers.length}`,
    }
    workers.unshift(record)
    return { ...record }
  },
  async getProjects() {
    return [...demoProjects]
  },
  async getComplaints() {
    return getStoredComplaints().map((item) => ({ ...item }))
  },
  async updateComplaintStatus(id, status) {
    if (!validComplaintStatuses.has(status)) {
      throw new Error(`"${status}" is not a valid complaint status.`)
    }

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
}
