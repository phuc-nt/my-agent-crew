"""Words about a browser a person takes over: a Live View on a profile, an agent that hands
the browser to a person, a named profile another agent holds. The `PAGE_*` words are the
Live View page's, read by the person; the others are read by a model."""

# What a browser tool answers while a person drives the profile in a Live View.
HELD = (
    "The browser cannot be used right now: a person is working in it (a Live View). Wait "
    "until they are done, then call browser_navigate again."
)
# What it answers when another agent has the named profile a page opens on.
BUSY = (
    "The browser profile {profile} is in use by agent {holder}. It is lent to one agent at a "
    "time; try again in a few minutes."
)

HANDOFF_DESCRIPTION = (
    "Hand the browser to the owner for a step only a person can do: a sign-in, a code sent to "
    "their phone, a captcha, a choice you must not make. The owner opens the page you are on "
    "in a Live View, does the step and answers; the call returns when they are done. Say in "
    "`reason` exactly what they should do."
)
PARAM_REASON = "What the owner should do in the browser, in one or two sentences."
# The approval card the owner sees; {link} opens the Live View.
ASK_HANDOFF = (
    "The agent needs you in browser profile {profile}: {reason}\nOpen the Live View: {link}\n"
    "Approve when you are done, deny to tell the agent to give up."
)
HANDOFF_DONE = (
    "The owner is done in browser profile {profile}. Look at the page again "
    "(browser_snapshot) before going on."
)
# A job has nobody to hand to: it stops, and the line tells the owner what to fix.
HANDOFF_IN_JOB = (
    "Nobody is watching this job, so the browser cannot be handed to a person.\n"
    "fix: open the Live View of browser profile {profile} and {reason}, then run the job again."
)

PAGE_TITLE = "Live View: {profile}"
PAGE_DONE = "Done"
PAGE_EXTEND = "15 more minutes"
PAGE_TEXT = "Type here, then Send (passwords are not kept)"
PAGE_SEND = "Send"
PAGE_UNTIL = "Ends at"
PAGE_ENDED = "The Live View has ended. You can close this page."
PAGE_PASSWORD = "Password to open the Live View"
PAGE_OPEN = "Open"
PAGE_REFUSED = "Not opened: check the password and try again."
# The page a named profile shows instead of a host that is not its own.
CONFINED_TITLE = "Not opened"
CONFINED = (
    "Browser profile {profile} opens only its own sites ({hosts}), so {host} was not opened. "
    "Open it without that profile."
)
