import { useEffect, useState } from 'react'
import { api } from './api.js'
import { LANG_LABEL, translator } from './i18n.js'
import Start from './Start.jsx'
import Interview from './Interview.jsx'
import Progress from './Progress.jsx'
import Money from './Money.jsx'
import Partner from './Partner.jsx'
import Daily from './Daily.jsx'
import { Legal, Plan, Stress, Team, Verdict } from './Reports.jsx'

const TABS = ['verdict', 'money', 'stress', 'team', 'legal', 'plan', 'chat', 'daily']
const stored = () => { try { return localStorage.getItem('pakka-lang') } catch { return null } }

export default function App() {
  const [lang, setLang] = useState(stored() || 'en')
  const [config, setConfig] = useState({ llm: false, speech: false, ready: false })
  const [project, setProject] = useState(undefined)
  const [tab, setTab] = useState('verdict')
  const [peek, setPeek] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState(false)
  const t = translator(lang)

  useEffect(() => {
    api('/config').then((c) => setConfig({ ...c, ready: true })).catch(() => setError(true))
    api('/project').then((d) => { setProject(d.project); if (d.project && !stored()) setLang(d.project.lang) })
      .catch(() => { setProject(null); setError(true) })
  }, [])
  useEffect(() => { document.documentElement.lang = lang; try { localStorage.setItem('pakka-lang', lang) } catch { /* private mode */ } }, [lang])
  useEffect(() => {
    if (!project?.running) return
    const timer = setInterval(() => api('/project').then((d) => setProject(d.project)).catch(() => {}), 1500)
    return () => clearInterval(timer)
  }, [project?.running])

  // Every server call goes through here so the screen never gets stuck.
  async function call(path, options) {
    setBusy(true); setError(false)
    try {
      const d = await api(path, options)
      setProject(d.project !== undefined ? d.project : d)
      return true
    } catch {
      setError(true)
      api('/project').then((d) => setProject(d.project)).catch(() => {})
      return false
    } finally { setBusy(false) }
  }

  const analyse = (fresh) => { setPeek(false); setTab('verdict'); window.scrollTo(0, 0); return call('/analyze' + (fresh ? '?fresh=true' : ''), { method: 'POST' }) }
  const changeLang = (k) => {
    setLang(k)
    if (project && !project.running && project.lang !== k) {
      call('/language', { method: 'PUT', body: { lang: k } }).then((ok) => ok && project.current && call('/continue', { method: 'POST' }))
    }
  }
  async function more() { if (await call('/continue', { method: 'POST' })) window.scrollTo(0, 0) }
  async function wipe() {
    if (!window.confirm(t('delete_sure'))) return
    if (await call('/data', { method: 'DELETE' })) { setProject(null); setTab('verdict'); setPeek(false) }
  }

  const agentState = Object.values(project?.agents || {})
  const finished = agentState.length > 0 && agentState.every((s) => s === 'done')
  let screen = 'loading'
  if (project === null) screen = 'start'
  else if (project) {
    if (project.running) screen = 'progress'
    else if (project.current) screen = 'interview'
    else if (project.model && (finished || peek || project.edited)) screen = 'dashboard'
    else if (agentState.length) screen = 'progress'
    else screen = 'interview'
  }
  const shared = { config, lang, t, project, busy }

  return (
    <div className="app">
      <header className="noprint">
        <h1>Pakka <span>पक्का · పక్కా</span></h1>
        <div className="langs">{Object.entries(LANG_LABEL).map(([k, label]) => (
          <button key={k} className={k === lang ? 'on' : ''} disabled={busy} onClick={() => changeLang(k)}>{label}</button>))}</div>
      </header>
      {error && <p className="error" role="alert">{t('netError')}</p>}
      {screen === 'start' && <Start {...shared} onStart={(body) => call('/start', { method: 'POST', body })} />}
      {screen === 'interview' && <Interview {...shared} onAnalyse={() => analyse(!!project.model)} onContinue={more}
        onAnswer={(text) => call('/answer', { method: 'POST', body: { text } })} />}
      {screen === 'progress' && <Progress {...shared} onRetry={() => analyse(false)} onResults={() => setPeek(true)} />}
      {screen === 'dashboard' && (
        <>
          <nav className="noprint">{TABS.map((k) => <button key={k} className={k === tab ? 'on' : ''} onClick={() => setTab(k)}>{t('tab_' + k)}</button>)}</nav>
          <main>
            {tab === 'verdict' && <Verdict {...shared} onRerun={() => analyse(true)} onMore={more} />}
            {tab === 'money' && <Money {...shared} onSave={(model) => call('/model', { method: 'PUT', body: { model } })} />}
            {tab === 'stress' && <Stress {...shared} />}
            {tab === 'team' && <Team {...shared} />}
            {tab === 'legal' && <Legal {...shared} />}
            {tab === 'plan' && <Plan {...shared} />}
            {tab === 'chat' && <Partner {...shared} onSend={(message) => call('/chat', { method: 'POST', body: { message } })} />}
            {tab === 'daily' && <Daily {...shared} />}
          </main>
          {project.lang !== lang && <button className="ghost full noprint" onClick={() => analyse(true)}>{t('rerun')}</button>}
        </>
      )}
      {project && <button className="link noprint" onClick={wipe}>🗑️ {t('restart')}</button>}
    </div>
  )
}
