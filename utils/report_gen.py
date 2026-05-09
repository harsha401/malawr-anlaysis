import io
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.colors import HexColor, white, black
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Image as RLImage, HRFlowable
from reportlab.lib.units import inch
from reportlab.lib.enums import TA_LEFT, TA_CENTER
import base64

def _b64_to_rl_image(b64_str, width=2.3*inch, height=2.3*inch):
    """Convert base64 data URI to a ReportLab Image."""
    if b64_str.startswith("data:image"):
        b64_str = b64_str.split(",", 1)[1]
    img_bytes = base64.b64decode(b64_str)
    buf = io.BytesIO(img_bytes)
    return RLImage(buf, width=width, height=height)

def generate_pdf_report(scan_data):
    buffer = io.BytesIO()

    # Color Palette — all readable on white background
    accent    = HexColor('#0369a1')   # dark blue (readable on white)
    danger    = HexColor('#dc2626')   # dark red
    success   = HexColor('#059669')   # dark green
    warning   = HexColor('#d97706')   # dark amber
    body_txt  = HexColor('#1e293b')   # near-black for all body text
    muted_txt = HexColor('#475569')   # slate grey — muted but readable
    header_bg = HexColor('#0f172a')   # dark navy for table headers
    row_alt   = HexColor('#f1f5f9')   # light grey alternate row

    doc = SimpleDocTemplate(
        buffer, pagesize=letter,
        rightMargin=0.75*inch, leftMargin=0.75*inch,
        topMargin=0.75*inch, bottomMargin=0.75*inch
    )

    # Text styles (all on white PDF background)
    title_style  = ParagraphStyle('title',  fontSize=18, textColor=accent,    spaceAfter=4,  fontName='Helvetica-Bold')
    sub_style    = ParagraphStyle('sub',    fontSize=9,  textColor=muted_txt, spaceAfter=12, fontName='Helvetica')
    h2_style     = ParagraphStyle('h2',     fontSize=12, textColor=accent,    spaceAfter=4,  spaceBefore=14, fontName='Helvetica-Bold')
    body_style   = ParagraphStyle('body',   fontSize=9,  textColor=body_txt,  spaceAfter=4,  fontName='Helvetica', leading=14)
    bullet_style = ParagraphStyle('bullet', fontSize=9,  textColor=body_txt,  spaceAfter=3,  fontName='Helvetica', leftIndent=12, leading=13)
    muted_style  = ParagraphStyle('muted',  fontSize=8,  textColor=muted_txt, fontName='Helvetica', spaceAfter=3)
    verdict_color = danger if scan_data['verdict'] == 'Likely Malware' else success
    verdict_style = ParagraphStyle('verdict', fontSize=13, textColor=verdict_color, fontName='Helvetica-Bold', spaceAfter=3)
    caption_style = ParagraphStyle('caption', fontSize=8, textColor=muted_txt, fontName='Helvetica', alignment=TA_CENTER)

    story = []

    # ─── Title ───
    story.append(Paragraph("MVIS PRO — Cybersecurity Threat Intelligence Report", title_style))
    story.append(Paragraph(f"Generated for: <b>{scan_data['filename']}</b>", sub_style))
    story.append(HRFlowable(width="100%", thickness=1, color=HexColor('#e2e8f0')))
    story.append(Spacer(1, 0.1*inch))

    # ─── Verdict Banner ───
    story.append(Paragraph("Final Verdict", h2_style))
    story.append(Paragraph(f"▶  {scan_data['verdict']}", verdict_style))
    story.append(Paragraph(
        f"Risk Level: <b>{scan_data['risk_level']}</b> &nbsp;&nbsp;|&nbsp;&nbsp; "
        f"Threat Score: <b>{scan_data['threat_score']}/100</b>", body_style))
    story.append(Spacer(1, 0.1*inch))

    # ─── File Metadata ───
    story.append(Paragraph("File Metadata", h2_style))
    meta_data = [
        ["Field", "Value"],
        ["Filename",       scan_data['filename']],
        ["MD5 Hash",       scan_data['md5']],
        ["File Size",      f"{scan_data['size']:,} bytes"],
        ["Shannon Entropy",f"{scan_data['entropy']} bits"],
        ["Certainty Gap",  f"{scan_data['certainty_gap']}%"],
    ]
    meta_table = Table(meta_data, colWidths=[1.8*inch, 5.2*inch])
    meta_table.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), header_bg),
        ('TEXTCOLOR',  (0,0), (-1,0), white),
        ('FONTNAME',   (0,0), (-1,0), 'Helvetica-Bold'),
        ('FONTSIZE',   (0,0), (-1,-1), 9),
        ('TEXTCOLOR',  (0,1), (-1,-1), body_txt),
        ('ROWBACKGROUNDS', (0,1),(-1,-1), [white, row_alt]),
        ('GRID',       (0,0), (-1,-1), 0.5, HexColor('#cbd5e1')),
        ('TOPPADDING', (0,0), (-1,-1), 5),
        ('BOTTOMPADDING', (0,0),(-1,-1), 5),
    ]))
    story.append(meta_table)
    story.append(Spacer(1, 0.15*inch))

    # ─── AI Predictions ───
    story.append(Paragraph("AI Threat Predictions (Top 3)", h2_style))
    pred_data = [["Rank", "Family", "Confidence", "Severity"]]
    for i, pred in enumerate(scan_data['top3']):
        pred_data.append([f"#{i+1}", pred['family'], f"{pred['confidence']}%", pred['severity']])
    pred_table = Table(pred_data, colWidths=[0.5*inch, 2.5*inch, 1.5*inch, 2.5*inch])
    pred_table.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), header_bg),
        ('TEXTCOLOR',  (0,0), (-1,0), white),
        ('FONTNAME',   (0,0), (-1,0), 'Helvetica-Bold'),
        ('FONTSIZE',   (0,0), (-1,-1), 9),
        ('TEXTCOLOR',  (0,1), (-1,-1), body_txt),
        ('ROWBACKGROUNDS', (0,1),(-1,-1), [white, row_alt]),
        ('GRID',       (0,0), (-1,-1), 0.5, HexColor('#cbd5e1')),
        ('TOPPADDING', (0,0), (-1,-1), 5),
        ('BOTTOMPADDING', (0,0),(-1,-1), 5),
    ]))
    story.append(pred_table)
    story.append(Paragraph(
        f"<b>Confidence Interpretation:</b> {scan_data['confidence_label']} — {scan_data['confidence_detail']}",
        muted_style))
    story.append(Spacer(1, 0.15*inch))

    # ─── AI Explainability ───
    story.append(Paragraph("AI Explainability — Why This Prediction?", h2_style))
    story.append(Paragraph(scan_data['explanation'], body_style))
    story.append(Spacer(1, 0.15*inch))

    # ─── Behaviors ───
    story.append(Paragraph("Detected Threat Behaviors (Simulated)", h2_style))
    if scan_data.get('behaviors'):
        for b in scan_data['behaviors']:
            story.append(Paragraph(f"• &nbsp; {b}", bullet_style))
    else:
        story.append(Paragraph("No behaviors detected.", muted_style))
    story.append(Spacer(1, 0.15*inch))

    # ─── Visual Analysis ───
    story.append(HRFlowable(width="100%", thickness=1, color=HexColor('#e2e8f0')))
    story.append(Paragraph("Visual Analysis", h2_style))
    try:
        img_grayscale = _b64_to_rl_image(scan_data['images']['grayscale'])
        img_heatmap   = _b64_to_rl_image(scan_data['images']['heatmap_smooth'])
        img_entropy   = _b64_to_rl_image(scan_data['images']['entropy_heatmap'])

        img_table = Table(
            [[img_grayscale, img_heatmap, img_entropy],
             [Paragraph("Grayscale Binary", caption_style),
              Paragraph("Grad-CAM Heatmap", caption_style),
              Paragraph("Entropy Heatmap", caption_style)]],
            colWidths=[2.3*inch]*3
        )
        img_table.setStyle(TableStyle([
            ('ALIGN',      (0,0),(-1,-1), 'CENTER'),
            ('VALIGN',     (0,0),(-1,-1), 'MIDDLE'),
            ('TOPPADDING', (0,0),(-1,-1), 4),
            ('BOTTOMPADDING',(0,0),(-1,-1), 4),
        ]))
        story.append(img_table)
    except Exception as e:
        story.append(Paragraph(f"(Images could not be embedded: {e})", muted_style))

    # ─── Footer Note ───
    story.append(Spacer(1, 0.2*inch))
    story.append(HRFlowable(width="100%", thickness=0.5, color=HexColor('#e2e8f0')))
    story.append(Paragraph(
        "This report was generated by MVIS PRO — Malware Visual Intelligence System. "
        "All analysis is performed offline in sandbox mode. No files were executed.",
        muted_style))

    doc.build(story)
    buffer.seek(0)
    return buffer.getvalue()
