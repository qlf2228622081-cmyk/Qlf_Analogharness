# Analog Circuit Platform 设计规范 v2.0

**设计日期**: 2026-06-17  
**设计师**: Claude (基于 frontend-design skill)  
**项目定位**: 模拟集成电路智能优化平台 - 三种服务产品线的展示与交互门户

---

## 设计Brief理解

### 项目本质
这不是一个技术demo网站，而是一个**面向比赛评审和潜在客户的服务售卖平台**。

**核心商业模式**：三条服务产品线
1. **前端设计服务** - 参数优化/拓扑优化/工艺迁移（基于GRPO/RL sizing）
2. **后端设计服务** - 自动版图生成（MAGICAL + Sky130适配）⭐核心竞争力
3. **定制化服务** - 运放端到端解决方案（从需求到版图）

**目标用户**：
- 比赛评委（快速理解技术价值和商业化潜力）
- 模拟电路设计工程师（判断能否解决实际痛点）
- 研究人员/导师（评估技术路线合理性）
- 项目管理/投资人（看到产品雏形和交付能力）

**展示环境**：
- 比赛现场演示（评委会亲自操作）
- 本地开发服务器 localhost:3102
- 需要实时交互，不是静态展示

**设计约束**：
- 必须展示真实案例（inverter✓、OTA✓、DFCFC2🔄）
- 诚实展示进度（DRC通过✓、LVS优化中⚠️）
- 避免过度科技感/AI风格（要工程可信，不要营销浮夸）
- 字体使用本地托管（比赛现场可能断网）

---

## Phase 1: Design Token System (Brainstorm)

### 1.1 色彩系统 - 从工程验证平台提取

**设计理念**：不用炫酷的科技蓝或荧光绿，而是从**EDA工具界面、工程文档、验证报告**中提取色彩。

```typescript
const designTokens = {
  // 基础色：工程文档灰度
  slate: {
    50: '#f8fafc',   // 页面背景
    100: '#f1f5f9',  // 卡片背景
    200: '#e2e8f0',  // 边框
    600: '#475569',  // 次要文字
    700: '#334155',  // 主要文字
    900: '#0f172a',  // 深色背景（类似Cadence深色主题）
    950: '#020617',  // Hero区域背景
  },
  
  // 强调色1：验证通过绿（克制使用）
  success: {
    light: '#d1fae5', // 背景
    DEFAULT: '#10b981', // 主色
    dark: '#059669',  // 深色
  },
  
  // 强调色2：警告橙（DRC error标准色）
  warning: {
    light: '#fed7aa', // 背景
    DEFAULT: '#f59e0b', // 主色
    dark: '#d97706',  // 深色
  },
  
  // 强调色3：处理中蓝
  processing: {
    light: '#dbeafe', // 背景
    DEFAULT: '#3b82f6', // 主色
    dark: '#2563eb',  // 深色
  },
  
  // 功能色：参数高亮金（代表sizing优化）
  parameter: {
    light: '#fef3c7',
    DEFAULT: '#f59e0b',
    dark: '#d97706',
  },
};
```

**色彩使用原则**：
- **背景**：slate-50（浅色区域）、slate-900（Hero深色区域）
- **文字**：slate-700（主文字）、slate-600（说明文字）
- **状态标记**：
  - ✅ DRC通过 → success绿色
  - ⚠️ LVS优化中 → warning橙色
  - 🔄 进行中 → processing蓝色
- **交互元素**：
  - 主CTA按钮：slate-900背景 + 白字
  - 次要按钮：slate-200边框 + slate-700字
  - hover状态：subtle scale + 阴影变化

### 1.2 字体系统 - 工程文档 + 代码展示

**设计理念**：混合使用等宽字体（技术感）和无衬线字体（可读性）。

```typescript
const typography = {
  // Display: JetBrains Mono（工程师专用等宽，用于大标题）
  display: {
    family: 'JetBrains Mono',
    weights: [600, 700],
    usage: 'Hero标题、章节编号',
  },
  
  // Body: Inter（现代无衬线，清晰易读）
  body: {
    family: 'Inter',
    weights: [400, 500, 600],
    usage: '正文、按钮、导航',
  },
  
  // Code: Fira Code（代码/网表展示）
  code: {
    family: 'Fira Code',
    weights: [400, 500],
    usage: 'SPICE网表、参数列表、log输出',
  },
  
  // Chinese: Noto Sans SC（专业工程感）
  chinese: {
    family: 'Noto Sans SC',
    weights: [400, 500, 600],
    usage: '中文内容',
  },
};

// Type Scale（技术报告式层级）
const typeScale = {
  hero: '56px / 3.5rem',      // Hero大标题
  h1: '36px / 2.25rem',       // 页面标题
  h2: '24px / 1.5rem',        // 区块标题
  h3: '18px / 1.125rem',      // 卡片标题
  body: '16px / 1rem',        // 正文
  caption: '14px / 0.875rem', // 说明文字
  label: '12px / 0.75rem',    // 参数标签/状态标记
};
```

