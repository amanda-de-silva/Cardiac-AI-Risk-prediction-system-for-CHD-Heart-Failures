"""
LVH PDF report builder — extracted from original lvh_app.py _build_pdf().
"""

import io
import base64
import numpy as np


def build_lvh_pdf(patient_id, doctor_name, doctor_comment, filename,
                  lvh_prob, prediction, prediction_label, threshold, confidence,
                  peak_frame, high_act_count, spread, risk_level,
                  num_frames, frame_importance, top3_frames, heatmap_frames,
                  report_date):
    from reportlab.lib.pagesizes import A4
    from reportlab.lib import colors
    from reportlab.lib.units import mm
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib.enums import TA_CENTER
    from reportlab.platypus import (
        SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Image as RLImage
    )
    from reportlab.graphics.shapes import Drawing, Rect, Line

    NAVY = colors.HexColor("#1a237e")
    if lvh_prob >= 0.65:
        RISK_COL = colors.HexColor("#c62828"); RISK_BG = colors.HexColor("#ffebee")
    elif lvh_prob >= 0.40:
        RISK_COL = colors.HexColor("#e65100"); RISK_BG = colors.HexColor("#fff3e0")
    else:
        RISK_COL = colors.HexColor("#2e7d32"); RISK_BG = colors.HexColor("#e8f5e9")
    GREY_BG  = colors.HexColor("#f5f5f5")
    DARK_TXT = colors.HexColor("#212121")
    MID_TXT  = colors.HexColor("#555555")

    styles = getSampleStyleSheet()
    def S(name, parent="Normal", **kw):
        return ParagraphStyle(name, parent=styles[parent], **kw)

    S_title  = S("lt",  "Title",   fontSize=20, textColor=colors.white,  alignment=TA_CENTER)
    S_sub    = S("lsu", "Normal",  fontSize=10, textColor=colors.HexColor("#90caf9"), alignment=TA_CENTER)
    S_h2     = S("lh2", "Heading2",fontSize=12, textColor=NAVY, spaceBefore=10, spaceAfter=4)
    S_body   = S("lb",  "Normal",  fontSize=9,  textColor=DARK_TXT, leading=14)
    S_bodyB  = S("lbb", "Normal",  fontSize=9,  textColor=DARK_TXT, leading=14, fontName="Helvetica-Bold")
    S_small  = S("lsm", "Normal",  fontSize=8,  textColor=MID_TXT,  leading=12)
    S_disc   = S("ld",  "Normal",  fontSize=8,  textColor=colors.HexColor("#eceff1"), leading=13, alignment=TA_CENTER)
    S_diag   = S("ldg", "Normal",  fontSize=18, textColor=RISK_COL, fontName="Helvetica-Bold", alignment=TA_CENTER)
    S_prob   = S("lpr", "Normal",  fontSize=28, textColor=RISK_COL, fontName="Helvetica-Bold", alignment=TA_CENTER)
    S_label  = S("llb", "Normal",  fontSize=8,  textColor=MID_TXT,  alignment=TA_CENTER)

    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4,
        leftMargin=15*mm, rightMargin=15*mm,
        topMargin=12*mm, bottomMargin=12*mm,
        title="LVH Detection Clinical Report")
    W     = A4[0] - 30*mm
    story = []

    # 1. Header
    hdr = Table([
        [Paragraph("CARDIAC AI SCREENING REPORT  —  LVH DETECTION", S_title)],
        [Paragraph("Gradient-weighted Class Activation Mapping (Grad-CAM++)  •  X3D Echocardiogram Analysis", S_sub)],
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
        Paragraph(f"<b>Doctor:</b>  {doctor_name or '—'}", S_body),
        Paragraph(f"<b>File:</b>  {filename}", S_body),
        Paragraph(f"<b>Date:</b>  {report_date}", S_body),
    ]], colWidths=[W*0.22, W*0.23, W*0.30, W*0.25])
    meta.setStyle(TableStyle([
        ("BACKGROUND",(0,0),(-1,-1),GREY_BG),
        ("BOX",(0,0),(-1,-1),0.5,colors.HexColor("#e0e0e0")),
        ("TOPPADDING",(0,0),(-1,-1),6),("BOTTOMPADDING",(0,0),(-1,-1),6),
        ("LEFTPADDING",(0,0),(-1,-1),8),
    ]))
    story += [meta, Spacer(1, 4*mm)]

    # 3. Doctor comment
    if doctor_comment:
        story.append(Paragraph("DOCTOR'S COMMENT", S_h2))
        cmt = Table([[Paragraph(f"<i>{doctor_comment}</i>", S_body)]], colWidths=[W])
        cmt.setStyle(TableStyle([
            ("BACKGROUND",(0,0),(-1,-1),colors.HexColor("#fffde7")),
            ("BOX",(0,0),(-1,-1),1.2,colors.HexColor("#f9a825")),
            ("LEFTPADDING",(0,0),(-1,-1),10),("RIGHTPADDING",(0,0),(-1,-1),10),
            ("TOPPADDING",(0,0),(-1,-1),8),("BOTTOMPADDING",(0,0),(-1,-1),8),
        ]))
        story += [cmt, Spacer(1, 4*mm)]

    # 4. Diagnosis | Probability | Stats
    diag_inner = Table([
        [Paragraph("⚠" if prediction == 1 else "✓", S(f"lic", fontSize=22, alignment=TA_CENTER))],
        [Paragraph(prediction_label, S_diag)],
        [Paragraph(f"Risk Level: <b>{risk_level}</b>", S(f"lrl", fontSize=10, textColor=RISK_COL, alignment=TA_CENTER))],
        [Paragraph(f"AI Confidence: {confidence}%", S_label)],
    ], colWidths=[W*0.30])
    diag_inner.setStyle(TableStyle([
        ("BACKGROUND",(0,0),(-1,-1),RISK_BG),("BOX",(0,0),(-1,-1),1.5,RISK_COL),
        ("ALIGN",(0,0),(-1,-1),"CENTER"),
        ("TOPPADDING",(0,0),(-1,-1),6),("BOTTOMPADDING",(0,0),(-1,-1),6),
    ]))

    prob_inner = Table([
        [Paragraph("LVH PROBABILITY", S(f"llp", fontSize=9, textColor=MID_TXT, alignment=TA_CENTER, fontName="Helvetica-Bold"))],
        [Paragraph(f"{round(lvh_prob*100,1)}%", S_prob)],
        [Paragraph(f"Threshold: {round(threshold*100)}%", S_label)],
        [Paragraph(f"{'Above' if lvh_prob>=threshold else 'Below'} threshold", S_small)],
    ], colWidths=[W*0.30])
    prob_inner.setStyle(TableStyle([
        ("BACKGROUND",(0,0),(-1,-1),colors.white),("BOX",(0,0),(-1,-1),0.5,colors.HexColor("#e0e0e0")),
        ("ALIGN",(0,0),(-1,-1),"CENTER"),
        ("TOPPADDING",(0,0),(-1,-1),6),("BOTTOMPADDING",(0,0),(-1,-1),6),
    ]))

    fi_arr = np.array(frame_importance)
    stats_rows = [
        ["Frames Analysed",      str(num_frames)],
        ["Peak Activity Frame",  f"Frame {peak_frame}"],
        ["High-Activity Frames", f"{high_act_count} / {num_frames}"],
        ["Activation Pattern",   spread],
        ["Decision Threshold",   f"{round(threshold*100)}%"],
        ["XAI Method",           "Grad-CAM++"],
    ]
    stats_inner = Table(
        [[Paragraph(r[0], S_small),
          Paragraph(f"<b>{r[1]}</b>", S(f"lsv{i}", fontSize=9, textColor=NAVY, fontName="Helvetica-Bold"))]
         for i, r in enumerate(stats_rows)],
        colWidths=[W*0.20, W*0.16]
    )
    stats_inner.setStyle(TableStyle([
        ("BACKGROUND",(0,0),(-1,-1),GREY_BG),("BOX",(0,0),(-1,-1),0.5,colors.HexColor("#e0e0e0")),
        ("ROWBACKGROUNDS",(0,0),(-1,-1),[colors.white,GREY_BG]),
        ("TOPPADDING",(0,0),(-1,-1),4),("BOTTOMPADDING",(0,0),(-1,-1),4),("LEFTPADDING",(0,0),(-1,-1),8),
    ]))

    story.append(Table([[diag_inner, prob_inner, stats_inner]], colWidths=[W*0.32, W*0.32, W*0.36]))
    story.append(Spacer(1, 5*mm))

    # 5. Temporal bar chart
    story.append(Paragraph("FRAME-BY-FRAME CARDIAC ACTIVITY", S_h2))
    story.append(Paragraph("Which moments of the heartbeat were most important to the AI.", S_small))
    story.append(Spacer(1, 2*mm))

    max_fi   = fi_arr.max()
    chart_h  = 40*mm
    bar_w    = W / (num_frames * 1.4)
    gap      = bar_w * 0.4
    max_bar_h= chart_h - 8*mm
    mean_fi  = fi_arr.mean()

    drw = Drawing(W, chart_h + 6*mm)
    for i, v in enumerate(frame_importance):
        x   = i * (bar_w + gap) + gap / 2
        bh  = max(1, (v / (max_fi + 1e-8)) * max_bar_h)
        rank = top3_frames.index(i) if i in top3_frames else -1
        col = (colors.HexColor("#c62828") if rank==0 else
               colors.HexColor("#ef5350") if rank==1 else
               colors.HexColor("#ef9a9a") if rank==2 else
               colors.HexColor("#b0bec5"))
        drw.add(Rect(x, 6*mm, bar_w, bh, fillColor=col, strokeColor=colors.white, strokeWidth=0.5))
    mean_y = (mean_fi / (max_fi + 1e-8)) * max_bar_h + 6*mm
    drw.add(Line(0, mean_y, W, mean_y, strokeColor=colors.HexColor("#78909c"),
                 strokeWidth=1, strokeDashArray=[3,3]))
    story.append(drw)
    story.append(Table([[
        Paragraph("<font color='#c62828'>■</font> Rank #1", S_small),
        Paragraph("<font color='#ef5350'>■</font> Rank #2", S_small),
        Paragraph("<font color='#ef9a9a'>■</font> Rank #3", S_small),
        Paragraph("<font color='#b0bec5'>■</font> Lower relevance", S_small),
    ]], colWidths=[W/4]*4))
    story.append(Spacer(1, 5*mm))

    # 6. Top-3 heatmaps
    story.append(Paragraph("GRAD-CAM++ HEATMAP OVERLAYS — TOP 3 FRAMES", S_h2))
    rank_cols   = ["#c62828","#ef5350","#ef9a9a"]
    rank_labels = ["MOST RELEVANT","2ND MOST RELEVANT","3RD MOST RELEVANT"]
    img_w = W / 3 - 4*mm
    img_cells, cap_cells = [], []
    for rank, fi in enumerate(top3_frames[:3]):
        ib  = base64.b64decode(heatmap_frames[fi])
        img = RLImage(io.BytesIO(ib), width=img_w, height=img_w)
        pct = round((frame_importance[fi] / (max_fi + 1e-8)) * 100)
        img_cells.append(img)
        cap_cells.append(Paragraph(
            f"<font color='{rank_cols[rank]}'><b>{rank_labels[rank]}</b></font><br/>"
            f"Frame {fi+1}  |  {pct}% of peak",
            S(f"lcp{rank}", fontSize=8, alignment=TA_CENTER, textColor=DARK_TXT)
        ))
    hmap_tbl = Table([img_cells, cap_cells], colWidths=[img_w+3*mm]*3)
    hmap_tbl.setStyle(TableStyle([
        ("ALIGN",(0,0),(-1,-1),"CENTER"),("VALIGN",(0,0),(-1,-1),"TOP"),
        ("TOPPADDING",(0,0),(-1,-1),3),("BOTTOMPADDING",(0,0),(-1,-1),3),
        ("BOX",(0,0),(0,-1),2,colors.HexColor(rank_cols[0])),
        ("BOX",(1,0),(1,-1),2,colors.HexColor(rank_cols[1])),
        ("BOX",(2,0),(2,-1),2,colors.HexColor(rank_cols[2])),
    ]))
    story += [hmap_tbl, Spacer(1, 5*mm)]

    # 7. Colour legend
    story.append(Paragraph("HOW TO READ THE HEATMAP COLOURS", S_h2))
    cg_cells = []
    for col, name, desc in [
        ("#c62828","RED / ORANGE","Strong AI focus — heart wall features linked to LVH."),
        ("#f9a825","YELLOW","Moderate AI attention — relevant features detected."),
        ("#1565c0","BLUE / DARK","Low attention — less relevant for LVH diagnosis."),
    ]:
        cell = Table([
            [Paragraph(f"<font color='{col}'><b>■  {name}</b></font>", S_small)],
            [Paragraph(desc, S_small)],
        ], colWidths=[W/3-4*mm])
        cell.setStyle(TableStyle([
            ("BOX",(0,0),(-1,-1),1.5,colors.HexColor(col)),
            ("BACKGROUND",(0,0),(-1,-1),colors.white),
            ("TOPPADDING",(0,0),(-1,-1),5),("BOTTOMPADDING",(0,0),(-1,-1),5),
            ("LEFTPADDING",(0,0),(-1,-1),7),
        ]))
        cg_cells.append(cell)
    story += [Table([cg_cells], colWidths=[W/3]*3), Spacer(1, 5*mm)]

    # 8. Clinical interpretation
    story.append(Paragraph("CLINICAL INTERPRETATION", S_h2))
    direction = "above" if lvh_prob >= threshold else "below"
    if prediction == 1:
        interp = [
            ("<b>What the AI found:</b>",
             f"The AI detected LVH-consistent features in {high_act_count}/{num_frames} frames "
             f"({round(lvh_prob*100,1)}% probability). Activation was {spread.lower()}, peaking at Frame {peak_frame}."),
            ("<b>What this means:</b>",
             "LVH means the left ventricle wall appears thicker than normal, commonly caused by hypertension or valvular disease."),
            ("<b>Recommended next steps:</b>",
             "• Formal measurement of IVSd and LVPWd  • LVMI calculation  • BP evaluation  • Cardiology referral"),
        ]
    else:
        interp = [
            ("<b>What the AI found:</b>",
             f"No dominant LVH patterns detected. LVH probability ({round(lvh_prob*100,1)}%) is {direction} the {round(threshold*100)}% threshold."),
            ("<b>What this means:</b>",
             "The left ventricle does not show typical LVH thickening. This is a reassuring result."),
            ("<b>Recommended next steps:</b>",
             "• Continue routine cardiac monitoring  • Maintain BP within target range  • Repeat echo if symptoms change"),
        ]
    interp_tbl = Table(
        [[Paragraph(h, S_bodyB), Paragraph(b, S_body)] for h, b in interp],
        colWidths=[W*0.22, W*0.78]
    )
    interp_tbl.setStyle(TableStyle([
        ("BACKGROUND",(0,0),(-1,-1),RISK_BG),("BOX",(0,0),(-1,-1),0.5,RISK_COL),
        ("INNERGRID",(0,0),(-1,-1),0.3,colors.HexColor("#e0e0e0")),
        ("VALIGN",(0,0),(-1,-1),"TOP"),
        ("TOPPADDING",(0,0),(-1,-1),6),("BOTTOMPADDING",(0,0),(-1,-1),6),
        ("LEFTPADDING",(0,0),(-1,-1),8),
    ]))
    story += [interp_tbl, Spacer(1, 5*mm)]

    # 9. Disclaimer
    disc = Table([
        [Paragraph("<b>WARNING: IMPORTANT NOTICE</b>",
                   S("ldh", fontSize=9, textColor=colors.HexColor("#ffcc02"), alignment=TA_CENTER))],
        [Paragraph(
            "This report is generated by an AI system and is intended as a clinical decision SUPPORT tool only. "
            "It does NOT replace professional medical judgement. All findings must be reviewed and confirmed by a "
            "qualified cardiologist before any clinical decision, treatment, or diagnosis is made.",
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
