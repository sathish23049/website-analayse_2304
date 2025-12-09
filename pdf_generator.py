"""
PDF Report Generator for Company Website Analysis
Generates professional PDF reports with complete company profile
"""
from reportlab.lib.pagesizes import letter, A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.lib import colors
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak, Image
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_JUSTIFY
from datetime import datetime
import os

def generate_company_profile_pdf(analysis_data: dict, output_path: str) -> str:
    """
    Generate a comprehensive PDF report for company website analysis
    
    Args:
        analysis_data: Dictionary containing all analysis results
        output_path: Path where PDF should be saved
    
    Returns:
        Path to generated PDF file
    """
    # Create PDF document
    doc = SimpleDocTemplate(
        output_path,
        pagesize=letter,
        rightMargin=72,
        leftMargin=72,
        topMargin=72,
        bottomMargin=18,
    )
    
    # Container for the 'Flowable' objects
    elements = []
    
    # Define styles
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        'CustomTitle',
        parent=styles['Heading1'],
        fontSize=24,
        textColor=colors.HexColor('#1f77b4'),
        spaceAfter=30,
        alignment=TA_CENTER,
        fontName='Helvetica-Bold'
    )
    
    heading_style = ParagraphStyle(
        'CustomHeading',
        parent=styles['Heading2'],
        fontSize=16,
        textColor=colors.HexColor('#1f77b4'),
        spaceAfter=12,
        spaceBefore=12,
        fontName='Helvetica-Bold'
    )
    
    subheading_style = ParagraphStyle(
        'CustomSubHeading',
        parent=styles['Heading3'],
        fontSize=14,
        textColor=colors.HexColor('#ff7f0e'),
        spaceAfter=10,
        fontName='Helvetica-Bold'
    )
    
    body_style = ParagraphStyle(
        'CustomBody',
        parent=styles['BodyText'],
        fontSize=11,
        alignment=TA_JUSTIFY,
        spaceAfter=12,
    )
    
    # Title Page
    elements.append(Spacer(1, 1*inch))
    elements.append(Paragraph("COMPREHENSIVE WEBSITE ANALYSIS REPORT", title_style))
    elements.append(Spacer(1, 0.3*inch))
    
    # Company Info
    company_name = analysis_data.get('company_name', 'Unknown Company')
    company_url = analysis_data.get('company_url', '')
    
    elements.append(Paragraph(f"<b>Company:</b> {company_name}", body_style))
    elements.append(Paragraph(f"<b>Website:</b> {company_url}", body_style))
    elements.append(Paragraph(f"<b>Report Date:</b> {datetime.now().strftime('%B %d, %Y')}", body_style))
    elements.append(Paragraph(f"<b>Prepared By:</b> Analysis Team", body_style))
    
    elements.append(Spacer(1, 0.5*inch))
    
    # Executive Summary
    elements.append(Paragraph("EXECUTIVE SUMMARY", heading_style))
    overall_score = analysis_data.get('overall_score', 'N/A')
    elements.append(Paragraph(
        f"This comprehensive analysis evaluates the technical infrastructure, security posture, "
        f"and overall digital presence of {company_name}. "
        f"<b>Overall Score: {overall_score}</b>",
        body_style
    ))
    elements.append(Spacer(1, 0.2*inch))
    
    # Page Break
    elements.append(PageBreak())
    
    # Technologies Found
    elements.append(Paragraph("1. TECHNOLOGIES IDENTIFIED", heading_style))
    technologies = analysis_data.get('technologies_found', [])
    if technologies:
        # Group technologies by category if they're in dict format
        if isinstance(technologies, dict):
            for category, techs in technologies.items():
                if techs:
                    elements.append(Paragraph(f"<b>{category.upper()}:</b>", subheading_style))
                    tech_list = ", ".join(techs)
                    elements.append(Paragraph(tech_list, body_style))
        else:
            tech_text = ", ".join(technologies) if isinstance(technologies, list) else str(technologies)
            elements.append(Paragraph(tech_text, body_style))
    else:
        elements.append(Paragraph("No specific technologies detected.", body_style))
    
    elements.append(Spacer(1, 0.2*inch))
    
    # Missing/Outdated Technologies
    elements.append(Paragraph("2. MISSING OR OUTDATED TECHNOLOGIES", heading_style))
    missing_tech = analysis_data.get('technologies_missing_or_outdated', [])
    if missing_tech:
        for tech in missing_tech:
            elements.append(Paragraph(f"• {tech}", body_style))
    else:
        elements.append(Paragraph("All technologies appear up-to-date.", body_style))
    
    elements.append(Spacer(1, 0.2*inch))
    
    # Security Analysis
    elements.append(Paragraph("3. SECURITY ASSESSMENT", heading_style))
    security_analysis = analysis_data.get('security_analysis', 'No security analysis available.')
    elements.append(Paragraph(security_analysis, body_style))
    
    elements.append(Spacer(1, 0.2*inch))
    
    # Pros and Cons
    elements.append(Paragraph("4. STRENGTHS AND WEAKNESSES", heading_style))
    
    elements.append(Paragraph("<b>Strengths:</b>", subheading_style))
    pros = analysis_data.get('pros', [])
    if pros:
        for pro in pros:
            elements.append(Paragraph(f"✓ {pro}", body_style))
    else:
        elements.append(Paragraph("• Modern, functional design", body_style))
    
    elements.append(Spacer(1, 0.1*inch))
    
    elements.append(Paragraph("<b>Areas for Improvement:</b>", subheading_style))
    cons = analysis_data.get('cons', [])
    if cons:
        for con in cons:
            elements.append(Paragraph(f"✗ {con}", body_style))
    else:
        elements.append(Paragraph("• Security enhancements recommended", body_style))
    
    elements.append(Spacer(1, 0.2*inch))
    
    # Page Break
    elements.append(PageBreak())
    
    # Recommendations
    elements.append(Paragraph("5. RECOMMENDATIONS", heading_style))
    suggestions = analysis_data.get('suggestions', [])
    if suggestions:
        for i, suggestion in enumerate(suggestions, 1):
            elements.append(Paragraph(f"<b>{i}.</b> {suggestion}", body_style))
    else:
        elements.append(Paragraph("• Implement comprehensive security measures", body_style))
        elements.append(Paragraph("• Upgrade to latest technology stack", body_style))
        elements.append(Paragraph("• Optimize website performance", body_style))
    
    elements.append(Spacer(1, 0.2*inch))
    
    # Mitigation Plan
    elements.append(Paragraph("6. IMPLEMENTATION ROADMAP", heading_style))
    mitigation = analysis_data.get('mitigation_plan', '')
    if mitigation:
        elements.append(Paragraph(mitigation, body_style))
    else:
        elements.append(Paragraph(
            "We recommend a phased approach to implementing the suggested improvements:\n\n"
            "<b>Phase 1 (Immediate - 1-2 weeks):</b> Address critical security vulnerabilities\n\n"
            "<b>Phase 2 (Short-term - 1-2 months):</b> Upgrade outdated technologies\n\n"
            "<b>Phase 3 (Long-term - 3-6 months):</b> Implement performance optimizations and modern features",
            body_style
        ))
    
    elements.append(Spacer(1, 0.3*inch))
    
    # Scoring Table
    elements.append(Paragraph("7. DETAILED SCORING", heading_style))
    
    score_data = [
        ['Category', 'Score', 'Status'],
        ['Overall Assessment', overall_score, '⭐' * int(overall_score.split('/')[0]) if '/' in str(overall_score) else ''],
        ['Security', analysis_data.get('security_score', 'N/A'), ''],
        ['Performance', analysis_data.get('performance_score', 'N/A'), ''],
        ['Technology Stack', analysis_data.get('tech_score', 'N/A'), ''],
    ]
    
    score_table = Table(score_data, colWidths=[2.5*inch, 1.5*inch, 2*inch])
    score_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1f77b4')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 12),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
        ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
        ('GRID', (0, 0), (-1, -1), 1, colors.black),
    ]))
    
    elements.append(score_table)
    elements.append(Spacer(1, 0.3*inch))
    
    # Page Break
    elements.append(PageBreak())
    
    # Contact and Next Steps
    elements.append(Paragraph("NEXT STEPS", heading_style))
    elements.append(Paragraph(
        "Our team specializes in helping businesses modernize their digital infrastructure. "
        "We can assist you in implementing the recommendations outlined in this report.",
        body_style
    ))
    
    elements.append(Spacer(1, 0.2*inch))
    
    elements.append(Paragraph("<b>How We Can Help:</b>", subheading_style))
    elements.append(Paragraph("• Website redesign and modernization", body_style))
    elements.append(Paragraph("• Security audits and implementation", body_style))
    elements.append(Paragraph("• Cloud migration and optimization", body_style))
    elements.append(Paragraph("• Performance tuning and SEO", body_style))
    elements.append(Paragraph("• Technology stack upgrades", body_style))
    
    elements.append(Spacer(1, 0.3*inch))
    
    # Footer with contact info
    elements.append(Paragraph("CONTACT INFORMATION", heading_style))
    elements.append(Paragraph("<b>Analysis Team</b>", body_style))
    elements.append(Paragraph("Email: susi230498@gmail.com", body_style))
    elements.append(Paragraph("Phone: +91 8870297829", body_style))
    
    elements.append(Spacer(1, 0.3*inch))
    elements.append(Paragraph(
        "<i>This report is confidential and intended solely for the use of the addressed recipient. "
        "© 2025 All rights reserved.</i>",
        ParagraphStyle('Footer', parent=styles['Normal'], fontSize=9, textColor=colors.grey, alignment=TA_CENTER)
    ))
    
    # Build PDF
    doc.build(elements)
    
    return output_path
