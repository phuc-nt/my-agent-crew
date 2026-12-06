"""A small quotes site served on loopback for the recipe tests: tag pages, a search form
whose answer page reads its query, a page that sends the browser to another host, a JSON
API page that loads quotes by page, pages that show what cookie the browser sent, and a
like button that posts to the site's API with the token of its meta tag."""

from __future__ import annotations

import html
import json
from urllib.parse import parse_qs, urlsplit

QUOTES = {
    "love": ["Love is patient — Paul", "Love all, trust a few — Shakespeare"],
    "life": ["Life is short — Seneca", "Life goes on — Frost"],
}


def tag_page(tag: str) -> str:
    items = "".join(f"<li>{html.escape(q)}</li>" for q in QUOTES[tag])
    return (
        f"<title>{tag}</title><h1>Viewing tag: {tag}</h1>"
        f"<ul aria-label='Quotes'>{items}</ul><a href='/'>Home</a>"
    )


HOME = (
    "<title>Quotes</title><h1>Quotes to scrape</h1>"
    "<form action='/search'><input name=q aria-label='Search'>"
    "<button>Go</button></form>"
    "<button onclick=\"document.title='bought'\">Buy now</button>"
)


def query_of(site) -> dict[str, str]:
    asked = site.seen[-1].split(" ", 1)[1]
    return {k: v[0] for k, v in parse_qs(urlsplit(asked).query).items()}


def search(site):
    q = query_of(site).get("q", "")
    found = [x for quotes in QUOTES.values() for x in quotes if q.casefold() in x.casefold()]
    items = "".join(f"<li>{html.escape(x)}</li>" for x in found)
    head = f"<title>Search</title><h1>Results for {html.escape(q)}</h1>"
    body = f"{head}<ul aria-label='Quotes'>{items}</ul>"
    return 200, {}, body


def api_quotes(site):
    page = int(query_of(site).get("page", "1"))
    quotes = list(QUOTES.values())[page - 1] if page <= len(QUOTES) else []
    body = json.dumps({"page": page, "quotes": [{"text": q} for q in quotes]})
    return 200, {"content-type": "application/json"}, body


SCROLL = (
    "<title>Scroll</title><h1>Scroll</h1><ul aria-label='Quotes' id=list></ul><script>"
    "const at=new URLSearchParams(location.search).get('page')||'1';"
    "fetch('/api/quotes?page='+at).then(r=>r.json()).then(d=>{for(const q of d.quotes){"
    "const li=document.createElement('li');li.textContent=q.text;"
    "document.getElementById('list').appendChild(li)}})</script>"
)


def login(_site):
    return 200, {"set-cookie": "who=reader; Path=/"}, "<title>In</title><h1>Signed in</h1>"


def whoami(site):
    cookie = site.heads[-1].get("cookie", "")
    return 200, {}, f"<title>Who</title><h1>Cookie: [{html.escape(cookie)}]</h1>"


def pages() -> dict:
    """`/away` sends the browser to the same site under another host name."""
    return {
        "/": HOME,
        "/tag/love/": tag_page("love"),
        "/tag/life/": tag_page("life"),
        "/search": search,
        "/away": lambda s: (302, {"location": s.url("/tag/love/", host="localhost")}, ""),
        "/scroll": SCROLL,
        "/api/quotes": api_quotes,
        "/login": login,
        "/whoami": whoami,
        "/api/me": api_me,
        "/like": LIKE,
        "/api/like": api_like,
    }


def api_me(site):
    """The cookie it was sent, and a new one counting the requests the site had."""
    cookie = site.heads[-1].get("cookie", "")
    body = json.dumps({"cookie": cookie, "quotes": [{"text": cookie or "nobody"}]})
    return (
        200,
        {"content-type": "application/json", "set-cookie": f"n={len(site.seen)}; Path=/"},
        body,
    )


LIKE = (
    "<title>Like</title><meta name='csrf-token' content='t0k'><h1>Like a quote</h1>"
    "<p id=said>Not yet</p><button onclick=\"fetch('/api/like',{method:'POST',headers:{"
    "'content-type':'application/json','x-csrf-token':document.querySelector("
    "'meta[name=csrf-token]').content},body:JSON.stringify({quote:'Love'})}).then(r=>r.json())"
    ".then(d=>{document.getElementById('said').textContent='Liked '+d.liked})\">Like</button>"
)


def api_like(site):
    """A like, only with the token the page's meta tag holds."""
    if site.heads[-1].get("x-csrf-token") != "t0k":
        return 403, {"content-type": "application/json"}, '{"error": "token"}'
    quote = json.loads(site.bodies[-1] or b"{}").get("quote", "")
    return 200, {"content-type": "application/json"}, json.dumps({"liked": quote})


def scroll_recipe(port: int, page: str = "/", url: str = "/api/quotes?page={{page}}") -> str:
    return f"""
name: scroll-quotes
hosts: [127.0.0.1]
params:
  page: {{type: string, pattern: "[0-9]"}}
steps:
  - navigate: "http://127.0.0.1:{port}/scroll?page={{{{page}}}}"
  - wait: {{text: "—"}}
  - read: {{query: Quotes, as: quotes}}
returns: quotes
api:
  page: "http://127.0.0.1:{port}{page}"
  request: {{method: GET, url: "http://127.0.0.1:{port}{url}"}}
  expect: {{status: 200, json: ["quotes[].text"]}}
  returns: {{quotes: "quotes[].text"}}
"""


def like_recipe(port: int, url: str = "/api/like") -> str:
    return f"""
name: like-love
hosts: [127.0.0.1]
effect: write
steps:
  - navigate: "http://127.0.0.1:{port}/like"
  - act: {{kind: click, target: {{role: button, name: Like}}}}
    expect: {{text: "Liked Love"}}
  - read: {{query: Liked, as: said}}
returns: said
api:
  page: "http://127.0.0.1:{port}/like"
  request: {{method: POST, url: "http://127.0.0.1:{port}{url}", body: {{quote: Love}}}}
  prime: {{meta: csrf-token, send: x-csrf-token}}
  expect: {{status: 200, json: [liked]}}
  returns: {{said: liked}}
"""


def tag_recipe(port: int, name: str = "quotes-by-tag") -> str:
    return f"""
name: {name}
description: The quotes of one tag
hosts: [127.0.0.1]
params:
  tag: {{type: string, pattern: "[a-z]{{1,20}}"}}
steps:
  - intent: open the tag
    navigate: "http://127.0.0.1:{port}/tag/{{{{tag}}}}/"
    expect: {{role: heading, name: "Viewing tag: {{{{tag}}}}"}}
  - read: {{query: Quotes, as: quotes}}
returns: quotes
"""


def search_recipe(port: int, button: str = "Go", name: str = "quote-search") -> str:
    return f"""
name: {name}
hosts: [127.0.0.1]
params:
  q: {{type: string, pattern: "[A-Za-z ]{{1,30}}"}}
steps:
  - navigate: "http://127.0.0.1:{port}/"
  - act: {{kind: fill, target: {{role: textbox, name: Search}}, text: "{{{{q}}}}"}}
  - intent: send the search
    act: {{kind: click, target: {{role: button, name: {button}}}}}
    expect: {{role: heading, name: "Results for {{{{q}}}}"}}
  - read: {{query: Quotes, as: found}}
returns: found
"""
