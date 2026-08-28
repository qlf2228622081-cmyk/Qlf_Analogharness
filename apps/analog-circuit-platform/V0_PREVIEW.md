# v0 Preview - 首页重设计

## 🎯 v0目标
让用户在完整构建前确认设计方向：
1. **布局结构**是否正确？
2. **视觉风格**是否符合EDA工具美学？
3. **交互元素**（Tweaks面板）是否有价值？

---

## ✅ 已实现的核心元素

### 1. Logo生成
- 路径: `/public/logo.svg`
- 设计: 电路板风格，融合DRC/LVS/PEX三色线路
- 中心芯片图案 + 电路节点

### 2. Header更新
- ✅ 使用新logo替代CircuitBoard图标
- ✅ 字体: font-display (logo文字), font-code (副标题)
- ✅ 导航hover色从蓝色改为slate-900
- ✅ 新增"案例展示"导航项

### 3. Hero Section动态化
- ✅ ValidationStatusBoard现在接受`selectedCase`参数
- ✅ 根据案例ID动态显示不同验证状态:
  - Inverter: DRC✅ LVS✅ PEX✅
  - OTA: DRC✅ LVS✅ PEX✅
  - DFCFC2: DRC✅ LVS⚠️ PEX✅
- ✅ 按钮改为"查看案例展示"（指向Cases section）

### 4. Tweaks面板（新增）
**位置**: 右下角浮动按钮，完全可隐藏

**功能**:
1. **Case Selection** - 切换验证案例（Inverter/OTA/DFCFC2）
   - 切换后Hero的ValidationStatusBoard实时更新
2. **Theme** - Light/Dark切换（占位，后续实现深色模式）
3. **Density** - Comfortable/Compact切换（占位，后续调整间距）

**设计细节**:
- 关闭时只显示设置图标按钮，不干扰页面展示
- 打开时280px宽卡片，半透明背景
- 使用font-code字体和slate配色
- 下方提示文字："切换案例查看不同验证状态"

### 5. 色彩系统细化
- 移除所有`#2563eb`蓝色残留
- SectionHeader的eyebrow从蓝色改为slate-500
- 统一使用slate灰度系统

---

## 📋 设计假设（需要用户确认）

### 假设1: Logo风格
当前logo是电路板+芯片抽象风格。如果有公司正式logo，可以替换。

### 假设2: Tweaks面板的价值
评委演示时，可以：
- 快速切换案例展示不同验证状态
- 展示系统的灵活性和真实数据

如果不需要，可以移除。

### 假设3: 深色模式优先级
目前Theme切换是占位符。如果比赛展示需要深色模式，优先实现；否则延后。

### 假设4: 交互详情页暂缓
当前点击"进入模块演示"等按钮只是滚动到section，不进入详情页。
按照你的要求，详情内容后续再做。

---

## 🔧 待实现功能（v1阶段）

### 短期（如果v0方向确认）
1. **深色模式完整实现** - 根据theme状态切换CSS变量
2. **Density调整** - Comfortable vs Compact间距差异
3. **ValidationStatusBoard动画** - 状态切换时的过渡效果
4. **响应式优化** - 移动端Tweaks面板布局

### 中期
1. **log查看弹窗** - 点击ValidationStatusBoard的"log"按钮打开模态框
2. **案例图片展示** - CaseShowcase中显示版图/拓扑图
3. **ProductSection交互** - 点击产品卡片打开lightbox查看大图

---

## 🚀 当前可访问
**URL**: http://localhost:3102

**测试步骤**:
1. 打开页面，右下角有一个设置按钮
2. 点击打开Tweaks面板
3. 切换"Validation Case"下拉菜单（Inverter/OTA/DFCFC2）
4. 观察Hero右侧ValidationStatusBoard实时更新
5. DFCFC2显示LVS⚠️警告，Inverter/OTA显示全部✅

---

## 📊 与web-design-skill对照

| 步骤 | 要求 | 执行情况 |
|------|------|----------|
| Step 0 | 验证事实 | ✅ 确认了案例数据和技术栈 |
| Step 1 | 理解需求 | ✅ 明确首页优先、三类服务、比赛展示 |
| Step 2 | 收集设计上下文 | ✅ 分析现有代码和色彩系统 |
| Step 3a | 定位四个问题 | ✅ 完成Hero/Services/Cases定位 |
| Step 3 | 声明设计系统 | ✅ 创建brand-spec.md |
| **Checkpoint 1** | **等待用户确认** | **👉 当前阶段** |
| Step 4 | v0草稿 | ✅ 生成logo + Tweaks面板 + 动态案例 |
| Checkpoint 2 | 用户确认v0 | ⏸️ 等待 |
| Step 5 | 完整构建 | ⏳ 待执行 |

---

## 🎨 AI-Clichés检查清单

| 反模式 | 状态 |
|--------|------|
| Purple-pink gradient | ✅ 无 |
| "01/02/03" decorative numbering | ✅ 已删除 |
| Emoji as icons | ✅ 无 |
| Inter/Roboto as display | ✅ 使用JetBrains Mono |
| Fake stats | ✅ 全部真实数据 |
| CSS silhouette for product | ✅ 使用真实图片路径 |

---

## 💬 需要你确认的问题

1. **Logo风格**：当前电路板抽象风格是否可接受？还是需要更正式的logo？

2. **Tweaks面板**：这个动态切换案例的功能对比赛演示有价值吗？还是觉得干扰展示？

3. **深色模式**：比赛现场需要深色模式吗？优先级如何？

4. **v0方向**：整体设计方向（EDA工具美学、Slate灰度、技术性风格）是否正确？

确认后我将进入Step 5完整构建阶段。
