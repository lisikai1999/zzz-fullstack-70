import { onMounted, onUnmounted } from 'vue'
import { subscribe, connect, disconnect } from '../api/ws'
import { useAgvStore } from '../stores/agv'
import { useTaskStore } from '../stores/task'
import { useAlertStore } from '../stores/alerts'

export function useWebSocket() {
  let unsub = null

  function handleMessage(data) {
    const agvStore = useAgvStore()
    const taskStore = useTaskStore()
    const alertStore = useAlertStore()

    if (data.agv_updates) {
      data.agv_updates.forEach(u => agvStore.updateFromWS(u))
    }
    if (data.task_updates) {
      data.task_updates.forEach(u => taskStore.updateFromWS(u))
    }
    if (data.events) {
      data.events.forEach(evt => {
        alertStore.addEvent(evt)
      })
    }
  }

  onMounted(() => {
    connect()
    unsub = subscribe(handleMessage)
  })

  onUnmounted(() => {
    if (unsub) unsub()
    disconnect()
  })
}
