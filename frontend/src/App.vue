<template>
  <div class="app">
    <header class="app-header">
      <h1>AGV 调度系统</h1>
      <div class="header-controls">
        <span class="status-dot" :class="{ running: engineRunning }"></span>
        <span class="status-text">{{ engineRunning ? '运行中' : '已停止' }} | 步数: {{ timestep }}</span>
        <button @click="toggleEngine" class="btn" :class="engineRunning ? 'btn-stop' : 'btn-start'">
          {{ engineRunning ? '停止' : '启动' }}
        </button>
        <button @click="stepOnce" class="btn btn-step" :disabled="engineRunning">单步</button>
      </div>
    </header>
    <main class="app-main">
      <div class="map-area">
        <MapCanvas />
      </div>
      <aside class="sidebar">
        <AGVList />
        <TaskPanel />
        <BatteryDashboard />
        <AlertPanel />
      </aside>
    </main>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import http from './api/http'
import { useWebSocket } from './composables/useWebSocket'
import { useWarehouseStore } from './stores/warehouse'
import { useAgvStore } from './stores/agv'
import { useTaskStore } from './stores/task'
import MapCanvas from './components/MapCanvas.vue'
import TaskPanel from './components/TaskPanel.vue'
import AGVList from './components/AGVList.vue'
import BatteryDashboard from './components/BatteryDashboard.vue'
import AlertPanel from './components/AlertPanel.vue'

const warehouseStore = useWarehouseStore()
const agvStore = useAgvStore()
const taskStore = useTaskStore()

const engineRunning = ref(false)
const timestep = ref(0)

useWebSocket()

onMounted(async () => {
  await warehouseStore.fetchMap()
  await agvStore.fetchAgvs()
  await taskStore.fetchTasks()
  await refreshStatus()
})

async function refreshStatus() {
  const { data } = await http.get('/dispatch/status')
  engineRunning.value = data.running
  timestep.value = data.timestep
}

async function toggleEngine() {
  if (engineRunning.value) {
    await http.post('/dispatch/stop')
  } else {
    await http.post('/dispatch/start')
  }
  await refreshStatus()
}

async function stepOnce() {
  await http.post('/dispatch/step')
  await refreshStatus()
  await agvStore.fetchAgvs()
  await taskStore.fetchTasks()
}
</script>

<style>
* { margin: 0; padding: 0; box-sizing: border-box; }
body { font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif; background: #0f0f23; color: #ECF0F1; }

.app { display: flex; flex-direction: column; height: 100vh; }

.app-header {
  display: flex; align-items: center; justify-content: space-between;
  padding: 8px 16px; background: #1a1a2e; border-bottom: 1px solid #2C3E50;
}
.app-header h1 { font-size: 18px; color: #3498DB; }
.header-controls { display: flex; align-items: center; gap: 12px; }
.status-dot { width: 8px; height: 8px; border-radius: 50%; background: #7F8C8D; }
.status-dot.running { background: #2ECC71; animation: pulse 1.5s infinite; }
@keyframes pulse { 0%, 100% { opacity: 1; } 50% { opacity: 0.5; } }
.status-text { font-size: 12px; color: #95A5A6; }
.btn {
  padding: 6px 14px; border: none; border-radius: 4px; cursor: pointer;
  font-size: 12px; font-weight: bold; transition: background 0.15s;
}
.btn-start { background: #27AE60; color: #fff; }
.btn-start:hover { background: #2ECC71; }
.btn-stop { background: #E74C3C; color: #fff; }
.btn-stop:hover { background: #C0392B; }
.btn-step { background: #2980B9; color: #fff; }
.btn-step:hover { background: #3498DB; }
.btn-step:disabled { background: #34495E; color: #7F8C8D; cursor: not-allowed; }

.app-main { display: flex; flex: 1; overflow: hidden; }
.map-area { flex: 1; min-width: 0; }
.sidebar {
  width: 320px; display: flex; flex-direction: column; gap: 12px;
  padding: 12px; overflow-y: auto; background: #16213E; border-left: 1px solid #2C3E50;
}

.panel {
  background: #1a1a2e; border-radius: 8px; padding: 12px;
  border: 1px solid #2C3E50;
}
</style>
