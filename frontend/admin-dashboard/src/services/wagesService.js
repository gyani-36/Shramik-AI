import { demoWorkers } from '../data/mockData.js'
import { getAllPages } from './apiClient.js'
import { runServiceOperation } from './serviceMode.js'

function normalizeWage(record) {
  const workerName = typeof record.worker === 'object' ? record.worker.name : record.worker
  const workerId = record.workerId ?? record.worker?.id
  const dailyWage = record.dailyWage
    ?? (Number.isFinite(record.dailyWagePaise) ? record.dailyWagePaise / 100 : null)
  const pendingWage = Number.isFinite(record.amountPendingPaise)
    ? record.amountPendingPaise / 100
    : record.pendingWage ?? 0

  return {
    ...record,
    id: workerId ?? record.id,
    recordId: record.id,
    workerId,
    name: workerName ?? 'Worker record unavailable',
    worker: workerName ?? 'Worker record unavailable',
    project: typeof record.project === 'object' ? record.project.name : record.project ?? '',
    dailyWage,
    pendingWage,
    monthlyWage: Number.isFinite(record.netAmountPaise)
      ? record.netAmountPaise / 100
      : Number.isFinite(record.grossAmountPaise)
        ? record.grossAmountPaise / 100
        : null,
    paymentStatus: record.status ?? (pendingWage > 0 ? 'Payment pending' : 'Paid'),
  }
}

function demoWageData() {
  return {
    records: demoWorkers.map((worker) => ({
      ...worker,
      workerId: worker.id,
      monthlyWage: worker.dailyWage * 26,
      paymentStatus: worker.pendingWage ? 'Payment pending' : 'Paid',
    })),
    totals: null,
  }
}

async function getApiWageData() {
  const response = await getAllPages('/wages')
  const records = response.items.map(normalizeWage)
  return {
    records,
    totals: records.reduce((result, record) => ({
      payablePaise: result.payablePaise + (Number(record.netAmountPaise) || 0),
      paidPaise: result.paidPaise + (Number(record.amountPaidPaise) || 0),
      pendingPaise: result.pendingPaise + (Number(record.amountPendingPaise) || 0),
    }), { payablePaise: 0, paidPaise: 0, pendingPaise: 0 }),
  }
}

export const wagesService = {
  async getWageData() {
    return runServiceOperation({
      service: 'Wages',
      api: async () => ({ ...await getApiWageData(), source: 'api' }),
      demo: async () => ({ ...demoWageData(), source: 'demo' }),
    })
  },
}
