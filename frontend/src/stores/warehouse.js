import { defineStore } from 'pinia'
import { ref } from 'vue'
import http from '../api/http'

export const useWarehouseStore = defineStore('warehouse', () => {
  const nodes = ref([])
  const edges = ref([])
  const chargers = ref([])
  const gridWidth = ref(0)
  const gridHeight = ref(0)

  async function fetchMap() {
    const { data } = await http.get('/map')
    nodes.value = data.nodes
    edges.value = data.edges
    chargers.value = data.chargers || []
    if (data.nodes.length > 0) {
      gridWidth.value = Math.max(...data.nodes.map(n => n.x)) + 1
      gridHeight.value = Math.max(...data.nodes.map(n => n.y)) + 1
    }
  }

  async function importMap(mapData) {
    await http.post('/map/import', mapData)
    await fetchMap()
  }

  return { nodes, edges, chargers, gridWidth, gridHeight, fetchMap, importMap }
})
