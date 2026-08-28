# Brand Specification - 模拟集成电路多维自动化设计系统

## Design Anchor
- **School**: Information Architecture (Pentagram / Bloomberg Terminal)
- **Rationale**: 比赛评审环境需要专业/技术/可信的视觉语言，而非营销式设计

---

## Brand Assets

### Logo
**Status**: ⚠️ Missing - 需要用户提供
**Fallback**: 使用CircuitBoard图标 + "智芯未来"文字组合

### Product Imagery
**Status**: ✅ Available
- 拓扑图: `/demo-assets/circuit/Peng_ACBC.png`
- 版图图: `/demo-assets/layout/diff_pair_postlayout.png`
- 仿真结果: `/demo-assets/result/Peng_ACBC_result.png`

---

## Color Palette

**Primary**: Slate灰度系统 (from Cadence/Synopsys EDA tools)
```css
--slate-50: #f8fafc   /* 背景 */
--slate-700: #334155  /* 主色调 */
--slate-900: #0f172a  /* 标题文字 */
```

**Validation Status Colors** (DRC/LVS/PEX验证状态专用):
```css
--success: #10b981  /* ✓ Pass */
--warning: #f59e0b  /* ⚠ Warning */
--error: #ef4444    /* ✗ Error */
--info: #3b82f6     /* Info */
```

**Rationale**: 
- Slate灰度来自真实EDA工具界面，建立工程可信度
- 验证状态色采用标准DRC/LVS语义(绿色通过/橙色警告/红色错误)
- 避免AI-generic的purple-pink渐变、neon cyan、#3b82f6蓝色主色

---

## Typography

```css
--font-display: 'JetBrains Mono', monospace;  /* 标题/大字 */
--font-body: 'Inter', 'Noto Sans SC', sans-serif;  /* 正文 */
--font-code: 'Fira Code', monospace;  /* 代码/技术标签 */
```

**Rationale**:
- JetBrains Mono = 工程师日常使用的等宽字体，建立专业感
- Inter = 现代清晰的无衬线体，可读性好
- Fira Code = 代码展示专用
- 全部本地托管(@fontsource)，支持离线比赛演示

---

## Spacing System
- Base: 4px (Tailwind默认)
- Scale: 4, 8, 12, 16, 20, 24, 32, 48, 64, 80, 96

---

## Border-radius Strategy
- Small: 0.25rem (4px) - 技术性，非圆润
- **Rationale**: EDA工具美学，避免过度圆润的消费级感觉

---

## Shadow Hierarchy
```css
card: 0 1px 3px rgba(15, 23, 42, 0.1)
hover: 0 4px 12px rgba(15, 23, 42, 0.15)
modal: 0 20px 60px rgba(15, 23, 42, 0.3)
```

---

## Motion Style
- Easing: ease-out (快速响应，技术工具感)
- Duration: 150ms (微交互), 300ms (状态转换)
- **No heavy animations** - 保持专业克制

---

## Signature Element
**ValidationStatusBoard**: 展示真实DRC/LVS/PEX验证状态
- 诚实展示LVS未完成(橙色警告)
- 可切换不同案例(Inverter/OTA/DFCFC2)
- 可点击查看log详情

---

## Anti-patterns to Avoid
- ❌ Purple-pink gradients
- ❌ "01/02/03" decorative numbering
- ❌ Emoji as icons
- ❌ Inter/Roboto as display font (too common)
- ❌ Fabricated stats or fake success status
- ❌ Wafer photography + neon overlays

---

## Variants to Explore (via Tweaks Panel)
1. **Case Selection**: Inverter / OTA / DFCFC2
2. **Theme**: Light / Dark
3. **Density**: Comfortable / Compact
