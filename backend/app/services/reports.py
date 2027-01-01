import re
from io import BytesIO
from pathlib import Path
from typing import Literal
from xml.sax.saxutils import escape

from fastapi import APIRouter, Response
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Image, Paragraph, SimpleDocTemplate, Spacer, Table

from app.api.auth import Me
from app.core.db import DB, check, get, one
from app.models import File, Invoice
from app.schemas import ID
from app.services.jobs import access, detail
from app.services.storage import read, save

router = APIRouter()
assets = Path(__file__).resolve().parents[1] / "assets"
for name, file in [
    ("Sans", "NotoSans-Regular"),
    ("Strong", "NotoSans-Bold"),
    ("Kannada", "NotoSansKannada-Regular"),
    ("Hindi", "NotoSansDevanagari-Regular"),
]:
    pdfmetrics.registerFont(TTFont(name, str(assets / (file + ".ttf"))))


def rich(text):
    content = escape(str(text))
    for name, pattern in [
        ("Kannada", r"[\u0c80-\u0cff\u200c\u200d]+"),
        ("Hindi", r"[\u0900-\u097f\u200c\u200d]+"),
    ]:
        content = re.sub(pattern, lambda m: f'<font name="{name}">{m.group(0)}</font>', content)
    return content


def pdf(d, kind, images=None):
    buf = BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=44,
        rightMargin=44,
        topMargin=48,
        bottomMargin=44,
        title="FixSure " + kind,
    )
    elements = []

    def line(text, size=11, bold=False, color="#122745"):
        elements.append(
            Paragraph(
                rich(text),
                ParagraphStyle(
                    "body",
                    fontName="Strong" if bold else "Sans",
                    shaping=True,
                    fontSize=size,
                    textColor=color,
                    leading=size * 1.42,
                    spaceAfter=6,
                ),
            )
        )

    def title(text):
        elements.append(Spacer(1, 12))
        line(text, 13, True, "#145AE7")

    rep = d["repair"]
    invoice = d["invoice"]
    q = next(q for q in d["quotes"] if q["status"] == "approved")
    line("FixSure", 22, True, "#145AE7")
    line("Service report" if kind == "report" else "Repair invoice", 19, True)
    line("Invoice " + invoice["id"])
    line("Booking " + d["id"])
    line(rep["finished"].strftime("%d %B %Y, %H:%M UTC") + "   /   " + rep["technician_name"])
    title("Appliance")
    line(" · ".join(d["device"].values()))
    if kind == "report":
        for k, text in [
            ("Reported issue", d["problem"]),
            ("Diagnosis", rep["diagnosis"]),
            ("Work performed", rep["work"]),
            ("Warranty", rep["warranty"]["terms"]),
        ]:
            title(k)
            line(text)
        if rep["warranty"]["until"]:
            line("Until " + str(rep["warranty"]["until"]))
        for i in rep["parts"]:
            line(
                f"{i['name']} · {i['brand'] or 'Brand unrecorded'} · {i['identifier'] or 'No identifier supplied'}"
            )
        if images:
            title("Repair photos")
            cells = []
            for raw in images:
                img = Image(BytesIO(raw))
                img._restrictSize(225, 150)
                cells.append(img)
            elements.append(
                Table(
                    [["Before", "After"], cells],
                    colWidths=[245, 245],
                    style=[
                        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                        ("TEXTCOLOR", (0, 0), (-1, 0), "#122745"),
                    ],
                )
            )
    title("Approved charges in INR")
    for name, amt in [
        ("Inspection", q["inspection"]),
        ("Labour", q["labour"]),
        ("Additional", q["additional"]),
    ] + [(i["name"] + " x " + str(i["quantity"]), i["quantity"] * i["price"]) for i in q["items"]]:
        line(f"{name}   /   {amt / 100:,.2f}")
    if q["explanation"]:
        line(q["explanation"])
    line(f"Total     INR {invoice['amount'] / 100:,.2f}", 15, True)
    title("Digital Repair Passport")
    line(
        "Check your passport for photos, payment status and customer confirmation. This document is not proof of payment."
    )
    doc.build(elements)
    return buf.getvalue()


@router.get("/bookings/{id}/pdf/{kind}")
def document(id: ID, kind: Literal["report", "invoice"], me: Me, db: DB):
    b, r = access(db, me, id, True)
    inv = one(db, Invoice, booking_id=id)
    check(inv, "Repair not completed", 409)
    key = "file_id" if kind == "invoice" else "report_id"
    if getattr(inv, key):
        raw = read(get(db, File, getattr(inv, key)))
    else:
        record = detail(db, b, r, me)
        photos = {p["stage"]: p["file_id"] for p in record["repair"]["photos"]}
        images = (
            [read(get(db, File, photos[stage])) for stage in ("before", "after")]
            if kind == "report"
            else None
        )
        raw = pdf(record, kind, images)
        setattr(inv, key, save(db, r.customer_id, raw, "application/pdf", kind))
    return Response(
        raw,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="FixSure-{kind}-{id[:8]}.pdf"'},
    )
