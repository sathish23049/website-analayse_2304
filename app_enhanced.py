"""
Enhanced Website Analysis App with Comprehensive Company Profile Review
Includes PDF report generation, Excel upload/download, and JSON output
"""
import os
import sys
import json
from typing import List, Dict, Tuple
from dotenv import load_dotenv
from datetime import datetime
import streamlit as st
import requests
from bs4 import BeautifulSoup
from urllib.parse import urljoin, urlparse
import time
import traceback
from email.mime.base import MIMEBase
from email import encoders

# Import existing modules
from langchain_community.embeddings import HuggingFaceEmbeddings
from langchain_community.vectorstores import FAISS
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_community.document_loaders import WebBaseLoader
from langchain_core.prompts import PromptTemplate
from langchain_groq import ChatGroq
from langchain_core.output_parsers import StrOutputParser
from tenacity import retry, stop_after_attempt, wait_exponential
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
import markdown
import re

# Import custom modules
from utils import (
    detect_technologies, detect_cms, detect_hosting,
    analyze_security, calculate_performance_score,
    extract_company_info, format_json_output, extract_pros_cons
)
from pdf_generator import generate_company_profile_pdf
from excel_utils import read_companies_from_excel, save_results_to_excel, create_sample_excel

# =========================================================
# CONFIGURATION
# =========================================================
os.environ["USER_AGENT"] = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/119.0.0.0 Safari/537.36"
)
load_dotenv()

st.set_page_config(
    page_title="Website Analysis System",
    layout="wide",
    page_icon="🌐",
)

# =========================================================
# CUSTOM CSS
# =========================================================
st.markdown(
    """
    <style>
        body {
            background-color: #f9fafc;
        }
        .main-title {
            text-align: center;
            color: #1f77b4;
            font-size: 42px;
            font-weight: bold;
            margin-bottom: 5px;
        }
        .subtitle {
            text-align: center;
            color: #ff7f0e;
            font-size: 24px;
            margin-bottom: 20px;
        }
        .section-header {
            background-color: #1f77b4;
            color: white;
            padding: 10px;
            border-radius: 5px;
            font-size: 18px;
            margin-top: 20px;
        }
        .card {
            background-color: #ffffff;
            padding: 15px;
            border-radius: 10px;
            box-shadow: 1px 1px 6px rgba(0,0,0,0.1);
            margin-bottom: 10px;
        }
        .score-badge {
            display: inline-block;
            padding: 5px 15px;
            border-radius: 20px;
            font-weight: bold;
            color: white;
        }
        .score-high { background-color: #28a745; }
        .score-medium { background-color: #ffc107; color: #000; }
        .score-low { background-color: #dc3545; }
    </style>
    """,
    unsafe_allow_html=True,
)

# =========================================================
# HEADER
# =========================================================
st.markdown("<div class='main-title'>Website Analysis System</div>", unsafe_allow_html=True)
st.markdown(
    "<div class='subtitle'>Comprehensive Website Analysis & Automated Outreach</div>",
    unsafe_allow_html=True,
)
st.markdown(
    "Generate complete company profile reviews with detailed technical analysis, "
    "security assessment, PDF reports, and automated email outreach."
)

# =========================================================
# SESSION STATE
# =========================================================
if "analysis_results" not in st.session_state:
    st.session_state.analysis_results = {}
if "email_status" not in st.session_state:
    st.session_state.email_status = {}
if "logs" not in st.session_state:
    st.session_state.logs = []
if "email_drafts" not in st.session_state:
    st.session_state.email_drafts = {}
if "pdf_reports" not in st.session_state:
    st.session_state.pdf_reports = {}
if "json_results" not in st.session_state:
    st.session_state.json_results = {}

def log(message):
    st.session_state.logs.append(f"[{datetime.now().strftime('%H:%M:%S')}] {message}")
    print(message)

log(f"GROQ_API_KEY: {'Set' if os.getenv('GROQ_API_KEY') else 'Not set'}")
log(f"SENDER_EMAIL: {os.getenv('SENDER_EMAIL', 'Not set')}")

