let ws = null
let reconnectTimer = null
const listeners = new Set()

export function connect() {
  const protocol = location.protocol === 'https:' ? 'wss:' : 'ws:'
  const url = `${protocol}//${location.host}/ws`
  ws = new WebSocket(url)

  ws.onopen = () => {
    console.log('[WS] Connected')
    if (reconnectTimer) {
      clearTimeout(reconnectTimer)
      reconnectTimer = null
    }
  }

  ws.onmessage = (event) => {
    try {
      const data = JSON.parse(event.data)
      listeners.forEach(fn => fn(data))
    } catch (e) {
      console.error('[WS] Parse error:', e)
    }
  }

  ws.onclose = () => {
    console.log('[WS] Disconnected, reconnecting...')
    reconnectTimer = setTimeout(connect, 2000)
  }

  ws.onerror = () => {
    ws.close()
  }
}

export function subscribe(fn) {
  listeners.add(fn)
  return () => listeners.delete(fn)
}

export function disconnect() {
  if (ws) {
    ws.close()
    ws = null
  }
}
