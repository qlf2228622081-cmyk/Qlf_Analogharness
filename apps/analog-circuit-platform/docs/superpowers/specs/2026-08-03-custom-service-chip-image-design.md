# 定制化服务详情页芯片图片替换设计

## 目标

将“服务详情”页面中定制化服务右侧的绿色 PCB 图片替换为用户提供的真实芯片放大图，使展示内容更贴近模拟芯片设计服务。

## 范围

- 只修改定制化服务详情页图片。
- 首页定制化服务卡片继续使用 `/images/services/custom.png`。
- 前端服务和后端服务图片不变。
- 页面文案、布局、按钮及交互不变。

## 实现设计

1. 将用户提供的真实芯片图保存为 `public/images/services/detail/custom-chip.png`。
2. 在 `src/pages/ServicesPage.tsx` 的 `serviceImages` 映射中，将 `custom` 的资源地址从 `/images/services/detail/custom.png` 改为 `/images/services/detail/custom-chip.png`。
3. 保持详情页现有 `object-cover` 样式。新图与图片区域均接近正方形，不增加裁切逻辑或额外样式。
4. 保留原文件 `public/images/services/detail/custom.png`，方便恢复，也避免扩大变更范围。

## 数据流与失败行为

`ServicesPage` 根据服务的 `visual` 字段读取静态图片映射；定制化服务仍使用 `custom` 键，仅映射目标发生变化。如果新资源缺失，浏览器会显示图片加载失败，因此验证必须包含对该静态资源的 HTTP 检查。

## 成功标准

- 定制化服务详情页显示用户提供的真实芯片放大图，不再显示绿色 PCB 图。
- 首页定制化服务图片保持原样。
- 图片填满原有展示区域，页面布局无变化。
- `pnpm build` 成功。
- 开发服务器能够以 HTTP 200 返回新图片资源。

## 验证

```bash
pnpm build
curl -I http://127.0.0.1:3102/images/services/detail/custom-chip.png
```

最后在浏览器中打开服务详情页，确认定制化服务图片内容、裁切和布局。