# =========================================================
# LLM INITIALIZATION
# =========================================================
def get_llm():
    try:
        llm = ChatGroq(
            model="llama-3.1-8b-instant",
            temperature=0.1,
            api_key=os.getenv("GROQ_API_KEY"),
            max_retries=3,
            max_tokens=4096,
        )
        test_response = llm.invoke("Test: Capital of France?")
        if test_response and "paris" in test_response.content.lower():
            log("Groq LLM initialized successfully.")
            return llm
        else:
            raise ValueError("Invalid test response")
    except Exception as e:
        log(f"Groq LLM failed: {e}. Using fallback mode.")
        return None

llm = get_llm()

# =========================================================
# COMPREHENSIVE ANALYSIS FUNCTION
# =========================================================
def perform_comprehensive_analysis(website: str, llm) -> Dict:
    """
    Perform complete website analysis including scraping, tech detection,
    security analysis, and LLM-based insights
    """
    log(f"Starting comprehensive analysis for {website}")
    
    analysis_data = {
        'company_url': website,
        'company_name': 'Unknown',
        'analysis_date': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
    }
    
    try:
        # Fetch website content
        session = requests.Session()
        session.headers.update({"User-Agent": os.environ.get("USER_AGENT")})
        
        response = session.get(website, timeout=15)
        html_content = response.text
        headers = dict(response.headers)
        
        log(f"Successfully fetched {website}")
        
        # Extract company info
        company_info = extract_company_info(html_content, website)
        analysis_data.update(company_info)
        
        # Detect technologies
        technologies = detect_technologies(html_content, website, headers)
        analysis_data['technologies_found'] = technologies
        
        # Flatten for display
        all_techs = []
        for category, techs in technologies.items():
            all_techs.extend(techs)
        analysis_data['technologies_list'] = all_techs
        
        # Detect CMS
        cms_name, cms_confidence = detect_cms(html_content, headers)
        analysis_data['cms'] = cms_name
        analysis_data['cms_confidence'] = f"{cms_confidence*100:.0f}%"
        
        # Detect hosting
        hosting = detect_hosting(headers, html_content)
        analysis_data['hosting_provider'] = hosting
        
        # Security analysis
        security = analyze_security(website, headers, html_content)
        analysis_data['security_analysis_detailed'] = security
        analysis_data['security_score'] = f"{security['score']}/10"
        
        # Performance analysis
        perf_score, perf_issues = calculate_performance_score(html_content)
        analysis_data['performance_score'] = f"{perf_score}/10"
        analysis_data['performance_issues'] = perf_issues
        
        # LLM-based analysis (if available)
        if llm:
            try:
                # Create context from scraped data
                context = f"""
                Website: {website}
                Company: {company_info['company_name']}
                Technologies: {', '.join(all_techs[:10])}
                CMS: {cms_name}
                Hosting: {hosting}
                Security Score: {security['score']}/10
                Performance Score: {perf_score}/10
                """
                
                prompt = PromptTemplate(
                    template=(
                        "Based on this website analysis:\n{context}\n\n"
                        "Provide a comprehensive review with:\n"
                        "1. Company Overview (2-3 sentences)\n"
                        "2. Technology Stack Assessment\n"
                        "3. Security Posture\n"
                        "4. Strengths (3-5 bullet points)\n"
                        "5. Weaknesses (3-5 bullet points)\n"
                        "6. Recommendations (5-7 specific, actionable items)\n"
                        "7. Overall Score out of 10 with justification\n\n"
                        "Format in markdown with clear sections."
                    ),
                    input_variables=["context"]
                )
                
                chain = prompt | llm | StrOutputParser()
                llm_analysis = chain.invoke({"context": context})
                
                analysis_data['llm_analysis'] = llm_analysis
                
                # Extract pros/cons
                pros, cons = extract_pros_cons(llm_analysis)
                analysis_data['pros'] = pros if pros else ["Modern design", "Functional website"]
                analysis_data['cons'] = cons if cons else ["Security improvements needed"]
                
                # Extract score
                score_match = re.search(r'(\d+(?:\.\d+)?)\s*/\s*10', llm_analysis)
                if score_match:
                    analysis_data['overall_score'] = f"{score_match.group(1)}/10"
                else:
                    # Calculate average
                    avg_score = (security['score'] + perf_score) / 2
                    analysis_data['overall_score'] = f"{avg_score:.1f}/10"
                
            except Exception as llm_e:
                log(f"LLM analysis failed: {llm_e}")
                analysis_data['llm_analysis'] = "LLM analysis unavailable"
                analysis_data['pros'] = ["Functional website", "Active online presence"]
                analysis_data['cons'] = ["Limited analysis without LLM"]
                avg_score = (security['score'] + perf_score) / 2
                analysis_data['overall_score'] = f"{avg_score:.1f}/10"
        else:
            # Fallback without LLM
            analysis_data['llm_analysis'] = "LLM not available - using automated analysis"
            analysis_data['pros'] = ["Website is accessible", "Basic functionality present"]
            analysis_data['cons'] = security['issues'] + perf_issues
            avg_score = (security['score'] + perf_score) / 2
            analysis_data['overall_score'] = f"{avg_score:.1f}/10"
        
        # Generate recommendations
        recommendations = []
        if security['score'] < 7:
            recommendations.append("Implement comprehensive security headers (HSTS, CSP, X-Frame-Options)")
        if not website.startswith('https://'):
            recommendations.append("Migrate to HTTPS immediately")
        if perf_score < 7:
            recommendations.extend(perf_issues[:3])
        if cms_name != "Unknown" and cms_name in ["WordPress", "Drupal", "Joomla"]:
            recommendations.append(f"Ensure {cms_name} and all plugins are up-to-date")
        recommendations.append("Consider implementing a Web Application Firewall (WAF)")
        recommendations.append("Optimize images and enable lazy loading")
        recommendations.append("Implement CDN for global performance")
        
        analysis_data['suggestions'] = recommendations
        analysis_data['recommendations'] = recommendations  # Alias
        
        # Mitigation plan
        analysis_data['mitigation_plan'] = (
            "**Phase 1 (Immediate):** Address critical security vulnerabilities and SSL issues.\n\n"
            "**Phase 2 (1-2 months):** Upgrade outdated technologies and implement performance optimizations.\n\n"
            "**Phase 3 (3-6 months):** Modernize tech stack and implement advanced security measures."
        )
        
        # Missing/outdated technologies
        missing_tech = []
        if 'SSL/HTTPS' not in analysis_data.get('technologies_list', []):
            missing_tech.append("SSL/HTTPS Certificate")
        if not any('WAF' in str(t) for t in all_techs):
            missing_tech.append("Web Application Firewall (WAF)")
        if cms_name in ["WordPress", "Drupal"] and cms_confidence > 0.5:
            missing_tech.append(f"{cms_name} may need updates - verify latest version")
        
        analysis_data['technologies_missing_or_outdated'] = missing_tech
        
        # Security analysis summary
        security_summary = f"""
        **Security Score: {security['score']}/10**
        
        **Enabled:** {', '.join(security['security_headers']) if security['security_headers'] else 'None'}
        
        **Missing:** {', '.join(security['missing_headers']) if security['missing_headers'] else 'None'}
        
        **Issues:** {len(security['issues'])}
        
        **Recommendations:** {', '.join(security['recommendations'][:3])}
        """
        analysis_data['security_analysis'] = security_summary
        
        log(f"Analysis complete for {website}")
        return analysis_data
        
    except Exception as e:
        log(f"Analysis error for {website}: {e}")
        log(traceback.format_exc())
        return {
            'company_url': website,
            'company_name': 'Error',
            'error': str(e),
            'overall_score': '0/10',
            'pros': [],
            'cons': ['Analysis failed'],
            'suggestions': ['Unable to analyze - check URL'],
            'technologies_found': {},
            'technologies_missing_or_outdated': [],
            'security_analysis': 'Analysis failed',
        }

