<template>
  <div class="panel battery-dashboard">
    <h3>电量监控</h3>
    <div class="battery-list">
      <div v-for="agv in sorted" :key="agv.id" class="battery-row">
        <span class="label" :style="{ color: getColor(agv.id) }">{{ agv.name }}</span>
        <div class="bar-wrapper">
          <div class="bar" :style="{ width: agv.battery_level + '%', background: barColor(agv.battery_level) }"></div>
        </div>
        <span class="pct">{{ Math.round(agv.battery_level) }}%</span>
      </div>
    </div>
    <div class="fleet-avg" v-if="agvStore.agvs.length">
      车队平均: {{ avgBattery }}%
    </div>
  </div>
</template>

<script setup>
import { computed } from 'vue'
import { useAgvStore } from '../stores/agv'
import { getAgvColor } from '../utils/colors'

const agvStore = useAgvStore()

const sorted = computed(() => [...agvStore.agvs].sort((a, b) => a.battery_level - b.battery_level))

const avgBattery = computed(() => {
  if (!agvStore.agvs.length) return 0
  const sum = agvStore.agvs.reduce((s, a) => s + a.battery_level, 0)
  return Math.round(sum / agvStore.agvs.length)
})

function getColor(id) { return getAgvColor(id) }

function barColor(level) {
  if (level > 50) return '#27AE60'
  if (level > 20) return '#F39C12'
  return '#E74C3C'
}
</script>

<style scoped>
.battery-dashboard { display: flex; flex-direction: column; gap: 8px; }
h3 { margin: 0; font-size: 14px; color: #ECF0F1; }
.battery-list { display: flex; flex-direction: column; gap: 4px; }
.battery-row { display: flex; align-items: center; gap: 8px; }
.label { font-size: 11px; width: 60px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.bar-wrapper { flex: 1; height: 12px; background: #1a1a2e; border-radius: 3px; overflow: hidden; }
.bar { height: 100%; transition: width 0.3s; border-radius: 3px; }
.pct { font-size: 11px; color: #BDC3C7; width: 32px; text-align: right; }
.fleet-avg { font-size: 12px; color: #95A5A6; text-align: center; padding-top: 4px; border-top: 1px solid #34495E; }
</style>
