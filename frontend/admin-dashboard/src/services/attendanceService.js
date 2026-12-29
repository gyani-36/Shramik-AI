import { attendanceTrend as demoTrend, demoWorkers } from '../data/mockData.js'
import { getAllPages } from './apiClient.js'
import { runServiceOperation } from './serviceMode.js'

const DAY_MS = 24 * 60 * 60 * 1000

function shiftDate(date, offset) {
  const value = new Date(`${date}T00:00:00Z`)
  value.setTime(value.getTime() + offset * DAY_MS)
  return value.toISOString().slice(0, 10)
}

function displayTime(value) {
  if (!value) return '—'
  const date = new Date(value)
  return Number.isNaN(date.getTime())
    ? '—'
    : date.toLocaleTimeString('en-IN', { hour: '2-digit', minute: '2-digit' })
}

function normalizeAttendance(record) {
  const workerName = typeof record.worker === 'object' ? record.worker.name : record.worker
  const workerId = record.workerId ?? record.worker?.id ?? record.id
  return {
    ...record,
    id: workerId,
    workerId,
    name: workerName ?? 'Worker record unavailable',
    worker: workerName ?? 'Worker record unavailable',
    project: typeof record.project === 'object' ? record.project.name : record.project ?? '',
    status: record.status ?? record.attendance ?? 'Not recorded',
    attendance: record.status ?? record.attendance ?? 'Not recorded',
    checkInLabel: displayTime(record.checkIn),
    checkOutLabel: displayTime(record.checkOut),
  }
}

function makeDemoRecords(date) {
  return demoWorkers.map((worker, index) => ({
    ...worker,
    workerId: worker.id,
    date,
    status: worker.attendance,
    checkInLabel: worker.attendance === 'Present'
      ? `${String(8 + (index % 2)).padStart(2, '0')}:${index % 3 ? '12' : '04'} AM`
      : '—',
    checkOutLabel: worker.attendance === 'Present'
      ? `${String(5 + (index % 2)).padStart(2, '0')}:${index % 3 ? '36' : '52'} PM`
      : '—',
  }))
}

function buildTrend(records, from) {
  return Array.from({ length: 30 }, (_, index) => {
    const date = shiftDate(from, index)
    const dailyRecords = records.filter((record) => record.date === date)
    const total = dailyRecords.length
    const present = total
      ? Math.round((dailyRecords.filter((record) => record.status === 'Present').length / total) * 100)
      : 0
    const absent = total
      ? Math.round((dailyRecords.filter((record) => record.status === 'Absent').length / total) * 100)
      : 0
    return {
      day: new Date(`${date}T00:00:00`).toLocaleDateString('en-IN', { day: 'numeric', month: 'short' }),
      present,
      absent,
    }
  })
}

async function getApiAttendance(date) {
  const from = shiftDate(date, -29)
  const response = await getAllPages('/attendance', { from, to: date })
  const records = response.items.map(normalizeAttendance)
  return { records, trend: buildTrend(records, from) }
}

export const attendanceService = {
  async getDashboardData(date) {
    return runServiceOperation({
      service: 'Attendance',
      api: async () => ({ ...await getApiAttendance(date), source: 'api' }),
      demo: async () => ({ records: makeDemoRecords(date), trend: demoTrend, source: 'demo' }),
    })
  },
}
