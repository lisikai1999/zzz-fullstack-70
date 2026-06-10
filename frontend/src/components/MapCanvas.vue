<template>
  <div class="map-container">
    <canvas ref="canvasEl"></canvas>
    <div class="map-info" v-if="hoveredCell">
      格子: ({{ hoveredCell.x }}, {{ hoveredCell.y }})
    </div>
  </div>
</template>

<script setup>
import { ref } from 'vue'
import { useCanvas } from '../composables/useCanvas'
import { useWarehouseStore } from '../stores/warehouse'
import { useAgvStore } from '../stores/agv'

const canvasEl = ref(null)
const warehouseStore = useWarehouseStore()
const agvStore = useAgvStore()

const { hoveredCell } = useCanvas(canvasEl, warehouseStore, agvStore)
</script>

<style scoped>
.map-container {
  position: relative;
  width: 100%;
  height: 100%;
  background: #1a1a2e;
  overflow: hidden;
}
canvas {
  display: block;
  width: 100%;
  height: 100%;
  cursor: grab;
}
canvas:active {
  cursor: grabbing;
}
.map-info {
  position: absolute;
  bottom: 8px;
  left: 8px;
  background: rgba(0,0,0,0.7);
  color: #fff;
  padding: 4px 8px;
  border-radius: 4px;
  font-size: 12px;
}
</style>
