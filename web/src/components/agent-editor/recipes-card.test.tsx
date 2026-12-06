// An agent's browser recipes on its page: what each says of itself and of its runs, a fix the
// agent proposed taken at once, going back a version, its file read when opened, and no card
// where there is nothing to show.
import { act, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi as vitest } from "vitest";
import type { BrowserMode } from "../../api/types";
import { vi } from "../../i18n/vi";
import { FakeBackend, coachAgent, fakeAgent } from "../../test/fake-backend";
import { noOlder, recipeInfo } from "../../test/fake-recipes";
import { RecipesCard } from "./recipes-card";

const t = vi.recipes;
let backend: FakeBackend;

afterEach(() => {
  vitest.restoreAllMocks();
  vitest.unstubAllGlobals();
});

function crew() {
  backend = new FakeBackend();
  backend.agents = [fakeAgent, { ...coachAgent, browser: "act" }];
  vitest.stubGlobal("fetch", backend.fetch);
  return backend.recipes;
}

const settle = () => act(() => new Promise<void>((resolve) => setTimeout(resolve, 0)));
const sent = () => backend.requests.map((r) => `${r.method} ${r.path}`);
const row = (scope: string, name: string) => within(screen.getByTestId(`recipe-${scope}-${name}`));

async function show(mode: BrowserMode = "act") {
  render(<RecipesCard agentId="coach" savedMode={mode} />);
  await settle();
}

const ran = recipeInfo({
  name: "scroll-quotes",
  description: "Trích dẫn của một trang.",
  rungs: [
    { rung: 1, way: "steps", runs: 5, ok: 5, fallbacks: 0, mean_seconds: 3.2, tokens: 0 },
    { rung: 2, way: "api", runs: 12, ok: 12, fallbacks: 0, mean_seconds: 0.8, tokens: 0 },
  ],
  api: { page: "verified", browserless: "candidate" },
});

describe("RecipesCard", () => {
  it("tells each recipe's state, its runs on each way and where its call stands", async () => {
    crew().byAgent.set("coach", [ran, recipeInfo({ name: "shared-one", scope: "shared", effect: "send" })]);
    await show();
    const own = row("own", "scroll-quotes");
    expect(own.getByTestId("recipe-status").textContent).toBe(t.status.ok);
    expect(own.getByText("Trích dẫn của một trang.")).toBeTruthy();
    expect(own.getByTestId("recipe-rungs").textContent).toContain(t.rung("api", 12, 12, 0.8));
    expect(own.getByTestId("recipe-call").textContent).toBe(t.call(t.callState.verified, t.callState.candidate));
    // One version only: there is nothing to go back to.
    expect(own.queryByRole("button", { name: t.rollbackNamed("scroll-quotes") })).toBeNull();
    const shared = row("shared", "shared-one");
    expect(shared.getByText(t.shared)).toBeTruthy();
    expect(shared.getByText(t.effect.send)).toBeTruthy();
    expect(shared.queryByTestId("recipe-call")).toBeNull();
  });

  it("says why a broken recipe failed", async () => {
    crew().byAgent.set("coach", [recipeInfo({ status: "broken", fails: 2, last_error: "Không thấy nút Tìm." })]);
    await show();
    expect(row("own", "quotes").getByTestId("recipe-status").textContent).toBe(`${t.status.broken} · ${t.failsInRow(2)}`);
    expect(screen.getByText(t.lastError("Không thấy nút Tìm."))).toBeTruthy();
  });

  it("takes a proposed fix at once, for the version shown, and keeps it untried", async () => {
    const proposal = { version: "bbbbbbbbbbbb", text: "name: quotes\n", why: "Nút đổi tên.", at: 2 };
    crew().byAgent.set("coach", [recipeInfo({ status: "broken", fails: 2, proposal })]);
    await show();
    expect(screen.getByTestId("recipe-proposal").textContent).toContain(t.proposal("Nút đổi tên."));
    await userEvent.click(screen.getByRole("button", { name: t.acceptNamed("quotes") }));
    await settle();
    expect(backend.requests.find((r) => r.path.endsWith("/accept?scope=own"))?.body).toEqual({ version: "bbbbbbbbbbbb" });
    expect(sent().filter((line) => line === "GET /agents/coach/recipes")).toHaveLength(2);
    expect(screen.queryByTestId("recipe-proposal")).toBeNull();
    expect(row("own", "quotes").getByTestId("recipe-status").textContent).toBe(t.status.unverified);
  });

  it("goes back a version, and shows the server's words when there is none to go back to", async () => {
    const versions = [
      { version: "aaaaaaaaaaaa", at: 1 },
      { version: "bbbbbbbbbbbb", at: 2 },
    ];
    const recipes = crew();
    recipes.byAgent.set("coach", [recipeInfo({ version: "bbbbbbbbbbbb", versions })]);
    await show();
    await userEvent.click(screen.getByRole("button", { name: t.rollbackNamed("quotes") }));
    await settle();
    expect(sent()).toContain("POST /agents/coach/recipes/quotes/rollback?scope=own");
    expect(recipes.byAgent.get("coach")?.[0].version).toBe("aaaaaaaaaaaa");
    await userEvent.click(screen.getByRole("button", { name: t.rollbackNamed("quotes") }));
    await settle();
    expect(screen.getByTestId("recipes-note").textContent).toBe(noOlder("quotes"));
  });

  it("reads the file only when it is opened", async () => {
    const recipes = crew();
    recipes.byAgent.set("coach", [recipeInfo()]);
    recipes.files.set("own/quotes", "name: quotes\nhosts: [quotes.example]\n");
    await show();
    expect(sent()).toEqual(["GET /agents/coach/recipes"]);
    const summary = row("own", "quotes").getByText(t.showFile);
    await userEvent.click(summary);
    await settle();
    expect(sent()).toContain("GET /agents/coach/recipes/quotes?scope=own");
    expect(row("own", "quotes").getByText(/hosts: \[quotes.example\]/)).toBeTruthy();
  });

  it("draws no card where there is nothing to show, and a hint where recipes are to come", async () => {
    crew();
    await show("off");
    expect(screen.queryByTestId("recipes-card")).toBeNull();
    await show("read");
    expect(screen.getByTestId("recipes-card").textContent).toContain(t.empty);
  });

  it("draws no card on a server older than the routes", async () => {
    crew();
    vitest.stubGlobal("fetch", async () => new Response(JSON.stringify({ detail: "Not Found" }), { status: 404 }));
    await show();
    expect(screen.queryByTestId("recipes-card")).toBeNull();
  });
});
