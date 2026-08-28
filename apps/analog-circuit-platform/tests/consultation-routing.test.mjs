import assert from "node:assert/strict";
import test from "node:test";
import { createServer } from "vite";

test("builds consultation links and defaults unknown services to frontend", async (t) => {
  const vite = await createServer({ appType: "custom", server: { middlewareMode: true, hmr: false } });
  t.after(() => vite.close());

  const { consultationHref, resolveConsultationService } =
    await vite.ssrLoadModule("/src/lib/consultation.ts");
  const { services } = await vite.ssrLoadModule("/src/data/services.ts");

  assert.equal(consultationHref("backend"), "/consultations/new?service=backend");
  assert.equal(resolveConsultationService("custom").id, "custom");
  assert.equal(resolveConsultationService("unknown").id, "frontend");
  assert.equal(resolveConsultationService(null).id, "frontend");

  const originalServices = [...services];
  try {
    services.reverse();
    assert.equal(resolveConsultationService("unknown").id, "frontend");
  } finally {
    services.splice(0, services.length, ...originalServices);
  }
});
