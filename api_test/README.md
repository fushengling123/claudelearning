# API 接口自动化测试框架

基于 pytest + httpx 构建，覆盖 ecommerce 电商项目 6 个业务模块。

## 快速开始

```bash
# 1. 安装依赖
cd api_test && pip install -e .

# 2. 启动后端（test profile + 后门）
cd ../ecommerce
mvn spring-boot:run -Dspring-boot.run.profiles=test \\
  -Dspring-boot.run.arguments="--ecommerce.test-backdoor.enabled=true"

# 3. 运行测试
cd ../api_test
pytest testcases/http/ -v                               # 接口测试
pytest -m smoke                                         # 冒烟测试（< 5 分钟）
pytest -m "regression" -n 4                             # 全量回归（4 进程并行）
pytest -m smoke --alluredir=reports/allure-results      # 冒烟 + 输出 Allure 结果数据

# 4. 生成并查看 Allure 报告
allure generate reports/allure-results -o reports/allure-report --clean
allure open reports/allure-report                       # 浏览器打开报告
# 或者一步到位（生成临时报告并打开）：
# allure serve reports/allure-results
```

## 角色切换

```python
admin = client(role="admin")       # 管理员
user = client(role="user_normal")  # 普通用户
anon = client(role=None)           # 未登录访客
```

## 环境切换

```bash
pytest --env=test    # 本地测试环境
pytest --env=dev     # 开发环境
pytest --env=staging # 预发环境
```

## 标签筛选

| 标签 | 用途 |
|------|------|
| `-m smoke` | 冒烟用例 |
| `-m regression` | 全量回归 |
| `-m p0` / `-m p1` / `-m p2` | 按优先级筛选 |

## 项目结构

```
api_test/
├── config/          # 多环境 YAML 配置
├── core/            # 框架核心（客户端/认证/DB/断言/报告）
├── testcases/http/  # HTTP 接口用例（6 模块）
├── testcases/scenarios/ # 端到端场景用例
├── data/            # YAML 数据驱动用例
└── reports/         # Allure 报告
```
