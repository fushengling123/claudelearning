<template>
  <div>
    <h2>⏰ 定时任务</h2>
    <el-button type="primary" @click="openDialog()" style="margin-bottom:15px">+ 新建任务</el-button>
    <el-table :data="schedules" style="width:100%">
      <el-table-column prop="id" label="ID" width="60" />
      <el-table-column prop="project_id" label="项目ID" width="80" />
      <el-table-column prop="cron_expression" label="Cron表达式" width="140" />
      <el-table-column prop="test_marker" label="Marker" width="100" />
      <el-table-column prop="enabled" label="状态" width="80">
        <template #default="{row}"><el-tag :type="row.enabled?'success':'info'">{{ row.enabled?'启用':'禁用' }}</el-tag></template>
      </el-table-column>
      <el-table-column prop="last_run_at" label="上次执行" width="160" />
      <el-table-column label="操作" width="220">
        <template #default="{row}">
          <el-button size="small" @click="openDialog(row)">编辑</el-button>
          <el-button size="small" :type="row.enabled?'warning':'success'" @click="toggle(row)">{{ row.enabled?'禁用':'启用' }}</el-button>
          <el-button size="small" type="danger" @click="delSchedule(row.id)">删除</el-button>
        </template>
      </el-table-column>
    </el-table>

    <el-dialog v-model="dialogVisible" :title="editingId?'编辑任务':'新建任务'" width="450px">
      <el-form :model="form" label-width="100px">
        <el-form-item label="项目ID"><el-input-number v-model="form.project_id" :min="1" /></el-form-item>
        <el-form-item label="Cron表达式"><el-input v-model="form.cron_expression" placeholder="0 8 * * 1-5" /></el-form-item>
        <el-form-item label="Marker"><el-input v-model="form.test_marker" placeholder="smoke" /></el-form-item>
        <el-form-item label="启用"><el-switch v-model="form.enabled" /></el-form-item>
      </el-form>
      <template #footer><el-button @click="dialogVisible=false">取消</el-button><el-button type="primary" @click="save">保存</el-button></template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { schedulesApi } from '../api'
import { ElMessage } from 'element-plus'

const schedules = ref<any[]>([])
const dialogVisible = ref(false)
const editingId = ref<number|null>(null)
const form = ref({ project_id:1, cron_expression:'', test_marker:'', enabled:true })

async function load() { const r = await schedulesApi.list(); schedules.value = r.data }
function openDialog(row?: any) {
  editingId.value = row?.id || null
  Object.assign(form.value, row ? { project_id:row.project_id, cron_expression:row.cron_expression, test_marker:row.test_marker, enabled:row.enabled } : { project_id:1, cron_expression:'', test_marker:'', enabled:true })
  dialogVisible.value = true
}
async function save() {
  if (editingId.value) { await schedulesApi.update(editingId.value, form.value); ElMessage.success('已更新') }
  else { await schedulesApi.create(form.value); ElMessage.success('已创建') }
  dialogVisible.value = false; load()
}
async function toggle(row: any) { await schedulesApi.update(row.id, { enabled: !row.enabled }); load() }
async function delSchedule(id: number) { await schedulesApi.delete(id); ElMessage.success('已删除'); load() }
onMounted(load)
</script>
