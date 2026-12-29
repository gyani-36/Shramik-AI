import { useEffect, useMemo, useState } from 'react'
import {
  AlertTriangle, ArrowUpRight, BadgeCheck, BookOpen, Check, Clock3, FileCheck2, FilePlus2, FileText,
  FolderClock, ShieldAlert, ShieldCheck, Sparkles, UploadCloud, X,
} from 'lucide-react'
import { useNavigate, useSearchParams } from 'react-router-dom'
import { demoInjuryCases } from '../data/injuryClaimsData.js'
import { policyDetailSections } from '../data/policyKnowledgeData.js'
import { policyKnowledgeService } from '../services/policyKnowledgeService.js'
import { injuryClaimsService } from '../services/injuryClaimsService.js'
import { API_MODE } from '../config.js'
import { EmptyState, Modal, PageHeading, Panel, SearchField, StatCard, StatusBadge } from '../components/UI'

const policyTypes = [
  'Employer group accident insurance',
  'Employer employee compensation insurance',
  'Personal accident insurance',
  'Government notification',
  'Insurance certificate',
  'Employer policy schedule',
  'Claim form',
  'Other policy document',
]
const currentDate = new Date().toISOString().slice(0, 10)

function formatDate(value) {
  if (!value) return 'Not recorded'
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return 'Not recorded'
  return date.toLocaleDateString('en-IN', { day: 'numeric', month: 'short', year: 'numeric' })
}

function lifecycleStatus(policy) {
  if (!policy.expiryDate) return 'Active by recorded dates'
  return policy.expiryDate < currentDate
    ? 'Expired by recorded date'
    : 'Active by recorded dates'
}

function policyNeedsReview(policy) {
  return policy.verificationStatus === 'Pending verification'
    || policy.verificationStatus === 'Source checked · text not reviewed'
}

function statusFilterMatches(policy, filter) {
  if (filter === 'Active') return !policy.expiryDate || lifecycleStatus(policy) === 'Active by recorded dates'
  if (filter === 'Expired') return lifecycleStatus(policy) === 'Expired by recorded date'
  if (filter === 'Pending verification') return policyNeedsReview(policy)
  return true
}

function sourceDate(policy) {
  return policy.lastVerifiedAt ? new Date(policy.lastVerifiedAt).getTime() : null
}

