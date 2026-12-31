function deviceId() {
  const make = () => Array.from(crypto.getRandomValues(new Uint8Array(16)), (b) => b.toString(16).padStart(2, '0')).join('')
  try {
    let id = localStorage.getItem('pakka-device')
    if (!id) localStorage.setItem('pakka-device', (id = make()))
    return id
  } catch {
    return (window.__pakkaDevice ||= make())
  }
}

export async function api(path, { method = 'GET', body, form } = {}) {
  const headers = { 'X-Device-Id': deviceId() }
  if (body) headers['Content-Type'] = 'application/json'
  const res = await fetch('/api' + path, { method, headers, body: form || (body && JSON.stringify(body)) })
  if (!res.ok) throw new Error(`${res.status}`)
  return res.json()
}
