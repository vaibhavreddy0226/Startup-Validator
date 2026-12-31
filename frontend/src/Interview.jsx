import { useState } from 'react'
import { append, Listen, Mic } from './ui.jsx'

export default function Interview({ config, lang, t, project, onAnswer, onAnalyse, onContinue, busy }) {
  const [text, setText] = useState('')
  const q = project.current
  const values = Object.values(project.coverage || {})
  const known = values.length ? Math.round(values.reduce((a, b) => a + b, 0) / values.length) : 0

  async function send(answer) {
    if (answer.trim() && (await onAnswer(answer.trim()))) setText('')
  }

  return (
    <>
      <section className="card">
        <small className="hint">{t('covered')}: {known}%</small>
        <div className="bar"><i style={{ width: known + '%' }} /></div>
        {project.understanding && <><h3>{t('understood')}</h3><p>{project.understanding}</p></>}
      </section>
      {q ? (
        <section className="card">
          <h2>{q.question}</h2>
          {q.why && <p className="hint"><b>{t('whyAsk')}:</b> {q.why}</p>}
          {q.example && <p className="hint">{t('eg')}: {q.example}</p>}
          <Listen config={config} lang={project.lang} t={t} text={q.question} />
          <Mic key={q.question} config={config} lang={lang} t={t} onText={append(setText)} />
          <textarea rows="4" value={text} maxLength={4000} onChange={(e) => setText(e.target.value)} placeholder={t('typeHere')} />
          <div className="row">
            <button className="ghost" disabled={busy} onClick={() => send(t('dontKnow'))}>{t('dontKnow')}</button>
            <button className="primary" disabled={busy || !text.trim()} onClick={() => send(text)}>{busy ? t('working') : t('send')}</button>
          </div>
        </section>
      ) : (
        <button className="ghost full" disabled={busy} onClick={onContinue}>{busy ? t('working') : t('askMore')}</button>
      )}
      <button className="primary full" disabled={busy} onClick={onAnalyse}>🧠 {t('analyseNow')}</button>
      {project.turns.length > 0 && (
        <details className="card"><summary>{t('yourAnswers')} ({project.turns.length})</summary>
          {project.turns.map((turn, i) => <p key={i} className="assume">{turn.question}<br /><b>{turn.answer}</b></p>)}
        </details>
      )}
    </>
  )
}
