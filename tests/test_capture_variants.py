"""Per-breakpoint layout variants (Framer): the recorded selector is resolved at each width."""
import pytest
from playwright.sync_api import sync_playwright

from section_forge.capture.section import resolve_selector

PAGE = """<!doctype html><style>
.desk{display:block}.mob{display:none}
@media (max-width:1023px){.desk{display:none}.mob{display:block}}
section{height:200px}</style>
<div id="main"><div>
  <div class="mob"><main><section>a</section><section>b</section><section id=m3>c</section></main></div>
  <div class="desk"><main><section>a</section><section>b</section><section id=d3>c</section></main></div>
</div></div>"""
SEL = "#main > div:nth-of-type(1) > div:nth-of-type(2) > main > section:nth-of-type(3)"


@pytest.mark.browser
def test_selector_resolves_to_the_visible_variant_at_each_width():
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        pg = b.new_page(viewport={"width": 1440, "height": 900}); pg.set_content(PAGE)
        assert resolve_selector(pg, SEL) == SEL                     # recorded width: unchanged
        pg.set_viewport_size({"width": 390, "height": 844})
        got = resolve_selector(pg, SEL)
        assert got != SEL and pg.evaluate("s => document.querySelector(s).id", got) == "m3"
        assert resolve_selector(pg, "#main > nav") == "#main > nav"  # nothing matches: original kept
        b.close()