**字体加载方案**：
- 使用本地托管（放在 `/public/fonts/`）
- 通过 `@font-face` 声明
- 只加载必要的字重（减少体积）

### 1.3 布局系统 - 技术报告式结构

**设计理念**：不用营销式的卡片堆叠，改用**技术文档的章节结构**。

```
┌────────────────────────────────────────────────────────────┐
│ Header (固定顶部，72px)                                     │
│ Logo + 导航 + 用户状态                                      │
├────────────────────────────────────────────────────────────┤
│                                                            │
│ Hero Section (深色背景 slate-950)                          │
│ ┌──────────────────┬───────────────────────────────────┐  │
│ │ 左侧（40%）      │ 右侧（60%）                       │  │
│ │                  │                                   │  │
│ │ 大标题           │ 真实案例预览卡片                  │  │
│ │ 副标题           │ "DFCFC2运放 | 26器件 | 3天完成" │  │
│ │ 两个CTA按钮      │ 配真实版图截图                    │  │
│ │                  │ DRC✓ LVS⚠️ PEX✓ 状态显示         │  │
│ └──────────────────┴───────────────────────────────────┘  │
│                                                            │
├────────────────────────────────────────────────────────────┤
│ Section 1: 三种服务产品线 (浅色背景 slate-50)              │
│                                                            │
│ [章节标题] 1. 前端设计服务 | 2. 后端设计服务 | 3. 定制化  │
│                                                            │
│ 每个服务占一屏高度，包含：                                  │
│ - 痛点陈述（用户视角）                                      │
│ - 解决方案（我们提供什么）                                  │
│ - 真实案例（配数据和截图）                                  │
│ - CTA（查看详情/咨询报价）                                  │
│                                                            │
├────────────────────────────────────────────────────────────┤
│ Section 2: 已完成案例展示 (白色背景)                       │
│                                                            │
│ 不是"演示流程"，而是"验证报告"风格                         │
│                                                            │
│ Case 1: Inverter ✅                                        │
│ Case 2: OTA ✅                                             │
│ Case 3: DFCFC2 🔄 (诚实展示进度)                          │
│                                                            │
│ 每个case点击展开详细报告                                    │
│                                                            │
├────────────────────────────────────────────────────────────┤
│ Section 3: 技术支撑 (浅色背景 slate-50)                    │
│                                                            │
│ - PVT优化专利（受理通知书截图）                            │
│ - GRPO算法说明                                             │
│ - MAGICAL-Sky130适配进展                                   │
│                                                            │
├────────────────────────────────────────────────────────────┤
│ Footer (深色背景 slate-900)                                │
│ 联系方式 + 版权信息                                        │
└────────────────────────────────────────────────────────────┘
```

**布局参数**：
```typescript
const layout = {
  container: {
    maxWidth: '1400px',
    padding: '0 2rem',
  },
  
  section: {
    paddingY: '5rem', // 80px上下间距
  },
  
  grid: {
    columns: 12,
    gap: '2rem',
  },
  
  borderRadius: {
    card: '12px',
    button: '8px',
    tag: '6px',
  },
};
```

### 1.4 Signature Element - 实时验证状态看板

**核心创意**：不做炫酷动画，而是做一个**真实的验证状态看板**。

在Hero右侧，展示一个类似CI/CD pipeline的状态看板：

```
┌─────────────────────────────────────────────────┐
│ DFCFC2 Two-Stage Amplifier                     │
│ 26 MOSFET | 2 Capacitors | Sky130 PDK          │
├─────────────────────────────────────────────────┤
│ Pipeline Status:                                │
│                                                 │
│ ✅ Netlist Parsing         completed 2ms        │
│ ✅ MAGICAL Placement       completed 1.2s       │
│ ✅ MAGICAL Routing         completed 3.4s       │
│ ✅ GDS Remap (Sky130)      completed 0.8s       │
│ ✅ Magic DRC               0 errors             │
│ ⚠️ Netgen LVS              optimizing...        │
│    └─ vdda/gnda equiv issue (M8/M9 region)     │
│ ✅ Magic PEX               52 parasitics         │
│                                                 │
│ [查看完整报告] [下载GDS]                        │
└─────────────────────────────────────────────────┘
```

