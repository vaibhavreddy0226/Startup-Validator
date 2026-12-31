const ICON = { waiting: '⚪', working: '🟡', done: '✅', failed: '❌' }

export default function Progress({ t, project, onRetry, onResults }) {
  return (
    <main className="card">
      <h2>{t('teamWorking')}</h2>
      {project.order.map((a) => {
        const s = project.agents[a] || 'waiting'
        return <p key={a} className={'agent ' + s}>{ICON[s]} <b>{t('a_' + a)}</b><span>{t('st_' + s)}</span></p>
      })}
      {!project.running && (
        <>
          <p className="error">{t('netError')}</p>
          {project.error && <p className="hint">{project.error}</p>}
          <button className="primary full" onClick={onRetry}>{t('retry')}</button>
          {project.model && <button className="ghost full" onClick={onResults}>{t('seeResults')}</button>}
        </>
      )}
    </main>
  )
}
