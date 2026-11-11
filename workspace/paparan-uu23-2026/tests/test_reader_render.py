import build_reader_html as br


def test_sel_kosong_memakai_nbsp_mentah_tidak_di_escape():
    assert br.cell_html("") == "&nbsp;"
    assert br.cell_html("   ") == "&nbsp;"


def test_sel_berisi_di_escape_dan_diberi_penegasan():
    assert br.cell_html("A & B") == "A &amp; B"
    assert br.cell_html("**tebal**") == "<strong>tebal</strong>"


def test_render_tabel_memakai_nbsp_mentah():
    html_out, _ = br.render_markdownish("| | Arah |\n| :-- | :-- |\n| 1 | 2 |\n", "x")
    assert "&amp;nbsp;" not in html_out
    assert "&nbsp;" in html_out
