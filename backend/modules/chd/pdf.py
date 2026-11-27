"""
CHD PDF report builder — extracted from original app.py build_chd_pdf().
"""

from io import BytesIO


def build_chd_pdf(patient_id, doctor_name, doctor_comment,
                  form_data, prediction_result, report_date):
    from reportlab.lib.pagesizes import A4
    from reportlab.lib import colors
    from reportlab.lib.units import mm
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib.enums import TA_CENTER
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle

    risk_level = prediction_result.get("risk_level", "Unknown")
    risk_pct   = prediction_result.get("risk_percentage", 0)
    prediction = prediction_result.get("prediction", 0)
    prob_high  = prediction_result.get("probability", {}).get("high_risk", 0)

    if risk_level in ["High", "Very High"]:
        RISK_COL = colors.HexColor("#c62828"); RISK_BG = colors.HexColor("#ffebee")
    elif risk_level == "Moderate":
        RISK_COL = colors.HexColor("#e65100"); RISK_BG = colors.HexColor("#fff3e0")
    else:
        RISK_COL = colors.HexColor("#2e7d32"); RISK_BG = colors.HexColor("#e8f5e9")

    NAVY     = colors.HexColor("#1a237e")
    GREY_BG  = colors.HexColor("#f5f5f5")
    DARK_TXT = colors.HexColor("#212121")
    MID_TXT  = colors.HexColor("#555555")

    buf = BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4,
        leftMargin=15*mm, rightMargin=15*mm,
        topMargin=12*mm, bottomMargin=12*mm,
        title="CHD Risk Prediction Clinical Report")
    W     = A4[0] - 30*mm
    story = []
    styles = getSampleStyleSheet()

    def S(name, parent="Normal", **kw):
        return ParagraphStyle(name, parent=styles[parent], **kw)

    S_title = S("ct",  "Title",    fontSize=20, textColor=colors.white,  alignment=TA_CENTER)
    S_sub   = S("csu", "Normal",   fontSize=10, textColor=colors.HexColor("#90caf9"), alignment=TA_CENTER)
    S_h2    = S("ch2", "Heading2", fontSize=12, textColor=NAVY, spaceBefore=8, spaceAfter=3)
    S_body  = S("cb",  "Normal",   fontSize=9,  textColor=DARK_TXT, leading=14)
    S_bodyB = S("cbb", "Normal",   fontSize=9,  textColor=DARK_TXT, leading=14, fontName="Helvetica-Bold")
    S_small = S("csm", "Normal",   fontSize=8,  textColor=MID_TXT,  leading=12)
    S_disc  = S("cd",  "Normal",   fontSize=8,  textColor=colors.HexColor("#eceff1"), leading=13, alignment=TA_CENTER)
    S_risk  = S("crk", "Normal",   fontSize=30, textColor=RISK_COL, fontName="Helvetica-Bold", alignment=TA_CENTER)
    S_label = S("clb", "Normal",   fontSize=8,  textColor=MID_TXT,  alignment=TA_CENTER)

    GAP = 8
    C1  = (W - GAP) * 0.45
    C2  = (W - GAP) * 0.55
    PL  = 6
    PC1 = C2 - PL * 2 - 90
    PC2 = 90
    SC  = W / 4
    IC1 = W * 0.25
    IC2 = W - IC1

    # 1. Header
    hdr = Table([
        [Paragraph("CHD RISK PREDICTION - CLINICAL REPORT", S_title)],
        [Paragraph("ExtraTrees Model  |  SHAP Explainability  |  Framingham Risk Study", S_sub)],
    ], colWidths=[W])
    hdr.setStyle(TableStyle([
        ("BACKGROUND",(0,0),(-1,-1),NAVY),
        ("TOPPADDING",(0,0),(-1,-1),10),("BOTTOMPADDING",(0,0),(-1,-1),10),
        ("LEFTPADDING",(0,0),(-1,-1),12),("RIGHTPADDING",(0,0),(-1,-1),12),
    ]))
    story += [hdr, Spacer(1, 4*mm)]

    # 2. Meta row
    meta = Table([[
        Paragraph(f"<b>Patient ID:</b>  {patient_id}", S_body),
        Paragraph(f"<b>Doctor:</b>  {doctor_name or 'Not specified'}", S_body),
        Paragraph(f"<b>Report Date:</b>  {report_date}", S_body),
    ]], colWidths=[W*0.28, W*0.38, W*0.34])
    meta.setStyle(TableStyle([
        ("BACKGROUND",(0,0),(-1,-1),GREY_BG),("BOX",(0,0),(-1,-1),0.5,colors.HexColor("#e0e0e0")),
        ("TOPPADDING",(0,0),(-1,-1),6),("BOTTOMPADDING",(0,0),(-1,-1),6),
        ("LEFTPADDING",(0,0),(-1,-1),10),
    ]))
    story += [meta, Spacer(1, 3*mm)]

    # 3. Doctor comment
    if doctor_comment and doctor_comment.strip():
        story.append(Paragraph("DOCTOR'S COMMENT", S_h2))
        cmt = Table([[Paragraph(f"<i>{doctor_comment}</i>", S_body)]], colWidths=[W])
        cmt.setStyle(TableStyle([
            ("BACKGROUND",(0,0),(-1,-1),colors.HexColor("#fffde7")),
            ("BOX",(0,0),(-1,-1),1.2,colors.HexColor("#f9a825")),
            ("LEFTPADDING",(0,0),(-1,-1),10),("RIGHTPADDING",(0,0),(-1,-1),10),
            ("TOPPADDING",(0,0),(-1,-1),8),("BOTTOMPADDING",(0,0),(-1,-1),8),
        ]))
        story += [cmt, Spacer(1, 4*mm)]

    # 4. Risk banner
    story.append(Paragraph("PREDICTION RESULT", S_h2))
    risk_inner = Table([
        [Paragraph(f"{round(risk_pct,1)}%", S_risk)],
        [Paragraph(f"Risk Level: <b>{risk_level}</b>",
                   S("crl2", fontSize=11, textColor=RISK_COL, alignment=TA_CENTER))],
    ], colWidths=[C1])
    risk_inner.setStyle(TableStyle([
        ("BACKGROUND",(0,0),(-1,-1),RISK_BG),("BOX",(0,0),(-1,-1),1.5,RISK_COL),
        ("ALIGN",(0,0),(-1,-1),"CENTER"),
        ("TOPPADDING",(0,0),(-1,-1),8),("BOTTOMPADDING",(0,0),(-1,-1),8),
        ("LEFTPADDING",(0,0),(-1,-1),6),("RIGHTPADDING",(0,0),(-1,-1),6),
    ]))
    prob_rows = [
        ["Low Risk Probability",  f"{round((1-prob_high)*100,1)}%"],
        ["High Risk Probability", f"{round(prob_high*100,1)}%"],
        ["Risk Stage",            "1" if risk_level=="Low" else "2" if risk_level=="Moderate" else
                                  "3" if risk_level=="High" else "4"],
        ["AI Model",              "ExtraTrees + PCA"],
    ]
    prob_inner = Table(
        [[Paragraph(r[0], S_small),
          Paragraph(f"<b>{r[1]}</b>", S(f"cpi{i}", fontSize=9, textColor=NAVY, fontName="Helvetica-Bold"))]
         for i, r in enumerate(prob_rows)],
        colWidths=[PC1, PC2]
    )
    prob_inner.setStyle(TableStyle([
        ("BACKGROUND",(0,0),(-1,-1),GREY_BG),("BOX",(0,0),(-1,-1),0.5,colors.HexColor("#e0e0e0")),
        ("ROWBACKGROUNDS",(0,0),(-1,-1),[colors.white,GREY_BG]),
        ("TOPPADDING",(0,0),(-1,-1),5),("BOTTOMPADDING",(0,0),(-1,-1),5),
        ("LEFTPADDING",(0,0),(-1,-1),PL),("RIGHTPADDING",(0,0),(-1,-1),PL),
    ]))
    result_row = Table([[risk_inner, Spacer(GAP,1), prob_inner]], colWidths=[C1, GAP, C2])
    result_row.setStyle(TableStyle([
        ("VALIGN",(0,0),(-1,-1),"MIDDLE"),
        ("LEFTPADDING",(0,0),(-1,-1),0),("RIGHTPADDING",(0,0),(-1,-1),0),
    ]))
    story += [result_row, Spacer(1, 5*mm)]

    # 5. Patient data summary
    story.append(Paragraph("PATIENT DATA SUMMARY", S_h2))

    def safe(val, suffix=""):
        return f"{val}{suffix}" if val is not None else "—"

    data_rows = [
        ["Gender",         "Male" if form_data.get("gender")==1 else "Female",
         "Age",            safe(form_data.get("age"), " years")],
        ["Education",      str(form_data.get("education") or "—"),
         "BMI",            safe(form_data.get("BMI"))],
        ["Smoker",         "Yes" if form_data.get("currentSmoker")==1 else "No",
         "Cigs/Day",       str(form_data.get("cigsPerDay") or 0)],
        ["BP Medication",  "Yes" if form_data.get("BPMeds")==1 else "No",
         "Hypertension",   "Yes" if form_data.get("prevalentHyp")==1 else "No"],
        ["Stroke History", "Yes" if form_data.get("prevalentStroke")==1 else "No",
         "Diabetes",       "Yes" if form_data.get("diabetes")==1 else "No"],
        ["Systolic BP",    safe(form_data.get("sysBP"), " mmHg"),
         "Diastolic BP",   safe(form_data.get("diaBP"), " mmHg")],
        ["Pulse",          safe(form_data.get("Pulse"), " bpm"),
         "Total Chol.",    safe(form_data.get("totChol"), " mg/dL")],
        ["Glucose",        safe(form_data.get("glucose"), " mg/dL"), "", ""],
    ]
    summary_tbl = Table(
        [[Paragraph(r[0],S_bodyB),Paragraph(r[1],S_body),
          Paragraph(r[2],S_bodyB),Paragraph(r[3],S_body)] for r in data_rows],
        colWidths=[SC]*4
    )
    summary_tbl.setStyle(TableStyle([
        ("ROWBACKGROUNDS",(0,0),(-1,-1),[colors.white,GREY_BG]),
        ("BOX",(0,0),(-1,-1),0.5,colors.HexColor("#e0e0e0")),
        ("INNERGRID",(0,0),(-1,-1),0.3,colors.HexColor("#e0e0e0")),
        ("TOPPADDING",(0,0),(-1,-1),5),("BOTTOMPADDING",(0,0),(-1,-1),5),
        ("LEFTPADDING",(0,0),(-1,-1),6),("RIGHTPADDING",(0,0),(-1,-1),6),
    ]))
    story += [summary_tbl, Spacer(1, 5*mm)]

    # 6. Clinical interpretation
    story.append(Paragraph("CLINICAL INTERPRETATION", S_h2))
    if prediction == 1:
        interp = [
            ("<b>What the AI found:</b>",
             f"The model detected elevated CHD risk ({round(risk_pct,1)}% probability, {risk_level} risk level)."),
            ("<b>What this means:</b>",
             "Coronary Heart Disease risk factors are present. The patient may have elevated probability "
             "of a CHD event within 10 years based on Framingham-derived features."),
            ("<b>Recommended next steps:</b>",
             "Lipid profile and full cardiovascular workup. Blood pressure management review. "
             "Lifestyle modification counselling. Cardiology referral if not already under care."),
        ]
    else:
        interp = [
            ("<b>What the AI found:</b>",
             f"No dominant CHD risk pattern detected. Probability is {round(risk_pct,1)}% ({risk_level} risk)."),
            ("<b>What this means:</b>",
             "Current risk factors do not indicate elevated 10-year CHD risk. This is a reassuring result."),
            ("<b>Recommended next steps:</b>",
             "Continue routine cardiovascular monitoring. "
             "Maintain healthy lifestyle and BP within target range. Annual review recommended."),
        ]
    interp_tbl = Table(
        [[Paragraph(h,S_bodyB),Paragraph(b,S_body)] for h,b in interp],
        colWidths=[IC1,IC2]
    )
    interp_tbl.setStyle(TableStyle([
        ("BACKGROUND",(0,0),(-1,-1),RISK_BG),("BOX",(0,0),(-1,-1),0.5,RISK_COL),
        ("INNERGRID",(0,0),(-1,-1),0.3,colors.HexColor("#e0e0e0")),
        ("VALIGN",(0,0),(-1,-1),"TOP"),
        ("TOPPADDING",(0,0),(-1,-1),6),("BOTTOMPADDING",(0,0),(-1,-1),6),
        ("LEFTPADDING",(0,0),(-1,-1),6),("RIGHTPADDING",(0,0),(-1,-1),6),
    ]))
    story += [interp_tbl, Spacer(1, 5*mm)]

    # 7. Disclaimer
    disc = Table([
        [Paragraph("<b>WARNING: IMPORTANT NOTICE</b>",
                   S("cdh", fontSize=9, textColor=colors.HexColor("#ffcc02"), alignment=TA_CENTER))],
        [Paragraph(
            "This report is generated by an AI system and is intended as a clinical decision SUPPORT tool only. "
            "It does NOT replace professional medical judgement. All findings must be reviewed and confirmed "
            "by a qualified physician before any clinical decision, treatment, or diagnosis is made.",
            S_disc)],
    ], colWidths=[W])
    disc.setStyle(TableStyle([
        ("BACKGROUND",(0,0),(-1,-1),colors.HexColor("#37474f")),
        ("TOPPADDING",(0,0),(-1,-1),8),("BOTTOMPADDING",(0,0),(-1,-1),8),
        ("LEFTPADDING",(0,0),(-1,-1),12),("RIGHTPADDING",(0,0),(-1,-1),12),
    ]))
    story.append(disc)

    doc.build(story)
    buf.seek(0)
    return buf
