import { defineStore } from 'pinia'
import { ref } from 'vue'
import http from '../api/http'

export const useTaskStore = defineStore('task', () => {
  const tasks = ref([])

  async function fetchTasks() {
    const { data } = await http.get('/tasks')
    tasks.value = data
  }

  async function createTask(taskData) {
    await http.post('/tasks', taskData)
    await fetchTasks()
  }

  async function cancelTask(taskId) {
    await http.patch(`/tasks/${taskId}`, { status: 'failed' })
    await fetchTasks()
  }

  function updateFromWS(update) {
    const idx = tasks.value.findIndex(t => t.id === update.id)
    if (idx >= 0) {
      tasks.value[idx] = { ...tasks.value[idx], ...update }
    }
  }

  return { tasks, fetchTasks, createTask, cancelTask, updateFromWS }
})
