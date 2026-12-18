from app.pipeline.normalize import dedupe_key, html_to_text


def test_html_to_text_handles_double_escaped_html():
    assert html_to_text("&lt;p&gt;Hello &amp;amp; &lt;b&gt;world&lt;/b&gt;&lt;/p&gt;") == "Hello & world"


def test_reposts_dedupe_to_same_key():
    a = dedupe_key("Acme", "Backend Engineer II", "Bengaluru, India")
    b = dedupe_key("ACME ", "Backend Engineer - II (Urgent hiring)", "Bangalore India")
    assert a == b


def test_different_cities_are_different_jobs():
    assert dedupe_key("Acme", "Backend Engineer", "Pune") != dedupe_key("Acme", "Backend Engineer", "Delhi")