function PolicyKnowledgePage({ search = '' }) {
  const navigate = useNavigate()
  const [searchParams, setSearchParams] = useSearchParams()
  const [policies, setPolicies] = useState([])
  const [caseRecords, setCaseRecords] = useState(API_MODE === 'demo' ? demoInjuryCases : [])
  const [caseRecordsSource, setCaseRecordsSource] = useState(API_MODE === 'demo' ? 'demo' : 'unknown')
  const [caseLoadError, setCaseLoadError] = useState('')
  const [caseReviews, setCaseReviews] = useState({})
  const [loading, setLoading] = useState(true)
  const [loadError, setLoadError] = useState('')
  const [reloadCount, setReloadCount] = useState(0)
  const [query, setQuery] = useState('')
  const [categoryFilter, setCategoryFilter] = useState('all')
  const [authorityFilter, setAuthorityFilter] = useState('all')
  const [workerFilter, setWorkerFilter] = useState('all')
  const [statusFilter, setStatusFilter] = useState('all')
  const [sortOrder, setSortOrder] = useState('latest')
  const [uploadOpen, setUploadOpen] = useState(false)
  const [savingPolicyId, setSavingPolicyId] = useState('')
  const [savingCaseReview, setSavingCaseReview] = useState(false)
  const [notice, setNotice] = useState(null)

  function retryLoad() {
    setLoadError('')
    setLoading(true)
    setReloadCount((value) => value + 1)
  }

  useEffect(() => {
    let active = true
    Promise.all([
      policyKnowledgeService.getPolicyDocuments(),
      policyKnowledgeService.getCaseReviews(),
    ])
      .then(([documents, reviews]) => {
        if (!active) return
        setPolicies(documents)
        setCaseReviews(reviews)
      })
      .catch((error) => {
        if (active) setLoadError(error.message || 'Policy library metadata could not be loaded.')
      })
      .finally(() => {
        if (active) setLoading(false)
      })
    return () => { active = false }
  }, [reloadCount])

  const requestedPolicyId = searchParams.get('policy')
  const caseId = searchParams.get('case')
  const selectedPolicy = policies.find((item) => item.id === requestedPolicyId) ?? null

  useEffect(() => {
    let active = true
    injuryClaimsService.getDashboardData()
      .then(({ cases, source }) => {
        if (!active) return
        setCaseRecords(cases)
        setCaseRecordsSource(source)
      })
      .catch((error) => {
        if (!active) return
        setCaseRecords([])
        setCaseRecordsSource('unavailable')
        setCaseLoadError(error.message || 'The linked injury record could not be loaded.')
      })
    return () => { active = false }
  }, [])

  const caseRecord = useMemo(
    () => caseRecords.find((item) => item.id === caseId) ?? null,
    [caseRecords, caseId],
  )

  const availableAuthorities = useMemo(
    () => [...new Set(policies.map((item) => item.issuer))].sort((a, b) => a.localeCompare(b)),
    [policies],
  )
  const availableWorkerCategories = useMemo(
    () => [...new Set(policies.flatMap((item) => item.workerCategories))].sort((a, b) => a.localeCompare(b)),
    [policies],
  )

  const queryText = `${search} ${query}`.trim().toLowerCase()
  const filteredPolicies = useMemo(() => {
    const matches = policies.filter((policy) => {
      const searchableText = [
        policy.title,
        policy.issuer,
        policy.policyType,
        policy.employer,
        policy.sourceLabel,
        ...policy.workerCategories,
      ].join(' ').toLowerCase()
      return (!queryText || searchableText.includes(queryText))
        && (categoryFilter === 'all' || policy.category === categoryFilter)
        && (authorityFilter === 'all' || policy.issuer === authorityFilter)
        && (workerFilter === 'all' || policy.workerCategories.includes(workerFilter))
        && statusFilterMatches(policy, statusFilter)
    })
    return matches.sort((a, b) => {
      const aDate = sourceDate(a)
      const bDate = sourceDate(b)
      if (aDate === null && bDate === null) return 0
      if (aDate === null) return 1
      if (bDate === null) return -1
      return sortOrder === 'latest' ? bDate - aDate : aDate - bDate
    })
  }, [policies, queryText, categoryFilter, authorityFilter, workerFilter, statusFilter, sortOrder])

  const readiness = useMemo(() => {
    const verified = policies.filter((item) => ['Verified official document', 'Verified official text'].includes(item.verificationStatus)).length
    const pending = policies.filter(policyNeedsReview).length
    const expired = policies.filter((item) => item.expiryDate && item.expiryDate < currentDate).length
    const awaitingIndexing = policies.filter((item) => !item.indexedAt).length
    const dates = policies.map((item) => item.updatedAt || item.sourceCheckedAt).filter(Boolean).sort()
    return { total: policies.length, verified, pending, expired, awaitingIndexing, updatedAt: dates.at(-1) ?? null }
  }, [policies])

  function setPolicyLocation(policyId, linkedCaseId = '') {
    const params = new URLSearchParams()
    params.set('policy', policyId)
    if (linkedCaseId) params.set('case', linkedCaseId)
    setSearchParams(params)
  }

  function closeDetails() {
    const params = new URLSearchParams(searchParams)
    params.delete('policy')
    params.delete('case')
    setSearchParams(params, { replace: true })
  }

  function openPolicy(policy) {
    setPolicyLocation(policy.id)
  }

  async function addPolicyUpload(details) {
    const added = await policyKnowledgeService.addPolicyUpload(details)
    setPolicies((current) => [added, ...current])
    setUploadOpen(false)
    setPolicyLocation(added.id)
    setNotice({
      type: 'success',
      message: added.isDemoUpload
        ? 'Demo metadata saved in this browser. The PDF was not uploaded or indexed.'
        : 'The policy record was sent to the configured backend. Verify its storage and indexing state before relying on it.',
    })
  }

  async function markUploadReviewed(policy) {
    setSavingPolicyId(policy.id)
    try {
      const updated = await policyKnowledgeService.markUploadReviewed(policy)
      setPolicies((current) => current.map((item) => item.id === updated.id ? updated : item))
      setNotice({
        type: 'success',
        message: updated.isDemoUpload
          ? 'Administrator review marker saved locally. This is not official verification.'
          : 'Human document review recorded by the backend. This does not confirm worker coverage or claim eligibility.',
      })
    } catch (error) {
      setNotice({ type: 'error', message: error.message || 'The demo review status could not be updated.' })
    } finally {
      setSavingPolicyId('')
    }
  }

  async function markCaseReviewed(policy) {
    if (!caseRecord) return
    setSavingCaseReview(true)
    try {
      const review = await policyKnowledgeService.markCaseAssessmentReviewed(caseRecord.id, policy.id)
      setCaseReviews((current) => ({ ...current, [`${caseRecord.id}:${policy.id}`]: review }))
      setNotice({ type: 'success', message: 'Case-policy review marker saved in this browser. No claim decision was made.' })
    } catch (error) {
      setNotice({ type: 'error', message: error.message || 'The case-policy review marker could not be saved.' })
    } finally {
      setSavingCaseReview(false)
    }
  }

  function navigateToInjuryCase(policy) {
    const firstCase = caseRecord?.potentialRoutes?.includes(policy.id)
      ? caseRecord
      : caseRecords.find((item) => item.potentialRoutes?.includes(policy.id))
    if (!firstCase) {
      setNotice({ type: 'error', message: 'No demonstration injury case is linked to this policy route.' })
      return
    }
    navigate(`/injury-claims?case=${encodeURIComponent(firstCase.id)}`)
  }

  if (loading) {
    return <div className="policy-loading" role="status"><span className="loading-spinner" /> Loading policy library metadata…</div>
  }

  if (loadError) {
    return (
      <>
        <PageHeading eyebrow="REFERENCE LIBRARY" title="Policy Knowledge Base" description="Browse source references and locally held demonstration document metadata." />
        <div className="inline-notice error" role="alert"><AlertTriangle size={17} />{loadError}<button className="button secondary compact" onClick={retryLoad}>Retry</button></div>
      </>
    )
  }

  const caseReview = caseRecord && selectedPolicy
    ? caseReviews[`${caseRecord.id}:${selectedPolicy.id}`]
    : null

  return (
    <>
      <PageHeading
        eyebrow="POLICY & DOCUMENTS"
        title="Policy Knowledge Base"
        description="Find official source references and review employer-provided policy metadata."
        actions={<button className="button primary" onClick={() => setUploadOpen(true)}><FilePlus2 size={17} /> Add document</button>}
      />
      {caseId && !caseRecord && caseLoadError && <div className="inline-notice error" role="alert">{caseLoadError} The policy record can still be reviewed independently.</div>}
      {!caseId && caseLoadError && <div className="inline-notice error" role="alert">Injury-case linkage is unavailable: {caseLoadError} The policy library remains available.</div>}

      {notice && <div className={`inline-notice ${notice.type}`} role={notice.type === 'error' ? 'alert' : 'status'} aria-live="polite">
        {notice.type === 'error' ? <AlertTriangle size={17} /> : <Check size={17} />}
        <span>{notice.message}</span>
        <button className="icon-button subtle" onClick={() => setNotice(null)} aria-label="Dismiss notification"><X size={16} /></button>
      </div>}

      <div className="policy-trust-banner">
        <ShieldAlert size={20} />
        <div><strong>{API_MODE === 'demo' ? 'Reference and demo metadata only' : 'Backend records still require verification'}</strong><p>{API_MODE === 'demo' ? 'Official policy text has not been analyzed here. Uploaded PDFs are not sent to a backend, retained, or indexed for AI retrieval.' : 'Use the returned verification and indexing metadata; an API record alone does not establish worker coverage or eligibility.'} Never infer worker coverage or eligibility from these records.</p></div>
      </div>

      <Panel
        className="policy-readiness-panel"
        title="AI knowledge-base readiness"
        subtitle={API_MODE === 'demo' ? 'Metadata-only readiness view · RAG and backend integrations are not connected' : 'Readiness is derived from backend metadata; indexing is not inferred by this dashboard'}
        action={<span className="policy-readiness-state"><span /> {API_MODE === 'demo' ? 'Demo metadata' : 'API metadata'}</span>}
      >
        <div className="policy-readiness-grid">
          <StatCard label="Policy documents" value={readiness.total} icon={FileText} />
          <StatCard label="Verified official documents" value={readiness.verified} change="Full source text review only" icon={BadgeCheck} tone="olive" />
          <StatCard label="Pending human review" value={readiness.pending} icon={Clock3} tone="sand" />
          <StatCard label="Expired by recorded date" value={readiness.expired} icon={AlertTriangle} tone="terra" />
          <StatCard label="Awaiting AI indexing" value={readiness.awaitingIndexing} change="No document content indexed" icon={FolderClock} tone="sand" />
          <article className="policy-update-card"><div className="stat-icon burgundy"><Sparkles size={19} /></div><div><span>Catalogue metadata updated</span><strong>{formatDate(readiness.updatedAt)}</strong><small>Not an AI index timestamp</small></div></article>
        </div>
      </Panel>

      <Panel
        className="policy-library-panel"
        title="Policy library"
        subtitle={`${filteredPolicies.length} of ${policies.length} records · lifecycle is based on recorded dates only`}
        action={<span className="policy-library-count"><BookOpen size={16} /> {policies.length} records</span>}
      >
        <div className="policy-filter-grid">
          <SearchField value={query} onChange={setQuery} placeholder="Search policy, authority or worker category..." />
          <label className="sr-only" htmlFor="policy-category-filter">Filter by policy category</label>
          <select id="policy-category-filter" className="select" value={categoryFilter} onChange={(event) => setCategoryFilter(event.target.value)}>
            <option value="all">All categories</option><option value="government">Government</option><option value="private">Private insurance</option>
          </select>
          <label className="sr-only" htmlFor="policy-authority-filter">Filter by issuing authority</label>
          <select id="policy-authority-filter" className="select" value={authorityFilter} onChange={(event) => setAuthorityFilter(event.target.value)}>
            <option value="all">All authorities</option>{availableAuthorities.map((issuer) => <option key={issuer} value={issuer}>{issuer}</option>)}
          </select>
          <label className="sr-only" htmlFor="policy-worker-filter">Filter by worker category</label>
          <select id="policy-worker-filter" className="select" value={workerFilter} onChange={(event) => setWorkerFilter(event.target.value)}>
            <option value="all">All worker categories</option>{availableWorkerCategories.map((category) => <option key={category} value={category}>{category}</option>)}
          </select>
          <label className="sr-only" htmlFor="policy-status-filter">Filter by document status</label>
          <select id="policy-status-filter" className="select" value={statusFilter} onChange={(event) => setStatusFilter(event.target.value)}>
            <option value="all">All document statuses</option><option value="Active">Active by recorded date</option><option value="Expired">Expired by recorded date</option><option value="Pending verification">Pending verification</option>
          </select>
          <label className="sr-only" htmlFor="policy-sort">Sort by verification date</label>
          <select id="policy-sort" className="select" value={sortOrder} onChange={(event) => setSortOrder(event.target.value)}>
            <option value="latest">Latest verification first</option><option value="oldest">Oldest verification first</option>
          </select>
        </div>

        {filteredPolicies.length ? <div className="policy-document-grid">
          {filteredPolicies.map((policy) => (
            <PolicyCard key={policy.id} policy={policy} onOpen={() => openPolicy(policy)} />
          ))}
        </div> : <EmptyState title="No policy records match" detail="Adjust the search or filters to see available policy references." />}
      </Panel>

      {uploadOpen && <PolicyUploadModal onClose={() => setUploadOpen(false)} onSubmit={addPolicyUpload} />}
      {selectedPolicy && <PolicyDetails
        key={`${selectedPolicy.id}:${caseRecord?.id ?? ''}`}
        policy={selectedPolicy}
        caseRecord={caseRecord}
        caseReview={caseReview}
        savingPolicy={savingPolicyId === selectedPolicy.id}
        savingCaseReview={savingCaseReview}
        onClose={closeDetails}
        onMarkUploadReviewed={() => markUploadReviewed(selectedPolicy)}
        onMarkCaseReviewed={() => markCaseReviewed(selectedPolicy)}
        onNavigateToCase={() => navigateToInjuryCase(selectedPolicy)}
        allowLocalCaseReview={caseRecordsSource === 'demo'}
      />}
    </>
  )
}

