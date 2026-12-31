import { useEffect, useRef, useState } from 'react'
import { canListen, listen, say } from './voice.js'

export function Mic({ config, lang, t, onText }) {
  const [state, setState] = useState('idle')
  const [error, setError] = useState(false)
  const stop = useRef(null)
  const alive = useRef(true)
  const latest = useRef(onText)
  latest.current = onText
  useEffect(() => {
    alive.current = true
    return () => { alive.current = false; stop.current?.() }
  }, [])
  if (!canListen(config)) return null
  async function toggle() {
    if (state === 'on') { setState('wait'); stop.current?.(); return }
    setError(false)
    try {
      setState('on')
      stop.current = await listen(config, lang,
        (text) => alive.current && latest.current(text),
        (ok) => { if (alive.current) { setState('idle'); setError(!ok) } })
    } catch { setState('idle'); setError(true) }
  }
  return (
    <div className="micwrap">
      <button type="button" className={'mic ' + state} onClick={toggle} disabled={state === 'wait'}>
        <span aria-hidden="true">{state === 'on' ? '⏹' : '🎤'}</span>
        {state === 'on' ? t('stopRec') : state === 'wait' ? t('working') : t('speak')}
      </button>
      {state === 'on' && <p className="hint">{t('keepTalking')}</p>}
      {error && <p className="error" role="alert">{t('micError')}</p>}
    </div>
  )
}

export const append = (set) => (piece) => set((old) => (old ? old.trimEnd() + ' ' : '') + piece)

export function Listen({ config, lang, t, text }) {
  return <button type="button" className="listen" onClick={() => say(config, lang, text)}>🔊 {t('listen')}</button>
}

export const rupees = (n) => (n < 0 ? '−₹' : '₹') + Math.abs(Math.round(n)).toLocaleString('en-IN')
