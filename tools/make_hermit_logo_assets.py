"""Makes every Hermit logo and icon from two pictures: docs/brand/felixa-hermit-logo.png (the gold Felixa F over the name, on a transparent background) and
docs/brand/felixa-f.png (the F alone, for small places where the name cannot be read).  Run:  python3 tools/make_hermit_logo_assets.py

The app, the website, Master and the customer guide all take their pictures from here. Some file names still say "crab"; they show the F.
"""
import base64
import io
import pathlib

from PIL import Image

ROOT = pathlib.Path(__file__).resolve().parent.parent
DARK = (0, 0, 0, 255)


def tight(path):
    """The picture without the empty space around it."""
    im = Image.open(path).convert('RGBA')
    return im.crop(im.getchannel('A').point(lambda v: 255 if v > 24 else 0).getbbox())


def fit(pic, width, height, share, bg=None):
    """`pic` centred on a width x height canvas, filling `share` of it. Transparent, unless a background is given."""
    scale = min(width * share / pic.width, height * share / pic.height)
    small = pic.resize((max(1, round(pic.width * scale)), max(1, round(pic.height * scale))), Image.LANCZOS)
    canvas = Image.new('RGBA', (width, height), bg or (0, 0, 0, 0))
    canvas.alpha_composite(small, ((width - small.width) // 2, (height - small.height) // 2))
    return canvas.convert('RGB') if bg else canvas


def main():
    logo = tight(ROOT / 'docs' / 'brand' / 'felixa-hermit-logo.png')
    mark = tight(ROOT / 'docs' / 'brand' / 'felixa-f.png')
    app, site, web = ROOT / 'hermit-app' / 'icons', ROOT / 'site' / 'assets', ROOT / 'owner-dashboard' / 'web'

    # app icons: the whole logo on black; the maskable one is cut to a circle by the phone, so it sits further in
    fit(logo, 192, 192, .86, DARK).save(app / 'icon-192.png', optimize=True)
    fit(logo, 512, 512, .86, DARK).save(app / 'icon-512.png', optimize=True)
    fit(logo, 512, 512, .62, DARK).save(app / 'icon-512-maskable.png', optimize=True)

    # the logo on screens, forms and e-mails
    fit(logo, 512, 512, .96).save(app / 'welcome-logo.png', optimize=True)
    fit(logo, 640, 640, .90).save(web / 'hermit-logo.png', optimize=True)
    fit(logo, 512, 512, .96).save(site / 'hermit-logo.webp', quality=92, method=6)
    fit(logo, 414, 420, 1.0).save(site / 'hermit-lockup.webp', quality=92, method=6)
    for folder in (app, site):
        fit(mark, 144, 118, .94, DARK).save(folder / 'hermit-form-logo.png', optimize=True)

    # small places: the F alone
    fit(mark, 96, 96, .92).save(web / 'hermit-crab.png', optimize=True)
    fit(mark, 256, 256, .90).save(web / 'hermit-emblem.png', optimize=True)
    fit(mark, 128, 128, .92).save(site / 'hermit-crab.webp', quality=92, method=6)
    fit(mark, 64, 64, .84, DARK).save(site / 'hermit-favicon.png', optimize=True)
    fit(mark, 144, 143, .80, DARK).save(ROOT / 'deploy' / 'customer' / 'hermit-emblem.png', optimize=True)

    small = io.BytesIO()
    fit(mark, 64, 64, .84, DARK).save(small, 'PNG', optimize=True)
    (web / 'favicon.svg').write_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64"><image width="64" height="64" href="data:image/png;base64,'
                                     + base64.b64encode(small.getvalue()).decode() + '"/></svg>\n')
    print('Hermit logo assets written')


if __name__ == '__main__':
    main()
