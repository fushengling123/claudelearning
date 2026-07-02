# API 接口自动化测试平台设计文档

**日期：** 2026-07-01
**版本：** 1.0

---

## 1. 目标

构建 Web 测试平台，提供 API 自动化测试的在线配置、执行、结果查看和统计分析能力。

核心功能：
- 项目管理：绑定 Git 仓库，配置用例路径和环境变量
- 执行引擎：手动触发 + Cron 定时，subprocess 调用 pytest
- 执行记录：成功/失败数，重试，Allure 报告查看
- 总览大屏：今日执行统计、本周趋势、高频失败用例

---

## 2. 架构总览

```
浏览器 (localhost:8091)
  ↓
Vue 前端 (Vite, 端口 8091)
  ↓ /api/* 代理
FastAPI 后端 (端口 8090)
  ├── routers/        REST API
  ├── services/       subprocess + Git + Cron
  └── SQLite          项目/执行/定时 数据
```

---

## 3. 模块设计

### 3.1 项目管理
- Git 仓库 URL + 分支 + 本地 clone
- 用例路径（如 `testcases/http/`）
- 环境变量（JSON 格式，注入 pytest 进程）
- 支持 git pull 拉取最新代码

### 3.2 执行引擎
- `subprocess.Popen` 调用 `pytest --alluredir=...` 
- 实时日志通过 SSE 推送到前端
- 执行完成后 `allure generate` 生成报告
- 数据库记录总用例数/通过数/失败数/耗时/日志

### 3.3 定时调度
- APScheduler 管理 Cron 任务
- 每个项目可配置多个定时任务，指定 marker（如 `smoke`）
- 启用/禁用开关

### 3.4 执行记录
- 筛选：项目、状态、时间范围
- 每条记录：触发方式、状态、统计数、日志折叠面板
- 重试按钮：重新执行相同的 pytest 命令
- 报告按钮：跳转 Allure HTML 报告

### 3.5 总览大屏
- 今日执行情况：运行次数、通过率、失败数
- 本周趋势图：每天通过/失败/总数柱状图
- 高频失败用例 Top 10：按失败次数排序

---

## 4. 数据库表

```sql
projects(id, name, git_url, git_branch, test_path, env_vars, created_at)
executions(id, project_id, trigger_type, status, total, passed, failed, 
           error, started_at, finished_at, duration, log, allure_dir)
schedules(id, project_id, cron_expression, enabled, test_marker, last_run_at)
```

---

## 5. API 设计

| 模块 | 方法 | 路径 |
|------|------|------|
| 项目 | GET/POST | /api/projects |
| 项目 | GET/PUT/DELETE | /api/projects/{id} |
| 项目 | POST | /api/projects/{id}/git-pull |
| 执行 | GET | /api/executions |
| 执行 | POST | /api/executions/{project_id}/run |
| 执行 | POST | /api/executions/{id}/retry |
| 执行 | GET | /api/executions/{id}/log/stream |
| 定时 | GET/POST | /api/schedules |
| 定时 | PUT/DELETE | /api/schedules/{id} |
| 总览 | GET | /api/dashboard/today |
| 总览 | GET | /api/dashboard/weekly |
| 总览 | GET | /api/dashboard/top-failures |
| 报告 | GET | /api/reports/{execution_id}/{path} |

---

## 6. 项目目录结构

```
api_test_platform/
├── backend/              # FastAPI (端口 8090)
│   ├── main.py
│   ├── database.py
│   ├── models.py
│   ├── schemas.py
│   ├── routers/
│   │   ├── projects.py
│   │   ├── executions.py
│   │   ├── schedules.py
│   │   ├── dashboard.py
│   │   └── reports.py
│   ├── services/
│   │   ├── executor.py
│   │   ├── git_service.py
│   │   └── apscheduler_service.py
│   ├── requirements.txt
│   └── data/projects/
├── frontend/             # Vue (端口 8091)
│   ├── src/
│   │   ├── views/
│   │   │   ├── Dashboard.vue
│   │   │   ├── Projects.vue
│   │   │   ├── Executions.vue
│   │   │   └── Schedule.vue
│   │   ├── api/
│   │   ├── router/
│   │   └── App.vue
│   ├── vite.config.ts
│   └── package.json
└── README.md
```

---

## 7. 技术选型

| 层 | 技术 |
|----|------|
| 后端框架 | FastAPI (Python) |
| 数据库 | SQLite (aiosqlite) |
| 定时调度 | APScheduler |
| 执行引擎 | subprocess.Popen |
| 前端框架 | Vue 3 + Vite |
| UI 组件 | Element Plus |
| HTTP 客户端 | axios |
| 实时日志 | SSE (Server-Sent Events) |
