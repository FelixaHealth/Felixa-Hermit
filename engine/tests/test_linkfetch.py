"""Reading a public web page from a link (linkfetch.py): the address rules, the three sites that publish who wrote what, and a chat page."""
import json, socket, sys, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "server"))
from ptb_app import linkfetch as lf


class _Answer:
    def __init__(self, status, kind, body, location=None): self.status, self.h, self.body = status, {"Content-Type": kind, "Location": location}, body
    def getheader(self, k): return self.h.get(k)
    def read1(self, n):
        out, self.body = self.body[:n], self.body[n:]
        return out


def web(pages):
    """An opener that answers from `pages`: {url path with query: (status, content type, body[, location])}."""
    asked = []
    class C:
        def __init__(self, scheme, host, port): self.base = f"{scheme}://{host}"
        def request(self, method, path, headers=None): self.url = self.base + path; asked.append(self.url)
        def getresponse(self):
            got = pages.get(self.url, (404, "text/html", ""))
            return _Answer(got[0], got[1], got[2].encode(), *got[3:])
        def close(self): pass
    C.asked = asked
    return C


J = "application/json"


def post(i, who, words, at="2026-12-01T10:00:00Z"):
    return {"id": i, "username": who, "cooked": f"<p>{words}</p>", "created_at": at, "post_type": 1}


class Addresses(unittest.TestCase):
    def refused(self, url):
        with self.assertRaises(lf.LinkError): lf.read_link(url)

    def test_private_and_odd_addresses_are_refused(self):
        for url in ("http://127.0.0.1/", "http://localhost:8080/x", "http://10.0.0.5/", "http://192.168.1.1/", "http://169.254.169.254/latest/meta-data/",
                    "http://[::1]/", "file:///etc/passwd", "ftp://example.com/a", "https://user:pw@example.com/", "https://example.com:22/", "https://[bad"):
            self.refused(url)

    def test_a_name_that_points_inside_is_refused(self):
        real = socket.getaddrinfo
        socket.getaddrinfo = lambda *a, **k: [(2, 1, 6, "", ("93.184.216.34", 80)), (2, 1, 6, "", ("10.0.0.1", 80))]
        try:
            with self.assertRaises(lf.LinkError): lf.public_address("mixed.example", 80)
        finally: socket.getaddrinfo = real

    def test_a_redirect_is_checked_again(self):
        w = web({"https://a.example/x": (302, "text/html", "", "file:///etc/passwd")})
        with self.assertRaises(lf.LinkError): lf.read_link("https://a.example/x", w)


class Sites(unittest.TestCase):
    def test_discourse_reads_every_post_with_its_writer(self):
        t = "https://f.example/t/7"
        w = web({t + ".json": (200, J, json.dumps({"post_stream": {"posts": [post(1, "ana", "first"), post(2, "bo", "second<blockquote>first</blockquote>", "2026-12-01T10:01:00Z")], "stream": [1, 2, 3]}})),
                 t + "/posts.json?post_ids[]=3": (200, J, json.dumps({"post_stream": {"posts": [post(3, "ana", "third", "2026-12-01T10:02:00Z")]}}))})
        host, msgs = lf.read_link("https://f.example/t/some-topic/7", w)
        self.assertEqual(host, "f.example")
        self.assertEqual([(m["who"], m["text"]) for m in msgs], [("ana", "first"), ("bo", "second"), ("ana", "third")])
        self.assertTrue(all(isinstance(m["t"], float) for m in msgs))

    def test_bluesky_thread(self):
        def node(who, words, at, replies=()): return {"post": {"author": {"handle": who}, "record": {"text": words, "createdAt": at}}, "replies": list(replies)}
        url = "https://public.api.bsky.app/xrpc/app.bsky.feed.getPostThread?uri=at%3A%2F%2Fana.example%2Fapp.bsky.feed.post%2Fabc&depth=10&parentHeight=0"
        w = web({url: (200, J, json.dumps({"thread": node("ana", "hello", "2026-12-01T10:00:00Z", [node("bo", "hi", "2026-12-01T10:05:00Z")])}))})
        _, msgs = lf.read_link("https://bsky.app/profile/ana.example/post/abc", w)
        self.assertEqual([m["who"] for m in msgs], ["ana", "bo"])

    def test_mastodon_thread(self):
        base = "https://m.example/api/v1/statuses/1234567"
        w = web({base: (200, J, json.dumps({"content": "<p>one</p>", "account": {"acct": "ana"}, "created_at": "2026-12-01T10:00:00Z"})),
                 base + "/context": (200, J, json.dumps({"descendants": [{"content": "<p>two</p>", "account": {"acct": "bo"}, "created_at": "2026-12-01T10:01:00Z"}]}))})
        _, msgs = lf.read_link("https://m.example/@ana/1234567", w)
        self.assertEqual([(m["who"], m["text"]) for m in msgs], [("ana", "one"), ("bo", "two")])


class Pages(unittest.TestCase):
    CHAT = "".join(f"[2026-12-01 10:0{i}] {'ana' if i % 2 else 'bo'}: message number {i}\n" for i in range(8))

    def test_a_chat_text_file_is_read(self):
        _, msgs = lf.read_link("https://x.example/log.txt", web({"https://x.example/log.txt": (200, "text/plain", self.CHAT)}))
        self.assertEqual(len(msgs), 8); self.assertEqual({m["who"] for m in msgs}, {"ana", "bo"})

    def test_a_chat_page_with_times_is_read(self):
        body = "<html><body>" + "".join(f"<p>{line}</p>" for line in self.CHAT.splitlines()) + "</body></html>"
        _, msgs = lf.read_link("https://x.example/log", web({"https://x.example/log": (200, "text/html", body)}))
        self.assertEqual(len(msgs), 8)

    def test_an_ordinary_page_is_refused(self):
        body = "<html><body><h1>Our shop</h1><p>Price: 5 dollars</p><p>Phone: 555</p><p>Hours: nine to five</p><p>We sell tea and cups to everyone who asks.</p></body></html>"
        with self.assertRaises(lf.LinkError): lf.read_link("https://x.example/", web({"https://x.example/": (200, "text/html", body)}))

    def test_a_missing_page_says_so(self):
        with self.assertRaisesRegex(lf.LinkError, "404"): lf.read_link("https://x.example/gone", web({}))


if __name__ == "__main__": unittest.main()