**为什么这是signature element**：
1. **诚实展示进度**：LVS还没过，但DRC和PEX已经完成——这比假装"全部成功"更有说服力
2. **技术深度可见**：评委能看到真实的流程步骤和时间数据
3. **差异化**：其他AI产品都在炫动画，我们展示真实工程进展
4. **可点击交互**：每个步骤都能展开查看log细节

---

## Phase 2: Design Plan Critique

现在检查这个设计方案是否落入了"AI生成设计的generic defaults"：

### ❌ 需要避免的AI设计陷阱

1. **暖奶油色背景 + 高对比衬线字 + 赤陶色强调**：我没有用
2. **近黑背景 + 单一荧光绿/朱红色**：我没有用
3. **报纸式细线条 + 零圆角 + 密集栅格**：我没有用
4. **01/02/03装饰性编号**：当前App.tsx有这个问题，需要移除
5. **抽象的信号流动画**：我改成了真实的验证状态看板

### ✅ 本设计的特异性

1. **色彩来自真实工具**：Slate灰度系统来自Cadence/Synopsys深色主题，橙色是真实的DRC error颜色
2. **字体反映工作场景**：JetBrains Mono是工程师日常用的等宽字体，不是装饰性选择
3. **布局服务内容**：技术报告式章节结构，不是营销landing page的hero+feature堆叠
4. **Signature element源自真实需求**：验证状态看板直接对应MAGICAL-Sky130的实际输出

### 🎯 特异性检查通过

这个设计方案没有落入"任何科技公司都能用"的generic defaults。它的每个选择都基于：
- 模拟IC设计的真实工作流（DRC/LVS/PEX）
- 工程师的日常工具界面（EDA深色主题）
- 比赛评审的实际需求（看到真实进展，不是营销话术）

---

## Phase 3: Implementation Plan

### 3.1 字体准备

**需要下载的字体**：
1. JetBrains Mono (woff2格式，600/700字重)
2. Inter (woff2格式，400/500/600字重)
3. Fira Code (woff2格式，400/500字重)
4. Noto Sans SC (woff2格式，400/500/600字重)

**存放路径**：
```
/public/fonts/
  ├── JetBrainsMono-SemiBold.woff2
  ├── JetBrainsMono-Bold.woff2
  ├── Inter-Regular.woff2
  ├── Inter-Medium.woff2
  ├── Inter-SemiBold.woff2
  ├── FiraCode-Regular.woff2
  ├── FiraCode-Medium.woff2
  ├── NotoSansSC-Regular.woff2
  ├── NotoSansSC-Medium.woff2
  └── NotoSansSC-SemiBold.woff2
```

**CSS声明** (新建 `src/styles/fonts.css`):
```css
@font-face {
  font-family: 'JetBrains Mono';
  src: url('/fonts/JetBrainsMono-SemiBold.woff2') format('woff2');
  font-weight: 600;
  font-style: normal;
  font-display: swap;
}

/* 其他字体类似... */
```

### 3.2 主题系统重构

**修改 `src/styles/theme.css`**：
```css
:root {
  /* 基础灰度 */
  --slate-50: #f8fafc;
  --slate-100: #f1f5f9;
  --slate-200: #e2e8f0;
  --slate-600: #475569;
  --slate-700: #334155;
  --slate-900: #0f172a;
  --slate-950: #020617;
  
  /* 功能色 */
  --success: #10b981;
  --success-light: #d1fae5;
  --warning: #f59e0b;
  --warning-light: #fed7aa;
  --processing: #3b82f6;
  --processing-light: #dbeafe;
  
  /* 字体家族 */
  --font-display: 'JetBrains Mono', monospace;
  --font-body: 'Inter', 'Noto Sans SC', sans-serif;
  --font-code: 'Fira Code', monospace;
}
```

### 3.3 App.tsx 重构清单

#### 移除的部分
1. ❌ 删除Services区域的"01/02/03"编号
2. ❌ 删除Hero区域的晶圆照片背景
3. ❌ 删除ProductWorkbenchPreview中的假数据展示

#### 新增的部分
1. ✅ Hero右侧改为ValidationStatusBoard组件
2. ✅ Products区域改为三个服务的痛点-方案-案例结构
3. ✅ Demo Flow改为CaseShowcase组件（真实案例展示）
4. ✅ 新增TechSupport区域（PVT专利、GRPO算法）

