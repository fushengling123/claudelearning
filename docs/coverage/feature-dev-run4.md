# 增量覆盖率报告：feature/dev（run #4）

## 概览

- 分支：feature/dev
- commit：672724d （base：d41359d）
- 全量行覆盖率：7.12%（1111/15606）
- **增量行覆盖率：33.33%（2/6）**
- 增量未覆盖行数：4
- 运行耗时：23049 ms ｜ 完成时间：2026-06-02T09:03:46

## 按文件增量明细

| 文件 | 增量总行 | 增量已覆盖 | 增量覆盖率 |
|------|---------|-----------|-----------|
| com/ecommerce/product/service/impl/ProductServiceImpl.java | 6 | 2 | 33.33% |

## 未覆盖的增量行与手工覆盖建议

> 每条按优先级 🔴高 / 🟡中 / ⚪低（建议豁免）标注；同一文件内按 🔴→🟡→⚪ 排序。

### com/ecommerce/product/service/impl/ProductServiceImpl.java

未覆盖的 4 行分为两处「无法直接靠补测试覆盖」的演示代码：第 146 行是死分支，第 189/190/192 行属于一个没有调用方的私有方法。两处当前均**不可达**，故优先级都是 ⚪低（建议豁免）。下面如实说明它们的可达性与覆盖前提。

- **[⚪ 低（建议豁免）] 行 146**：`throw new BusinessException(ErrorCode.PRODUCT_NOT_FOUND);  // 不会执行（增量·红/未覆盖）`
  - 所在方法：`getProductDetail(Long productId)`（对应接口 `GET /api/products/{id}`）。
  - 可达性分析：该 throw 位于第 145 行 `if (viewer.isEmpty())` 内。`viewer` 在第 144 行由 `isAdmin ? "admin" : "guest"` 赋值，两个取值都是非空字符串，因此 `viewer.isEmpty()` **恒为 false**，第 146 行是一段不可达的死代码（源码注释亦标注「恒为 false」「不会执行」）。
  - 手工覆盖建议：不修改源码时，这一行**无法通过任何接口调用覆盖**——无论登录态、是否管理员、商品是否存在，`viewer` 都不会是空串。如确需让其变绿，必须先改源码使该分支可达；否则正确处置是将其作为「已知不可达死分支」在覆盖率门禁中豁免，而不是去补测试。

- **[⚪ 低（建议豁免）] 行 189~192**：私有方法 `unusedDemoTag(Product p)` —— `if (p == null) { return "none"; } return "product-" + p.getId();`
  - 所在方法：私有方法 `private String unusedDemoTag(Product p)`（第 188 行起）。
  - 可达性分析：该方法在整个类乃至整个工程中**没有任何调用点**（源码注释标注「未被任何地方调用的方法 → 增量里整段显示红/未覆盖」）。Service 公共方法与 Controller 均未引用它，因此任何接口请求都无法进入这三行。
  - 手工覆盖建议：要覆盖这三行，**必须先为 `unusedDemoTag` 增加调用点**（例如在 `getProductDetail` 等已有方法中调用它，或暴露一个会触达它的接口）。在没有调用点之前，仅靠发请求或加测试都无法执行到这里。覆盖路径设计（一旦有了调用点）：
    - 行 189 + 行 190：以 `p == null` 调用该方法，走进 if 分支并返回 `"none"`。
    - 行 192：以一个非 null 的 `Product`（设置了 id）调用该方法，走 if 外的 `return "product-" + p.getId()`。
  - 在保持「演示用未引用方法」语义不变的前提下，正确处置是将其从增量统计中剔除或删除该死方法，而非强行补测试。
