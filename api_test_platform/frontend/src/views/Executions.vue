<template>
  <div>
    <h2>📋 执行记录</h2>
    <el-form :inline="true" style="margin-bottom:15px">
      <el-form-item label="项目"><el-select v-model="filters.project_id" clearable @change="load" placeholder="全部"><el-option v-for="p in projects" :key="p.id" :label="p.name" :value="p.id"/></el-select></el-form-item>
      <el-form-item><el-button @click="load">刷新</el-button></el-form-item>
    </el-form>

    <el-table :data="executions" style="width:100%">
      <el-table-column prop="id" label="ID" width="60" />
      <el-table-column prop="project_id" label="项目ID" width="80" />
      <el-table-column prop="trigger_type" label="触发" width="70">
        <template #default="{row}">{{ row.trigger_type==='manual'?'手动':'定时' }}</template>
      </el-table-column>
      <el-table-column prop="status" label="状态" width="90">
        <template #default="{row}">
          <el-tag :type="row.status==='success'?'success':row.status==='failed'?'danger':row.status==='running'?'warning':'info'">{{ row.status }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column label="通过/失败/总数" width="180">
        <template #default="{row}"><span style="color:green">{{ row.passed }}</span> / <span style="color:red">{{ row.failed }}</span> / {{ row.total }}</template>
      </el-table-column>
      <el-table-column prop="duration" label="耗时" width="80">
        <template #default="{row}">{{ row.duration }}s</template>
      </el-table-column>
      <el-table-column prop="started_at" label="开始时间" width="160" />
      <el-table-column label="操作" width="220">
        <template #default="{row}">
          <el-button size="small" @click="retry(row.id)">重试</el-button>
          <el-button size="small" type="primary" @click="showLog(row)">日志</el-button>
          <el-button size="small" type="success" @click="openReport(row.id)" :disabled="row.allure_dir===''">报告</el-button>
        </template>
      </el-table-column>
    </el-table>

    <el-dialog v-model="logVisible" title="执行日志" width="700px" top="20px">
      <pre style="max-height:500px;overflow:auto;background:#1e1e1e;color:#d4d4d4;padding:12px;font-size:12px;white-space:pre-wrap">{{ logContent }}</pre>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { executionsApi, projectsApi } from '../api'
import { ElMessage } from 'element-plus'

const executions = ref<any[]>([])
const projects = ref<any[]>([])
const filters = ref({ project_id: null as number|null })
const logVisible = ref(false)
const logContent = ref('')

async function load() {
  const [e, p] = await Promise.all([executionsApi.list(filters.value), projectsApi.list()])
  executions.value = e.data; projects.value = p.data
}
async function retry(id: number) { await executionsApi.retry(id); ElMessage.success('重试已触发'); load() }
async function showLog(row: any) {
  if (row.log) { logContent.value = row.log; logVisible.value = true }
  else {
    const r = await executionsApi.get(row.id)
    logContent.value = r.data.log || '(无日志)'
    logVisible.value = true
  }
}
async function openReport(id: number) {
  const r = await executionsApi.reportUrl(id)
  if (r.data.ready) window.open(`/api/reports/${id}/health`, '_blank')
  else ElMessage.warning('报告未生成')
}
onMounted(load)
</script>
