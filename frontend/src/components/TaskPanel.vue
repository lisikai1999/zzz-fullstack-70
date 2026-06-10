<template>
  <div class="panel task-panel">
    <h3>任务管理</h3>
    <form @submit.prevent="submitTask" class="task-form">
      <div class="form-row">
        <input v-model.number="form.pickup_x" placeholder="取货X" type="number" min="0" />
        <input v-model.number="form.pickup_y" placeholder="取货Y" type="number" min="0" />
      </div>
      <div class="form-row">
        <input v-model.number="form.dropoff_x" placeholder="放货X" type="number" min="0" />
        <input v-model.number="form.dropoff_y" placeholder="放货Y" type="number" min="0" />
      </div>
      <div class="form-row">
        <select v-model.number="form.priority">
          <option :value="1">优先级: 最高</option>
          <option :value="3">优先级: 高</option>
          <option :value="5">优先级: 中</option>
          <option :value="7">优先级: 低</option>
        </select>
        <button type="submit">创建任务</button>
      </div>
    </form>
    <div class="task-list">
      <div v-for="task in taskStore.tasks" :key="task.id" class="task-item" :class="'status-' + task.status">
        <div class="task-header">
          <span class="task-id">#{{ task.id }}</span>
          <span class="task-status">{{ statusLabel(task.status) }}</span>
        </div>
        <div class="task-detail">
          ({{ task.pickup_x }},{{ task.pickup_y }}) → ({{ task.dropoff_x }},{{ task.dropoff_y }})
        </div>
        <div class="task-meta" v-if="task.assigned_agv_id">
          AGV #{{ task.assigned_agv_id }}
        </div>
      </div>
      <div v-if="taskStore.tasks.length === 0" class="empty">暂无任务</div>
    </div>
  </div>
</template>

<script setup>
import { reactive } from 'vue'
import { useTaskStore } from '../stores/task'

const taskStore = useTaskStore()

const form = reactive({ pickup_x: 0, pickup_y: 0, dropoff_x: 0, dropoff_y: 0, priority: 5 })

async function submitTask() {
  await taskStore.createTask({ ...form })
}

function statusLabel(status) {
  const map = { pending: '待分配', assigned: '已分配', in_progress: '执行中', completed: '已完成', failed: '失败' }
  return map[status] || status
}
</script>

<style scoped>
.task-panel { display: flex; flex-direction: column; gap: 8px; }
h3 { margin: 0; font-size: 14px; color: #ECF0F1; }
.task-form { display: flex; flex-direction: column; gap: 6px; }
.form-row { display: flex; gap: 6px; }
.form-row input, .form-row select {
  flex: 1; padding: 6px; border: 1px solid #34495E; border-radius: 4px;
  background: #2C3E50; color: #ECF0F1; font-size: 12px;
}
.form-row button {
  padding: 6px 12px; background: #3498DB; color: #fff; border: none;
  border-radius: 4px; cursor: pointer; font-size: 12px;
}
.form-row button:hover { background: #2980B9; }
.task-list { flex: 1; overflow-y: auto; display: flex; flex-direction: column; gap: 4px; }
.task-item {
  padding: 6px 8px; border-radius: 4px; background: #2C3E50; border-left: 3px solid #7F8C8D;
}
.task-item.status-pending { border-left-color: #F39C12; }
.task-item.status-assigned { border-left-color: #3498DB; }
.task-item.status-in_progress { border-left-color: #2ECC71; }
.task-item.status-completed { border-left-color: #27AE60; opacity: 0.6; }
.task-item.status-failed { border-left-color: #E74C3C; opacity: 0.6; }
.task-header { display: flex; justify-content: space-between; font-size: 12px; }
.task-id { color: #BDC3C7; }
.task-status { font-weight: bold; color: #ECF0F1; }
.task-detail { font-size: 11px; color: #95A5A6; margin-top: 2px; }
.task-meta { font-size: 11px; color: #7F8C8D; }
.empty { color: #7F8C8D; font-size: 12px; text-align: center; padding: 16px; }
</style>
