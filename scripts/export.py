"""docs/buy-zones.md 로 같은 이름의 PDF와 워드 파일을 만든다.

  pip install markdown pypandoc_binary python-docx
  python -X utf8 scripts/export.py

PDF는 크롬(또는 엣지)으로 인쇄한다. 자동으로 못 찾으면 환경변수 CHROME 에 실행 파일 경로를 넣는다.
"""
from pathlib import Path
import os, re, shutil, subprocess, tempfile
import docx, markdown, pypandoc
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

DOCS = Path(__file__).resolve().parents[1] / "docs"; SRC = DOCS / "buy-zones.md"; FONT = "맑은 고딕"
REPO = "https://github.com/CHO-kr/semiconductor-buy-zones/blob/main/"
md = SRC.read_text(encoding="utf8"); title = md.splitlines()[0].lstrip("# ")
md = re.sub(r"\]\((?!https?:|#|charts/)([^)]+)\)", lambda m: "](" + REPO + ("docs/" + m[1]).replace("docs/../", "") + ")", md)  # 파일 밖에서는 저장소 주소로 연다

CSS = """@page{size:A4;margin:16mm 15mm 17mm;@bottom-center{content:counter(page) " / " counter(pages);font:8pt 'Malgun Gothic';color:#777}}
body{font:9.6pt/1.65 Pretendard,'Noto Sans KR','Malgun Gothic','Apple SD Gothic Neo',sans-serif;color:#1a1a19;margin:0;word-break:keep-all;overflow-wrap:anywhere}
h1{font-size:19pt;margin:0 0 2mm}h2{font-size:14pt;margin:8mm 0 2mm}h3{font-size:11.5pt;margin:6mm 0 1.5mm}h1,h2,h3{line-height:1.35;break-after:avoid}p{margin:0 0 2.6mm}a{color:#1f5fae;text-decoration:none}
blockquote{margin:3mm 0;padding:1mm 4mm;border-left:3px solid #c3c2b7;color:#52514e}blockquote p{margin:0}ul{margin:0 0 3mm;padding-left:5mm}li{margin-bottom:1.4mm}sub{font-size:8pt;color:#52514e;vertical-align:baseline}
table{border-collapse:collapse;width:100%;margin:2mm 0 4mm;font-size:8.2pt;line-height:1.5}th,td{border:1px solid #d9d8d0;padding:1.3mm 1.8mm;text-align:left;vertical-align:top}th{background:#f0f0ea}thead{display:table-header-group}td:first-child{min-width:17mm}.n{white-space:nowrap}tr{break-inside:avoid}img{width:100%;display:block;margin:2mm 0;break-inside:avoid}"""