function PolicyCard({ policy, onOpen }) {
  const expired = lifecycleStatus(policy) === 'Expired by recorded date'
  return (
    <article className="policy-document-card">
      <div className="policy-card-topline">
        <span className={`policy-category-tag ${policy.category}`}>{policy.category === 'government' ? 'Government' : 'Private insurance'}</span>
        <StatusBadge>{policy.verificationStatus}</StatusBadge>
      </div>
      <button className="policy-card-title" onClick={onOpen}>{policy.title}<ArrowUpRight size={17} /></button>
      <p className="policy-card-issuer">{policy.issuer}</p>
      {policy.employer && <p className="policy-card-employer">Employer · {policy.employer}</p>}
      <div className="policy-worker-categories">{policy.workerCategories.map((category) => <span key={category}>{category}</span>)}</div>
      <div className="policy-card-meta">
        <div><span>Effective</span><strong>{formatDate(policy.effectiveDate)}</strong></div>
        <div><span>Expiry</span><strong className={expired ? 'expired-text' : ''}>{formatDate(policy.expiryDate)}</strong></div>
        <div><span>Last verified</span><strong>{formatDate(policy.lastVerifiedAt)}</strong></div>
      </div>
      <div className="policy-card-footer">
        <span className={`policy-date-state ${expired ? 'expired' : ''}`}>{lifecycleStatus(policy)}</span>
        <span className="policy-version">{policy.version}</span>
      </div>
      <div className="policy-card-actions">
        {policy.sourceUrl
          ? <a href={policy.sourceUrl} target="_blank" rel="noreferrer" className="policy-source-link">{policy.sourceLabel}<ArrowUpRight size={14} /></a>
          : <span className="policy-source-link muted">{policy.sourceLabel}</span>}
        <button className="button secondary compact" onClick={onOpen}>View details</button>
      </div>
    </article>
  )
}

