<template>
  <div>
    <h2>📁 项目管理</h2>
    <el-button type="primary" @click="openDialog()" style="margin-bottom:15px">+ 新建项目</el-button>
    <el-table :data="projects" style="width:100%">
      <el-table-column prop="id" label="ID" width="60" />
      <el-table-column prop="name" label="名称" />
      <el-table-column prop="git_url" label="Git仓库" show-overflow-tooltip />
      <el-table-column prop="git_branch" label="分支" width="100" />
      <el-table-column prop="test_path" label="用例路径" width="150" />
      <el-table-column label="操作" width="280">
        <template #default="{row}">
          <el-button size="small" @click="openDialog(row)">编辑</el-button>
          <el-button size="small" @click="gitPull(row)" :loading="pulling[row.id]">拉取</el-button>
          <el-button size="small" type="success" @click="runTests(row)">执行</el-button>
          <el-button size="small" type="danger" @click="delProject(row.id)">删除</el-button>
        </template>
      </el-table-column>
    </el-table>

    <el-dialog v-model="dialogVisible" :title="editingId?'编辑项目':'新建项目'" width="500px">
      <el-form :model="form" label-width="100px">
        <el-form-item label="名称"><el-input v-model="form.name" /></el-form-item>
        <el-form-item label="Git仓库"><el-input v-model="form.git_url" /></el-form-item>
        <el-form-item label="分支"><el-input v-model="form.git_branch" /></el-form-item>
        <el-form-item label="用例路径"><el-input v-model="form.test_path" /></el-form-item>
        <el-form-item label="环境变量"><el-input v-model="form.env_vars" type="textarea" placeholder='JSON格式，如 {"TEST_ENV":"ci"}' /></el-form-item>
      </el-form>
      <template #footer><el-button @click="dialogVisible=false">取消</el-button><el-button type="primary" @click="save">保存</el-button></template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { projectsApi, executionsApi } from '../api'
import { ElMessage } from 'element-plus'

const projects = ref<any[]>([])
const dialogVisible = ref(false)
const editingId = ref<number|null>(null)
const pulling = ref<Record<number,boolean>>({})
const form = ref({ name:'', git_url:'', git_branch:'master', test_path:'testcases/', env_vars:'{}' })

async function load() { const r = await projectsApi.list(); projects.value = r.data }
function openDialog(row?: any) {
  editingId.value = row?.id || null
  if (row) Object.assign(form.value, { name:row.name, git_url:row.git_url, git_branch:row.git_branch, test_path:row.test_path, env_vars:row.env_vars })
  else Object.assign(form.value, { name:'', git_url:'', git_branch:'master', test_path:'testcases/', env_vars:'{}' })
  dialogVisible.value = true
}
async function save() {
  if (editingId.value) { await projectsApi.update(editingId.value, form.value); ElMessage.success('已更新') }
  else { await projectsApi.create(form.value); ElMessage.success('已创建') }
  dialogVisible.value = false; load()
}
async function delProject(id: number) { await projectsApi.delete(id); ElMessage.success('已删除'); load() }
async function gitPull(row: any) { pulling.value[row.id] = true; await projectsApi.gitPull(row.id); pulling.value[row.id] = false; ElMessage.success('拉取完成') }
async function runTests(row: any) { await executionsApi.run(row.id); ElMessage.success('执行已触发'); }
onMounted(load)
</script>
