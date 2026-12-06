"""What finding an element by role and name, and running a recipe, say."""

# An element named by role and name.
TARGET_BAD = (
    "`target` takes `role` and `name` as the outline draws them (role button, name Search), "
    "with `within` (the name of an element it stands in) and `nth` (1 for the first of "
    "several) when needed."
)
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
