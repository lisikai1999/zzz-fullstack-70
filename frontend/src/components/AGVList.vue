<template>
  <div class="panel agv-list">
    <h3>AGV 车队</h3>
    <div class="agv-table">
      <div
        v-for="agv in agvStore.agvs" :key="agv.id"
        class="agv-row" :class="{ selected: agvStore.selectedAgvId === agv.id }"
        @click="agvStore.selectedAgvId = agv.id"
      >
        <div class="agv-id" :style="{ color: getColor(agv.id) }">#{{ agv.id }}</div>
        <div class="agv-name">{{ agv.name }}</div>
        <div class="agv-status" :class="'st-' + agv.status">{{ statusLabel(agv.status) }}</div>
        <div class="agv-battery">
          <div class="battery-bar" :style="{ width: agv.battery_level + '%', background: batteryColor(agv.battery_level) }"></div>
          <span>{{ Math.round(agv.battery_level) }}%</span>
        </div>
      </div>
      <div v-if="agvStore.agvs.length === 0" class="empty">暂无 AGV</div>
    </div>
  </div>
</template>

<script setup>
import { useAgvStore } from '../stores/agv'
import { getAgvColor } from '../utils/colors'

const agvStore = useAgvStore()

function getColor(id) { return getAgvColor(id) }

function statusLabel(s) {
  const m = { idle: '空闲', moving: '运行', charging: '充电', deadlocked: '死锁', error: '故障' }
  return m[s] || s
}

function batteryColor(level) {
  if (level > 50) return '#27AE60'
  if (level > 20) return '#F39C12'
  return '#E74C3C'
}
</script>

<style scoped>
.agv-list { display: flex; flex-direction: column; gap: 8px; }
h3 { margin: 0; font-size: 14px; color: #ECF0F1; }
.agv-table { display: flex; flex-direction: column; gap: 4px; overflow-y: auto; }
.agv-row {
  display: grid; grid-template-columns: 36px 1fr 48px 80px;
  align-items: center; gap: 6px; padding: 6px 8px;
  background: #2C3E50; border-radius: 4px; cursor: pointer;
  transition: background 0.15s;
}
.agv-row:hover { background: #34495E; }
.agv-row.selected { background: #2980B9; }
.agv-id { font-weight: bold; font-size: 12px; }
.agv-name { font-size: 12px; color: #BDC3C7; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.agv-status { font-size: 11px; text-align: center; }
.st-idle { color: #4ECDC4; }
.st-moving { color: #45B7D1; }
.st-charging { color: #FFEAA7; }
.st-deadlocked { color: #FF6B6B; }
.st-error { color: #E74C3C; }
.agv-battery {
  position: relative; height: 16px; background: #1a1a2e; border-radius: 3px; overflow: hidden;
}
.battery-bar { position: absolute; left: 0; top: 0; height: 100%; transition: width 0.3s; }
.agv-battery span {
  position: relative; z-index: 1; font-size: 10px; color: #fff; line-height: 16px; padding-left: 4px;
}
.empty { color: #7F8C8D; font-size: 12px; text-align: center; padding: 16px; }
</style>
