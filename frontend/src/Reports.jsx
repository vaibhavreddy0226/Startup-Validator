import { Listen, rupees } from './ui.jsx'

const ICON = { go: '✅', fix: '⚠️', stop: '🛑' }
const List = ({ title, items }) => items?.length > 0 && <section className="card"><h3>{title}</h3><ul>{items.map((x, i) => <li key={i}>{x}</li>)}</ul></section>

export function Verdict({ config, t, project, onRerun, onMore }) {
  const { result, chief, audit, edited, lang } = project
  const verdict = chief?.verdict || result.verdict
  return (
    <>
      <section className={'card verdict ' + verdict}>
        <div className="big">{ICON[verdict]}</div>
        <h2>{t('v_' + verdict)}</h2>
        {chief && <p>{chief.summary}</p>}
        <Listen config={config} lang={lang} t={t} text={t('v_' + verdict) + ' ' + (chief?.summary || '')} />
      </section>
      {edited && <section className="card flaw"><p>{t('stale')}</p><button className="primary full" onClick={onRerun}>{t('rerun')}</button></section>}
      {result.flags.map((f, i) => <section key={i} className={'card flaw ' + f.severity}><b>{t('f_' + f.code, f.params)}</b></section>)}
      <List title={t('fatal')} items={chief?.fatal_flaws} />
      <List title={t('conditions')} items={chief?.conditions} />
      <List title={t('strengths')} items={chief?.strengths} />
      <List title={t('openq')} items={chief?.open_questions} />
      {audit && (
        <details className="card"><summary>🔍 {t('audit')} · {t('confidence')}: {['high', 'medium', 'low'].includes(audit.confidence) ? t('conf_' + audit.confidence) : audit.confidence}</summary>
          <p>{audit.why}</p>
          <ul>{audit.contradictions.map((c, i) => <li key={i}>{c}</li>)}
            {audit.corrections.map((c, i) => <li key={'c' + i}><b>{c.agent}:</b> {c.claim} — {c.problem}</li>)}</ul>
        </details>
      )}
      <button className="ghost full" onClick={onMore}>💬 {t('askMore')}</button>
    </>
  )
}

export function Stress({ t, project }) {
  const rows = project.result.stress
  const card = (s, i) => (
    <section key={i} className={'card stress ' + s.state}>
      <span className={'tag ' + s.state}>{t(s.state)}</span>
      <h3>{s.standard ? t(s.id) : s.name}</h3>
      {s.story && <p>{s.story}</p>}
      <p>{t('monthProfit')}: <b className={s.profit < 0 ? 'neg' : ''}>{rupees(s.profit)}</b>
        {s.extra_cash_needed > 0 && <><br />{t('extraCash')}: <b>{rupees(s.extra_cash_needed)}</b></>}</p>
      {s.warning && <p className="hint"><b>{t('earlySign')}:</b> {s.warning}</p>}
      {s.mitigation && <p><b>{t('todo')}:</b> {s.mitigation}</p>}
    </section>
  )
  const own = rows.filter((r) => !r.standard)
  return (
    <>
      {own.length > 0 && <h2>{t('stressIdea')}</h2>}
      {own.map(card)}
      <h2>{t('stressStd')}</h2>
      {rows.filter((r) => r.standard).map(card)}
    </>
  )
}

