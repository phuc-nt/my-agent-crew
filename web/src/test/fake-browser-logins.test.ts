import { afterEach, describe, expect, it, vi as vitest } from "vitest";
import type { AgentBrowser, AgentInfo, RegistryTool } from "../api/types";
import { FakeBackend, fakeAgent } from "./fake-backend";
import { type BrowserCrewMember, browserMachine, browserTab, FakeBrowser } from "./fake-browser";
import { moment, TOLD } from "./fake-browser-logins";

const BASE = "/agents/coach/browser";
const NINE = new Date("2026-10-14T02:00:00Z");
const later = (seconds: number) => new Date(NINE.getTime() + seconds * 1000);
/** A day well after the clock of any test here, and one before it. */
const NOVEMBER = new Date("2026-11-11T17:30:00Z");
const DECEMBER = new Date("2026-12-01T00:00:00Z");
const GONE = new Date("2026-10-13T00:00:00Z");

/** A browser on a machine that has one switched on, in a crew whose coach has no hosts of its
 *  own unless `coach` gives it some. */
function crewed(coach: Partial<BrowserCrewMember> = {}): FakeBrowser {
  const crew: BrowserCrewMember[] = [{ id: "default" }, { id: "coach", browser: "act", ...coach }, { id: "reader", browser: "read" }];
  const browser = Object.assign(new FakeBrowser(), { crew: () => crew, machine: browserMachine({ enabled: true }) });
  browser.logins.now = () => NINE;
  return browser;
}

const read = (browser: FakeBrowser, agentId = "coach") => browser.route(`/agents/${agentId}/browser`, "GET")?.body as AgentBrowser;

afterEach(() => {
  vitest.unstubAllGlobals();
});

describe("where an agent's browser may still be signed in, as both fakes tell it", () => {
  it("writes a moment as the server does: UTC, to the second, with its offset spelled out", () => {
    expect(moment(new Date("2026-11-12T00:30:15.250+07:00"))).toBe("2026-11-11T17:30:15+00:00");
  });

  it("has nothing to tell of a profile no browser ever closed on", () => {
    expect(read(crewed()).logins).toBeNull();
    expect(read(crewed({ browser_hosts: ["shop.example"] })).logins).toBeNull();
  });

  it("tells of no host once a browser is up on the profile, and still once it went down", () => {
    const browser = crewed().start("coach", [browserTab()]);
    expect(read(browser).logins).toEqual([]);

    browser.route(`${BASE}/stop`, "POST");
    expect(read(browser).logins).toEqual([]);
  });

  it("tells an agent with hosts of its own of each of them in the order of its file, the ones holding nothing too", () => {
    const browser = crewed({ browser_hosts: ["track.example", "shop.example", "*.bank.example", "docs.example"] });
    browser.logins.signedIn("coach", { "shop.example": NOVEMBER, "www.bank.example": DECEMBER, "other.example": DECEMBER });

    expect(read(browser).logins).toEqual([
      { host: "track.example", until: null },
      { host: "shop.example", until: "2026-11-11T17:30:00+00:00" },
      { host: "*.bank.example", until: "2026-12-01T00:00:00+00:00" },
      { host: "docs.example", until: null },
    ]);
  });

  it.each([
    ["the host itself", "shop.example", "shop.example", true],
    ["a host under it", "shop.example", "pay.shop.example", true],
    ["the domain it sits under", "pay.shop.example", "shop.example", true],
    ["the bare domain of a starred one", "*.shop.example", "shop.example", true],
    ["a host under a starred one", "*.shop.example", "a.b.shop.example", true],
    ["a name that only ends alike", "shop.example", "notshop.example", false],
    ["a name it only ends like", "notshop.example", "shop.example", false],
    ["a host beside it", "pay.shop.example", "www.shop.example", false],
  ])("counts for one of its hosts a cookie of %s: %s against %s", (_, pattern, host, counted) => {
    const browser = crewed({ browser_hosts: [pattern] });
    browser.logins.signedIn("coach", { [host]: NOVEMBER });

    expect(read(browser).logins).toEqual([{ host: pattern, until: counted ? "2026-11-11T17:30:00+00:00" : null }]);
  });

  it("says for a host the last moment any cookie that counts for it runs out", () => {
    const browser = crewed({ browser_hosts: ["shop.example"] });
    browser.logins.signedIn("coach", { "pay.shop.example": DECEMBER, "shop.example": NOVEMBER, "www.shop.example": later(60) });

    expect(read(browser).logins).toEqual([{ host: "shop.example", until: "2026-12-01T00:00:00+00:00" }]);
  });

  it("leaves out a cookie that has run out, and one running out this very second", () => {
    const browser = crewed({ browser_hosts: ["shop.example", "docs.example"] });
    browser.logins.signedIn("coach", { "shop.example": GONE, "docs.example": NINE });
    expect(read(browser).logins).toEqual([
      { host: "shop.example", until: null },
      { host: "docs.example", until: null },
    ]);

    const plain = crewed();
    plain.logins.signedIn("coach", { "shop.example": GONE, "docs.example": NINE, "bank.example": later(1) });
    expect(read(plain).logins).toEqual([{ host: "bank.example", until: "2026-10-14T02:00:01+00:00" }]);
  });

  it("says a host written twice in the file once, where it first stands", () => {
    const browser = crewed({ browser_hosts: ["shop.example", "docs.example", "shop.example"] });
    browser.logins.signedIn("coach", { "shop.example": NOVEMBER });

    expect(read(browser).logins?.map((one) => one.host)).toEqual(["shop.example", "docs.example"]);
  });

  it("tells an agent with no hosts of its own of the hosts that hold something, by name", () => {
    const browser = crewed();
    browser.logins.signedIn("coach", { "shop.example": NOVEMBER, "bank.example": DECEMBER, "mail.example": NOVEMBER });

    expect(read(browser).logins).toEqual([
      { host: "bank.example", until: "2026-12-01T00:00:00+00:00" },
      { host: "mail.example", until: "2026-11-11T17:30:00+00:00" },
      { host: "shop.example", until: "2026-11-11T17:30:00+00:00" },
    ]);
  });

  it("tells such an agent of fifty at most, the first by name", () => {
    const browser = crewed();
    const names = Array.from({ length: 53 }, (_, at) => `h${String(52 - at).padStart(2, "0")}.example`);
    browser.logins.signedIn("coach", Object.fromEntries(names.map((name) => [name, NOVEMBER])));

    const told = read(browser).logins ?? [];

    expect(TOLD).toBe(50);
    expect(told).toHaveLength(50);
    expect(told[0].host).toBe("h00.example");
    expect(told[49].host).toBe("h49.example");
  });

  it("says beside the list how many more hold a sign-in than the fifty it tells of", () => {
    const browser = crewed();
    const sign = (count: number, extra: Record<string, Date> = {}) =>
      browser.logins.signedIn("coach", { ...Object.fromEntries(Array.from({ length: count }, (_, at) => [`h${at}.example`, NOVEMBER])), ...extra });

    sign(53);
    expect(read(browser).logins_more).toBe(3);
    // A host whose sign-in ran out holds nothing: it was not left out.
    sign(53, { "old.example": new Date("2026-10-13T00:00:00Z") });
    expect(read(browser).logins_more).toBe(3);
    // A list that was not cut leaves none out, and where there is no list there is no more of it.
    sign(50);
    expect(read(browser).logins_more).toBe(0);
    expect(read(browser, "reader")).toMatchObject({ logins: null, logins_more: 0 });
  });

  it("leaves none out of the list of an agent that has hosts of its own", () => {
    const browser = crewed({ browser_hosts: ["shop.example"] });
    browser.logins.signedIn("coach", Object.fromEntries(Array.from({ length: 53 }, (_, at) => [`h${at}.example`, NOVEMBER])));

    expect(read(browser)).toMatchObject({ logins: [{ host: "shop.example", until: null }], logins_more: 0 });
  });

  it("tells an agent with a list of every host of it, were it longer than fifty", () => {
    const hosts = Array.from({ length: 53 }, (_, at) => `h${at}.example`);
    const browser = crewed({ browser_hosts: hosts });
    browser.logins.signedIn("coach", {});

    expect(read(browser).logins?.map((one) => one.host)).toEqual(hosts);
  });

  it("keeps what one agent's profile holds from another's", () => {
    const browser = crewed();
    browser.logins.signedIn("coach", { "shop.example": NOVEMBER });

    expect(read(browser, "reader").logins).toBeNull();
    browser.start("reader");
    expect(read(browser, "reader").logins).toEqual([]);
  });
});

