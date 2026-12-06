// The hosts an agent's browser may still be signed in to, as a person meets them on the agent's
// page. A person signs a browser in through its Live View.
import { expect, type Page, test } from "@playwright/test";
import { vi } from "../src/i18n/vi";
import { FakeBrowser, browserMachine, browserTab } from "../src/test/fake-browser";
import { coachAgent, defaultAgent, mockApi } from "./mock-api";
import { smallTargets } from "./small-targets";
import { spills } from "./spills";

const t = vi.browser;
const master = { ...defaultAgent, name: "Trợ lý", delegates: ["coach"] };
const coach = (rest: object = {}) => ({ ...coachAgent, browser: "act", declared: { delegates: [], schedules: [], tools: [] }, ...rest });
/** Nine in the morning in Hanoi, where the page's clock is. */
const NINE = new Date("2026-10-14T02:00:00Z");
/** Half past midnight on the twelfth of November there. */
const NOVEMBER = new Date("2026-11-11T17:30:00Z");

/** A machine that has a browser to start, its clock at nine. */
function machine() {
  const browser = Object.assign(new FakeBrowser(), { machine: browserMachine({ enabled: true }) });
  browser.logins.now = () => NINE;
  return browser;
}

/** This many hosts that each hold a sign-in, after `first`. */
const held = (count: number, first: string[] = []) =>
  Object.fromEntries([...first, ...Array.from({ length: count }, (_, at) => `h${String(at + 1).padStart(2, "0")}.example`)].map((host) => [host, NOVEMBER]));

const pageWidth = (page: Page) => page.evaluate(() => document.documentElement.scrollWidth);
const READ = /\/api\/agents\/coach\/browser$/;

const HOSTS = "Có thể đang đăng nhập ở";

test("the hosts of an agent's own list are each shown, with the day its sign-in runs out or as holding none", async ({ page }) => {
  const browser = machine();
  browser.logins.signedIn("coach", { "pay.shop.example": NOVEMBER, "elsewhere.example": NOVEMBER });
  const hosts = ["shop.example", "*.track.example", ...Object.keys(held(8))];
  await mockApi(page, { agents: [master, coach({ browser_hosts: hosts })], browser });
  await page.goto("/#/manage/crew/coach");
  const card = page.getByTestId("browser-card");
  const chips = card.getByRole("list", { name: HOSTS }).getByRole("listitem");

  // Every host of the file, in its order, though there are more than an agent with no list is shown.
  await expect(chips).toHaveCount(10);
  await expect(chips.nth(0)).toHaveText("shop.example · đến 12/11/2026");
  await expect(chips.nth(1)).toHaveText("*.track.example · chưa thấy đăng nhập");
  await expect(chips.nth(0)).not.toHaveClass(/\bmuted\b/);
  await expect(chips.nth(1)).toHaveClass(/\bmuted\b/);
  await expect(card.getByRole("button", { name: /máy chủ nữa$/ })).toHaveCount(0);
  await expect(card.getByText(t.signedIn.caveat)).toBeVisible();
  await expect(card.getByText("elsewhere.example")).toHaveCount(0);
});

test("an agent with no list of its own is shown eight of the hosts its browser holds, and the rest at one press", async ({ page }) => {
  const browser = machine();
  browser.logins.signedIn("coach", held(11));
  await mockApi(page, { agents: [master, coach()], browser });
  await page.goto("/#/manage/crew/coach");
  const card = page.getByTestId("browser-card");
  const list = card.getByRole("list", { name: HOSTS });
  const more = card.getByRole("button", { name: "+3 máy chủ nữa" });

  await expect(list.getByRole("listitem")).toHaveCount(8);
  await expect(list.getByRole("listitem").last()).toHaveText("h08.example · đến 12/11/2026");
  await more.click();

  await expect(list.getByRole("listitem")).toHaveCount(11);
  // Gone under any count, not left behind as a button for no host at all.
  await expect(card.getByRole("button", { name: /máy chủ nữa$/ })).toHaveCount(0);
  // The button the press was on is gone: the keyboard is on the list it filled.
  await expect(list).toBeFocused();
});

