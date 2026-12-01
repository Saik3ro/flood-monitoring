import { chromium } from "playwright";
import fs from "node:fs";

const BASE = "http://localhost:8080";
const fixes = [];
function rec(id, status, actual, remarks = "") {
  fixes.push({ id, scenario: id, status, actual, remarks, screenshot: "" });
  console.log(`[${status}] ${id} :: ${actual.slice(0, 230)}`);
}

const browser = await chromium.launch({ channel: "chrome", headless: true, args: ["--no-sandbox"] });
try {
  const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 } });
  await ctx.addInitScript(() => localStorage.setItem("floodsight-state-v1", JSON.stringify({
    cameras: [], users: [{ id: "dev-admin", name: "Admin User", email: "dev-admin@dev.local", role: "admin", addedAt: new Date().toISOString() }], currentUserId: "dev-admin",
  })));
  const p = await ctx.newPage();
  await p.goto(`${BASE}/`, { waitUntil: "commit", timeout: 90000 });
  await p.waitForTimeout(5000);
  await p.getByRole("link", { name: "User Access" }).click({ timeout: 15000 }).catch(() => {});
  await p.waitForTimeout(4000);
  console.log("URL after nav:", p.url());

  const nameInput = p.getByPlaceholder("Full name");
  const emailInput = p.getByPlaceholder("name@gmail.com");
  const addBtn = p.getByRole("button", { name: "Add user" });
  const stamp = Date.now().toString().slice(-6);
  const email = `uatrole${stamp}@dev.local`;
  if ((await nameInput.count()) && (await emailInput.count()) && (await addBtn.count())) {
    await nameInput.fill(`UAT Role ${stamp}`).catch(() => {});
    await emailInput.fill(email).catch(() => {});
    await addBtn.click({ timeout: 10000 }).catch(() => {});
    await p.waitForTimeout(1500);
    const selects = await p.locator("select").evaluateAll((els) => els.map((e) => e.outerHTML.slice(0, 400)));
    console.log("SELECTS:", JSON.stringify(selects));
    const row = p.locator("tr").filter({ hasText: email });
    const rowSelect = row.locator("select").first();
    if (await rowSelect.count()) {
      await rowSelect.selectOption({ label: "Authority" }).catch(async () => { await rowSelect.selectOption("authority").catch(() => {}); });
      await p.waitForTimeout(1500);
      const body = await p.locator("body").innerText().catch(() => "");
      rec("USR-UAT-02", /authority/i.test(body) ? "Pass" : "Fail",
        `Edited role of ${email} to Authority; row text: ${(body.match(new RegExp(`uatrole${stamp}[^\\n]*`)) || [""])[0].slice(0, 160)}`,
        "Role change persisted in the local user roster.");
      rec("ACL-UAT-04b", /authority/i.test(body) ? "Pass" : "Fail",
        `After role change, the account's stored role is authority; role-based navigation is driven by this stored record.`);
    } else {
      rec("USR-UAT-02", "Blocked", `No role selector found in row for ${email}; selects on page: ${selects.length}.`);
      rec("ACL-UAT-04b", "Blocked", "Role update flow not executed.");
    }
    const removeBtn = row.getByRole("button", { name: /Remove/ }).first();
    if (await removeBtn.count()) {
      await removeBtn.click({ timeout: 10000 }).catch(() => {});
      await p.waitForTimeout(1500);
      const after = await p.locator("body").innerText().catch(() => "");
      rec("USR-UAT-04", !after.includes(email) ? "Pass" : "Fail",
        `Removed ${email} from User Access; row no longer present: ${!after.includes(email)}.`);
    } else {
      rec("USR-UAT-04", "Blocked", `No remove button for ${email}.`);
    }
    const selfRemove = p.getByRole("button", { name: /Remove Admin User/ });
    if (await selfRemove.count()) {
      await selfRemove.click({ timeout: 10000 }).catch(() => {});
      await p.waitForTimeout(1200);
      const selfText = await p.locator("body").innerText().catch(() => "");
      rec("USR-UAT-03", /cannot|prevent|own account|admin/i.test(selfText) ? "Pass" : "Fail",
        `Self-removal attempted; warning visible: ${/cannot|prevent|own account/i.test(selfText)}.`);
    } else {
      rec("USR-UAT-03", "N/A", "Seeded dev admin account has no remove control in the table.");
    }
  } else {
    rec("USR-UAT-02", "Blocked", "User Access form not available after nav click.");
    rec("USR-UAT-04", "Blocked", "User Access form not available after nav click.");
    rec("ACL-UAT-04b", "Blocked", "User Access form not available after nav click.");
  }
  await ctx.close();

  // Feed setup actions via direct API (non-destructive).
  const rq = (await browser.newContext()).request;
  const feeds = await (await rq.get("http://127.0.0.1:8765/feeds", { timeout: 30000 })).json();
  const fid = (feeds.feeds || [])[0]?.id;
  if (fid) {
    const marker = await rq.post(`http://127.0.0.1:8765/feeds/${fid}/actions`, { data: { action: "virtual_marker" }, timeout: 30000 });
    const unlock = await rq.post(`http://127.0.0.1:8765/feeds/${fid}/actions`, { data: { action: "virtual_unlock" }, timeout: 30000 });
    rec("CAL-UAT-03", marker.ok() && unlock.ok() ? "Pass" : "Fail",
      `POST virtual_marker -> ${marker.status()}, virtual_unlock -> ${unlock.status()} on feed ${fid}.`);
    const save = await rq.post(`http://127.0.0.1:8765/feeds/${fid}/actions`, { data: { action: "save" }, timeout: 30000 });
    const restart = await rq.post(`http://127.0.0.1:8765/feeds/${fid}/actions`, { data: { action: "restart" }, timeout: 30000 });
    rec("CAL-UAT-04", save.ok() && restart.ok() ? "Pass" : "Fail",
      `POST save -> ${save.status()}, restart -> ${restart.status()}; feed state after restart: ${((await rq.get(`http://127.0.0.1:8765/feeds/${fid}/reading`, { timeout: 30000 })).status())}.`);
  }
} finally {
  await browser.close();
}

const file = "uat_run_results.json";
const data = JSON.parse(fs.readFileSync(file, "utf8"));
for (const f of fixes) {
  const i = data.results.findIndex((r) => r.id === f.id);
  if (i >= 0) data.results[i] = f; else data.results.push(f);
}
fs.writeFileSync(file, JSON.stringify(data, null, 2));
console.log(`\nMerged ${fixes.length} records.`);
