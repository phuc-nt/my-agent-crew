import type { RecipeInfo } from "../types";
import { query, request } from "./http";

const recipeOf = (agentId: string, name: string) =>
  `/agents/${encodeURIComponent(agentId)}/recipes/${encodeURIComponent(name)}`;

export const recipesApi = {
  /** The agent's own recipes, then the crew's shared ones. A server older than them is a 404. */
  agentRecipes: (agentId: string) => request<{ recipes: RecipeInfo[] }>(`/agents/${encodeURIComponent(agentId)}/recipes`),
  /** One recipe with its file. */
  agentRecipe: (agentId: string, name: string, scope: string) =>
    request<RecipeInfo>(`${recipeOf(agentId, name)}${query({ scope })}`),
  /** Puts back the version before the one in use; a 409 says there is none. */
  rollbackRecipe: (agentId: string, name: string, scope: string) =>
    request<RecipeInfo>(`${recipeOf(agentId, name)}/rollback${query({ scope })}`, { method: "POST" }),
  /** Takes the proposed fix of `version`, the one the person read; a 409 says it is gone. */
  acceptRecipeFix: (agentId: string, name: string, scope: string, version: string) =>
    request<RecipeInfo>(`${recipeOf(agentId, name)}/accept${query({ scope })}`, {
      method: "POST",
      body: JSON.stringify({ version }),
    }),
};
