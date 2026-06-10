<template>
  <div class="panel alert-panel">
    <div class="alert-header">
      <h3>事件告警</h3>
      <span v-if="alertStore.unreadCount" class="badge">{{ alertStore.unreadCount }}</span>
      <button @click="alertStore.markAllRead" class="btn-clear">已读</button>
    </div>
    <div class="event-list">
      <div v-for="(evt, idx) in alertStore.events" :key="idx" class="event-item" :class="eventClass(evt)">
        <div class="event-time">{{ evt.time }}</div>
        <div class="event-body">
          <span class="event-type">{{ typeLabel(evt) }}</span>
          <span class="event-desc" v-if="evt.event && evt.event.description">{{ evt.event.description }}</span>
          <span class="event-desc" v-else-if="evt.agv_ids">AGVs: {{ evt.agv_ids.join(', ') }}</span>
        </div>
      </div>
      <div v-if="alertStore.events.length === 0" class="empty">暂无事件</div>
    </div>
  </div>
</template>

<script setup>
import { useAlertStore } from '../stores/alerts'

const alertStore = useAlertStore()

function eventClass(evt) {
  if (evt.type === 'deadlock_alert') return evt.resolved ? 'resolved' : 'deadlock'
  if (evt.type === 'battery_alert') return 'battery'
  return ''
}

function typeLabel(evt) {
  if (evt.type === 'deadlock_alert') return evt.resolved ? '死锁已解除' : '死锁告警'
  if (evt.type === 'battery_alert') return '电量告警'
  return evt.type || '事件'
}
</script>

<style scoped>
.alert-panel { display: flex; flex-direction: column; gap: 8px; }
.alert-header { display: flex; align-items: center; gap: 8px; }
.alert-header h3 { margin: 0; font-size: 14px; color: #ECF0F1; flex: 1; }
.badge {
  background: #E74C3C; color: #fff; font-size: 10px; padding: 2px 6px;
  border-radius: 10px; font-weight: bold;
}
.btn-clear {
  background: none; border: 1px solid #34495E; color: #95A5A6;
  padding: 2px 8px; border-radius: 4px; cursor: pointer; font-size: 11px;
}
.event-list { flex: 1; overflow-y: auto; display: flex; flex-direction: column; gap: 4px; }
.event-item {
  padding: 6px 8px; border-radius: 4px; background: #2C3E50; border-left: 3px solid #7F8C8D;
}
.event-item.deadlock { border-left-color: #E74C3C; background: #3D1F1F; }
.event-item.resolved { border-left-color: #27AE60; }
.event-item.battery { border-left-color: #F39C12; }
.event-time { font-size: 10px; color: #7F8C8D; }
.event-body { font-size: 12px; color: #ECF0F1; }
.event-type { font-weight: bold; margin-right: 6px; }
.event-desc { color: #BDC3C7; }
.empty { color: #7F8C8D; font-size: 12px; text-align: center; padding: 16px; }
</style>
