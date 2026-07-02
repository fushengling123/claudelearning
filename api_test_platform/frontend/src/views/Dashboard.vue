<template>
  <div>
    <h2>📊 总览大屏</h2>
    <el-row :gutter="20" style="margin-bottom:20px">
      <el-col :span="6"><el-card shadow="hover"><div style="text-align:center"><h4>今日运行</h4><h1>{{ today.total_runs }}</h1></div></el-card></el-col>
      <el-col :span="6"><el-card shadow="hover"><div style="text-align:center;color:#67c23a"><h4>通过</h4><h1>{{ today.passed }}</h1></div></el-card></el-col>
      <el-col :span="6"><el-card shadow="hover"><div style="text-align:center;color:#f56c6c"><h4>失败</h4><h1>{{ today.failed }}</h1></div></el-card></el-col>
      <el-col :span="6"><el-card shadow="hover"><div style="text-align:center"><h4>通过率</h4><h1>{{ today.pass_rate }}%</h1></div></el-card></el-col>
    </el-row>

    <el-card style="margin-bottom:20px">
      <h3>本周趋势</h3>
      <div style="display:flex;align-items:flex-end;gap:12px;height:200px;padding:10px">
        <div v-for="d in weekly" :key="d.date" style="flex:1;text-align:center">
          <div :style="{height:Math.max(d.total*30||10,10)+'px',background:d.failed>0?'#f56c6c':'#67c23a',borderRadius:'4px 4px 0 0'}"></div>
          <div style="font-size:11px;margin-top:4px">{{ d.date.slice(5) }}</div>
          <div style="font-size:11px;color:#999">{{ d.total }}次</div>
        </div>
      </div>
    </el-card>

    <el-card>
      <h3>🔴 高频失败用例 Top 10</h3>
      <el-table :data="topFailures" empty-text="暂无失败记录" style="width:100%">
        <el-table-column prop="test_name" label="用例名" show-overflow-tooltip />
        <el-table-column prop="fail_count" label="失败次数" width="100" />
      </el-table>
    </el-card>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { dashboardApi } from '../api'
const today = ref({ total_runs:0, passed:0, failed:0, pass_rate:0 })
const weekly = ref<Array<{date:string,total:number,passed:number,failed:number}>>([])
const topFailures = ref<Array<{test_name:string,fail_count:number}>>([])
onMounted(async () => {
  const [t,w,f] = await Promise.all([dashboardApi.today(), dashboardApi.weekly(), dashboardApi.topFailures()])
  today.value = t.data; weekly.value = w.data; topFailures.value = f.data
})
</script>
