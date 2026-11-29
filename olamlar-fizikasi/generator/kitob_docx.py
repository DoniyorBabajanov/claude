"""Kitobning Word fayliga rasmlarni joylash.

Foydalanish: python3 kitob_docx.py <ochilgan_docx_papkasi> <chiqish.docx> [vektor|blender]

Har bir «RASM X.Y: ...» o'rinbosar paragrafi ustiga rasm (haqiqiy o'lchamda,
300 dpi PNG) qo'yiladi; o'rinbosarning punktir ramkasi olib tashlanadi, izoh
matni o'zgarmaydi. 2.1 — muallif qarori bilan ChatGPT (fotorealistik) varianti.
"""
import os
import re
import shutil
import subprocess
import sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
EMU_PER_MM = 36000


def svg_size_mm(svg_path):
    head = open(svg_path, encoding="utf-8").read(2000)
    w = float(re.search(r'width="([\d.]+)mm"', head).group(1))
    h = float(re.search(r'height="([\d.]+)mm"', head).group(1))
    return w, h


def sources(num, variant):
    """(png, svg) — 2.1 uchun ChatGPT varianti, qolganlari tanlangan to'plamdan."""
    name = f"rasm_{num.replace('.', '-')}"
    gpt = os.path.join(ROOT, "chatgpt")
    if os.path.exists(os.path.join(gpt, "png", name + ".png")):
        return os.path.join(gpt, "png", name + ".png"), os.path.join(gpt, "svg", name + ".svg")
    base = os.path.join(ROOT, "blender") if variant == "blender" else ROOT
    return os.path.join(base, "png", name + ".png"), os.path.join(base, "svg", name + ".svg")


def image_par(rid, pid, num, cx, cy):
    return (
        '<w:p><w:pPr><w:keepNext/><w:spacing w:before="240" w:after="80"/><w:jc w:val="center"/></w:pPr>'
        '<w:r><w:drawing><wp:inline distT="0" distB="0" distL="0" distR="0">'
        f'<wp:extent cx="{cx}" cy="{cy}"/><wp:effectExtent l="0" t="0" r="0" b="0"/>'
        f'<wp:docPr id="{pid}" name="Rasm {num}" descr="Rasm {num}"/>'
        '<wp:cNvGraphicFramePr><a:graphicFrameLocks xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
        'noChangeAspect="1"/></wp:cNvGraphicFramePr>'
        '<a:graphic xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main">'
        '<a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/picture">'
        '<pic:pic xmlns:pic="http://schemas.openxmlformats.org/drawingml/2006/picture">'
        f'<pic:nvPicPr><pic:cNvPr id="{pid}" name="rasm_{num.replace(".", "-")}.png"/><pic:cNvPicPr/></pic:nvPicPr>'
        f'<pic:blipFill><a:blip r:embed="{rid}"/><a:stretch><a:fillRect/></a:stretch></pic:blipFill>'
        f'<pic:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="{cx}" cy="{cy}"/></a:xfrm>'
        '<a:prstGeom prst="rect"><a:avLst/></a:prstGeom></pic:spPr></pic:pic>'
        '</a:graphicData></a:graphic></wp:inline></w:drawing></w:r></w:p>')


def main(src_dir, out_docx, variant):
    work = out_docx + ".dir"
    if os.path.exists(work):
        shutil.rmtree(work)
    shutil.copytree(src_dir, work)
    doc_p = os.path.join(work, "word", "document.xml")
    rel_p = os.path.join(work, "word", "_rels", "document.xml.rels")
    x = open(doc_p, encoding="utf-8").read()
    rels = open(rel_p, encoding="utf-8").read()
    os.makedirs(os.path.join(work, "word", "media"), exist_ok=True)
    # matn eni (sectPr dan): rasm undan keng bo'lmasin
    pg = re.findall(r'<w:pgSz w:w="(\d+)"', x)[-1]
    ml = re.findall(r'<w:pgMar [^>]*w:right="(\d+)"[^>]*w:left="(\d+)"', x)[-1]
    text_w_mm = (int(pg) - int(ml[0]) - int(ml[1])) / 1440 * 25.4
    done = []

    def repl(m):
        p = m.group(0)
        t = "".join(re.findall(r"<w:t[^>]*>([^<]*)</w:t>", p))
        mm = re.match(r"\s*RASM (\d\.\d):", t)
        if not mm:
            return p
        num = mm.group(1)
        png, svg = sources(num, variant)
        if not os.path.exists(png):
            print("YO'Q:", png)
            return p
        w_mm, h_mm = svg_size_mm(svg)
        if w_mm > text_w_mm + 0.01:
            h_mm *= text_w_mm / w_mm
            w_mm = text_w_mm
        k = len(done) + 1
        rid = f"rIdRasm{k}"
        media = f"rasm_{num.replace('.', '-')}.png"
        shutil.copy(png, os.path.join(work, "word", "media", media))
        nonlocal_rels.append(f'<Relationship Id="{rid}" Type="http://schemas.openxmlformats.org/officeDocument/2006/'
                             f'relationships/image" Target="media/{media}"/>')
        # o'rinbosar ramkasini olib tashlab, izohni rasm ostiga yopishtiramiz
        cap = re.sub(r"<w:pBdr>.*?</w:pBdr>", "", p, flags=re.S)
        cap = cap.replace('<w:spacing w:after="200" w:before="200"/>', '<w:spacing w:after="280" w:before="0"/>')
        done.append((num, round(w_mm, 1), round(h_mm, 1), os.path.relpath(png, ROOT)))
        return image_par(rid, 900 + k, num, int(w_mm * EMU_PER_MM), int(h_mm * EMU_PER_MM)) + cap

    nonlocal_rels = []
    x = re.sub(r"<w:p[ >].*?</w:p>", repl, x, flags=re.S)
    rels = rels.replace("</Relationships>", "".join(nonlocal_rels) + "</Relationships>")
    open(doc_p, "w", encoding="utf-8").write(x)
    open(rel_p, "w", encoding="utf-8").write(rels)
    if os.path.exists(out_docx):
        os.remove(out_docx)
    subprocess.run(["zip", "-XrDyq", os.path.abspath(out_docx), "."], cwd=work, check=True)
    subprocess.run(["zip", "-dq", os.path.abspath(out_docx), "*/"], check=False)
    shutil.rmtree(work)
    for d in done:
        print("Rasm %s  %5.1f x %5.1f mm  <- %s" % d)
    print(len(done), "ta rasm joylandi ->", out_docx)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else "vektor")