function PolicyDetails({
  policy,
  caseRecord,
  caseReview,
  savingPolicy,
  savingCaseReview,
  onClose,
  onMarkUploadReviewed,
  onMarkCaseReviewed,
  onNavigateToCase,
  allowLocalCaseReview,
}) {
  return (
    <Modal title="Policy record details" onClose={onClose} size="wide-modal">
      <div className="policy-detail-head">
        <div>
          <span className={`policy-category-tag ${policy.category}`}>{policy.category === 'government' ? 'Government source reference' : 'Private policy record'}</span>
          <h3>{policy.title}</h3>
          <p>{policy.issuer}{policy.employer ? ` · ${policy.employer}` : ''}</p>
        </div>
        <StatusBadge>{policy.verificationStatus}</StatusBadge>
      </div>

      <div className="policy-detail-metadata">
        <div><span>Document version</span><strong>{policy.version}</strong></div>
        <div><span>Effective date</span><strong>{formatDate(policy.effectiveDate)}</strong></div>
        <div><span>Expiry date</span><strong>{formatDate(policy.expiryDate)}</strong></div>
        <div><span>Last verified</span><strong>{formatDate(policy.lastVerifiedAt)}</strong></div>
        <div><span>Source link checked</span><strong>{formatDate(policy.sourceCheckedAt)}</strong></div>
        <div><span>Record updated</span><strong>{formatDate(policy.updatedAt)}</strong></div>
        <div><span>Worker category</span><strong>{policy.workerCategories.join('; ')}</strong></div>
      </div>

      <div className="policy-source-panel">
        <ShieldCheck size={18} />
        <div><strong>{policy.sourceLabel}</strong><span>{policy.sourceType} · {lifecycleStatus(policy)}</span></div>
        {policy.sourceUrl && <a href={policy.sourceUrl} target="_blank" rel="noreferrer" className="button secondary compact">Open source <ArrowUpRight size={14} /></a>}
      </div>

      {policy.fileName && <div className="policy-upload-note"><FileText size={16} /><span><strong>{policy.isDemoUpload ? 'Demo upload metadata:' : 'Uploaded document:'}</strong> {policy.fileName}{Number.isFinite(policy.fileSize) ? ` · ${(policy.fileSize / 1024).toFixed(0)} KB` : ''}. {policy.isDemoUpload ? 'The file contents are not stored in this dashboard.' : 'Use the authorized backend file route to access the stored document.'}</span></div>}

      <div className="policy-detail-sections">
        {policyDetailSections.map((section) => (
          <section className="policy-detail-section" key={section.key}>
            <h4>{section.label}</h4>
            <p>{policy[section.key] || 'Not available in this demo record. Review the linked authority or complete policy wording.'}</p>
          </section>
        ))}
      </div>

      {caseRecord && (
        <CasePolicyAssessment
          policy={policy}
          injuryCase={caseRecord}
          review={caseReview}
          saving={savingCaseReview}
          allowLocalReview={allowLocalCaseReview}
          onMarkReviewed={onMarkCaseReviewed}
          onNavigateToCase={onNavigateToCase}
        />
      )}

      {(policy.isDemoUpload || (API_MODE !== 'demo' && policy.fileId))
        && ['Pending verification', 'Source checked · text not reviewed'].includes(policy.verificationStatus)
        && (
        <div className="policy-review-action">
          <div><strong>Administrator document review</strong><span>Record a human review of this document version. This does not establish worker coverage, eligibility, or claim approval.</span></div>
          <button className="button primary" disabled={savingPolicy} onClick={onMarkUploadReviewed}>
            {savingPolicy ? 'Saving…' : <><Check size={16} /> Mark review recorded</>}
          </button>
        </div>
      )}
      {policy.isDemoUpload && policy.reviewedAt && <p className="policy-review-footnote">Administrator review marker saved locally on {formatDate(policy.reviewedAt)}. This is not official verification.</p>}

      <p className="modal-footnote">Source references and review markers are not a legal opinion, verified coverage, an eligibility decision, or claim approval.</p>
    </Modal>
  )
}

