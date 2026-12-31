import { useEffect, useState } from 'react'
import { api } from './api.js'
import { append, Mic, rupees } from './ui.jsx'

export default function Daily({ config, lang, t }) {
  const [s, setS] = useState(null)
  const [sale, setSale] = useState('')
  const [spend, setSpend] = useState('')
  const [pending, setPending] = useState(null)
  const [error, setError] = useState('')
  const [purpose, setPurpose] = useState('')
  const [draft, setDraft] = useState('')
  const [writing, setWriting] = useState(false)
  useEffect(() => { api('/ledger').then(setS).catch(() => setError(t('netError'))) }, [])

  async function call(path, options) {
    setError('')
    try { setS(await api(path, options)); return true } catch { setError(t('netError')); return false }
  }
  async function add(entryKind, raw, clear) {
    const value = Number(raw)
    if (value > 0 && (await call('/ledger', { method: 'POST', body: { kind: entryKind, value } }))) clear()
  }
  async function write() {
    setError(''); setWriting(true)
    try { setDraft((await api('/message', { method: 'POST', body: { message: purpose.trim() } })).message) }
    catch { setError(t('netError')) }
    setWriting(false)
  }
  async function heard(text) {
    setError('')
    try {
      const { entry } = await api('/parse-entry', { method: 'POST', body: { text } })
      entry ? setPending(entry) : setError(t('notNumber'))
    } catch { setError(t('netError')) }
  }

  return (
    <>
      {s && (
        <section className="stats">
          <div><small>{t('today')}</small><strong>{s.today_units}</strong><small>{t('sold')} · {rupees(s.today_revenue)}</small></div>
          <div><small>{t('thisMonth')}</small><strong>{s.month_units}</strong><small>{t('sold')}</small></div>
          <div><small>{t('revenue')}</small><strong>{rupees(s.month_revenue)}</strong></div>
          <div><small>{t('extra_spent')}</small><strong>{rupees(s.month_spent)}</strong></div>
          <div className="wide"><small>{t('est_profit')}</small><strong className={s.month_profit < 0 ? 'neg' : ''}>{rupees(s.month_profit)}</strong>
            {s.breakeven_units > 0 && <><div className="bar"><i style={{ width: s.progress_pct + '%' }} /></div>
              <small>{t('progress', { n: s.month_units, b: s.breakeven_units })}</small></>}</div>
        </section>
      )}
      <section className="card">
        <p className="hint">{t('say_entry')}</p>
        <Mic key={lang} config={config} lang={lang} t={t} onText={heard} />
        {pending && (
          <div className="confirm">
            <b>{t('confirm_' + pending.kind, { n: pending.value })}</b>
            <div className="row">
              <button className="ghost" onClick={() => setPending(null)}>{t('no')}</button>
              <button className="primary" onClick={() => add(pending.kind, pending.value, () => setPending(null))}>{t('yes')}</button>
            </div>
          </div>
        )}
        <form className="inline" onSubmit={(e) => { e.preventDefault(); add('sale', sale, () => setSale('')) }}>
          <label>{t('add_sale')}<input inputMode="numeric" value={sale} onChange={(e) => setSale(e.target.value)} /></label>
          <button className="primary">＋</button>
        </form>
        <form className="inline" onSubmit={(e) => { e.preventDefault(); add('expense', spend, () => setSpend('')) }}>
          <label>{t('add_spend')}<input inputMode="numeric" value={spend} onChange={(e) => setSpend(e.target.value)} /></label>
          <button className="primary">＋</button>
        </form>
        {error && <p className="error">{error}</p>}
        {s?.entries > 0 && <button className="ghost full" onClick={() => call('/ledger/last', { method: 'DELETE' })}>↩️ {t('undo')}</button>}
      </section>
      <section className="card">
        <h3>{t('msgTitle')}</h3>
        <Mic key={lang} config={config} lang={lang} t={t} onText={append(setPurpose)} />
        <input value={purpose} maxLength={500} onChange={(e) => setPurpose(e.target.value)} placeholder={t('msgFor')} />
        <button className="ghost full" disabled={writing || !purpose.trim()} onClick={write}>{writing ? t('working') : t('msgWrite')}</button>
        {draft && (
          <>
            <textarea rows="6" value={draft} onChange={(e) => setDraft(e.target.value)} />
            <a className="primary full" target="_blank" rel="noreferrer" href={'https://wa.me/?text=' + encodeURIComponent(draft)}>{t('msgSend')}</a>
          </>
        )}
      </section>
    </>
  )
}
