// The recipe routes of an agent as the fake answers them. It mirrors
// `server/routes_recipes.py`: the list is the agent's own recipes then the shared ones, an
// agent the crew does not have is a 404, going back needs a version before the one in use,
// and a fix is taken only when it is the version the person read, kept untried.
import type { RecipeInfo } from "../api/types";

export type RecipesReply = { status: number; body: unknown };

/** `texts_browser_recipes.RECIPE_NO_OLDER`, word for word. */
export const noOlder = (name: string) => `Recipe ${name} không còn giữ phiên bản cũ hơn.`;
/** `texts_browser_recipes.RECIPE_NO_PROPOSAL`, word for word. */
export const noProposal = (name: string) => `Recipe ${name} không có bản sửa đề xuất với phiên bản đó.`;

export function recipeInfo(overrides: Partial<RecipeInfo> = {}): RecipeInfo {
  const version = overrides.version ?? "aaaaaaaaaaaa";
  return {
    name: "quotes",
    scope: "own",
    version,
    effect: "read",
    description: "",
    hosts: ["quotes.example"],
    params: [],
    error: "",
    status: "ok",
    fails: 0,
    last_error: "",
    versions: [{ version, at: 1 }],
    rungs: [],
    proposal: null,
    api: null,
    ...overrides,
  };
}

export class FakeRecipes {
  /** Each agent's recipes, own and shared alike, by agent id. */
  byAgent = new Map<string, RecipeInfo[]>();
  /** The file a recipe reads as, by `scope/name`. */
  files = new Map<string, string>();

  constructor(private readonly known: (agentId: string) => boolean) {}

  route(path: string, method: string, body: unknown, search: URLSearchParams): RecipesReply | null {
    const found = path.match(/^\/agents\/([^/]+)\/recipes(?:\/([^/]+)(?:\/(rollback|accept))?)?$/);
    if (!found) return null;
    const agentId = decodeURIComponent(found[1]);
    if (!this.known(agentId)) return { status: 404, body: { detail: `agent ${agentId} not found` } };
    const list = this.byAgent.get(agentId) ?? [];
    if (!found[2]) return method === "GET" ? { status: 200, body: { recipes: list } } : null;
    const name = decodeURIComponent(found[2]);
    const scope = search.get("scope") ?? "own";
    const at = list.findIndex((r) => r.name === name && r.scope === scope);
    if (at < 0) return { status: 404, body: { detail: `Không có recipe ${name}.` } };
    const recipe = list[at];
    const told = (r: RecipeInfo) => ({ status: 200, body: { ...r, yaml: this.files.get(`${scope}/${name}`) ?? "" } });
    if (!found[3] && method === "GET") return told(recipe);
    if (found[3] === "rollback" && method === "POST") {
      const now = recipe.versions.findIndex((v) => v.version === recipe.version);
      const back = recipe.versions[(now < 0 ? recipe.versions.length : now) - 1];
      if (!back) return { status: 409, body: { detail: noOlder(name) } };
      list[at] = { ...recipe, version: back.version, status: "ok", fails: 0 };
      return told(list[at]);
    }
    if (found[3] === "accept" && method === "POST") {
      const asked = (body as { version?: string } | null)?.version;
      if (!recipe.proposal || recipe.proposal.version !== asked) return { status: 409, body: { detail: noProposal(name) } };
      const version = recipe.proposal.version;
      list[at] = { ...recipe, version, status: "unverified", fails: 0, proposal: null, versions: [...recipe.versions, { version, at: 2 }] };
      return told(list[at]);
    }
    return null;
  }
}
