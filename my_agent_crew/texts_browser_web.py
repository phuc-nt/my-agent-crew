"""What the web is told about an agent's browser, in the owner's language. The words a model
reads are in `texts_browser.py`."""

TAB_UNKNOWN = "Không còn tab này trong trình duyệt của agent."

# A remote call on an agent's browser (an MCP client through the platform): the
# conversation it is written in, and the line that opens each call there.
REMOTE_TITLE = "Trình duyệt từ xa: {caller}"
REMOTE_NOTE = "{caller} gọi {tool} trên trình duyệt của agent."
