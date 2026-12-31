import { useEffect, useState } from 'react'
import { BCP47 } from './i18n.js'
import { rupees } from './ui.jsx'

const RANGE = ['low', 'likely', 'high']

function Range({ t, label, value, onChange }) {
  return (
    <div className="range">
      <span>{label}</span>
      {RANGE.map((k) => (
        <label key={k}><small>{t(k)}</small>
          <input inputMode="decimal" value={value[k]} onChange={(e) => onChange({ ...value, [k]: e.target.value.replace(/[^\d.]/g, '') })} />
        </label>
      ))}
    </div>
  )
}

function Items({ t, title, items, periods, onChange }) {
  const set = (i, patch) => onChange(items.map((it, j) => (j === i ? { ...it, ...patch } : it)))
  return (
    <>
      <h3>{title}</h3>
      {items.map((it, i) => (
        <div key={i} className="item">
          <div className="itemhead">
            <input value={it.name} onChange={(e) => set(i, { name: e.target.value })} />
            <button aria-label="remove" onClick={() => onChange(items.filter((_, j) => j !== i))}>✕</button>
          </div>
          <span className={'tag ' + (it.basis === 'founder' ? 'eligible' : 'check')}>{t(it.basis === 'founder' ? 'you_said' : 'estimate')}</span>
          {periods && (
            <select value={it.period} onChange={(e) => set(i, { period: e.target.value })}>
              {['day', 'week', 'month', 'year'].map((p) => <option key={p} value={p}>{t(p)}</option>)}
            </select>
          )}
          {it.quote && it.basis === 'founder' && <p className="quote">“{it.quote}”</p>}
          {it.condition && <p className="hint">⚠️ {it.condition}</p>}
          <Range t={t} label="₹" value={it.amount} onChange={(amount) => set(i, { amount, basis: 'founder', quote: '' })} />
        </div>
      ))}
      <button className="ghost full" onClick={() => onChange([...items, { name: '', amount: { low: 0, likely: 0, high: 0 }, period: 'month', basis: 'founder', quote: '', condition: '' }])}>＋ {t('addCost')}</button>
    </>
  )
}

export default function Money({ lang, t, project, onSave, busy }) {
  const { cases, numbers: n } = project.result
  const [model, setModel] = useState(project.model)
  useEffect(() => setModel(project.model), [JSON.stringify(project.model)])
  const offering = (i, patch) => setModel({ ...model, offerings: model.offerings.map((o, j) => (j === i ? { ...o, ...patch } : o)) })
  const months = cases.likely.months
  const peak = Math.max(1, ...months.map((m) => Math.abs(m.cash)))

  return (
    <>
      <section className="stats">
        <div><small>{t('n_breakeven')}</small><strong>{n.breakeven_units?.toLocaleString('en-IN') ?? '—'}</strong></div>
        <div><small>{t('n_margin')}</small><strong>{rupees(n.margin_per_unit)}</strong></div>
        <div><small>{t('n_loan')}</small><strong>{rupees(n.loan_needed)}</strong></div>
        <div><small>{t('n_emi')}</small><strong>{rupees(n.emi)}</strong><small>{t('emi_note', { r: n.loan_rate_pct, m: n.loan_months })}</small></div>
        {n.payback_months && <div className="wide"><small>{t('n_payback')}</small><strong>{n.payback_months}</strong></div>}
      </section>
      <section className="card scroll">
        <table>
          <thead><tr><th></th>{['worst', 'likely', 'best'].map((c) => <th key={c}>{t('c_' + c)}</th>)}</tr></thead>
          <tbody>{['revenue', 'variable', 'fixed', 'profit', 'setup'].map((row) => (
            <tr key={row} className={row === 'profit' ? 'now' : ''}><td>{t(row)}</td>
              {['worst', 'likely', 'best'].map((c) => <td key={c} className={cases[c][row] < 0 ? 'neg' : ''}>{rupees(cases[c][row])}</td>)}</tr>
          ))}</tbody>
        </table>
      </section>
      <section className="card">
        <h3>{t('canFall')}</h3>
        <p>{t('cf_sales')}: <b>{n.can_fall.sales_pct}%</b><br />{t('cf_price')}: <b>{n.can_fall.price_pct}%</b>
          {n.can_fall.cost_rise_pct !== null && <><br />{t('cf_cost')}: <b>{n.can_fall.cost_rise_pct}%</b></>}</p>
      </section>
      <section className="card">
        <h3>{t('cashflow')}</h3>
        {months.map((m, i) => (
          <div key={i} className="cash"><span>{new Date(2027, m.month - 1, 1).toLocaleString(BCP47[lang], { month: 'short' })}</span>
            <div><i className={m.cash < 0 ? 'negbar' : ''} style={{ width: (100 * Math.abs(m.cash)) / peak + '%' }} /></div>
            <b className={m.cash < 0 ? 'neg' : ''}>{rupees(m.cash)}</b></div>
        ))}
        <p className="hint">{t('cash_note')}</p>
        {model.season_note && <p className="hint">{model.season_note}</p>}
      </section>
      <section className="card">
        <h2>{t('editNumbers')}</h2>
        {model.offerings.map((o, i) => (
          <div key={i}>
            <h3>{o.name} {o.unit && <small>({o.unit})</small>}</h3>
            {o.note && <p className="hint">{o.note}</p>}
            <Range t={t} label={t('price')} value={o.price} onChange={(price) => offering(i, { price })} />
            <Range t={t} label={t('units')} value={o.units_per_month} onChange={(units_per_month) => offering(i, { units_per_month })} />
            <Items t={t} title={t('costPer')} items={o.cost_items} onChange={(cost_items) => offering(i, { cost_items })} />
          </div>
        ))}
        <Items t={t} title={t('monthlyCosts')} periods items={model.monthly_costs} onChange={(monthly_costs) => setModel({ ...model, monthly_costs })} />
        <Items t={t} title={t('setupCosts')} items={model.setup_costs} onChange={(setup_costs) => setModel({ ...model, setup_costs })} />
        <label>{t('savings')}<input inputMode="decimal" value={model.savings} onChange={(e) => setModel({ ...model, savings: e.target.value.replace(/[^\d.]/g, '') })} /></label>
        <button className="primary full" disabled={busy} onClick={() => onSave(model)}>{busy ? t('working') : t('save')}</button>
      </section>
    </>
  )
}