test("a browser that holds no sign-in says so in one sentence, and a profile no browser closed on says nothing", async ({ page }) => {
  const browser = machine();
  await mockApi(page, { agents: [master, coach()], browser });
  await page.goto("/#/manage/crew/coach");
  const card = page.getByTestId("browser-card");

  await expect(card.getByTestId("browser-state")).toHaveText(t.card.stopped);
  await expect(card.getByTestId("browser-signed-in-none")).toHaveCount(0);
  await expect(card.getByText(t.signedIn.caveat)).toHaveCount(0);

  // The agent's first call starts its browser, which has cookies for nowhere yet.
  browser.start("coach", [browserTab()]);
  await expect(card.getByTestId("browser-signed-in-none")).toHaveText("Chưa thấy đăng nhập ở máy chủ nào.", { timeout: 10_000 });
  await expect(card.getByRole("list", { name: HOSTS })).toHaveCount(0);
});

test("a server from before the list of sign-ins has the card as it was, with no host said", async ({ page }) => {
  const browser = machine().start("coach", [browserTab()]);
  browser.logins.old = true;
  browser.logins.signedIn("coach", { "shop.example": NOVEMBER });
  await mockApi(page, { agents: [master, coach({ browser_hosts: ["shop.example"] })], browser });
  const read = page.waitForResponse((r) => r.status() === 200 && READ.test(r.url()));
  await page.goto("/#/manage/crew/coach");
  const told = await (await read).json();
  expect(told).not.toHaveProperty("logins");
  const card = page.getByTestId("browser-card");

  await expect(card.getByTestId("browser-state")).toHaveText(t.card.running(1));
  await expect(card.getByRole("button", { name: t.card.stop })).toBeVisible();
  await expect(card.getByRole("textbox")).toHaveCount(0);
  await expect(card.getByText(HOSTS)).toHaveCount(0);
  await expect(card.getByText(t.signedIn.none)).toHaveCount(0);
  await expect(card.getByText(t.signedIn.caveat)).toHaveCount(0);
  await expect(page.locator(".crash")).toHaveCount(0);

  // Its catalogue has the six tools of that release.
  await page.goto("/#/manage/tools");
  const matrix = page.getByTestId("tools-matrix");
  await expect(matrix.getByText(t.withBrowser)).toHaveCount(6);
  await expect(matrix.getByText("browser_download")).toHaveCount(0);
  await expect(matrix.getByText("browser_pdf")).toHaveCount(0);
  await expect(page.locator(".crash")).toHaveCount(0);
});

test.describe("on a phone", () => {
  // A touch screen at the width people hold.
  test.use({ viewport: { width: 390, height: 844 }, hasTouch: true, isMobile: true });

  // What a cookie names has nowhere to break at: no space, and no hyphen either.
  const LONG_HOST = "d3b07384d113edec49eaa6238ad5ff00c1f169fbd61e9b5bb2f0a7c8.cdn.shop.example";
  const CARD = '[data-testid="browser-card"]';

  test("the hosts stay inside the page, with every control big enough for a finger", async ({ page }) => {
    const browser = machine();
    browser.logins.signedIn("coach", held(10, [LONG_HOST]));
    await mockApi(page, { agents: [master, coach()], browser });
    await page.goto("/#/manage/crew/coach");
    const card = page.getByTestId("browser-card");
    const chips = card.getByRole("list", { name: HOSTS }).getByRole("listitem");
    const more = card.getByRole("button", { name: "+3 máy chủ nữa" });

    await expect(chips).toHaveCount(8);
    await expect(chips.first()).toContainText(LONG_HOST);
    await expect(more).toBeVisible();
    expect(await pageWidth(page)).toBeLessThanOrEqual(390);
    expect(await spills(page, CARD)).toEqual([]);
    expect(await smallTargets(page, CARD)).toEqual([]);

    await more.click();
    await expect(chips).toHaveCount(11);
    expect(await pageWidth(page)).toBeLessThanOrEqual(390);
    expect(await spills(page, CARD)).toEqual([]);
  });

  test("a host of the agent's own list named past the width of a phone wraps inside the page", async ({ page }) => {
    const browser = machine();
    browser.logins.signedIn("coach", {});
    await mockApi(page, { agents: [master, coach({ browser_hosts: ["shop.example", `*.${LONG_HOST}`] })], browser });
    await page.goto("/#/manage/crew/coach");
    const card = page.getByTestId("browser-card");

    await expect(card.getByRole("list", { name: HOSTS }).getByRole("listitem")).toHaveCount(2);
    expect(await pageWidth(page)).toBeLessThanOrEqual(390);
    expect(await spills(page, CARD)).toEqual([]);
    expect(await smallTargets(page, CARD)).toEqual([]);
  });
});
