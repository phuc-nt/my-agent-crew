"""What finding an element by role and name, and running a recipe, say."""

# An element named by role and name.
TARGET_BAD = (
    "`target` takes `role` and `name` as the outline draws them (role button, name Search), "
    "with `within` (the name of an element it stands in) and `nth` (1 for the first of "
    'several) when needed. In a recipe `nth` may be one parameter alone, "{{n}}".'
)
TARGET_NTH = "`nth` came out as «{value}»; it takes a count from 1 to {most}."
TARGET_MISSING = "No {role} named «{name}» is on the page. Call browser_snapshot to see the page."
TARGET_AMBIGUOUS = (
    "{count} elements are a {role} named «{name}». Add `within` or `nth`, or use the ref."
)
TARGET_RESOLVED = "The element was the {role} «{name}»."
PARAM_TARGET = (
    "Instead of ref and name: the element by `role` and `name` as the outline draws them, with "
    "`within` (the name of an element it stands in) and `nth` (1 for the first of several) "
    "when one is not enough."
)

# A recipe's file, read and checked.
RECIPE_YAML = "The recipe is not YAML that reads: {error}"
RECIPE_KEYS = "A recipe has no key {keys}."
RECIPE_NAME = "A recipe's name is lowercase letters, digits and dashes, at most 60."
RECIPE_NAME_FILE = "The file of recipe {name} names another recipe."
RECIPE_HOSTS = "A recipe lists the hosts it goes to under `hosts`, one at least."
RECIPE_STEPS = "A recipe has between 1 and {most} steps."
RECIPE_NO_EXPECT = (
    "The last step says what shows it worked: an `expect`, or a wait, assert or read step."
)
RECIPE_EFFECT = "`effect` is one of {effects}."
RECIPE_EFFECT_LOW = "A recipe that acts on a page is not `effect: read`."
RECIPE_SHARED_PROFILE = "A recipe of the crew's runs on a fresh profile and names none."
RECIPE_PROFILE_NOT = (
    "Recipe {name} names the profile {profile}, which is not lent to this agent: name one of"
    " {granted} or none."
)
RECIPE_RETURNS = "`returns` names what a read or extract step keeps `as`."
RECIPE_PARAM_BAD = "Parameter {name} is `type: string` or `type: integer`."
RECIPE_PARAM_PATTERN = "Parameter {name} is text, so it needs a `pattern` that its values match."
RECIPE_URL_BAD = "A recipe goes to http or https addresses only, not {url}."
RECIPE_URL_HOST = "A parameter never stands in a host or a scheme: {url}."
RECIPE_URL_OUTSIDE = "Host {host} is not one of the recipe's hosts."
RECIPE_UNKNOWN = "There is no recipe {name}."
RECIPE_NO_OLDER = "Recipe {name} has no older version kept."
RECIPE_NO_PROPOSAL = "Recipe {name} has no proposed fix with that version."
RECIPE_BUSY = "A recipe of this agent is running now. Try again when it is done."
RECIPE_PACED = (
    "Recipe {name} waits: {host} gets a run at most once in {minutes} minutes "
    "(browser_min_interval). Run it again in {left} minutes."
)
STEP_BAD = "Step {step} is one of {kinds}, with `intent` and `expect` beside it if needed."
STEP_ACT_BAD = "An act step's `kind` is one of {kinds}."
STEP_ACT_TARGET = "An act step names its element by `target` (role and name)."
STEP_ACT_NEEDS = "An act step of kind {kind} needs `{what}`."
STEP_READ_BAD = "A read step needs `query`; `as` names what it keeps."
STEP_READ_NONE = "The step found nothing to keep."
STEP_ASKS = "The element «{name}» holds the word «{word}», which nobody said yes to for this run."
STEP_LEFT_HOSTS = "The page went to {host}, which is not one of the recipe's hosts."
EXPECT_BAD = (
    "`expect` is one of: role and name of an element, text on the page, or a url pattern; "
    "with `seconds` up to 60."
)
EXPECT_URL = "the address matching {pattern}"
EXPECT_TEXT = "the text «{text}»"
EXPECT_ELEMENT = "a {role} named «{name}»"
EXPECT_UNMET = "After {seconds} s the page still showed no {what}."
PARAM_UNKNOWN = "No parameter {names} is declared."
PARAM_MISSING = "Parameter {name} has no value."
PARAM_WRONG = "Parameter {name} is not of its type."
PARAM_PATTERN = "The value of parameter {name} does not match its pattern."

