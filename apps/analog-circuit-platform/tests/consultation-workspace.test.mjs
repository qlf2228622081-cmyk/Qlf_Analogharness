import assert from "node:assert/strict";
import test from "node:test";
import { renderToStaticMarkup } from "react-dom/server";
import { createServer } from "vite";

const copy = {
  brandName: "融智芯",
  brandSubtitle: "模拟芯片设计服务平台",
  back: "返回服务详情",
  myConsultations: "我的咨询",
  purchaseHistory: "购买记录",
  login: "登录/注册",
  currentConsultation: "当前咨询",
  notStarted: "未开始",
  emptyHint: "请描述您的芯片设计需求",
  intendedService: "意向服务",
  materialStatus: "资料状态",
  notSubmitted: "未提交",
  advisor: "对接运营",
  pendingAssignment: "待分配",
  inputPlaceholder: "咨询功能暂未开放",
  attachment: "添加附件",
  send: "发送",
};

test("renders an empty consultation with every composer control disabled", async (t) => {
  const vite = await createServer({ appType: "custom", server: { middlewareMode: true, hmr: false } });
  t.after(() => vite.close());
  const { ConsultationWorkspace } =
    await vite.ssrLoadModule("/src/components/ConsultationWorkspace.tsx");

  const html = renderToStaticMarkup(ConsultationWorkspace({
    serviceTitle: "后端服务",
    copy,
    lang: "zh",
    onLangChange: () => {},
  }));

  assert.match(html, />后端服务</);
  assert.match(html, />未开始</);
  assert.match(html, />请描述您的芯片设计需求</);
  assert.equal((html.match(/disabled=""/g) ?? []).length, 4);
  assert.doesNotMatch(html, /data-message/);
});
