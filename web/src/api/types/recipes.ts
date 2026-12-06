// An agent's browser recipes as the server tells of them. Mirrors
// `agent_browser/recipe_told.py` and `server/routes_recipes.py`.

/** What a recipe may do on its sites, the strongest of its steps. */
export type RecipeEffect = "read" | "write" | "send" | "delete";

/** `new` and `unverified` have not run since they were written; `broken` failed in a row. */
export type RecipeStatus = "new" | "unverified" | "ok" | "broken";

/** One way a recipe ran: by its steps, by its call from a page, or with no browser. */
export interface RecipeRung {
  rung: number;
  way: "steps" | "api" | "http";
  runs: number;
  ok: number;
  /** Runs that went down to a lower rung. */
  fallbacks: number;
  mean_seconds: number;
  tokens: number;
}

/** A fix the model proposed, waiting for a person: the whole file and why. */
export interface RecipeProposal {
  version: string;
  text: string;
  why: string;
  /** Seconds since the epoch. */
  at: number;
}

/** Where a recipe's call stands: `verified` once it agreed with the steps often enough. */
export interface RecipeCall {
  page: "candidate" | "verified";
  browserless: "candidate" | "verified";
}

export interface RecipeInfo {
  name: string;
  scope: "own" | "shared";
  version: string;
  /** "" for a file that cannot be read; `error` says why. */
  effect: RecipeEffect | "";
  description: string;
  hosts: string[];
  params: string[];
  error: string;
  status: RecipeStatus;
  fails: number;
  last_error: string;
  /** Oldest first; the last is the one in use unless it was rolled back. */
  versions: { version: string; at: number }[];
  rungs: RecipeRung[];
  proposal: RecipeProposal | null;
  /** Null for a recipe with no call; absent from a server older than the key. */
  api?: RecipeCall | null;
  /** The file, on the routes that read one recipe. */
  yaml?: string;
}