function CasePolicyAssessment({ policy, injuryCase, review, saving, allowLocalReview, onMarkReviewed, onNavigateToCase }) {
  const isLinked = injuryCase.potentialRoutes?.includes(policy.id)
  return (
    <section className="case-policy-assessment">
      <div className="case-policy-heading">
        <div><span className="detail-label">INJURY CLAIMS CONNECTION</span><h4>Preliminary case-policy review</h4></div>
        <StatusBadge>{review ? 'Admin review recorded · demo' : 'Human review required'}</StatusBadge>
      </div>
      <div className="case-policy-facts">
        <div><span>Injury case</span><strong>{injuryCase.id} · {injuryCase.worker}</strong></div>
        <div><span>Employer / worksite</span><strong>{injuryCase.employer} · {injuryCase.worksite}</strong></div>
        <div><span>Possible route match</span><strong>{isLinked ? 'Listed as a possible route for review' : 'No route match recorded'}</strong></div>
      </div>
      <div className="case-policy-note"><Sparkles size={16} /><span><strong>Preliminary case note — not policy wording</strong>{injuryCase.policyClause}</span></div>
      <div className="case-policy-documents">
        <div><h5>Missing case documents</h5><ul>{(injuryCase.missingDocuments ?? []).map((item) => <li key={item}><Clock3 size={14} />{item}</li>)}</ul></div>
        <div><h5>Documents noted on case</h5><ul>{(injuryCase.policyDocuments ?? []).map((item) => <li key={item}><FileCheck2 size={14} />{item}</li>)}</ul></div>
      </div>
      <div className="case-policy-safety"><ShieldAlert size={16} /><span>Coverage and eligibility remain unverified. Case-policy review markers are local demo-only; they never approve a claim.</span></div>
      <div className="case-policy-actions">
        <button className="button secondary compact" onClick={onNavigateToCase}>Open injury case <ArrowUpRight size={14} /></button>
        {!review
          ? <button className="button primary compact" onClick={onMarkReviewed} disabled={saving || !allowLocalReview}>{saving ? 'Saving…' : allowLocalReview ? <><Check size={15} /> Mark assessment reviewed locally</> : 'Backend review route not defined'}</button>
          : <span className="policy-review-local">Reviewed locally · {formatDate(review.reviewedAt)}</span>}
      </div>
    </section>
  )
}

