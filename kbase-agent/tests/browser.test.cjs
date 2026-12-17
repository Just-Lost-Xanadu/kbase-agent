// 直接加载交付的单文件页面。拦截全部请求，不需要索引、密钥或外部服务。
const { before, after, test } = require("node:test");
const assert = require("node:assert/strict");
const { chromium } = require("playwright");
const { join } = require("node:path");

let browser;
before(async () => {
  browser = await chromium.launch({ channel: process.env.BROWSER_CHANNEL || undefined });
});
after(async () => browser?.close());

async function open(t, width, waitForA) {
  const page = await browser.newPage({ viewport: {width, height: 844} });
  t.after(() => page.close());
  page.setDefaultTimeout(5000);
  await page.route("**/*", async route => {
    const path = new URL(route.request().url()).pathname;
    if (path === "/") return route.fulfill({path: join(__dirname, "../static/index.html")});
    if (path === "/api/sessions") return route.fulfill({json: ["A","B"].map(id =>
      ({id, title: id, updated_at: "2026-12-01 12:00:00", message_count: 2}))});
    if (path.endsWith("/messages")) {
      const id = path.split("/")[3];
      if (id === "A") await waitForA;
      return route.fulfill({json: [{role:"user", content:"问题" + id}, {role:"assistant", content:"回答" + id}]});
    }
    if (path === "/api/chat/stream") {
      const {session_id} = route.request().postDataJSON();
      return route.fulfill({contentType:"text/event-stream", body:
        "event: done\r\ndata: " + JSON.stringify({answer:"已发送至" + session_id}) + "\r\n\r\n"});
    }
    return route.abort();
  });
  await page.goto("http://localhost/");
  return page;
}

test("会话 A 晚于 B 返回，显示与发送均归属 B", async t => {
  let release;
  const page = await open(t, 1280, new Promise(resolve => { release = resolve; }));
  const first = page.waitForRequest("**/A/messages");
  await page.click('[data-sid="A"]');
  await first;
  await page.click('[data-sid="B"]');
  await page.getByText("回答B").waitFor();
  release();
  await page.waitForLoadState("networkidle");
  assert.equal(await page.innerText("#sessionLabel"), "问题B");
  assert.equal(await page.innerText(".bot"), "回答B");
  assert.equal(await page.getAttribute(".session-item.active","data-sid"), "B");
  await page.fill("#input","继续");
  await page.click("#send");
  await page.getByText("已发送至B").waitFor();
});

test("手机能回看和新建会话，旋转到桌面布局后保留会话入口", async t => {
  const page = await open(t, 390);
  await page.click("#menu");
  await page.click('[data-sid="A"]');
  await page.getByText("回答A").waitFor();
  assert.equal(await page.isVisible("#drawer"),false);
  await page.click("#mobileNew");
  await page.waitForSelector("#emptyTip");
  assert.equal(await page.locator(".msg").count(),0);
  await page.click("#menu");
  await page.setViewportSize({width:1200,height:844});
  await page.waitForSelector("body > #sidebar #newChat");
  assert.equal(await page.isVisible("#drawer"),false);
});
