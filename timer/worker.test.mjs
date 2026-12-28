import assert from "node:assert/strict";
import { test } from "node:test";
import worker, { workflowAt } from "./worker.mjs";

const at = (time) => workflowAt(Date.parse(time));

test("picks the job by Athens time, in winter and summer", () => {
  assert.equal(at("2026-12-31T05:47:00Z"), "morning.yml"); // 07:47
  assert.equal(at("2026-12-31T08:47:00Z"), "morning.yml"); // 10:47, the last before the deadline
  assert.equal(at("2026-12-31T09:47:00Z"), undefined);
  assert.equal(at("2027-07-01T04:47:00Z"), "morning.yml"); // 07:47
  assert.equal(at("2027-07-01T08:47:00Z"), undefined); // 11:47
  assert.equal(at("2026-12-31T12:47:00Z"), "afternoon.yml"); // 14:47
  assert.equal(at("2026-12-31T20:47:00Z"), "evening.yml"); // 22:47
  assert.equal(at("2026-12-31T22:47:00Z"), undefined); // 00:47
});

test("asks GitHub for a real run", async (t) => {
  const fetch = t.mock.method(globalThis, "fetch", async () => new Response(null, { status: 204 }));
  await worker.scheduled({ scheduledTime: Date.parse("2026-12-31T05:47:00Z") }, { GITHUB_TOKEN: "x" });
  const [url, request] = fetch.mock.calls[0].arguments;
  assert.match(url, /workflows\/morning\.yml\/dispatches$/);
  assert.deepEqual(JSON.parse(request.body), { ref: "main", inputs: { rehearsal: "false" } });
});

test("does nothing at other hours", async (t) => {
  const fetch = t.mock.method(globalThis, "fetch", async () => new Response());
  await worker.scheduled({ scheduledTime: Date.parse("2026-12-31T00:47:00Z") }, { GITHUB_TOKEN: "x" });
  assert.equal(fetch.mock.callCount(), 0);
});

test("fails loudly, without showing the token", async (t) => {
  t.mock.method(globalThis, "fetch", async () => new Response("no", { status: 401 }));
  const run = (env) => worker.scheduled({ scheduledTime: Date.parse("2026-12-31T05:47:00Z") }, env);
  await assert.rejects(run({ GITHUB_TOKEN: "hidden" }), (e) => /401/.test(e.message) && !/hidden/.test(e.message));
  await assert.rejects(run({}), /GITHUB_TOKEN is not set/);
});
