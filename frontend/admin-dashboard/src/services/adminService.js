import axios from 'axios'
import { API_BASE_URL } from '../config'
import {
  attendanceDistribution,
  attendanceTrend,
  dashboardTotals,
  demoActivity,
  demoComplaints,
  demoInsights,
  demoProjects,
  demoWorkers,
} from '../data/mockData'

const workers = [...demoWorkers]
const complaints = [...demoComplaints]

export const apiClient = axios.create({
  baseURL: API_BASE_URL,
  timeout: 10000,
})

export const adminService = {
  async getDashboard() {
    return {
      totals: dashboardTotals,
      attendanceTrend,
      attendanceDistribution,
      complaints: [...complaints],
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
    return [...complaints]
  },
  async updateComplaintStatus(id, status) {
    const complaint = complaints.find((item) => item.id === id)
    if (!complaint) throw new Error(`Complaint ${id} was not found.`)
    complaint.status = status
    return { ...complaint }
  },
}
