"""
Extract structured inventory of SRS FR1-FR27, NFR1-NFR7, Report Tables & Figures,
and Paper Tables I-IX, Figures 1-5, Equations 1-5, Algorithm 1, and References
using built-in zipfile + ElementTree for DOCX and available PDF library.
"""
import json
import re
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path

SUB_DIR = Path("AKASIC_PHASE_6/submission_extracted/1RV24CS227,1RV24CS226,1RV24CS208")
OUT = Path("AKASIC_PHASE_6/evidence/submission_claims_extracted.json")
W_NS = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


def read_docx_xml(path: Path):
    with zipfile.ZipFile(path, "r") as z:
        root = ET.fromstring(z.read("word/document.xml"))
    body = root.find(f"{W_NS}body")
    paras = []
    for p in root.iter(f"{W_NS}p"):
        txt = "".join(t.text or "" for t in p.iter(f"{W_NS}t")).strip()
        if txt:
            paras.append(txt)
    tables = []
    for tbl in root.iter(f"{W_NS}tbl"):
        rows = []
        for tr in tbl.iter(f"{W_NS}tr"):
            cells = []
            for tc in tr.iter(f"{W_NS}tc"):
                ct = " ".join("".join(t.text or "" for t in p.iter(f"{W_NS}t")).strip() for p in tc.iter(f"{W_NS}p")).strip()
                cells.append(ct)
            rows.append(cells)
        tables.append(rows)
    return paras, tables


def extract_srs():
    _, tables = read_docx_xml(SUB_DIR / "Akasic_SRS (1).docx")
    frs, nfrs = [], []
    for t_idx, rows in enumerate(tables):
        for cells in rows:
            if not cells:
                continue
            first = cells[0].strip()
            if re.match(r"^FR[- ]?\d+$", first, re.I):
                frs.append({"table": t_idx, "id": first, "cells": cells})
            elif re.match(r"^NFR[- ]?\d+$", first, re.I):
                nfrs.append({"table": t_idx, "id": first, "cells": cells})
    return {"fr_count": len(frs), "frs": frs, "nfr_count": len(nfrs), "nfrs": nfrs}


def extract_report():
    paras, tables = read_docx_xml(SUB_DIR / "Akasic_Hybrid_Report.docx")
    table_captions = [p[:220] for p in paras if re.match(r"^Table\s+\d+", p, re.I)]
    fig_captions = [p[:220] for p in paras if re.match(r"^(Figure|Fig\.?)\s+\d+", p, re.I)]
    return {"total_tables": len(tables), "table_captions": table_captions, "figure_captions": fig_captions}


def extract_paper():
    pdf_path = SUB_DIR / "DBMS_paper_Revised_final.pdf"
    full_text = ""
    reader_used = None
    for modname in ("fitz", "pypdf", "PyPDF2", "pdfplumber"):
        try:
            if modname == "fitz":
                import fitz
                doc = fitz.open(pdf_path)
                full_text = "\n".join(p.get_text("text") for p in doc)
                reader_used = "fitz"
                break
            elif modname in ("pypdf", "PyPDF2"):
                mod = __import__(modname)
                r = mod.PdfReader(str(pdf_path))
                full_text = "\n".join((p.extract_text() or "") for p in r.pages)
                reader_used = modname
                break
            elif modname == "pdfplumber":
                import pdfplumber
                with pdfplumber.open(pdf_path) as pdf:
                    full_text = "\n".join((p.extract_text() or "") for p in pdf.pages)
                reader_used = "pdfplumber"
                break
        except Exception:
            continue

    tables = re.findall(r"(TABLE\s+[IVXLC]+[^\n]*)", full_text)
    figs = re.findall(r"(Fig\.?\s+\d+[^\n]*)", full_text)
    algos = re.findall(r"(Algorithm\s+\d+[^\n]*)", full_text)
    refs = []
    m = re.search(r"REFERENCES\s*(.*)", full_text, re.S | re.I)
    if m:
        refs = [r.strip().replace("\n", " ")[:220] for r in re.findall(r"(\[\d+\][^\[]+)", m.group(1))]
    return {
        "reader_used": reader_used,
        "text_len": len(full_text),
        "tables": [t[:180] for t in tables],
        "figures": [f[:180] for f in figs],
        "algorithms": algos,
        "references": refs,
    }


def main():
    out = {"srs": extract_srs(), "report": extract_report(), "paper": extract_paper()}
    OUT.write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(f"Wrote {OUT} | FRs={out['srs']['fr_count']} NFRs={out['srs']['nfr_count']} "
          f"ReportTbls={out['report']['total_tables']} TblCaps={len(out['report']['table_captions'])} "
          f"FigCaps={len(out['report']['figure_captions'])} PaperReader={out['paper']['reader_used']} "
          f"PaperRefs={len(out['paper']['references'])}")


if __name__ == "__main__":
    main()
