import { useState } from 'react'
import { append, Mic } from './ui.jsx'

const FLAGS = ['woman', 'sc_st', 'age18', 'is_new', 'street_vendor', 'traditional_trade']
const STATES = ['Telangana', 'Andhra Pradesh', 'Arunachal Pradesh', 'Assam', 'Bihar', 'Chhattisgarh', 'Delhi', 'Goa', 'Gujarat',
  'Haryana', 'Himachal Pradesh', 'Jharkhand', 'Karnataka', 'Kerala', 'Madhya Pradesh', 'Maharashtra', 'Manipur', 'Meghalaya',
  'Mizoram', 'Nagaland', 'Odisha', 'Puducherry', 'Punjab', 'Rajasthan', 'Sikkim', 'Tamil Nadu', 'Tripura', 'Uttar Pradesh',
  'Uttarakhand', 'West Bengal', 'Other']

export default function Start({ config, lang, t, onStart, busy }) {
  const [pitch, setPitch] = useState('')
  const [name, setName] = useState('')
  const [agreed, setAgreed] = useState(false)
  const [profile, setProfile] = useState({ woman: false, sc_st: false, age18: true, is_new: true, street_vendor: false, traditional_trade: false, state: 'Telangana', town: '' })
  const set = (k, v) => setProfile((p) => ({ ...p, [k]: v }))

  return (
    <main className="card">
      <p className="hint">{t('tagline')}</p>
      {config.ready && !config.llm && <p className="error">{t('needKey')}</p>}
      <h2>{t('tellIdea')}</h2>
      <p className="hint">{t('tellHint')}</p>
      <Mic key={lang} config={config} lang={lang} t={t} onText={append(setPitch)} />
      <textarea rows="7" value={pitch} maxLength={6000} onChange={(e) => setPitch(e.target.value)} placeholder={t('typeHere')} />
      <button className="link" onClick={() => setPitch(t('exampleText'))}>{t('example')}</button>
      <label>{t('name')}<input value={name} maxLength={80} onChange={(e) => setName(e.target.value)} /></label>
      <label>{t('town')}<input value={profile.town} maxLength={80} onChange={(e) => set('town', e.target.value)} /></label>
      <label>{t('state')}<select value={profile.state} onChange={(e) => set('state', e.target.value)}>{STATES.map((s) => <option key={s}>{s}</option>)}</select></label>
      <p className="hint">{t('aboutYou')}</p>
      <div className="flags">{FLAGS.map((f) => (
        <button key={f} aria-pressed={profile[f]} className={profile[f] ? 'flag on' : 'flag'} onClick={() => set(f, !profile[f])}>
          {profile[f] ? '✅' : '⬜'} {t('p_' + f)}</button>))}
      </div>
      <label className="consent"><input type="checkbox" checked={agreed} onChange={(e) => setAgreed(e.target.checked)} /><span>{t('consent')}</span></label>
      <button className="primary full" disabled={!agreed || busy || pitch.trim().length < 10 || !config.llm}
        onClick={() => onStart({ pitch: pitch.trim(), name, profile, lang })}>{busy ? t('working') : t('startBtn')}</button>
    </main>
  )
}
