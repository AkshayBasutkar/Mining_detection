from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Dict, Optional

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import (
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
    PageBreak,
)
from reportlab.pdfgen import canvas


def generate_pdf_report(
    job_id: str,
    summary_stats: Dict[str, float],
    output_path: Path,
    job_name: Optional[str] = None,
    comparison_results: Optional[Dict] = None,
) -> Path:
    """Generate a PDF report for the mining detection analysis.
    
    Args:
        job_id: Job identifier
        summary_stats: Summary statistics dictionary
        output_path: Path where PDF will be saved
        job_name: Optional job name
        comparison_results: Optional comparison results GeoJSON
        
    Returns:
        Path to generated PDF file
    """
    output_path.parent.mkdir(parents=True, exist_ok=True)
    
    # Create PDF document
    doc = SimpleDocTemplate(
        str(output_path),
        pagesize=A4,
        rightMargin=72,
        leftMargin=72,
        topMargin=72,
        bottomMargin=18,
    )
    
    # Container for PDF elements
    story = []
    styles = getSampleStyleSheet()
    
    # Title style
    title_style = ParagraphStyle(
        "CustomTitle",
        parent=styles["Heading1"],
        fontSize=24,
        textColor=colors.HexColor("#1e40af"),
        spaceAfter=30,
        alignment=1,  # Center
    )
    
    # Heading style
    heading_style = ParagraphStyle(
        "CustomHeading",
        parent=styles["Heading2"],
        fontSize=16,
        textColor=colors.HexColor("#1e40af"),
        spaceAfter=12,
    )
    
    # Add title
    story.append(Paragraph("Illegal Mining Detection Report", title_style))
    story.append(Spacer(1, 0.2 * inch))
    
    # Report metadata
    metadata_data = [
        ["Job ID:", job_id],
        ["Job Name:", job_name or "N/A"],
        ["Report Date:", datetime.now().strftime("%Y-%m-%d %H:%M:%S")],
    ]
    metadata_table = Table(metadata_data, colWidths=[2 * inch, 4 * inch])
    metadata_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#e0e7ff")),
                ("TEXTCOLOR", (0, 0), (-1, -1), colors.black),
                ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 10),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
                ("TOPPADDING", (0, 0), (-1, -1), 8),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
            ]
        )
    )
    story.append(metadata_table)
    story.append(Spacer(1, 0.3 * inch))
    
    # Executive Summary
    story.append(Paragraph("Executive Summary", heading_style))
    
    total_polygons = summary_stats.get("total_polygons", 0)
    legal_count = summary_stats.get("legal_count", 0)
    mixed_count = summary_stats.get("mixed_count", 0)
    illegal_count = summary_stats.get("illegal_count", 0)
    total_area = summary_stats.get("total_area_ha", 0)
    compliance_rate = summary_stats.get("compliance_rate", 0)
    violation_rate = summary_stats.get("violation_rate", 0)
    
    summary_text = (
        f"This report presents the results of illegal mining detection analysis. "
        f"A total of {int(total_polygons)} mining areas were detected covering "
        f"{total_area:.2f} hectares. The analysis classified {int(legal_count)} areas as legal, "
        f"{int(mixed_count)} as mixed, and {int(illegal_count)} as illegal. "
        f"The overall compliance rate is {compliance_rate:.2f}%, while the violation rate is {violation_rate:.2f}%."
    )
    story.append(Paragraph(summary_text, styles["Normal"]))
    story.append(Spacer(1, 0.2 * inch))
    
    # Statistics Table
    story.append(Paragraph("Summary Statistics", heading_style))
    
    stats_data = [
        ["Metric", "Value"],
        ["Total Detected Areas", f"{int(total_polygons)}"],
        ["Legal Zones", f"{int(legal_count)}"],
        ["Mixed Zones", f"{int(mixed_count)}"],
        ["Illegal Zones", f"{int(illegal_count)}"],
        ["Total Area (hectares)", f"{total_area:.2f}"],
        ["Compliance Rate (%)", f"{compliance_rate:.2f}%"],
        ["Violation Rate (%)", f"{violation_rate:.2f}%"],
    ]
    
    stats_table = Table(stats_data, colWidths=[3.5 * inch, 2.5 * inch])
    stats_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1e40af")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, 0), 12),
                ("BOTTOMPADDING", (0, 0), (-1, 0), 12),
                ("BACKGROUND", (0, 1), (-1, -1), colors.beige),
                ("FONTNAME", (0, 1), (-1, -1), "Helvetica"),
                ("FONTSIZE", (0, 1), (-1, -1), 10),
                ("GRID", (0, 0), (-1, -1), 1, colors.grey),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8fafc")]),
            ]
        )
    )
    story.append(stats_table)
    story.append(Spacer(1, 0.3 * inch))
    
    # Classification Details
    story.append(Paragraph("Classification Details", heading_style))
    
    classification_text = (
        "<b>Legal Zones:</b> Mining activities that are fully within legal lease boundaries "
        "with minimal or no area outside permitted zones.<br/><br/>"
        "<b>Mixed Zones:</b> Mining activities that overlap significantly (≥80%) with legal "
        "leases but may have some areas outside boundaries.<br/><br/>"
        "<b>Illegal Zones:</b> Mining activities that are primarily outside legal lease "
        "boundaries or have minimal overlap with permitted areas."
    )
    story.append(Paragraph(classification_text, styles["Normal"]))
    story.append(Spacer(1, 0.2 * inch))
    
    # Recommendations
    story.append(Paragraph("Recommendations", heading_style))
    
    recommendations = []
    if illegal_count > 0:
        recommendations.append(
            f"• {int(illegal_count)} illegal mining zone(s) detected. Immediate investigation and "
            "enforcement action recommended."
        )
    if mixed_count > 0:
        recommendations.append(
            f"• {int(mixed_count)} mixed zone(s) identified. Review lease boundaries and "
            "verify compliance with regulations."
        )
    if violation_rate > 10:
        recommendations.append(
            f"• High violation rate ({violation_rate:.2f}%) detected. Enhanced monitoring "
            "and regular inspections recommended."
        )
    if compliance_rate < 50:
        recommendations.append(
            f"• Low compliance rate ({compliance_rate:.2f}%). Comprehensive review of mining "
            "operations and lease management required."
        )
    
    if not recommendations:
        recommendations.append(
            "• No significant violations detected. Continue regular monitoring."
        )
    
    for rec in recommendations:
        story.append(Paragraph(rec, styles["Normal"]))
        story.append(Spacer(1, 0.1 * inch))
    
    story.append(Spacer(1, 0.2 * inch))
    
    # Footer note
    footer_text = (
        "<i>This report was generated automatically by the Illegal Mining Detection System. "
        "For detailed spatial data, please download the GeoJSON or CSV exports.</i>"
    )
    story.append(Paragraph(footer_text, styles["Normal"]))
    
    # Build PDF
    doc.build(story)
    
    return output_path

