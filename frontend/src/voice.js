import { api } from './api.js'
import { BCP47 } from './i18n.js'

const Recognition = window.SpeechRecognition || window.webkitSpeechRecognition
const CHUNK_MS = 25000 // the speech service takes at most 30 s per request
let serverSttFailed = false

const useServer = (config) => config.speech && !(serverSttFailed && Recognition)

export function canListen(config) {
  return useServer(config) ? !!(navigator.mediaDevices && window.MediaRecorder) : !!Recognition
}

// Records until the returned stop() is called. onText gets every finished piece, in order,
// so nothing the person says is thrown away. onEnd(ok) fires once at the end.
export async function listen(config, lang, onText, onEnd) {
  let stopped = false
  let got = false
  if (useServer(config)) {
    const stream = await navigator.mediaDevices.getUserMedia({ audio: true })
    let queue = Promise.resolve()
    let failed = false
    let recorder, timer
    const record = () => {
      recorder = new MediaRecorder(stream)
      const chunks = []
      recorder.ondataavailable = (e) => chunks.push(e.data)
      recorder.onstop = () => {
        clearTimeout(timer)
        const form = new FormData()
        form.append('file', new Blob(chunks, { type: recorder.mimeType }), 'answer')
        form.append('lang', lang)
        const upload = api('/stt', { method: 'POST', form })
        queue = queue.then(async () => {
          try { const { text } = await upload; if (text) { got = true; onText(text) } } catch { failed = true; serverSttFailed = true }
        })
        if (!stopped && !failed) return record()
        stream.getTracks().forEach((t) => t.stop())
        queue.then(() => onEnd(got && !failed))
      }
      recorder.start()
      timer = setTimeout(() => recorder.state === 'recording' && recorder.stop(), CHUNK_MS)
    }
    record()
    return () => { stopped = true; if (recorder.state === 'recording') recorder.stop() }
  }
  const r = new Recognition()
  r.lang = BCP47[lang]
  r.continuous = true
  r.onresult = (e) => {
    for (let i = e.resultIndex; i < e.results.length; i++) {
      if (e.results[i].isFinal !== false) { got = true; onText(e.results[i][0].transcript.trim()) }
    }
  }
  r.onerror = (e) => { if (e.error !== 'no-speech') stopped = true }
  r.onend = () => { // browsers stop after a pause; keep going until the person says stop
    if (stopped) return onEnd(got)
    try { r.start() } catch { onEnd(got) }
  }
  r.start()
  return () => { stopped = true; r.stop() }
}

let player
export async function say(config, lang, text) {
  player?.pause()
  window.speechSynthesis?.cancel()
  if (config.speech) {
    try {
      const { audio } = await api('/tts', { method: 'POST', body: { text: text.slice(0, 2500), lang } })
      player = new Audio('data:audio/wav;base64,' + audio)
      await player.play()
      return
    } catch { /* fall back to the device voice */ }
  }
  if (!window.speechSynthesis) return
  const u = new SpeechSynthesisUtterance(text)
  u.lang = BCP47[lang]
  window.speechSynthesis.speak(u)
}
