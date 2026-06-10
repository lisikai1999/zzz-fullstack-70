import { defineStore } from 'pinia'
import { ref, computed } from 'vue'

export const useAlertStore = defineStore('alerts', () => {
  const events = ref([])
  const maxEvents = 100

  const unreadCount = computed(() => events.value.filter(e => !e.read).length)

  function addEvent(event) {
    events.value.unshift({ ...event, read: false, time: new Date().toLocaleTimeString() })
    if (events.value.length > maxEvents) {
      events.value.pop()
    }
  }

  function markAllRead() {
    events.value.forEach(e => { e.read = true })
  }

  function clear() {
    events.value = []
  }

  return { events, unreadCount, addEvent, markAllRead, clear }
})
