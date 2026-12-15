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
    def test_sign_in_return_address_stays_in_the_app(self):
        self.assertEqual(s.phantom_location("/vault/open?next=/", "https://u.example"), "/phantom/app/vault/open?next=/phantom/app/")
        self.assertEqual(s.phantom_location("/vault/open?next=/analysis/4/step/1", "https://u.example"), "/phantom/app/vault/open?next=/phantom/app/analysis/4/step/1")
    def test_host_cookie_gets_a_name_the_browser_accepts_on_the_app_path(self):
        out = s.phantom_cookie("__Host-phantom_vault=abc; HttpOnly; Path=/; SameSite=strict; Secure")
        self.assertTrue(out.startswith("__Secure-hostx-phantom_vault=abc")); self.assertIn("Path=/phantom/app", out)
    def test_redirect_and_cookie(self):
        self.assertEqual(s.phantom_location("https://u.example/login", "https://u.example"), "/phantom/app/login")
        self.assertIn("Path=/phantom/app;", s.phantom_cookie("a=b; Path=/; Secure") + ";")
    def test_the_demo_form_moves_too(self):
        self.assertIn('action="/phantom/app/demo"', s.phantom_rewrite(b'<form action="/demo">', "text/html").decode())
    def test_the_logo_of_the_sign_in_pages_moves_too(self):
        # Phantom shows /logo-anim.webp on its sign-in, lock, join and request pages. Left at the root it is asked of the website, which answers 404: the page shows the alt text and a broken picture.
        page = s.phantom_rewrite(b'<main><img class="sil-logo flogo" src="/logo-anim.webp" alt="Felixa Phantom" width="210" height="210"><img class="logo" src="/logo-side.png" alt="">', "text/html").decode()
        self.assertIn('src="/phantom/app/logo-anim.webp"', page); self.assertIn('src="/phantom/app/logo-side.png"', page)
        form = s.phantom_rewrite(b"window.FelixaForm.open({ mode: 'trial', logo: '/logo-anim.webp', lead: 'x' });", "text/javascript").decode()
        self.assertIn("logo: '/phantom/app/logo-anim.webp'", form)
        self.assertEqual(s.phantom_rewrite(b"/logo-anim.webp", "image/webp"), b"/logo-anim.webp")
    def test_images_untouched(self):
        self.assertEqual(s.phantom_rewrite(b"/analysis", "image/png"), b"/analysis")

if __name__ == "__main__": unittest.main()