describe("a server that has the browser and not yet the signed-in list", () => {
  const before = () => {
    const browser = crewed().start("coach", [browserTab()]);
    browser.logins.old = true;
    browser.logins.signedIn("coach", { "shop.example": NOVEMBER });
    return browser;
  };

  it("reads an agent's browser with neither key of the list", () => {
    const told = read(before());

    expect(told).not.toHaveProperty("logins");
    expect(told).not.toHaveProperty("logins_more");
    expect(told).toMatchObject({ mode: "act", running: true });
  });

  it("still stops a browser and closes a tab", () => {
    const browser = before();

    expect(browser.route(`${BASE}/tabs/1`, "DELETE")).toEqual({ status: 200, body: { closed: 1 } });
    expect(browser.route(`${BASE}/stop`, "POST")).toEqual({ status: 200, body: { stopped: true } });
  });

  it("lists the six tools it had: neither the page saved as a file nor the download", () => {
    const names = before().registryTools().map((tool) => tool.name);

    expect(names).toEqual(["browser_act", "browser_navigate", "browser_screenshot", "browser_snapshot", "browser_tabs", "browser_text"]);
  });
});

describe("the signed-in list as the fake server wires it", () => {
  const coach: AgentInfo = { ...fakeAgent, id: "coach", name: "HLV", is_master: false, browser: "act", browser_hosts: ["shop.example"] };

  function served() {
    const backend = new FakeBackend();
    backend.agents = [fakeAgent, coach];
    backend.browser.machine = browserMachine({ enabled: true });
    backend.browser.logins.now = () => NINE;
    vitest.stubGlobal("fetch", backend.fetch);
    return backend;
  }

  const ask = async (path: string) => {
    const response = await fetch(`/api${path}`);
    return { status: response.status, body: await response.json() };
  };

  it("tells of the hosts of the agent's own file, as the crew it serves has them", async () => {
    const backend = served();
    backend.browser.logins.signedIn("coach", { "pay.shop.example": NOVEMBER, "other.example": NOVEMBER });

    expect((await ask(BASE)).body.logins).toEqual([{ host: "shop.example", until: "2026-11-11T17:30:00+00:00" }]);
  });

  it("lists the tools that came with the list among the browser's, unless the server is from before it", async () => {
    const backend = served();
    const marked = async () => ((await ask("/tools")).body as RegistryTool[]).filter((tool) => tool.with_browser).map((tool) => tool.name);

    expect(await marked()).toEqual(expect.arrayContaining(["browser_pdf", "browser_download"]));

    backend.browser.logins.old = true;
    expect(await marked()).toHaveLength(6);
    expect(await marked()).not.toContain("browser_pdf");
    expect(await marked()).not.toContain("browser_download");
  });
});
