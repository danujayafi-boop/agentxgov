from app.extract.dates import extract_dates_from_html


def test_extract_dates_from_meta():
    html = """
    <html><head>
      <meta property="article:published_time" content="2024-01-15" />
      <meta property="article:modified_time" content="2024-01-20" />
    </head><body></body></html>
    """
    result = extract_dates_from_html(html)
    assert result.published_at.startswith("2024-01-15")
    assert result.updated_at.startswith("2024-01-20")
