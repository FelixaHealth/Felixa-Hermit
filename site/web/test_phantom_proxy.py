import unittest, serve as s

class PhantomProxy(unittest.TestCase):
    def test_html_paths_move_under_prefix_and_inline_scripts_stay(self):
        out = s.phantom_rewrite(b'<a href="/">x</a><a href="/analysis/3">a</a><script>var u="/analysis/1"</script><script src="/pwa.js"></script>', "text/html").decode()
        self.assertIn('href="/phantom/app/"', out); self.assertIn('/phantom/app/analysis/3', out)
        self.assertIn('var u="/analysis/1"', out); self.assertIn('src="/phantom/app/pwa.js"', out)
    def test_js_keeps_plain_slashes(self):
        out = s.phantom_rewrite(b"fetch('/vault/close');x.split('/')", "text/javascript").decode()
        self.assertEqual(out, "fetch('/phantom/app/vault/close');x.split('/')")
    def test_home_fallback_after_sign_in_stays_in_the_app(self):
        src = open('/home/user/felixa-phantom/static/vault.js', 'rb').read() if __import__('os').path.exists('/home/user/felixa-phantom/static/vault.js') else b"get('next') || '/'; return n.charAt(0) === '/' && n.charAt(1) !== '/' ? n : '/';"
        out = s.phantom_rewrite(src, "text/javascript").decode()
        self.assertIn("|| '/phantom/app/'", out); self.assertIn(": '/phantom/app/'", out)
        self.assertIn("=== '/' &&", out); self.assertIn("!== '/' ?", out); self.assertIn("replace(/\\//g", out) if "replace(/\\//g" in src.decode() else None
    def test_redirect_and_cookie(self):
        self.assertEqual(s.phantom_location("https://u.example/login", "https://u.example"), "/phantom/app/login")
        self.assertIn("Path=/phantom/app;", s.phantom_cookie("a=b; Path=/; Secure") + ";")
    def test_the_demo_form_moves_too(self):
        self.assertIn('action="/phantom/app/demo"', s.phantom_rewrite(b'<form action="/demo">', "text/html").decode())
    def test_images_untouched(self):
        self.assertEqual(s.phantom_rewrite(b"/analysis", "image/png"), b"/analysis")

if __name__ == "__main__": unittest.main()
