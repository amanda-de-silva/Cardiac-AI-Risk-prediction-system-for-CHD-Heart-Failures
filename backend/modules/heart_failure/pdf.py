"""
Heart Failure PDF report builder — fully rewritten with safe width math.
"""

from io import BytesIO


def build_hf_pdf(patient_id, doctor_name, doctor_comment,
                 form_data, prediction_result, report_date):
    from reportlab.lib.pagesizes import A4
    from reportlab.lib import colors
    from reportlab.lib.units import mm
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
    from reportlab.platypus import (
        SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
    )
    from reportlab.graphics.shapes import Drawing, Rect, String
    from reportlab.graphics import renderPDF

    # ── Safe value extraction ────────────────────────────────
    risk_level  = str(prediction_result.get("risk_level") or "Unknown")
    probability = float(prediction_result.get("probability") or 0)
    prediction  = int(prediction_result.get("prediction") or 0)
    top_factors = prediction_result.get("topFactors") or []
    risk_pct    = probability * 100

    # ── Colours ──────────────────────────────────────────────
    if risk_level in ("High", "Very High"):
        RISK_COL = colors.HexColor("#b71c1c")
        RISK_BG  = colors.HexColor("#ffebee")
    elif risk_level == "Moderate":
        RISK_COL = colors.HexColor("#e65100")
        RISK_BG  = colors.HexColor("#fff3e0")
    else:
        RISK_COL = colors.HexColor("#1b5e20")
        RISK_BG  = colors.HexColor("#e8f5e9")

    NAVY     = colors.HexColor("#0d47a1")
    GREY_BG  = colors.HexColor("#f5f5f5")
    DARK_TXT = colors.HexColor("#212121")
    MID_TXT  = colors.HexColor("#555555")
    WHITE    = colors.white

    # ── Document ─────────────────────────────────────────────
    buf = BytesIO()
    doc = SimpleDocTemplate(
        buf, pagesize=A4,
        leftMargin=15*mm, rightMargin=15*mm,
        topMargin=12*mm,  bottomMargin=12*mm,
        title="Heart Failure Risk Clinical Report"
    )
    W = A4[0] - 30*mm   # 510.2 pt usable width
    story = []
    styles = getSampleStyleSheet()

    def S(name, parent="Normal", **kw):
        return ParagraphStyle(name, parent=styles[parent], **kw)

    S_title = S("ht",  "Title",    fontSize=19, textColor=WHITE,    alignment=TA_CENTER)
    S_sub   = S("hsu", "Normal",   fontSize=10, textColor=colors.HexColor("#90caf9"), alignment=TA_CENTER)
    S_h2    = S("hh2", "Heading2", fontSize=12, textColor=NAVY,     spaceBefore=8, spaceAfter=3)
    S_body  = S("hb",  "Normal",   fontSize=9,  textColor=DARK_TXT, leading=14)
    S_bodyB = S("hbb", "Normal",   fontSize=9,  textColor=DARK_TXT, leading=14, fontName="Helvetica-Bold")
    S_small = S("hsm", "Normal",   fontSize=8,  textColor=MID_TXT,  leading=12)
    S_disc  = S("hd",  "Normal",   fontSize=8,  textColor=colors.HexColor("#eceff1"), leading=13, alignment=TA_CENTER)
    S_risk  = S("hrk", "Normal",   fontSize=30, textColor=RISK_COL, fontName="Helvetica-Bold", alignment=TA_CENTER)
    S_label = S("hlb", "Normal",   fontSize=8,  textColor=MID_TXT,  alignment=TA_CENTER)

    # ── 1. Header ────────────────────────────────────────────
    hdr = Table([
        [Paragraph("HEART FAILURE RISK PREDICTION — CLINICAL REPORT", S_title)],
        [Paragraph("XGBoost Model  |  SHAP Explainability  |  Clinical Decision Support", S_sub)],
    ], colWidths=[W])
    hdr.setStyle(TableStyle([
        ("BACKGROUND",    (0,0),(-1,-1), NAVY),
        ("TOPPADDING",    (0,0),(-1,-1), 10),
        ("BOTTOMPADDING", (0,0),(-1,-1), 10),
        ("LEFTPADDING",   (0,0),(-1,-1), 12),
        ("RIGHTPADDING",  (0,0),(-1,-1), 12),
    ]))
    story += [hdr, Spacer(1, 4*mm)]

    # ── 2. Meta row ──────────────────────────────────────────
    meta = Table([[
        Paragraph(f"<b>Patient ID:</b>  {patient_id or '—'}", S_body),
        Paragraph(f"<b>Doctor:</b>  {doctor_name or 'Not specified'}", S_body),
        Paragraph(f"<b>Report Date:</b>  {report_date}", S_body),
    ]], colWidths=[W*0.28, W*0.38, W*0.34])
    meta.setStyle(TableStyle([
        ("BACKGROUND",    (0,0),(-1,-1), GREY_BG),
        ("BOX",           (0,0),(-1,-1), 0.5, colors.HexColor("#e0e0e0")),
        ("TOPPADDING",    (0,0),(-1,-1), 6),
        ("BOTTOMPADDING", (0,0),(-1,-1), 6),
        ("LEFTPADDING",   (0,0),(-1,-1), 10),
        ("RIGHTPADDING",  (0,0),(-1,-1), 6),
    ]))
    story += [meta, Spacer(1, 3*mm)]

    # ── 3. Doctor comment ────────────────────────────────────
    if doctor_comment and doctor_comment.strip():
        story.append(Paragraph("DOCTOR'S COMMENT", S_h2))
        cmt = Table([[Paragraph(f"<i>{doctor_comment}</i>", S_body)]], colWidths=[W])
        cmt.setStyle(TableStyle([
            ("BACKGROUND",    (0,0),(-1,-1), colors.HexColor("#fffde7")),
            ("BOX",           (0,0),(-1,-1), 1.2, colors.HexColor("#f9a825")),
            ("LEFTPADDING",   (0,0),(-1,-1), 10),
            ("RIGHTPADDING",  (0,0),(-1,-1), 10),
            ("TOPPADDING",    (0,0),(-1,-1), 8),
            ("BOTTOMPADDING", (0,0),(-1,-1), 8),
        ]))
        story += [cmt, Spacer(1, 4*mm)]

    # ── 4. Prediction result ─────────────────────────────────
    story.append(Paragraph("PREDICTION RESULT", S_h2))

    # Left card: diagnosis
    diag_label = "DEATH EVENT LIKELY" if prediction == 1 else "NO DEATH EVENT"
    diag_card = Table([

        [Paragraph(f"{round(risk_pct, 1)}%", S_risk)],
        [Paragraph(f"Risk Level: <b>{risk_level}</b>",
                   S("hrl2", fontSize=11, textColor=RISK_COL, alignment=TA_CENTER))],
    ], colWidths=[W * 0.42])
    diag_card.setStyle(TableStyle([
        ("BACKGROUND",    (0,0),(-1,-1), RISK_BG),
        ("BOX",           (0,0),(-1,-1), 1.5, RISK_COL),
        ("ALIGN",         (0,0),(-1,-1), "CENTER"),
        ("TOPPADDING",    (0,0),(-1,-1), 8),
        ("BOTTOMPADDING", (0,0),(-1,-1), 8),
        ("LEFTPADDING",   (0,0),(-1,-1), 6),
        ("RIGHTPADDING",  (0,0),(-1,-1), 6),
    ]))

    # Right card: stats table — two columns that fit inside W*0.52
    stage_num  = {"Low":1,"Moderate":2,"High":3,"Very High":4}.get(risk_level, 1)
    RIGHT_W    = W * 0.52          # total right-card width
    RPAD       = 6                 # cell padding
    RCOL2      = 90                # right value column
    RCOL1      = RIGHT_W - RCOL2  # label column — always positive

    stats_rows = [
        ("Mortality Probability", f"{round(risk_pct, 1)}%"),
        ("Risk Stage",            str(stage_num)),
        ("Clinical Decision",     "At Risk" if prediction == 1 else "Stable"),
        ("AI Model",              "XGBoost + SHAP"),
    ]
    stats_card = Table(
        [[Paragraph(r[0], S_small),
          Paragraph(f"<b>{r[1]}</b>",
                    S(f"hpi{i}", fontSize=9, textColor=NAVY, fontName="Helvetica-Bold"))]
         for i, r in enumerate(stats_rows)],
        colWidths=[RCOL1, RCOL2]
    )
    stats_card.setStyle(TableStyle([
        ("BACKGROUND",    (0,0),(-1,-1), GREY_BG),
        ("BOX",           (0,0),(-1,-1), 0.5, colors.HexColor("#e0e0e0")),
        ("ROWBACKGROUNDS",(0,0),(-1,-1), [WHITE, GREY_BG]),
        ("TOPPADDING",    (0,0),(-1,-1), 5),
        ("BOTTOMPADDING", (0,0),(-1,-1), 5),
        ("LEFTPADDING",   (0,0),(-1,-1), RPAD),
        ("RIGHTPADDING",  (0,0),(-1,-1), RPAD),
    ]))

    GAP = W - W*0.42 - W*0.52   # remaining gap between cards
    result_row = Table(
        [[diag_card, Spacer(GAP, 1), stats_card]],
        colWidths=[W*0.42, GAP, W*0.52]
    )
    result_row.setStyle(TableStyle([("VALIGN",(0,0),(-1,-1),"TOP")]))
    story += [result_row, Spacer(1, 5*mm)]

    # ── 5. Patient data summary ──────────────────────────────
    story.append(Paragraph("PATIENT CLINICAL DATA SUMMARY", S_h2))

    def safe(val, suffix=""):
        return f"{val}{suffix}" if val is not None else "—"

    SC = W / 4
    data_rows = [
        ["Age",               safe(form_data.get("age"), " yrs"),
         "Sex",               "Male" if str(form_data.get("sex") or "")=="1" else "Female"],
        ["Ejection Fraction", safe(form_data.get("ejection_fraction"), "%"),
         "Serum Creatinine",  safe(form_data.get("serum_creatinine"), " mg/dL")],
        ["Serum Sodium",      safe(form_data.get("serum_sodium"), " mEq/L"),
         "Platelets",         safe(form_data.get("platelets"), " k/mL")],
        ["CPK",               safe(form_data.get("creatinine_phosphokinase"), " mcg/L"),
         "Anaemia",           "Yes" if str(form_data.get("anaemia") or "")=="1" else "No"],
        ["Diabetes",          "Yes" if str(form_data.get("diabetes") or "")=="1" else "No",
         "High BP",           "Yes" if str(form_data.get("high_blood_pressure") or "")=="1" else "No"],
    ]
    summary_tbl = Table(
        [[Paragraph(r[0],S_bodyB), Paragraph(r[1],S_body),
          Paragraph(r[2],S_bodyB), Paragraph(r[3],S_body)]
         for r in data_rows],
        colWidths=[SC]*4
    )
    summary_tbl.setStyle(TableStyle([
        ("ROWBACKGROUNDS", (0,0),(-1,-1), [WHITE, GREY_BG]),
        ("BOX",            (0,0),(-1,-1), 0.5, colors.HexColor("#e0e0e0")),
        ("INNERGRID",      (0,0),(-1,-1), 0.3, colors.HexColor("#e0e0e0")),
        ("TOPPADDING",     (0,0),(-1,-1), 5),
        ("BOTTOMPADDING",  (0,0),(-1,-1), 5),
        ("LEFTPADDING",    (0,0),(-1,-1), 6),
        ("RIGHTPADDING",   (0,0),(-1,-1), 6),
    ]))
    story += [summary_tbl, Spacer(1, 5*mm)]

    # ── 6. SHAP factors — bar drawn with ReportLab Drawing ──
    if top_factors:
        story.append(Paragraph("TOP CONTRIBUTING FACTORS (SHAP)", S_h2))

        # Column layout — guaranteed to sum to W
        COL_ARROW = 18
        COL_SHAP  = 52
        COL_BAR   = 110
        COL_DESC  = W - COL_ARROW - COL_BAR - COL_SHAP   # fills remainder
        COL_DESC  = max(COL_DESC, 80)                      # safety floor

        factor_widths = [COL_ARROW, COL_DESC, COL_BAR, COL_SHAP]

        # Header row
        hdr_f = Table([[
            Paragraph("", S_body),
            Paragraph("<b>Factor</b>",          S("hfhd", fontSize=9, textColor=WHITE, fontName="Helvetica-Bold")),
            Paragraph("<b>Impact</b>",           S("hfhb", fontSize=9, textColor=WHITE, fontName="Helvetica-Bold", alignment=TA_CENTER)),
            Paragraph("<b>SHAP</b>",             S("hfhs", fontSize=9, textColor=WHITE, fontName="Helvetica-Bold", alignment=TA_CENTER)),
        ]], colWidths=factor_widths)
        hdr_f.setStyle(TableStyle([
            ("BACKGROUND",    (0,0),(-1,-1), NAVY),
            ("TOPPADDING",    (0,0),(-1,-1), 6),
            ("BOTTOMPADDING", (0,0),(-1,-1), 6),
            ("LEFTPADDING",   (0,0),(-1,-1), 6),
            ("RIGHTPADDING",  (0,0),(-1,-1), 6),
        ]))
        story.append(hdr_f)

        for i, f in enumerate(top_factors[:5]):
            shap_val    = float(f.get("shap_value") or 0)
            increases   = shap_val > 0
            dir_col     = colors.HexColor("#c62828") if increases else colors.HexColor("#1b5e20")
            arrow       = "▲" if increases else "▼"
            description = str(f.get("description") or f.get("impact") or
                               f.get("feature") or "Unknown factor")
            abs_pct     = min(abs(shap_val) * 100, 100.0)

            # Draw progress bar as a ReportLab Drawing (no nested tables)
            BAR_H    = 10
            BAR_W    = COL_BAR - 12        # leave 6pt padding each side
            fill_px  = max(BAR_W * abs_pct / 100.0, 2.0)
            empty_px = max(BAR_W - fill_px, 0.0)

            bar_drw = Drawing(COL_BAR, BAR_H + 4)
            bar_drw.add(Rect(6, 2, fill_px, BAR_H,
                             fillColor=dir_col, strokeColor=None))
            if empty_px > 0:
                bar_drw.add(Rect(6 + fill_px, 2, empty_px, BAR_H,
                                 fillColor=colors.HexColor("#e0e0e0"),
                                 strokeColor=None))

            row_bg = WHITE if i % 2 == 0 else GREY_BG
            row = Table([[
                Paragraph(arrow, S(f"hic{i}", fontSize=10, textColor=dir_col, alignment=TA_CENTER)),
                Paragraph(description, S(f"hdc{i}", fontSize=9, textColor=DARK_TXT, leading=13)),
                bar_drw,
                Paragraph(f"{shap_val:+.3f}",
                          S(f"hsv{i}", fontSize=9, textColor=dir_col,
                            fontName="Helvetica-Bold", alignment=TA_CENTER)),
            ]], colWidths=factor_widths)
            row.setStyle(TableStyle([
                ("BACKGROUND",    (0,0),(-1,-1), row_bg),
                ("BOX",           (0,0),(-1,-1), 0.5, colors.HexColor("#e0e0e0")),
                ("TOPPADDING",    (0,0),(-1,-1), 7),
                ("BOTTOMPADDING", (0,0),(-1,-1), 7),
                ("LEFTPADDING",   (0,0),(-1,-1), 6),
                ("RIGHTPADDING",  (0,0),(-1,-1), 6),
                ("VALIGN",        (0,0),(-1,-1), "MIDDLE"),
            ]))
            story.append(row)
        story.append(Spacer(1, 5*mm))

    # ── 7. Clinical interpretation ───────────────────────────
    story.append(Paragraph("CLINICAL INTERPRETATION", S_h2))
    IC1 = W * 0.25
    IC2 = W * 0.75
    if prediction == 1:
        interp = [
            ("<b>What the AI found:</b>",
             f"XGBoost detected elevated mortality risk ({round(risk_pct,1)}%, {risk_level} level)."),
            ("<b>What this means:</b>",
             "Key markers indicate elevated risk of a death event. Immediate cardiology review is advised."),
            ("<b>Recommended next steps:</b>",
             "Urgent cardiology referral. Review ejection fraction and serum creatinine. "
             "Optimise HF medications (ACE inhibitors, beta-blockers, diuretics). "
             "Consider hospitalisation if clinically unstable."),
        ]
    else:
        interp = [
            ("<b>What the AI found:</b>",
             f"No dominant mortality risk pattern detected ({round(risk_pct,1)}%, {risk_level} risk)."),
            ("<b>What this means:</b>",
             "Current clinical parameters do not indicate elevated short-term mortality risk."),
            ("<b>Recommended next steps:</b>",
             "Continue current management. Monitor EF and renal function regularly. "
             "Routine follow-up in 3–6 months. Reinforce lifestyle modifications."),
        ]
    interp_tbl = Table(
        [[Paragraph(h, S_bodyB), Paragraph(b, S_body)] for h, b in interp],
        colWidths=[IC1, IC2]
    )
    interp_tbl.setStyle(TableStyle([
        ("BACKGROUND",    (0,0),(-1,-1), RISK_BG),
        ("BOX",           (0,0),(-1,-1), 0.5, RISK_COL),
        ("INNERGRID",     (0,0),(-1,-1), 0.3, colors.HexColor("#e0e0e0")),
        ("VALIGN",        (0,0),(-1,-1), "TOP"),
        ("TOPPADDING",    (0,0),(-1,-1), 6),
        ("BOTTOMPADDING", (0,0),(-1,-1), 6),
        ("LEFTPADDING",   (0,0),(-1,-1), 6),
        ("RIGHTPADDING",  (0,0),(-1,-1), 6),
    ]))
    story += [interp_tbl, Spacer(1, 5*mm)]

    # ── 8. Disclaimer ────────────────────────────────────────
    disc = Table([
        [Paragraph("<b>WARNING: IMPORTANT NOTICE</b>",
                   S("hdh", fontSize=9, textColor=colors.HexColor("#ffcc02"), alignment=TA_CENTER))],
        [Paragraph(
            "This report is generated by an AI system and is intended as a clinical decision SUPPORT "
            "tool only. It does NOT replace professional medical judgement. All findings must be "
            "reviewed and confirmed by a qualified cardiologist before any clinical decision, "
            "treatment, or diagnosis is made.",
            S_disc)],
    ], colWidths=[W])
    disc.setStyle(TableStyle([
        ("BACKGROUND",    (0,0),(-1,-1), colors.HexColor("#37474f")),
        ("TOPPADDING",    (0,0),(-1,-1), 8),
        ("BOTTOMPADDING", (0,0),(-1,-1), 8),
        ("LEFTPADDING",   (0,0),(-1,-1), 12),
        ("RIGHTPADDING",  (0,0),(-1,-1), 12),
    ]))
    story.append(disc)

    doc.build(story)
    buf.seek(0)
    return buf