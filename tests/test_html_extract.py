from app.extract.html import extract_html


def test_extract_html_links_tables():
    html = """
    <html><head><title>Test</title></head>
    <body>
      <a href="/docs/report">Report</a>
      <table><tr><td>Cell</td></tr></table>
    </body></html>
    """
    result = extract_html(html, "https://example.gov/base")
    assert result.title == "Test"
    assert any("Cell" in table for table in result.tables)
    assert "https://example.gov/docs/report" in result.links
