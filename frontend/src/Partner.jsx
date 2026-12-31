import { useState } from 'react'
import { append, Listen, Mic, rupees } from './ui.jsx'

export default function Partner({ config, lang, t, project, onSend, busy }) {
  const [text, setText] = useState('')
  async function send() {
    if (text.trim() && (await onSend(text.trim()))) setText('')
  }
  return (
    <>
      {project.chat.map((m, i) => (
        <section key={i} className={'bubble ' + m.from}>
          <p>{m.text}</p>
          {m.what_if && <p className="whatif">{t('whatIf', { before: rupees(m.what_if.before), after: rupees(m.what_if.profit) })}</p>}
          {m.from === 'partner' && <Listen config={config} lang={project.lang} t={t} text={m.text} />}
        </section>
      ))}
      <section className="card">
        <p className="hint">{t('chatHint')}</p>
        <Mic key={lang} config={config} lang={lang} t={t} onText={append(setText)} />
        <textarea rows="3" value={text} maxLength={2000} onChange={(e) => setText(e.target.value)} placeholder={t('typeHere')} />
        <button className="primary full" disabled={busy || !text.trim()} onClick={send}>{busy ? t('working') : t('send')}</button>
      </section>
    </>
  )
}
