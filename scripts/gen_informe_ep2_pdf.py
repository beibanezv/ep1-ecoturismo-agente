"""Genera docs/EP2_ISY0101_Informe.pdf con el mismo contenido del DOCX.

Uso: uv run --with reportlab python scripts/gen_informe_ep2_pdf.py
"""
import sys
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import inch
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (BaseDocTemplate, Frame, HRFlowable, Image,
                                KeepTogether, LongTable, PageTemplate, Paragraph,
                                Spacer, TableStyle)

sys.path.insert(0, str(Path(__file__).resolve().parent))
from gen_informe_ep2 import (DOCS, META, REFERENCIAS, REPO, RESUMEN, SECCIONES,
                             SUBTITULO, TITULO)

PDF = DOCS / "EP2_ISY0101_Informe.pdf"
AZUL = colors.HexColor("#1F3864")
GRIS = colors.HexColor("#595959")
AZUL_CLARO = colors.HexColor("#EEF2F8")
BORDE = colors.HexColor("#B4C6E7")

for nombre, archivo in [
    ("SegoeUI", "segoeui.ttf"),
    ("SegoeUI-Bold", "segoeuib.ttf"),
    ("SegoeUI-Italic", "segoeuii.ttf"),
    ("SegoeUI-BoldItalic", "segoeuiz.ttf"),
]:
    pdfmetrics.registerFont(TTFont(nombre, f"C:/Windows/Fonts/{archivo}"))
pdfmetrics.registerFontFamily("SegoeUI", normal="SegoeUI", bold="SegoeUI-Bold",
                              italic="SegoeUI-Italic", boldItalic="SegoeUI-BoldItalic")

S = {
    "titulo": ParagraphStyle("titulo", fontName="SegoeUI-Bold", fontSize=16.5, leading=19,
                             textColor=AZUL, alignment=TA_CENTER, spaceAfter=2),
    "subtitulo": ParagraphStyle("subtitulo", fontName="SegoeUI", fontSize=10.2, leading=12,
                                textColor=GRIS, alignment=TA_CENTER, spaceAfter=1),
    "meta": ParagraphStyle("meta", fontName="SegoeUI", fontSize=8.6, leading=10.4,
                           alignment=TA_CENTER, spaceAfter=1),
    "repo": ParagraphStyle("repo", fontName="SegoeUI", fontSize=8.6, leading=10.4,
                           textColor=AZUL, alignment=TA_CENTER, spaceAfter=5),
    "resumen_t": ParagraphStyle("resumen_t", fontName="SegoeUI-Bold", fontSize=9.2,
                                leading=11, textColor=AZUL, spaceBefore=2, spaceAfter=1),
    "resumen": ParagraphStyle("resumen", fontName="SegoeUI-Italic", fontSize=9.0, leading=11.2,
                              alignment=TA_JUSTIFY, spaceAfter=2),
    "h1": ParagraphStyle("h1", fontName="SegoeUI-Bold", fontSize=11.5, leading=13.5,
                         textColor=AZUL, spaceBefore=7, spaceAfter=1),
    "p": ParagraphStyle("p", fontName="SegoeUI", fontSize=9.4, leading=11.6,
                        alignment=TA_JUSTIFY, spaceAfter=3),
    "caption": ParagraphStyle("caption", fontName="SegoeUI-Italic", fontSize=8.0, leading=9.6,
                              textColor=GRIS, alignment=TA_CENTER, spaceAfter=4),
    "celda": ParagraphStyle("celda", fontName="SegoeUI", fontSize=7.6, leading=9.0),
    "celda_b": ParagraphStyle("celda_b", fontName="SegoeUI-Bold", fontSize=7.6, leading=9.0,
                              textColor=colors.white),
    "ref": ParagraphStyle("ref", fontName="SegoeUI", fontSize=8.2, leading=9.8,
                          leftIndent=14, firstLineIndent=-14, spaceAfter=1.5),
}


def _tabla(spec):
    headers = [Paragraph(h, S["celda_b"]) for h in spec["headers"]]
    filas = [[Paragraph(str(v), S["celda"]) for v in fila] for fila in spec["rows"]]
    anchos = [w * inch for w in spec["widths"]]
    t = LongTable([headers] + filas, colWidths=anchos, repeatRows=1, splitByRow=1)
    estilo = [
        ("BACKGROUND", (0, 0), (-1, 0), AZUL),
        ("GRID", (0, 0), (-1, -1), 0.35, BORDE),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 3),
        ("RIGHTPADDING", (0, 0), (-1, -1), 3),
        ("TOPPADDING", (0, 0), (-1, -1), 2),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
    ]
    for i in range(1, len(filas) + 1):
        if i % 2 == 0:
            estilo.append(("BACKGROUND", (0, i), (-1, i), AZUL_CLARO))
    t.setStyle(TableStyle(estilo))
    if spec.get("caption"):
        cap = Paragraph(spec["caption"], ParagraphStyle(
            "tabla_caption", parent=S["caption"], alignment=0, spaceAfter=2))
        return KeepTogether([cap, t])
    return t


def _figura(nombre, caption):
    ruta = DOCS / nombre
    from PIL import Image as PILImage
    with PILImage.open(ruta) as im:
        w, h = im.size
    ancho = 6.9 * inch
    alto = ancho * h / w
    return KeepTogether([Image(str(ruta), width=ancho, height=alto),
                         Paragraph(caption, S["caption"])])


def _pie(canvas, doc):
    canvas.saveState()
    canvas.setFont("SegoeUI", 7.5)
    canvas.setFillColor(GRIS)
    canvas.drawCentredString(
        letter[0] / 2, 0.4 * inch,
        f"ISY0101 · EP2 · Agente de ecoturismo · Página {canvas.getPageNumber()}")
    canvas.restoreState()


def build():
    doc = BaseDocTemplate(str(PDF), pagesize=letter,
                          leftMargin=0.75 * inch, rightMargin=0.75 * inch,
                          topMargin=0.65 * inch, bottomMargin=0.65 * inch,
                          title="Informe EP2 — Agente de ecoturismo",
                          author="[Nombre 1] y [Nombre 2]")
    frame = Frame(doc.leftMargin, doc.bottomMargin, doc.width, doc.height, id="normal")
    doc.addPageTemplates([PageTemplate(id="pagina", frames=[frame], onPage=_pie)])

    story = [
        Paragraph(TITULO, S["titulo"]),
        Paragraph(SUBTITULO, S["subtitulo"]),
        Paragraph(META, S["meta"]),
        Paragraph(REPO, S["repo"]),
        Paragraph("Resumen", S["resumen_t"]),
        Paragraph(RESUMEN, S["resumen"]),
    ]
    for seccion in SECCIONES:
        story.append(Paragraph(seccion["titulo"], S["h1"]))
        story.append(HRFlowable(width="100%", thickness=0.6, color=AZUL,
                                spaceBefore=0, spaceAfter=3))
        for bloque in seccion["bloques"]:
            if bloque[0] == "p":
                story.append(Paragraph(bloque[1], S["p"]))
            elif bloque[0] == "figura":
                story.append(_figura(bloque[1], bloque[2]))
            elif bloque[0] == "tabla":
                story.append(_tabla(bloque[1]))
                story.append(Spacer(1, 2))

    story.append(Paragraph("Referencias", S["h1"]))
    story.append(HRFlowable(width="100%", thickness=0.6, color=AZUL,
                            spaceBefore=0, spaceAfter=3))
    for ref in REFERENCIAS:
        story.append(Paragraph(ref, S["ref"]))

    doc.build(story)
    print("OK:", PDF)


if __name__ == "__main__":
    build()