function PolicyUploadModal({ onClose, onSubmit }) {
  const [file, setFile] = useState(null)
  const [error, setError] = useState('')
  const [saving, setSaving] = useState(false)
  const [form, setForm] = useState({
    title: '',
    issuer: '',
    category: 'private',
    policyType: policyTypes[0],
    employer: '',
    workerCategory: '',
    effectiveDate: '',
    expiryDate: '',
    source: '',
  })

  function updateField(event) {
    setForm((current) => ({ ...current, [event.target.name]: event.target.value }))
  }

  async function submit(event) {
    event.preventDefault()
    setError('')
    if (!file) {
      setError('Choose a PDF document to continue.')
      return
    }
    setSaving(true)
    try {
      await onSubmit({ ...form, file, fileName: file.name, fileSize: file.size })
    } catch (uploadError) {
      setError(uploadError.message || 'The demo document metadata could not be saved.')
    } finally {
      setSaving(false)
    }
  }

  return (
    <Modal title="Add policy document" onClose={onClose} size="wide-modal">
      <div className="policy-upload-disclaimer"><UploadCloud size={18} /><span><strong>{API_MODE === 'demo' ? 'Demo upload only.' : API_MODE === 'api' ? 'Backend upload mode.' : 'API upload with demo fallback.'}</strong> {API_MODE === 'demo' ? 'The selected PDF is not transferred, stored, or indexed. Only its filename and metadata are saved in this browser.' : API_MODE === 'api' ? 'The PDF will be sent to the configured backend. Storage and indexing depend on the backend response.' : 'The PDF is sent only if the documented endpoint is available; local fallback stores metadata only. Check the workspace notice after saving.'}</span></div>
      <form className="policy-upload-form" onSubmit={submit}>
        <label className="policy-file-picker"><input type="file" accept="application/pdf,.pdf" onChange={(event) => setFile(event.target.files?.[0] ?? null)} /><span><UploadCloud size={21} /><strong>{file?.name ?? 'Choose a PDF policy document'}</strong><small>Policy, insurance certificate, policy schedule, claim form, or government notification</small></span></label>
        <div className="policy-form-grid">
          <label className="form-field"><span>Document title *</span><input name="title" value={form.title} onChange={updateField} required maxLength={140} /></label>
          <label className="form-field"><span>Provider / issuing authority *</span><input name="issuer" value={form.issuer} onChange={updateField} required maxLength={140} /></label>
          <label className="form-field"><span>Policy category *</span><select name="category" value={form.category} onChange={updateField}><option value="government">Government policy / notification</option><option value="private">Private insurance / employer document</option></select></label>
          <label className="form-field"><span>Policy type *</span><select name="policyType" value={form.policyType} onChange={updateField}>{policyTypes.map((type) => <option key={type}>{type}</option>)}</select></label>
          <label className="form-field"><span>Employer (if applicable)</span><input name="employer" value={form.employer} onChange={updateField} maxLength={140} /></label>
          <label className="form-field"><span>Applicable worker category *</span><input name="workerCategory" value={form.workerCategory} onChange={updateField} required maxLength={140} /></label>
          <label className="form-field"><span>Effective date</span><input name="effectiveDate" type="date" value={form.effectiveDate} onChange={updateField} /></label>
          <label className="form-field"><span>Expiry date</span><input name="expiryDate" type="date" value={form.expiryDate} onChange={updateField} /></label>
          <label className="form-field full"><span>Source URL or reference *</span><input name="source" value={form.source} onChange={updateField} required maxLength={500} placeholder="Official source URL or employer-provided reference" /></label>
        </div>
        {error && <div className="inline-notice error" role="alert"><AlertTriangle size={16} />{error}</div>}
        <div className="policy-upload-footer"><span>Uploaded metadata will be marked pending verification.</span><div><button type="button" className="button secondary" onClick={onClose}>Cancel</button><button type="submit" className="button primary" disabled={saving}>{saving ? 'Saving…' : <><FilePlus2 size={16} /> {API_MODE === 'demo' ? 'Save demo metadata' : 'Upload document'}</>}</button></div></div>
      </form>
    </Modal>
  )
}

export default PolicyKnowledgePage