### 3.4 交互逻辑

**ValidationStatusBoard 组件**：
- 显示DFCFC2的真实pipeline状态
- 每个步骤可点击展开查看详细log
- LVS失败区域显示具体的issue code（如"vdda/gnda equiv, M8/M9 region"）
- 用户可以切换不同case（inverter/OTA/DFCFC2）

**CaseShowcase 组件**：
- 不是"点击运行看演示"
- 而是"点击查看验证报告"
- 每个case展示：
  - 输入网表摘要
  - 版图生成参数
  - DRC/LVS/PEX结果
  - 耗时统计
  - 可下载的GDS/log

---

## Phase 4: File Structure

实施后的文件结构：

```
src/
├── app/
│   ├── App.tsx (重构后的主文件)
│   ├── components/
│   │   ├── Header.tsx
│   │   ├── Hero.tsx
│   │   ├── ValidationStatusBoard.tsx (新增)
│   │   ├── ServiceSection.tsx (重构)
│   │   ├── CaseShowcase.tsx (新增)
│   │   ├── TechSupport.tsx (新增)
│   │   └── Footer.tsx
│   └── data/
│       ├── cases.ts (真实案例数据)
│       └── services.ts (三种服务数据)
├── styles/
│   ├── fonts.css (新增)
│   ├── theme.css (重构)
│   ├── globals.css
│   └── tailwind.css
└── main.tsx

public/
├── fonts/ (新增字体文件)
├── demo-assets/ (保持现有真实图片)
└── site-assets/ (移除晶圆照片，保留必要图片)
```

---

## Phase 5: Success Criteria

设计成功的标准：

### 视觉层面
- [ ] 字体全部使用本地托管，断网环境可正常显示
- [ ] 色彩系统没有使用#F4F1EA/#00ff41等AI generic defaults
- [ ] Hero区域展示真实的validation status，不是抽象动画

### 内容层面
- [ ] 三种服务清晰陈述痛点-方案-案例
- [ ] 诚实展示DFCFC2的LVS未完成状态
- [ ] 每个真实案例都能点击查看详细验证报告

### 交互层面
- [ ] 评委可以切换不同case查看
- [ ] ValidationStatusBoard可以展开查看log细节
- [ ] 页面响应流畅，适合现场演示

### 工程层面
- [ ] 移除所有装饰性的01/02/03编号
- [ ] 移除Hero晶圆照片背景
- [ ] 代码组件化清晰，便于后续接入真实后端

---

## Phase 6: Next Steps

用户确认后，执行顺序：

1. **下载字体文件** (10分钟)
   - 从Google Fonts下载woff2格式
   - 放入 `/public/fonts/`
   - 创建 `fonts.css`

2. **重构theme.css** (15分钟)
   - 替换色彩变量
   - 添加字体家族声明

3. **创建新组件** (1小时)
   - ValidationStatusBoard.tsx
   - CaseShowcase.tsx
   - TechSupport.tsx

4. **重构App.tsx** (45分钟)
   - 移除旧的ProductWorkbenchPreview
   - 移除Services区域的编号
   - 调整布局结构

5. **准备真实数据** (30分钟)
   - cases.ts (inverter/OTA/DFCFC2的真实数据)
   - services.ts (三种服务的痛点-方案描述)

6. **测试验证** (20分钟)
   - 本地启动 `npm run dev`
   - 检查字体加载
   - 测试交互逻辑
   - 模拟比赛现场操作

**总计时间**：约3小时

---

## Design Rationale Summary

**为什么这个设计不是generic的？**

1. **色彩系统** 来自真实EDA工具界面，不是AI设计的高频组合
2. **字体选择** 基于工程师日常工作环境（JetBrains Mono），不是装饰性serif
3. **布局结构** 采用技术报告式章节，不是营销landing page的feature堆叠
4. **Signature element** 是真实的validation pipeline状态看板，不是抽象动画
5. **内容策略** 诚实展示进度（LVS未完成），不是假装全部成功

**这个设计为什么适合比赛评审？**

1. **技术深度可见**：评委能看到DRC/LVS/PEX的真实流程
2. **诚实可信**：不隐瞒问题，反而增强可信度
3. **交互性强**：评委可以点击查看log、切换case
4. **差异化明显**：其他项目都在炫AI，我们展示工程落地

---

**设计规范文档完成**。

等待用户确认后，开始实施。
