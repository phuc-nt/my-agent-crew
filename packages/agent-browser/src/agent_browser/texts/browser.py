"""Words of the browser tools: the words that make an action stop for a person, and what the
tools answer when they refuse or fail."""

# A click, a key or a choice on an element named with one of these stops for a person, in an
# autonomous conversation too. Whole words, any case; a name written without accents is
# matched too. A harness's settings replace the list.
DEFAULT_ASK_WORDS = tuple(
    "pay|buy|purchase|order|checkout|check out|submit|send|delete|remove|confirm|agree|"
    "transfer|publish|post|log out|logout|sign out|"
    # Money that moves and things one is held to, under their other names.
    "subscribe|accept|book now|withdraw|deposit|donate|bid".split("|")
)

# A field named with one of these takes no key from an agent, like a field the page itself
# marks as a password, a one-time code or a card number. No setting changes the list.
SECRET_FIELD_WORDS = tuple(
    "password|passcode|otp|cvv|cvc|card number|pin code|security code|verification code|"
    "one time code|cardnumber|cc number|ccnumber|cvv2|cvc2".split("|")
)

# Refusals of a page address, before any tab is opened.
URL_SCHEME = (
    "The browser only opens full http and https addresses, e.g. https://shop.example/orders. The "
    "host must be written plainly: no user name before it (user@…), no \\, no % escapes and no "
    "spaces."
)
URL_UNREACHABLE = "Could not resolve the host {host}: {error}"
URL_PRIVATE = (
    "Refused to open {host}: it is an internal address (this machine, a private network or a "
    "local network). The browser only reaches public addresses, and no setting turns this on."
)

# Refusals about tabs.
NO_TAB = "No tab is open in this conversation yet. Call browser_navigate with an address first."
UNKNOWN_TAB = "There is no tab «{label}» in this conversation. Open tabs: {labels}."
TAB_GONE = (
    "The tab of the previous call is gone. Open tabs: {labels}. Call browser_snapshot(tab=…) and "
    "act on the new outline."
)
BAD_LABEL = (
    "The tab label «{label}» is not valid: lowercase letters without accents, digits, hyphens "
    "and underscores only, at most 24 characters."
)
TOO_MANY_TABS = (
    "The browser already has {count} tabs open, the most it may. Close some with "
    "browser_tabs(close=…) and open again."
)

# What a tool says of a page. Everything a page has a say in (its address, its title, what it
# shows and what it tried to reach) goes between the two fence lines of `texts.fence`, never
# outside them.
PAGE_HEAD = "Tab {label} · HTTP {status}"
PAGE_HEAD_PLAIN = "Tab {label}"
PAGE_NEW_TABS = "The page opened more tabs: {labels}."
PAGE_URL = "Address: {url}"
PAGE_TITLE = "Title: {title}"
PAGE_REFUSED = "The page tried to reach internal addresses and was blocked: {hosts}"
PAGE_DIALOG = "A dialog of the page (dismissed, not accepted): {text}"
PAGE_EMPTY = "(the page has nothing to list)"
PAGE_NO_MATCH = "(no line contains «{query}»)"
PAGE_LISTED = (
    "The page is long, so only {shown}/{total} actionable elements are listed. Find others with "
    "browser_snapshot(query=…); read the page's text with browser_text."
)
PAGE_CUT = "Cut to {shown}/{total} lines. Narrow it with browser_snapshot(query=…)."
WAIT_TIMEOUT = "«{text}» did not appear after {seconds} seconds; below is the page as it is now."
TEXT_CUT = "Cut to {shown}/{total} characters. Read one element with browser_text(ref=…)."
TEXT_EMPTY = "(no text)"
TABS_NONE = "This conversation has no tab open."
TAB_LINE = "- {label}: {url} — {title}"
TAB_CLOSED = "Closed tab «{label}»."
TAB_NOT_OPEN = "There is no tab «{label}» to close."

# A browser or a page that failed. `{error}` is the kind of the error and no more: the line
# the browser wrote, the hosts a page led to and the address it ended at go inside a fence.
BROWSER_DOWN = "Could not start the browser: {error}"
BROWSER_FAILED = "The browser reported an error: {error}"
BROWSER_GONE = (
    "This agent was removed, or its browser was turned off, while this turn was running. Do not "
    "call any more browser_* tools; tell the user."
)
BROWSER_STOPPED = (
    "The browser was stopped (by the user, or the server is shutting down) while it was starting "
    "for this call, so the call did nothing. Call again if the page is still needed."
)
PAGE_STUCK = (
    "The page did not respond after {seconds} seconds. Try again, reopen the page with "
    "browser_navigate, or close the tab with browser_tabs(close=…)."
)
NAV_REFUSED = (
    "Refused: this page leads to an internal address. The browser only reaches public "
    "addresses, and no setting turns this on."
)
NAV_UNREACHABLE = "Could not connect to the page's server."
NAV_SLOW = "The page did not finish loading after {seconds} seconds."
NAV_FAILED = "Could not open the page: {error}"

