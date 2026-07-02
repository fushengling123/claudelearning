<template>
  <el-container style="min-height:100vh">
    <el-aside width="200px" style="background:#304156">
      <el-menu router background-color="#304156" text-color="#bfcbd9" active-text-color="#409EFF" default-active="/dashboard">
        <el-menu-item index="/dashboard"><el-icon><DataAnalysis /></el-icon> 总览</el-menu-item>
        <el-menu-item index="/projects"><el-icon><Folder /></el-icon> 项目</el-menu-item>
        <el-menu-item index="/executions"><el-icon><List /></el-icon> 执行记录</el-menu-item>
        <el-menu-item index="/schedules"><el-icon><Clock /></el-icon> 定时任务</el-menu-item>
      </el-menu>
    </el-aside>
    <el-main><router-view /></el-main>
  </el-container>
</template>

<script setup lang="ts">
import { DataAnalysis, Folder, List, Clock } from '@element-plus/icons-vue'
</script>
