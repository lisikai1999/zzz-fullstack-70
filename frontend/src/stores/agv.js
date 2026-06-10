import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import http from '../api/http'

export const useAgvStore = defineStore('agv', () => {
  const agvs = ref([])
  const selectedAgvId = ref(null)
  const paths = ref({})

  const selectedAgv = computed(() => agvs.value.find(a => a.id === selectedAgvId.value))

  async function fetchAgvs() {
    const { data } = await http.get('/agvs')
    agvs.value = data
  }

  async function createAgv(agvData) {
    await http.post('/agvs', agvData)
    await fetchAgvs()
  }

  function updateFromWS(update) {
    const idx = agvs.value.findIndex(a => a.id === update.id)
    if (idx >= 0) {
      agvs.value[idx] = { ...agvs.value[idx], ...update }
    }
  }

  function updatePath(agvId, path) {
    paths.value[agvId] = path
  }

  return { agvs, selectedAgvId, selectedAgv, paths, fetchAgvs, createAgv, updateFromWS, updatePath }
})
