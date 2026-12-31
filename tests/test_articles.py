"""Fetches from a small local web server, so no real site is contacted."""
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from brief import articles
from brief.models import Article, Event

PAGE = "<html><body><nav>Menu</nav><article><h1>Oil jumps</h1>" + "".join(
    f"<p>Paragraph {i} says that oil prices rose after a tanker was hit near the strait on Tuesday.</p>" for i in range(6)
) + "</article></body></html>"


@pytest.fixture
def site():
    state = {"robots": (200, "User-agent: *\nDisallow: /private/"), "page": (200, PAGE, "text/html")}

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path == "/robots.txt":
                status, body, kind = *state["robots"], "text/plain"
            else:
                status, body, kind = state["page"]
            self.send_response(status)
            self.send_header("Content-Type", kind)
            self.end_headers()
            self.wfile.write(body.encode())

        def log_message(self, *args):
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    articles._robots.cache_clear()
    state["url"] = f"http://127.0.0.1:{server.server_port}"
    yield state
    server.shutdown()


def article(url, outlet="a.com", **kw):
    return Article(title="Oil jumps as tanker is hit", url=url, outlet=outlet, published="2026-12-30T05:00:00Z", source="gdelt", **kw)


def test_reads_article_text(site):
    text = articles._text(article(site["url"] + "/story"))
    assert "Paragraph 5 says that oil prices rose" in text
    assert "Menu" not in text


def test_respects_robots_txt(site):
    assert articles._text(article(site["url"] + "/private/story")) == ""


def test_a_site_that_blocks_robots_txt_is_left_alone(site):
    site["robots"] = (403, "")
    assert articles._text(article(site["url"] + "/story")) == ""


@pytest.mark.parametrize("page", [(402, PAGE, "text/html"), (200, "%PDF", "application/pdf"), (200, "", "text/html")])
def test_pages_it_cannot_use_give_no_text(site, page):
    site["page"] = page
    assert articles._text(article(site["url"] + "/story")) == ""


def test_sources_with_text_come_first_and_outlets_appear_once(site):
    event = Event([
        article(site["url"] + "/private/1", "bbc.com"), article(site["url"] + "/2", "cnbc.com"),
        article(site["url"] + "/3", "cnbc.com"), article("http://127.0.0.1:1/x", "ft.com", snippet="Text from Marketaux."),
    ])
    found = articles.sources_for(event)
    assert [bool(s.text) for s in found] == [True, True, False]
    assert sorted(s.article.outlet for s in found) == ["bbc.com", "cnbc.com", "ft.com"]