def pdf():
    body = markdown.markdown(md.replace(r"\~", "~"), extensions=["tables", "sane_lists"])
    body = re.sub(r"<td>((?:<strong>)?[$\d,.~원%배+\-]+(?:</strong>)?)</td>", r'<td class="n">\1</td>', body)  # 숫자만 있는 칸은 줄을 나누지 않는다
    chrome = os.environ.get("CHROME") or next((p for p in (*(str(Path(os.environ.get(v, "")) / q) for v in ("ProgramFiles", "ProgramFiles(x86)") for q in ("Google/Chrome/Application/chrome.exe", "Microsoft/Edge/Application/msedge.exe")),
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome", shutil.which("google-chrome"), shutil.which("chromium")) if p and Path(p).exists()), None)
    if not chrome: raise SystemExit("크롬을 찾지 못했다. 환경변수 CHROME 에 경로를 넣는다.")
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as t:
        shutil.copytree(DOCS / "charts", Path(t) / "charts"); h = Path(t) / "doc.html"
        h.write_text(f'<!doctype html><html lang="ko"><meta charset="utf-8"><title>{title}</title><style>{CSS}</style>{body}</html>', encoding="utf8")
        subprocess.run([chrome, "--headless=new", "--disable-gpu", f"--user-data-dir={t}/profile", "--no-pdf-header-footer", f"--print-to-pdf={SRC.with_suffix('.pdf')}", h.as_uri()], check=True, capture_output=True, timeout=180)

def word():
    out = SRC.with_suffix(".docx"); text = re.sub(r"</?sub>", "", md.split("\n", 1)[1])
    pypandoc.convert_text(text, "docx", format="markdown-implicit_figures+pipe_tables-subscript-strikeout-yaml_metadata_block-tex_math_dollars+lists_without_preceding_blankline+autolink_bare_uris", outputfile=str(out), extra_args=[f"--resource-path={DOCS}", f"--metadata=title:{title}", "--metadata=lang:ko-KR"])
    d = docx.Document(out); sec = d.sections[0]; sec.page_width, sec.page_height = Cm(21), Cm(29.7); sec.left_margin = sec.right_margin = Cm(1.8); sec.top_margin = sec.bottom_margin = Cm(1.8); wide = sec.page_width - sec.left_margin - sec.right_margin
    for s in d.styles:
        if s.type not in (1, 2): continue
        f = s.element.get_or_add_rPr().get_or_add_rFonts()
        for k in list(f.attrib): del f.attrib[k]
        for k in ("ascii", "hAnsi", "eastAsia", "cs"): f.set(qn("w:" + k), FONT)
    for n, z in (("Normal", 10), ("Body Text", 10), ("First Paragraph", 10), ("Compact", 9.5), ("Title", 20), ("Heading 1", 18), ("Heading 2", 15), ("Heading 3", 12)):
        if n in [s.name for s in d.styles]:
            s = d.styles[n]; s.font.size = Pt(z)
            if n == "Title" or n.startswith("Heading"): s.font.color.rgb = RGBColor(0x1A, 0x1A, 0x19); s.font.bold = True
    for p in d.element.body.iter(qn("w:p")):  # 한글과 숫자 사이에 워드가 넣는 빈칸을 끈다
        for tag in ("w:autoSpaceDE", "w:autoSpaceDN"): e = OxmlElement(tag); e.set(qn("w:val"), "0"); p.get_or_add_pPr().append(e)
    for p in d.paragraphs:
        if p.style.name == "Title": p.alignment = 0
        if p.style.name.startswith("Heading"): p.paragraph_format.space_before = Pt(16 if p.style.name == "Heading 2" else 11)
    for g in d.inline_shapes: g.height = int(g.height * wide / g.width); g.width = wide
    for t in d.tables:
        t.alignment = WD_TABLE_ALIGNMENT.CENTER; t.autofit = False; n = len(t.columns); pr = t._tbl.tblPr
        for tag in ("w:tblBorders", "w:tblW", "w:tblLayout"):
            for e in pr.findall(qn(tag)): pr.remove(e)
        b = OxmlElement("w:tblBorders")
        for k in ("top", "left", "bottom", "right", "insideH", "insideV"): e = OxmlElement("w:" + k); [e.set(qn("w:" + a), v) for a, v in (("val", "single"), ("sz", "4"), ("color", "D9D8D0"))]; b.append(e)
        pr.append(b)
        # 칸 너비는 글자 수에 맞춘다. 짧은 칸도 읽을 수 있게 최솟값을 둔다
        size = lambda s: sum(1.8 if ord(c) > 0x2E80 else 1 for c in s); w = [min(46, max(9, max(size(x) for x in (r.cells[i].text for r in t.rows)))) for i in range(n)]; w = [int(wide * x / sum(w)) for x in w]
        for i, col in enumerate(t._tbl.tblGrid.findall(qn("w:gridCol"))): col.set(qn("w:w"), str(int(w[i] / 635)))
        for j, r in enumerate(t.rows):
            cant = OxmlElement("w:cantSplit"); r._tr.get_or_add_trPr().append(cant)
            for i, c in enumerate(r.cells):
                c.width = w[i]
                for p in c.paragraphs:
                    p.paragraph_format.space_after = p.paragraph_format.space_before = Pt(2)
                    for x in p._p.iter(qn("w:r")):  # 링크 안의 글자까지 같은 크기로
                        z = x.get_or_add_rPr(); e = z.get_or_add_sz(); e.set(qn("w:val"), "17")
                        if j == 0: z.get_or_add_b()
                if j == 0: e = OxmlElement("w:shd"); [e.set(qn("w:" + a), v) for a, v in (("val", "clear"), ("color", "auto"), ("fill", "F0F0EA"))]; c._tc.get_or_add_tcPr().append(e)
    cp = d.core_properties; cp.title, cp.author, cp.last_modified_by, cp.comments = title, "", "", ""; d.save(out)

pdf(); word(); print("만듦:", SRC.with_suffix(".pdf").name, SRC.with_suffix(".docx").name)
