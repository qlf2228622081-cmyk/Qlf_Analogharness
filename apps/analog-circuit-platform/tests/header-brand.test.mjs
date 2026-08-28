import assert from "node:assert/strict";
import test from "node:test";
import { renderToStaticMarkup } from "react-dom/server";
import { createServer } from "vite";

test("renders the Rongzhixin logo, primary name, and service subtitle", async (t) => {
  const vite = await createServer({
    appType: "custom",
    server: { middlewareMode: true, hmr: false },
  });
  t.after(() => vite.close());

  const { HeaderBrand } = await vite.ssrLoadModule("/src/components/HeaderBrand.tsx");
  const markup = renderToStaticMarkup(
    HeaderBrand({
      logoSrc: "/logo.jpg",
      primaryName: "融智芯",
      subtitle: "模拟芯片设计服务平台",
    }),
  );

  assert.match(markup, /src="\/logo\.jpg"/);
  assert.match(markup, /alt="融智芯"/);
  assert.match(markup, />融智芯</);
  assert.match(markup, />模拟芯片设计服务平台</);
});