# Running, saving and fixing a recipe.
RECIPE_DESCRIPTION = (
    "Run a saved recipe: a browser task saved once and done again step by step with no "
    "model, faster and cheaper than doing it by hand. Use it whenever one fits. A step that "
    "fails says which and why; a recipe that failed twice is broken until fixed. "
    "Recipes: {names}."
)
PARAM_RECIPE_NAME = "The recipe's name."
PARAM_RECIPE_PARAMS = "Values of the recipe's parameters, by name."
RECIPE_DONE = "Recipe {name} ran in {seconds} s."
RECIPE_FAILED = "Recipe {name} stopped at step {step} ({intent}): {reason}"
RECIPE_BROKEN = (
    "Recipe {name} is broken ({error}) and is tried again in {hours} hours. "
    "Fix it with browser_recipe_fix or do the task by hand."
)
RECIPE_NOW = "The recipe as it is now, for browser_recipe_fix:\n```yaml\n{yaml}\n```"
RECIPE_NEEDS_ACT = "Recipe {name} acts on pages, and this agent's browser only reads."
ASK_RECIPE_FIRST = "Recipe {name} acts on pages and has not run since it was written."
ASK_RECIPE_EFFECT = "Recipe {name} is `effect: {effect}`."
ASK_RECIPE_HOSTS = "Recipe {name} goes to hosts outside this agent's: {hosts}."
ASK_RECIPE_STEP = "Recipe {name}, step {step}: the element «{element}» holds the word «{word}»."
ASK_RECIPE_SAVE = "Save recipe {name} ({effect}, hosts {hosts}) with these steps:\n{steps}"
SAVE_DESCRIPTION = (
    "Save what was just done in the browser as a recipe, so it runs again with no model. "
    "Give `name` and the values that change between runs in `params` (each with its value "
    "this time and a `pattern`), or the whole recipe as `yaml`. A recipe that only reads is "
    "tried at once and kept if it works; one that acts asks a person first."
)
PARAM_SAVE_YAML = "The whole recipe as YAML, instead of what was just done."
PARAM_SAVE_PARAMS = (
    "Parameters by name, each an object with `value` (what it was this time), `pattern` (a "
    "regular expression its values match) and `type` (string or integer)."
)
PARAM_SAVE_DESCRIPTION = "What the recipe does, in one line."
PARAM_SAVE_RETURNS = "The name a read or extract step keeps `as`, to answer with."
PARAM_SAVE_VALUES = "Values to try the recipe with, by parameter name."
NOTHING_DONE = "Nothing was done in the browser since the last recipe was saved."
PARAM_NOT_IN_RUN = "The value of parameter {name} appears nowhere in what was done."
RECIPE_SAVED = "Recipe {name} is saved, version {version}."
RECIPE_SAVED_UNTRIED = "Recipe {name} is saved, version {version}, not yet run."
FIX_DESCRIPTION = (
    "Fix a recipe that failed: give its `name`, the whole fixed recipe as `yaml` and `why`. "
    "A fix can't change `effect`. A recipe that only reads is tried at once and used if it "
    "works; a fix of one that acts goes to a person as a proposal."
)
PARAM_FIX_WHY = "What changed on the site and what the fix does about it."
RECIPE_FIX_EFFECT = "A fix keeps the recipe's effect ({effect})."
RECIPE_FIXED = "Recipe {name} is fixed and ran, version {version}."
RECIPE_PROPOSED = "The fix of recipe {name} waits for a person, version {version}."


# A recipe's call: the `api:` block, made from a page or with no browser.
API_BAD = "The `api` block is not usable at `{what}`: see the recipe format."
API_HEADERS = "An `api` request sends only these headers: {names}."
API_EFFECT_LOW = "A {method} call is at least `effect: {least}`."
API_EFFECT_HIGH = "The call is `effect: {effect}`, above the recipe's own `{recipe}`."
API_RETURNS = "`api.returns` names what the recipe's steps read, among: {names}."
API_STATUS = "The call answered {status}, not {wanted}."
API_NOT_JSON = "The call did not answer JSON."
API_MISSING = "The call's answer holds nothing at `{path}`."
API_NO_PAGE = "The call has no page to be made from: give `api.page`."
API_PRIME = "The token `{name}` the call needs was not found."
API_REDIRECT = "The call was sent elsewhere by the site."
API_SIGNED_OUT = "The site answered {status}: the session needs the browser."
API_BROWSER_UP = "The call needs the browser: it is up, or has nothing kept to call with."
ASK_API_WORD = "Recipe {name}'s call holds the word «{word}» (in {part})."
ASK_API_FIRST = "Recipe {name} calls the site directly for the first time: {method} {url} {body}"
