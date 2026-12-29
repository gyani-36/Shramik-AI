import { useMemo, useState } from 'react'
import { ArrowRight, BriefcaseBusiness, CalendarDays, MapPin, Users } from 'lucide-react'
import { demoProjects } from '../data/mockData'
import { PageHeading, Panel, ProgressBar, SearchField, StatCard, StatusBadge } from '../components/UI'

function daysRemaining(endDate) {
  return Math.max(0, Math.ceil((new Date(`${endDate}T00:00:00`) - new Date('2026-12-29T00:00:00')) / 86400000))
}

function ProjectsPage({ search = '' }) {
  const [query, setQuery] = useState('')
  const [status, setStatus] = useState('All projects')
  const projects = useMemo(() => demoProjects.filter((project) => {
    const q = `${query} ${search}`.trim().toLowerCase()
    return (!q || `${project.name} ${project.location} ${project.id}`.toLowerCase().includes(q)) && (status === 'All projects' || project.status === status)
  }), [query, search, status])

  return (
    <>
      <PageHeading eyebrow="PUBLIC WORKS PORTFOLIO" title="Projects" description="Track delivery, workforce allocation and key dates across active works." actions={<button className="button button-primary" onClick={() => window.print()}><BriefcaseBusiness size={16} /> Project summary</button>} />
      <div className="stats-grid three-stats">
        <StatCard label="Active projects" value="12" change="Across 4 districts" icon={BriefcaseBusiness} tone="burgundy" />
        <StatCard label="Workers assigned" value="751" change="Across displayed projects" icon={Users} tone="olive" />
        <StatCard label="Average completion" value="55%" change="2 milestones this month" icon={CalendarDays} tone="sand" />
      </div>
      <Panel className="project-list-panel" title="Active projects" subtitle={`${projects.length} projects shown`}>
        <div className="table-toolbar"><SearchField value={query} onChange={setQuery} placeholder="Search projects or locations..." /><select className="select" value={status} onChange={(event) => setStatus(event.target.value)}><option>All projects</option><option>On track</option><option>Needs attention</option></select></div>
        <div className="project-cards-grid">{projects.map((project) => <article className="project-card" key={project.id}>
          <div className="project-card-top"><span className={`project-marker ${project.color}`} /><span className="project-id">{project.id}</span><StatusBadge>{project.status}</StatusBadge></div>
          <h3>{project.name}</h3><div className="project-location"><MapPin size={14} />{project.location}</div>
          <div className="project-metrics"><span><Users size={15} /><strong>{project.workers}</strong> workers</span><span><CalendarDays size={15} /><strong>{daysRemaining(project.end)}</strong> days left</span></div>
          <div className="project-dates"><span>START<strong>{new Date(`${project.start}T00:00:00`).toLocaleDateString('en-IN', { day: 'numeric', month: 'short', year: 'numeric' })}</strong></span><span>EXPECTED COMPLETION<strong>{new Date(`${project.end}T00:00:00`).toLocaleDateString('en-IN', { day: 'numeric', month: 'short', year: 'numeric' })}</strong></span></div>
          <div className="project-progress-heading"><span>Overall completion</span><strong>{project.progress}%</strong></div><ProgressBar value={project.progress} tone={project.color} />
          {project.status === 'Needs attention' && <div className="project-attention"><span>Review schedule and roster updates</span><ArrowRight size={14} /></div>}
        </article>)}</div>
      </Panel>
    </>
  )
}

export default ProjectsPage