export function Team({ config, t, project }) {
  const map = project.map
  return ['market', 'competition', 'operations', 'marketing'].filter((a) => project.reports[a]).map((a) => {
    const r = project.reports[a]
    return (
      <details key={a} className="card">
        <summary>{t('a_' + a)} · {t('score')} {r.score}/10<br /><small>{r.headline}</small></summary>
        <Listen config={config} lang={project.lang} t={t} text={[r.headline, ...r.findings.map((f) => f.detail)].join(' ')} />
        {a === 'competition' && map?.available && (
          <div className="mapbox"><a href={map.url} target="_blank" rel="noreferrer">{t('mapFound', map)} ↗</a>
            <p>{map.names.join(' · ')}</p><p className="hint">{t('mapNote')} © OpenStreetMap</p></div>
        )}
        {r.findings.map((f, i) => <div key={i}><h3>{f.title} <span className="tag">{t('e_' + f.evidence)}</span></h3><p>{f.detail}</p></div>)}
        {r.risks.length > 0 && <><h3>{t('risks')}</h3><ul>{r.risks.map((x, i) => <li key={i}><b>{x.risk}</b> — {x.mitigation}</li>)}</ul></>}
        {r.actions.length > 0 && <><h3>{t('actions')}</h3><ul>{r.actions.map((x, i) => <li key={i}>{x.do} <small>({[x.when, x.cost].filter(Boolean).join(', ')})</small></li>)}</ul></>}
        {r.unknowns.length > 0 && <><h3>{t('unknowns')}</h3><ul>{r.unknowns.map((x, i) => <li key={i}>{x}</li>)}</ul></>}
        {r.sources?.map((s) => <p key={s.url} className="hint"><a href={s.url} target="_blank" rel="noreferrer">{s.title} ↗</a></p>)}
      </details>
    )
  })
}

export function Legal({ t, project }) {
  const { taxes, schemes } = project.result
  const legal = project.reports.legal
  return (
    <>
      <h2>{t('taxTitle')}</h2>
      {taxes.map((x) => <section key={x.code} className="card"><p>{t(x.code, x.params)}</p><a className="hint" href={x.url} target="_blank" rel="noreferrer">{t('source')} ↗</a></section>)}
      <p className="hint">{t('tax_note')}</p>
      {legal && (
        <section className="card"><h2>{t('licences')}</h2>
          {legal.findings.map((f, i) => <div key={i}><h3>{f.title}</h3><p>{f.detail}</p></div>)}
          <ul>{legal.actions.map((a, i) => <li key={i}>{a.do} <small>({[a.when, a.cost].filter(Boolean).join(', ')})</small></li>)}</ul>
        </section>
      )}
      <h2>{t('schemeTitle')}</h2>
      {schemes.map((s) => (
        <section key={s.id} className={'card scheme ' + s.status}>
          <span className={'tag ' + s.status}>{t('s_' + s.status)}</span><h3>{s.name}</h3><p>{t('r_' + s.reason, s.params)}</p>
          <p className="hint"><a href={s.url} target="_blank" rel="noreferrer">{t('source')} ↗</a> · {t('checked', { date: s.checked_on })}</p>
        </section>
      ))}
    </>
  )
}

export function Plan({ t, project }) {
  const { chief, result, name, profile } = project
  const n = result.numbers
  return (
    <>
      {chief?.plan.length > 0 && (
        <section className="card noprint"><h2>{t('plan30')}</h2>
          {chief.plan.map((p, i) => <label key={i} className="consent"><input type="checkbox" /><span><b>{t('week_n', { n: p.week })}:</b> {p.task}<br /><small>{t('doneWhen')}: {p.done_when}</small></span></label>)}
        </section>
      )}
      <article className="card">
        <h2>{t('bankPlan')}</h2>
        <p><b>{name}</b> {profile.town}, {profile.state}</p>
        <p>{chief?.pitch || project.pitch}</p>
        <table><tbody>
          {[['revenue', result.cases.likely.revenue], ['profit', result.cases.likely.profit], ['setup', result.cases.likely.setup], ['savings', project.model.savings], ['n_loan', n.loan_needed], ['n_emi', n.emi]]
            .map(([k, v]) => <tr key={k}><td>{t(k)}</td><td><b>{rupees(v)}</b></td></tr>)}
        </tbody></table>
        <p className="hint">{t('disclaimer')}</p>
      </article>
      <button className="primary full noprint" onClick={() => window.print()}>🖨️ {t('print')}</button>
    </>
  )
}