# An action that is not carried out, and what to do instead.
NO_SNAPSHOT = (
    "You have not been given an outline of this tab yet. Call browser_snapshot and use its refs."
)
REF_UNKNOWN = (
    "There is no ref «{ref}» in this tab's latest outline. Call browser_snapshot and use a ref "
    "from it."
)
REF_GONE = "Element {ref} is no longer on the page. Call browser_snapshot for a new outline."
PAGE_MOVED = (
    "The page moved to another address since you saw the outline. Call browser_snapshot and act "
    "on the new outline."
)
NAME_MISMATCH = (
    "Element {ref} is no longer named «{name}». Call browser_snapshot and use the ref and name "
    "of the new outline."
)
STALE_ASK = "Element {ref} changed since you saw the outline. Call browser_snapshot and act again."
ACT_KIND = "There is no action «{kind}». The actions: {kinds}."
ACT_NEEDS = "The {kind} action needs the parameter `{what}`."
ACT_SECRET_FIELD = (
    "Refused: this is a password, verification code or card number field. The browser types "
    "into none of these and no setting turns it on: signing in and paying are the user's. Tell "
    "the user what the page is asking for."
)
ACT_NEWLINE = (
    "Text typed with type may not contain a line break, because a line break is the Enter key. "
    "Use fill for a multi-line field, or press with key=Enter."
)
ACT_KEY = (
    "The key «{key}» cannot be used. The keys: {keys}, or one character; add Shift+ when needed."
)
ACT_ENTER_SUBMITS = (
    "Enter here would submit a form with the word «{word}», which must be asked of the user. "
    "Click the form's submit button with kind=click so the user is asked."
)
ACT_UPLOAD_MISSING = "There is no file {path} in the workspace."
ACT_NO_CHOOSER = (
    "Clicking {ref} opened no file chooser, so nothing was uploaded. upload is only for a file "
    "button or field. Call browser_snapshot to see the page as it is now."
)
ACT_NOT_FIELD = (
    "Element {ref} is not an input field, so it cannot be filled. Pick the right textbox."
)
ACT_NOT_SELECT = (
    "Element {ref} is not a native select list of the page. For a drawn list, click to open it "
    "and click the option."
)
ACT_NOT_FOCUSED = (
    "Element {ref} takes no text or keys: it cannot hold the input focus. Pick the right input "
    "(textbox, combobox) or button in the outline."
)
ACT_TIMEOUT = (
    "Element {ref} was not ready after {seconds} seconds: it may be covered, disabled, lack that "
    "option, or the page is still loading. Call browser_snapshot and try again."
)
ACT_DONE = "Did {kind} on {ref}."
ACT_TAB_CLOSED = "Did {kind} on {ref}; tab «{label}» closed after the action."
ACT_UNSEEN = (
    "The action is done but the page could not be read again. {error} Call browser_snapshot to "
    "see the page as it is now; do not repeat the action before looking."
)

# Why a call stops for a person: shown to them as written.
ASK_NAV_OUTSIDE = "Open a page on {host}: this host is outside the agent's list of hosts."
ASK_OUTSIDE_HOSTS = "{kind} on a page on {host}: this host is outside the agent's list of hosts."
ASK_WORD = (
    "{kind} on «{name}» on {host}: it has the word «{word}», which must be asked of the user."
)
ASK_UPLOAD = "Upload the workspace file {path} to the page on {host}, through «{name}»."

# Screenshots.
SHOT_SAVED = "Saved a screenshot of tab {label} to {path}."
SHOT_NO_VISION = (
    "No picture reader is set up, so no description comes with it. Read the page with "
    "browser_snapshot or browser_text."
)
SHOT_UNREAD = "The picture reader could not read this picture."
SHOT_NOT_SAVED = "Could not save the screenshot in the workspace: {error}"
SHOT_TOO_LARGE = "The screenshot is larger than {limit:.0f} MB. Take it again without full_page."
