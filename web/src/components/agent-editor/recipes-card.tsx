import { useState } from "react";
import { api } from "../../api/client";
import type { BrowserMode, RecipeInfo } from "../../api/types";
import { type AgentRecipesController, recipeKey, useAgentRecipes } from "../../hooks/use-agent-recipes";
import { vi } from "../../i18n/vi";
import { errorText } from "../../lib/error-text";

interface Props {
  agentId: string;
  /** The agent's `browser` key as its file has it: an agent with none and no recipe has no card. */
  savedMode?: BrowserMode;
}

/** The recipe's file, read when it is first opened. */
function FileView({ agentId, recipe }: { agentId: string; recipe: RecipeInfo }) {
  const t = vi.recipes;
  const [text, setText] = useState<string | null>(null);
  const load = (open: boolean) => {
    if (!open || text !== null) return;
    api.agentRecipe(agentId, recipe.name, recipe.scope).then(
      (told) => setText(told.yaml ?? ""),
      (e) => setText(errorText(e)),
    );
  };
  return (
    <details onToggle={(e) => load((e.target as HTMLDetailsElement).open)}>
      <summary>{t.showFile}</summary>
      <pre className="recipe-file">{text ?? t.loading}</pre>
    </details>
  );
}

interface RowProps {
  agentId: string;
  recipe: RecipeInfo;
  control: AgentRecipesController;
}

/** One recipe: what it does, how it stands, how it ran each way, and what a person can do. */
function RecipeRow({ agentId, recipe, control }: RowProps) {
  const t = vi.recipes;
  const busy = control.pending !== null;
  const mine = control.pending === recipeKey(recipe);
  const proposal = recipe.proposal;
  return (
    <li className="browser-tab recipe" data-testid={`recipe-${recipe.scope}-${recipe.name}`}>
      <div className="browser-tab-head">
        <code>{recipe.name}</code>
        {recipe.scope === "shared" && <span className="muted">{t.shared}</span>}
        {recipe.effect && <span className="muted">{t.effect[recipe.effect]}</span>}
        <span className={`recipe-status ${recipe.status}`} data-testid="recipe-status">
          {t.status[recipe.status] ?? recipe.status}
          {recipe.fails > 0 && ` · ${t.failsInRow(recipe.fails)}`}
        </span>
      </div>
      {recipe.description && <p className="muted recipe-line">{recipe.description}</p>}
      {recipe.error && <p className="recipe-line danger">{t.unreadable(recipe.error)}</p>}
      {recipe.status === "broken" && recipe.last_error && (
        <p className="recipe-line danger">{t.lastError(recipe.last_error)}</p>
      )}
      {recipe.rungs.length > 0 && (
        <ul className="recipe-rungs muted" data-testid="recipe-rungs">
          {recipe.rungs.map((r) => (
            <li key={r.rung}>{t.rung(r.way, r.ok, r.runs, r.mean_seconds)}</li>
          ))}
        </ul>
      )}
      {recipe.api && (
        <p className="muted recipe-line" data-testid="recipe-call">
          {t.call(t.callState[recipe.api.page], t.callState[recipe.api.browserless])}
        </p>
      )}
      {proposal && (
        <div className="recipe-proposal" data-testid="recipe-proposal">
          <p className="recipe-line">{t.proposal(proposal.why)}</p>
          <details>
            <summary>{t.showFile}</summary>
            <pre className="recipe-file">{proposal.text}</pre>
          </details>
          <div className="credential-actions">
            <button
              type="button"
              aria-label={t.acceptNamed(recipe.name)}
              disabled={busy}
              onClick={() => control.accept(recipe)}
            >
              {mine ? t.accepting : t.accept}
            </button>
            <span className="muted field-hint">{t.acceptNote}</span>
          </div>
        </div>
      )}
      <FileView agentId={agentId} recipe={recipe} />
      {recipe.versions.length > 1 && (
        <div className="credential-actions">
          <button
            type="button"
            aria-label={t.rollbackNamed(recipe.name)}
            disabled={busy}
            onClick={() => control.rollback(recipe)}
          >
            {mine && !proposal ? t.rollingBack : t.rollback}
          </button>
          <span className="muted field-hint">{t.versions(recipe.versions.length)}</span>
        </div>
      )}
    </li>
  );
}

/**
 * The agent's browser recipes: each one's state, how it ran by its steps, by its call from a
 * page and with no browser, a fix the agent proposed, and going back a version.
 *
 * Like the browser card it stands outside the form: taking a fix and going back act at once.
 * Neither asks first, because neither runs anything: a fix taken is kept untried, so its first
 * run is asked about like any new recipe.
 *
 * A server older than the routes draws no card, and neither does an agent with no browser and
 * no recipe.
 */
export function RecipesCard({ agentId, savedMode }: Props) {
  const control = useAgentRecipes(agentId);
  const { recipes, note } = control;
  const t = vi.recipes;
  if (recipes === null && note === null) return null;
  if (recipes !== null && recipes.length === 0 && (savedMode ?? "off") === "off") return null;

  return (
    <section className="editor-section recipes-card" data-testid="recipes-card">
      <h3>{t.title}</h3>
      <p className="muted field-hint">{t.hint}</p>
      {recipes !== null && recipes.length === 0 && <p className="muted">{t.empty}</p>}
      {recipes !== null && recipes.length > 0 && (
        <ul className="browser-tabs" aria-label={t.list}>
          {recipes.map((recipe) => (
            <RecipeRow key={recipeKey(recipe)} agentId={agentId} recipe={recipe} control={control} />
          ))}
        </ul>
      )}
      {note && (
        <p className={`credential-note ${note.tone}`} role="status" data-testid="recipes-note">
          {note.text}
        </p>
      )}
    </section>
  );
}
