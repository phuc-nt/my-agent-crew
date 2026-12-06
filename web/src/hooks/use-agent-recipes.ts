// One agent's browser recipes, and the two things a person does to one at once: go back a
// version, and take a fix the agent proposed.
//
// The list is read when the page opens and again after each of them. Nothing tells the page
// when an agent runs a recipe, and its counts can wait for the next visit.
//
// The state belongs to one agent: the card that uses this is keyed by the agent's id.
import { useCallback, useEffect, useRef, useState } from "react";
import { ApiError, api } from "../api/client";
import type { RecipeInfo } from "../api/types";
import { vi } from "../i18n/vi";
import { errorText } from "../lib/error-text";
import type { BrowserNote } from "./use-agent-browser";

export interface AgentRecipesController {
  /** Null until the first answer, and for good from a server without the route. */
  recipes: RecipeInfo[] | null;
  /** `scope/name` of the recipe an action is in flight on, or null. */
  pending: string | null;
  note: BrowserNote | null;
  rollback: (recipe: RecipeInfo) => void;
  accept: (recipe: RecipeInfo) => void;
}

export const recipeKey = (recipe: RecipeInfo) => `${recipe.scope}/${recipe.name}`;

/** A refusal of the server's own (409: no older version, the fix is gone) is shown as it is. */
function refusal(error: unknown): BrowserNote {
  if (error instanceof ApiError && error.status === 409) return { tone: "warn", text: errorText(error) };
  return { tone: "danger", text: vi.connectionsPage.failed(errorText(error)) };
}

export function useAgentRecipes(agentId: string): AgentRecipesController {
  const [recipes, setRecipes] = useState<RecipeInfo[] | null>(null);
  const [pending, setPending] = useState<string | null>(null);
  const [note, setNote] = useState<BrowserNote | null>(null);
  const alive = useRef(true);

  const read = useCallback(async () => {
    try {
      const answer = await api.agentRecipes(agentId);
      if (alive.current) setRecipes(answer.recipes);
    } catch (e) {
      // An older server has no route, and a page with nothing to show draws no card.
      if (alive.current && !(e instanceof ApiError && e.status === 404)) setNote(refusal(e));
    }
  }, [agentId]);

  useEffect(() => {
    alive.current = true;
    void read();
    return () => {
      alive.current = false;
    };
  }, [read]);

  const act = useCallback(
    async (recipe: RecipeInfo, run: () => Promise<RecipeInfo>) => {
      setPending(recipeKey(recipe));
      setNote(null);
      try {
        await run();
      } catch (e) {
        if (alive.current) setNote(refusal(e));
      }
      await read();
      if (alive.current) setPending(null);
    },
    [read],
  );

  const rollback = useCallback(
    (recipe: RecipeInfo) => void act(recipe, () => api.rollbackRecipe(agentId, recipe.name, recipe.scope)),
    [act, agentId],
  );
  const accept = useCallback(
    (recipe: RecipeInfo) => {
      const version = recipe.proposal?.version ?? "";
      void act(recipe, () => api.acceptRecipeFix(agentId, recipe.name, recipe.scope, version));
    },
    [act, agentId],
  );

  return { recipes, pending, note, rollback, accept };
}