# =========================================================
# EMAIL FUNCTIONS
# =========================================================
def find_company_email(website: str) -> str:
    """Find company email from website"""
    log(f"Searching for email on {website}")
    
    try:
        session = requests.Session()
        session.headers.update({"User-Agent": os.environ.get("USER_AGENT")})
        
        contact_paths = ["/contact", "/contact-us", "/about", "/about-us"]
        
        for path in contact_paths:
            try:
                url = urljoin(website, path)
                response = session.get(url, timeout=10)
                if response.status_code == 200:
                    emails = re.findall(r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b', response.text)
                    if emails:
                        # Filter for business emails
                        for email in emails:
                            if any(kw in email.lower() for kw in ['info', 'contact', 'support', 'hello', 'cs']):
                                log(f"Found email: {email}")
                                return email
                time.sleep(0.5)
            except:
                continue
        
        # Fallback emails
        fallback_emails = {
            "tcs.com": "investor.relations@tcs.com",
            "infosys.com": "askus@infosys.com",
            "guvi.in": "cs@guvi.in",
        }
        
        domain = urlparse(website).netloc.replace('www.', '')
        for key, email in fallback_emails.items():
            if key in domain:
                log(f"Using fallback email: {email}")
                return email
        
        log("No email found")
        return ""
    
    except Exception as e:
        log(f"Email search error: {e}")
        return ""

def generate_professional_email(analysis_data: Dict) -> Tuple[str, str]:
    """Generate professional email with analysis summary"""
    
    company_name = analysis_data.get('company_name', 'Your Company')
    website = analysis_data.get('company_url', '')
    overall_score = analysis_data.get('overall_score', 'N/A')
    
    subject = f"Comprehensive Website Analysis Report - {company_name}"
    
    body = f"""
Dear {company_name} Team,

I hope this email finds you well. We recently conducted a comprehensive technical analysis of your website ({website}).

**ANALYSIS SUMMARY**

We performed an in-depth evaluation of your digital infrastructure, including technology stack assessment, security posture analysis, and performance metrics.

**Overall Score: {overall_score}**

**KEY FINDINGS:**

Strengths:
"""
    
    pros = analysis_data.get('pros', [])
    for pro in pros[:5]:
        body += f"✓ {pro}\n"
    
    body += "\nAreas for Improvement:\n"
    cons = analysis_data.get('cons', [])
    for con in cons[:5]:
        body += f"• {con}\n"
    
    body += "\n**TOP RECOMMENDATIONS:**\n\n"
    suggestions = analysis_data.get('suggestions', [])
    for i, suggestion in enumerate(suggestions[:5], 1):
        body += f"{i}. {suggestion}\n"
    
    body += f"""

**DETAILED REPORT ATTACHED**

Please find attached a comprehensive PDF report with detailed analysis, security assessment, technology breakdown, and implementation roadmap.

**HOW WE CAN HELP**

We specialize in:
• Website modernization and redesign
• Security audits and implementation
• Performance optimization
• Cloud migration and DevOps
• Technology stack upgrades

We would be delighted to discuss how we can help implement these recommendations and enhance your digital presence.

**NEXT STEPS**

I would love to schedule a brief call to discuss the findings and explore how we can support your goals. Please let me know your availability.

Best Regards,

Website Analysis Team
Email: susi230498@gmail.com
Phone: +91 8870297829

---
This analysis was conducted on {analysis_data.get('analysis_date', datetime.now().strftime('%Y-%m-%d'))}
© 2025 IAT TECHNOLOGIES. All rights reserved.
"""
    
    return subject, body

@retry(stop=stop_after_attempt(2), wait=wait_exponential(multiplier=1, min=2, max=5))
def send_email_with_attachment(subject: str, body: str, recipient: str, pdf_path: str = None):
    """Send email with optional PDF attachment"""
    
    sender_email = os.getenv("SENDER_EMAIL")
    smtp_password = os.getenv("SMTP_PASSWORD")
    
    if not all([sender_email, smtp_password, recipient]):
        return {"success": False, "error": "Missing email credentials"}
    
    msg = MIMEMultipart()
    msg['Subject'] = subject
    msg['From'] = sender_email
    msg['To'] = recipient
    
    # Add body
    msg.attach(MIMEText(body, 'plain'))
    
    # Add PDF attachment if provided
    if pdf_path and os.path.exists(pdf_path):
        try:
            with open(pdf_path, 'rb') as f:
                part = MIMEBase('application', 'octet-stream')
                part.set_payload(f.read())
                encoders.encode_base64(part)
                part.add_header(
                    'Content-Disposition',
                    f'attachment; filename= {os.path.basename(pdf_path)}'
                )
                msg.attach(part)
            log(f"Attached PDF: {pdf_path}")
        except Exception as e:
            log(f"Failed to attach PDF: {e}")
    
    try:
        with smtplib.SMTP("smtp.gmail.com", 587) as server:
            server.starttls()
            server.login(sender_email, smtp_password)
            server.send_message(msg)
            log(f"Email sent to {recipient}")
            return {"success": True, "error": None}
    except Exception as e:
        log(f"Email send failed: {e}")
        return {"success": False, "error": str(e)}

# =========================================================
# MAIN ANALYSIS WORKFLOW
# =========================================================
def run_complete_analysis(websites: List[str]):
    """Run complete analysis workflow for all websites"""
    
    results = {}
    
    for website in websites:
        with st.spinner(f"🔍 Analyzing {website}..."):
            # Perform analysis
            analysis_data = perform_comprehensive_analysis(website, llm)
            
            # Find email
            email = find_company_email(website)
            analysis_data['contact_email_found'] = email
            
            # Generate email
            subject, body = generate_professional_email(analysis_data)
            analysis_data['email_subject'] = subject
            analysis_data['email_body'] = body
            analysis_data['manual_email_text'] = body
            
            # Generate PDF report
            pdf_filename = f"report_{analysis_data['company_name'].replace(' ', '_')}_{datetime.now().strftime('%Y%m%d')}.pdf"
            pdf_path = os.path.join(os.getcwd(), pdf_filename)
            
            try:
                generate_company_profile_pdf(analysis_data, pdf_path)
                analysis_data['pdf_report_path'] = pdf_path
                st.session_state.pdf_reports[website] = pdf_path
                log(f"PDF generated: {pdf_path}")
            except Exception as pdf_e:
                log(f"PDF generation failed: {pdf_e}")
                analysis_data['pdf_report_path'] = None
            
            # Format JSON output
            json_output = format_json_output(website, analysis_data)
            st.session_state.json_results[website] = json_output
            
            # Auto-send email if recipient found
            if email and analysis_data.get('pdf_report_path'):
                send_result = send_email_with_attachment(subject, body, email, analysis_data['pdf_report_path'])
                analysis_data['auto_email_status'] = 'Sent' if send_result['success'] else 'Failed'
                analysis_data['email_error'] = send_result.get('error')
                
                st.session_state.email_status[website] = {
                    'sent': send_result['success'],
                    'reason': send_result.get('error'),
                    'recipient': email
                }
            else:
                analysis_data['auto_email_status'] = 'Not sent - no email found'
                st.session_state.email_status[website] = {
                    'sent': False,
                    'reason': 'No email found - use manual send',
                    'recipient': None
                }
            
            results[website] = analysis_data
            st.session_state.email_drafts[website] = {'subject': subject, 'body': body}
    
    st.session_state.analysis_results = results
    return results

# =========================================================
# STREAMLIT UI
# =========================================================

# Input Section
st.markdown("<div class='section-header'>📝 Step 1: Input Company Websites</div>", unsafe_allow_html=True)

input_method = st.radio("Choose input method:", ["Manual Entry", "Upload Excel File"])

websites = []

if input_method == "Manual Entry":
    website_input = st.text_area(
        "Enter website URLs (one per line or comma-separated):",
        value="https://www.guvi.in",
        height=100
    )
    if website_input:
        websites = [url.strip() for url in website_input.replace(',', '\n').split('\n') if url.strip()]

else:
    uploaded_file = st.file_uploader("Upload Excel file with 'company_url' column", type=['xlsx', 'xls'])
    
    if uploaded_file:
        try:
            # Save uploaded file temporarily
            temp_path = f"temp_{uploaded_file.name}"
            with open(temp_path, 'wb') as f:
                f.write(uploaded_file.getbuffer())
            
            websites = read_companies_from_excel(temp_path)
            st.success(f"✅ Loaded {len(websites)} URLs from Excel")
            st.write("URLs:", websites)
            
            # Clean up
            if os.path.exists(temp_path):
                os.remove(temp_path)
        except Exception as e:
            st.error(f"Error reading Excel: {e}")
    
    # Download sample Excel
    if st.button("📥 Download Sample Excel Template"):
        sample_path = "sample_companies.xlsx"
        create_sample_excel(sample_path)
        with open(sample_path, 'rb') as f:
            st.download_button(
                label="Click to Download",
                data=f,
                file_name="sample_companies.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
            )

# Run Analysis Button
st.markdown("<div class='section-header'>🚀 Step 2: Run Analysis</div>", unsafe_allow_html=True)

if st.button("🔍 Analyze Websites & Generate Reports", use_container_width=True, type="primary"):
    if not websites:
        st.error("Please enter at least one website URL")
    else:
        run_complete_analysis(websites)
        st.success("✅ Analysis complete! Scroll down to view results.")
        st.rerun()

# Results Section
st.markdown("<div class='section-header'>📊 Step 3: View Results & Download Reports</div>", unsafe_allow_html=True)

if st.session_state.analysis_results:
    
    # Summary metrics
    col1, col2, col3, col4 = st.columns(4)
    
    total_analyzed = len(st.session_state.analysis_results)
    emails_sent = sum(1 for status in st.session_state.email_status.values() if status.get('sent'))
    pdfs_generated = len(st.session_state.pdf_reports)
    avg_score = sum(
        float(data.get('overall_score', '0/10').split('/')[0]) 
        for data in st.session_state.analysis_results.values()
    ) / total_analyzed if total_analyzed > 0 else 0
    
    col1.metric("Websites Analyzed", total_analyzed)
    col2.metric("Emails Sent", emails_sent)
    col3.metric("PDF Reports", pdfs_generated)
    col4.metric("Avg Score", f"{avg_score:.1f}/10")
    
    # Download all results as Excel
    if st.button("📥 Download All Results as Excel"):
        excel_path = f"analysis_results_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx"
        save_results_to_excel(st.session_state.analysis_results, excel_path)
        
        with open(excel_path, 'rb') as f:
            st.download_button(
                label="Click to Download Excel",
                data=f,
                file_name=excel_path,
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
            )
    
    # Individual results
    for website, data in st.session_state.analysis_results.items():
        with st.expander(f"📄 {data.get('company_name', website)} - {data.get('overall_score', 'N/A')}", expanded=False):
            
            # Score badge
            score_val = float(data.get('overall_score', '0/10').split('/')[0])
            badge_class = 'score-high' if score_val >= 7 else 'score-medium' if score_val >= 4 else 'score-low'
            st.markdown(f"<span class='score-badge {badge_class}'>Score: {data.get('overall_score', 'N/A')}</span>", unsafe_allow_html=True)
            
            # Tabs for different sections
            tab1, tab2, tab3, tab4, tab5 = st.tabs(["📋 Overview", "🔧 Technologies", "🔒 Security", "📧 Email", "📥 Downloads"])
            
            with tab1:
                st.write(f"**Company:** {data.get('company_name', 'Unknown')}")
                st.write(f"**Website:** {website}")
                st.write(f"**CMS:** {data.get('cms', 'Unknown')} ({data.get('cms_confidence', 'N/A')})")
                st.write(f"**Hosting:** {data.get('hosting_provider', 'Unknown')}")
                
                col_a, col_b = st.columns(2)
                with col_a:
                    st.write("**Strengths:**")
                    for pro in data.get('pros', []):
                        st.write(f"✓ {pro}")
                
                with col_b:
                    st.write("**Improvements:**")
                    for con in data.get('cons', []):
                        st.write(f"• {con}")
            
            with tab2:
                techs = data.get('technologies_found', {})
                if isinstance(techs, dict):
                    for category, tech_list in techs.items():
                        if tech_list:
                            st.write(f"**{category.upper()}:** {', '.join(tech_list)}")
                
                missing = data.get('technologies_missing_or_outdated', [])
                if missing:
                    st.write("**Missing/Outdated:**")
                    for tech in missing:
                        st.write(f"⚠️ {tech}")
            
            with tab3:
                st.write(f"**Security Score:** {data.get('security_score', 'N/A')}")
                st.write(f"**Performance Score:** {data.get('performance_score', 'N/A')}")
                
                sec_details = data.get('security_analysis_detailed', {})
                if sec_details:
                    st.write(f"**HTTPS Enabled:** {'✅ Yes' if sec_details.get('https_enabled') else '❌ No'}")
                    if sec_details.get('security_headers'):
                        st.write(f"**Security Headers:** {', '.join(sec_details['security_headers'])}")
                    if sec_details.get('issues'):
                        st.write("**Issues:**")
                        for issue in sec_details['issues'][:5]:
                            st.write(f"• {issue}")
            
            with tab4:
                email_status = st.session_state.email_status.get(website, {})
                email = data.get('contact_email_found', 'Not found')
                
                st.write(f"**Detected Email:** {email}")
                st.write(f"**Auto-Send Status:** {data.get('auto_email_status', 'Not sent')}")
                
                if email_status.get('sent'):
                    st.success(f"✅ Email sent to {email_status.get('recipient')}")
                else:
                    st.warning(f"⚠️ {email_status.get('reason', 'Not sent')}")
                    
                    # Manual send option
                    st.write("**Manual Send:**")
                    manual_email = st.text_input(f"Enter email for {website}:", key=f"manual_{website}")
                    
                    if st.button(f"Send Email to {manual_email or 'recipient'}", key=f"send_{website}"):
                        if manual_email:
                            draft = st.session_state.email_drafts.get(website, {})
                            pdf_path = st.session_state.pdf_reports.get(website)
                            result = send_email_with_attachment(
                                draft.get('subject', 'Website Analysis'),
                                draft.get('body', ''),
                                manual_email,
                                pdf_path
                            )
                            if result['success']:
                                st.success(f"✅ Email sent to {manual_email}")
                            else:
                                st.error(f"❌ Failed: {result['error']}")
                        else:
                            st.warning("Please enter an email address")
                
                # Show email preview
                with st.expander("📧 View Email Draft"):
                    draft = st.session_state.email_drafts.get(website, {})
                    st.write(f"**Subject:** {draft.get('subject', '')}")
                    st.text_area("Body:", draft.get('body', ''), height=300, key=f"preview_{website}")
            
            with tab5:
                # Download PDF
                pdf_path = st.session_state.pdf_reports.get(website)
                if pdf_path and os.path.exists(pdf_path):
                    with open(pdf_path, 'rb') as f:
                        st.download_button(
                            label="📄 Download PDF Report",
                            data=f,
                            file_name=os.path.basename(pdf_path),
                            mime="application/pdf",
                            key=f"pdf_{website}"
                        )
                else:
                    st.info("PDF report not available")
                
                # Download JSON
                json_data = st.session_state.json_results.get(website, {})
                if json_data:
                    json_str = json.dumps(json_data, indent=2)
                    st.download_button(
                        label="📋 Download JSON Data",
                        data=json_str,
                        file_name=f"analysis_{data.get('company_name', 'company').replace(' ', '_')}.json",
                        mime="application/json",
                        key=f"json_{website}"
                    )

else:
    st.info("👆 Run the analysis above to see results here")

# Logs Section
st.markdown("<div class='section-header'>📜 Application Logs</div>", unsafe_allow_html=True)

if st.button("🗑️ Clear Logs"):
    st.session_state.logs = []
    st.rerun()

if st.session_state.logs:
    log_container = st.container(height=200)
    with log_container:
        for entry in st.session_state.logs[-100:]:
            st.text(entry)
else:
    st.info("No logs yet")

# Footer
st.markdown(
    """
    <hr>
    <div style='text-align:center; color: gray;'>
        Website Analysis System | © 2025 All Rights Reserved<br>
        Contact: susi230498@gmail.com | +91 8870297829
    </div>
    """,
    unsafe_allow_html=True,
)
