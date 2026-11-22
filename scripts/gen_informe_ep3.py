"""Genera docs/EP3_ISY0101_Informe.docx desde docs/INFORME_EP3.md.

Uso: .venv\\Scripts\\python.exe scripts/gen_informe_ep3.py
"""

import argparse
import re
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Cm, Pt, RGBColor

parser = argparse.ArgumentParser()
parser.add_argument("--md", default="INFORME_EP3.md")
parser.add_argument("--docx", default="EP3_ISY0101_Informe.docx")
parser.add_argument("--font", type=float, default=8.5)
parser.add_argument("--img-width", type=float, default=13.5)
args = parser.parse_args()

DOCS = Path(__file__).resolve().parent.parent / "docs"
MD = DOCS / args.md
SALIDA = DOCS / args.docx

doc = Document()
seccion = doc.sections[0]
seccion.top_margin = seccion.bottom_margin = Cm(1.2)
seccion.left_margin = seccion.right_margin = Cm(1.5)

estilo = doc.styles["Normal"]
estilo.font.name = "Calibri"
estilo.font.size = Pt(args.font)
estilo.paragraph_format.space_after = Pt(3)
estilo.paragraph_format.line_spacing = 1.0

AZUL = RGBColor(31, 56, 100)


def enriquecer(parrafo, texto):
    for parte in re.split(r"(\*\*[^*]+\*\*|`[^`]+`)", texto):
        if not parte:
            continue
        if parte.startswith("**") and parte.endswith("**"):
            parrafo.add_run(parte[2:-2]).bold = True
        elif parte.startswith("`") and parte.endswith("`"):
            parrafo.add_run(parte[1:-1]).font.name = "Consolas"
        else:
            parrafo.add_run(parte)


lineas = MD.read_text(encoding="utf-8").splitlines()
i = 0
en_referencias = False
while i < len(lineas):
    linea = lineas[i].strip()
    i += 1
    if not linea:
        continue
    if linea.startswith("```"):
        while i < len(lineas) and not lineas[i].strip().startswith("```"):
            i += 1
        i += 1
        continue
    if linea.startswith("# "):
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = p.add_run(linea[2:])
        r.bold = True
        r.font.size = Pt(15)
        r.font.color.rgb = AZUL
        continue
    if linea.startswith("## "):
        titulo = linea[3:]
        en_referencias = titulo == "Referencias"
        p = doc.add_paragraph()
        p.paragraph_format.space_before = Pt(7)
        r = p.add_run(titulo)
        r.bold = True
        r.font.size = Pt(11)
        r.font.color.rgb = AZUL
        continue
    m = re.match(r"!\[([^]]*)\]\(([^)]+)\)", linea)
    if m:
        archivo = DOCS / m.group(2)
        if archivo.exists():
            p = doc.add_paragraph()
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p.add_run().add_picture(str(archivo), width=Cm(args.img_width))
        continue
    if linea.startswith("|"):
        celdas = [c.strip() for c in linea.strip("|").split("|")]
        if all(re.fullmatch(r":?-{3,}:?", c) for c in celdas):
            continue
        es_encabezado = i < len(lineas) and lineas[i].strip().startswith("|")
        fila = doc.add_table(rows=1, cols=len(celdas)).rows[0]
        fila.cells[0].width = Cm(2.6)
        for celda, texto in zip(fila.cells, celdas):
            celda.text = ""
            enriquecer(celda.paragraphs[0], texto)
            for run in celda.paragraphs[0].runs:
                run.font.size = Pt(7.8)
                if es_encabezado:
                    run.bold = True
        doc.add_paragraph().paragraph_format.space_after = Pt(0)
        continue
    if linea.startswith("*") and linea.endswith("*") and not linea.startswith("**"):
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = p.add_run(linea.strip("*"))
        r.italic = True
        r.font.size = Pt(args.font)
        continue
    if re.match(r"^\d+\. ", linea):
        p = doc.add_paragraph(style="List Number")
        enriquecer(p, re.sub(r"^\d+\. ", "", linea))
        continue
    p = doc.add_paragraph()
    if en_referencias:
        p.paragraph_format.left_indent = Cm(0.8)
        p.paragraph_format.first_line_indent = Cm(-0.8)
        for run in p.runs:
            run.font.size = Pt(args.font)
    enriquecer(p, linea)

doc.save(SALIDA)
print(f"Generado {SALIDA}")
