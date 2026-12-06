"""Words the browser shares with the rest of a harness: a failed tool, a cut answer, a path
outside the workspace, a picture a model said nothing of."""

TOOL_FAILED = "Tool failed: {error}"
OUTPUT_TRUNCATED = "\n…[cut {dropped} characters]"
WORKSPACE_ESCAPE = "The path is outside the workspace."
WORKSPACE_WRITE_OUTSIDE = (
    "This agent may only write files under: {paths}. {path} is not under them, so nothing was "
    "written."
)
IMAGE_EMPTY = "(the model said nothing about this picture)"
