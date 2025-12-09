# import os
# from typing import List
# from dotenv import load_dotenv
# from langchain_community.embeddings import HuggingFaceEmbeddings
# from langchain_community.vectorstores import FAISS
# from langchain_text_splitters import RecursiveCharacterTextSplitter
# from langchain_community.document_loaders import WebBaseLoader
# from langchain_core.prompts import PromptTemplate
# from langchain_groq import ChatGroq
# from langchain_core.output_parsers import StrOutputParser
# from crewai import Agent, Task, Crew, Process
# from crewai_tools.tools import RagTool
# from tenacity import retry, stop_after_attempt, wait_exponential
# import smtplib
# from email.mime.text import MIMEText
# from email.mime.multipart import MIMEMultipart
# import re
# import streamlit as st
# import requests
# from urllib.parse import urljoin, urlparse
# import time
# import traceback # For better error logging
# # Force USER_AGENT
# os.environ["USER_AGENT"] = (
#     "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
#     "AppleWebKit/537.36 (KHTML, like Gecko) "
#     "Chrome/119.0.0.0 Safari/537.36"
# )
# # Load environment variables
# load_dotenv()
# # Streamlit UI setup
# st.set_page_config(page_title="IATT SOLUTIONS Multi-Company Website Analysis and Email Automation", layout="wide")
# # Header with Title (skipping logo)
# st.markdown("<h1 style='color: #1f77b4; margin: 0;'>IATT SOLUTIONS</h1>", unsafe_allow_html=True)
# st.markdown("<h2 style='color: #ff7f0e; margin: 0;'>Multi-Company Website Analysis and Email Automation</h2>", unsafe_allow_html=True)
# st.markdown(
#     "Analyze company websites (e.g., TCS, Infosys), identify technologies, "
#     "assess design, provide tailored suggestions, and send recommendations via email."
# )
# # Session state
# if "analysis_results" not in st.session_state:
#     st.session_state.analysis_results = {}
# if "email_status" not in st.session_state:
#     st.session_state.email_status = {}
# if "logs" not in st.session_state:
#     st.session_state.logs = []
# if "email_drafts" not in st.session_state:
#     st.session_state.email_drafts = {} # Store drafts for manual send
# # Custom logging
# def log(message):
#     st.session_state.logs.append(message)
#     print(message)
# # Display environment variables (masked)
# log(f"GROQ_API_KEY: {'Set' if os.getenv('GROQ_API_KEY') else 'Not set'}")
# log(f"SENDER_EMAIL: {os.getenv('SENDER_EMAIL') if os.getenv('SENDER_EMAIL') else 'Not set'}")
# log(f"SMTP_PASSWORD: {'Set' if os.getenv('SMTP_PASSWORD') else 'Not set'}")
# log(f"USER_AGENT: {os.getenv('USER_AGENT')}")
# # Initialize LLM
# def get_llm():
#     try:
#         llm = ChatGroq(
#             model="groq/llama-3.1-8b-instant",
#             temperature=0.2,
#             api_key=os.getenv("GROQ_API_KEY"),
#             max_retries=3,
#             max_tokens=1000
#         )
#         log("LLM initialized successfully.")
#         return llm
#     except Exception as e:
#         log(f"LLM initialization failed: {e}")
#         st.error("LLM unavailable. Check GROQ_API_KEY and quota.")
#         st.stop()
# llm = get_llm()
# # Test LLM (optional, comment out if slow)
# try:
#     test_response = llm.invoke("Test query: What is the capital of France?")
#     log(f"LLM Test Response: {test_response.content[:50]}...")
# except Exception as e:
#     log(f"LLM Test Failed: {e}")
# # Fallback analysis
# FALLBACK_ANALYSIS = """
# # Fallback Analysis for {website}
# Unable to process detailed RAG query. Generic analysis:
# ## Company Details
# - Company: Unknown
# - Website: {website}
# - Industry: IT Services & Consulting
# ## Technologies Used
# - Frontend: HTML/CSS/JS, likely React
# - Backend: Java/Node.js
# - Hosting: AWS/Azure
# ## Design Assessment
# - Responsive: Likely yes
# - SEO-Optimized: Moderate
# - Modern: Likely uses basic frameworks
# ## Pros and Cons
# - Pros: Functional design, enterprise-grade
# - Cons: Limited SEO, potential security gaps
# ## Suggestions
# - **Security**: OWASP ZAP, Cloudflare WAF
# - **Latest Tech**: WebAssembly, GenAI APIs
# - **Domain-Specific**: SAP S/4HANA, Salesforce
# """
# # Predefined fallback emails (updated with verified guvi)
# FALLBACK_EMAILS = {
#     "https://www.tcs.com": "investor.relations@tcs.com",
#     "https://www.infosys.com": "askus@infosys.com",
#     "https://www.guvi.in": "cs@guvi.in", # Verified from /contact/
#     "https://guvi.in": "cs@guvi.in" # Handle without www
# }
# # --- RAG Analyzer Tool ---
# class RAGAnalyzerTool(RagTool):
#     name: str = "RAG Website Analyzer"
#     description: str = "Analyzes website content for technologies, design completeness, and improvement suggestions."
#     @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=4, max=10))
#     def load_web_content(self, loader):
#         return loader.load()
#     def _run(self, sources: List[str]) -> str:
#         log(f"USER_AGENT in RAGAnalyzerTool: {os.environ.get('USER_AGENT')}")
#         documents = []
#         for source in sources:
#             try:
#                 if source.startswith("http"):
#                     loader = WebBaseLoader(
#                         source, header_template={"User-Agent": os.environ.get("USER_AGENT")}
#                     )
#                     docs = self.load_web_content(loader)
#                     documents.extend(docs)
#                 else:
#                     log(f"Skipping invalid source: {source}")
#                     continue
#             except Exception as e:
#                 log(f"Error loading source {source}: {e}")
#                 continue
#         if not documents:
#             return FALLBACK_ANALYSIS.format(website=sources[0] if sources else "Unknown")
#         try:
#             text_splitter = RecursiveCharacterTextSplitter(chunk_size=500, chunk_overlap=100)
#             splits = text_splitter.split_documents(documents)[:10]
#             vectorstore = FAISS.from_documents(splits, HuggingFaceEmbeddings(model_name="all-MiniLM-L6-v2"))
#             retriever = vectorstore.as_retriever(search_kwargs={"k": 3})
#             query = (
#                 "Analyze the website to identify technologies used (frontend, backend, frameworks, hosting), "
#                 "assess if the design is complete (responsive, SEO-optimized, modern), and suggest improvements "
#                 "for security (e.g., WAF), latest tech (e.g., WebAssembly), and domain-specific software (e.g., SAP for IT consulting)."
#             )
#             context_docs = retriever.invoke(query)
#             context = "\n\n".join([doc.page_content for doc in context_docs])[:1000]
#             prompt = PromptTemplate(
#                 template=(
#                     "Context: {context}\n\nQuestion: {question}\n\nProvide a structured analysis in markdown format with sections: "
#                     "Company Details, Technologies Used, Design Assessment, Pros and Cons, Suggestions (security, latest tech, domain-specific software). "
#                     "Keep response concise (under 500 words)."
#                 ),
#                 input_variables=["context", "question"]
#             )
#             chain = prompt | llm | StrOutputParser()
#             @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=4, max=10))
#             def invoke_chain(chain, input_data):
#                 response = chain.invoke(input_data)
#                 if not response or response.strip() == "":
#                     raise ValueError("Empty LLM response - retrying...")
#                 return response
#             analysis = invoke_chain(chain, {"context": context, "question": query})
#             return analysis if analysis else FALLBACK_ANALYSIS.format(website=sources[0] if sources else "Unknown")
#         except Exception as e:
#             log(f"RAG Error: {e}")
#             return FALLBACK_ANALYSIS.format(website=sources[0] if sources else "Unknown")
# # --- Enhanced Email Collector Agent ---
# class EmailCollectorAgent:
#     def __init__(self, llm):
#         self.llm = llm
#         self.session = requests.Session()
#         self.session.headers.update({"User-Agent": os.environ.get("USER_AGENT", "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36")})
#     @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=2, max=5))
#     def probe_contact_page(self, base_url: str, path: str) -> str:
#         try:
#             url = urljoin(base_url, path.lstrip('/'))
#             response = self.session.get(url, timeout=10)
#             if response.status_code == 200:
#                 return response.text
#             return ""
#         except Exception as e:
#             log(f"Probe failed for {url}: {e}")
#             return ""
#     def find_email(self, base_url: str) -> str:
#         log(f"Searching contacts for {base_url}...")
       
#         # Common contact paths (added /contact/ explicitly)
#         contact_paths = [
#             "/contact", "/contact/", "/contact-us", "/contacts", "/get-in-touch",
#             "/about", "/about-us", "/support", "/help", "/info"
#         ]
       
#         domain = urlparse(base_url).netloc.replace("www.", "") # e.g., 'guvi.in'
#         content_sources = []
       
#         # Probe each path
#         for path in contact_paths:
#             content = self.probe_contact_page(base_url, path)
#             if content:
#                 content_sources.append(content)
#                 log(f"Found content at {path}")
#             time.sleep(0.5)
       
#         # Fallback: Homepage
#         if not content_sources:
#             try:
#                 response = self.session.get(base_url, timeout=10)
#                 content_sources.append(response.text)
#                 log("Fallback to homepage")
#             except Exception as e:
#                 log(f"Homepage load failed: {e}")
#                 return ""
       
#         # Extract & log all emails for debug
#         full_content = "\n".join(content_sources)
#         email_pattern = r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b'
#         all_emails = re.findall(email_pattern, full_content)
#         log(f"All emails found: {list(set(all_emails))}") # Debug: Print all
       
#         # Filter business
#         business_keywords = ["info", "contact", "support", "relations", "sales", "team", "hello", "cs"]
#         company_emails = []
#         for email in set(all_emails):
#             email_lower = email.lower()
#             if f"@{domain}" in email_lower or f"@{domain.replace('.', '')}" in email_lower: # Flexible domain
#                 log(f"Domain match: {email}")
#                 return email
#             if any(keyword in email_lower for keyword in business_keywords):
#                 company_emails.append(email)
       
#         if company_emails:
#             selected = company_emails[0]
#             log(f"Selected email: {selected} (keyword match)")
#             return selected
       
#         # Fallback
#         fallback_key = base_url.strip("/")
#         fallback = FALLBACK_EMAILS.get(fallback_key, "")
#         if fallback:
#             log(f"Using fallback: {fallback}")
#             return fallback
#         log("No valid company email found – skipping auto-send.")
#         return ""
# # --- Markdown to HTML ---
# def markdown_to_html(markdown_text):
#     # Basic conversion (improve if needed with markdown lib)
#     html = markdown_text.replace('# ', '<h1>').replace('## ', '<h2>').replace('### ', '<h3>')
#     html = html.replace('\n* ', '\n<li>').replace('\n', '<br>\n')
#     html = re.sub(r'\[(.*?)\]\((.*?)\)', r'<a href="\2">\1</a>', html)
#     return f'<html><body>{html}</body></html>'
# # --- Deduplicate Email Content ---
# def deduplicate_email_content(email_draft: str) -> str:
#     lines = email_draft.split('\n')
#     seen = set()
#     deduplicated_lines = []
#     for line in lines:
#         if line.strip() and line not in seen:
#             seen.add(line)
#             deduplicated_lines.append(line)
#     return '\n'.join(deduplicated_lines)
# # --- Send Email (with retry & better logging) ---
# @retry(stop=stop_after_attempt(2), wait=wait_exponential(multiplier=1, min=2, max=5))
# def send_email(subject, markdown_body, recipient_email):
#     sender_email = os.getenv("SENDER_EMAIL")
#     smtp_password = os.getenv("SMTP_PASSWORD")
#     smtp_server = "smtp.gmail.com"
#     smtp_port = 587
#     if not all([sender_email, smtp_password, recipient_email]):
#         error_msg = "Missing sender_email, password, or recipient."
#         log(f"Send error: {error_msg}")
#         return {"success": False, "error": error_msg}
#     msg = MIMEMultipart('alternative')
#     msg['Subject'] = subject
#     msg['From'] = sender_email
#     msg['To'] = recipient_email
#     msg['Disposition-Notification-To'] = sender_email
#     html_body = markdown_to_html(markdown_body)
#     plain_part = MIMEText(markdown_body, 'plain')
#     html_part = MIMEText(html_body, 'html')
#     msg.attach(plain_part)
#     msg.attach(html_part)
#     try:
#         with smtplib.SMTP(smtp_server, smtp_port) as server:
#             server.starttls()
#             server.login(sender_email, smtp_password)
#             server.send_message(msg)
#             log(f"Email sent successfully to {recipient_email}!")
#             return {"success": True, "error": None}
#     except smtplib.SMTPAuthenticationError as e:
#         error_msg = f"Auth failed: {e}. Check App Password (if 2FA on)."
#         log(error_msg)
#         return {"success": False, "error": error_msg}
#     except smtplib.SMTPRecipientsRefused as e:
#         error_msg = f"Recipient {recipient_email} rejected: {e}."
#         log(error_msg)
#         return {"success": False, "error": error_msg}
#     except Exception as e:
#         error_msg = f"Send error to {recipient_email}: {e}\n{traceback.format_exc()}"
#         log(error_msg)
#         return {"success": False, "error": error_msg}
# # --- Agents (unchanged) ---
# researcher = Agent(
#     role="Website Researcher",
#     goal="Analyze websites for technologies, design completeness, and improvement suggestions.",
#     backstory="Expert web analyst skilled in identifying tech stacks and design quality.",
#     verbose=True,
#     allow_delegation=False,
#     tools=[RAGAnalyzerTool()],
#     llm=llm
# )
# recommendation_analyst = Agent(
#     role="Recommendation Analyst",
#     goal="Provide tailored tech and software recommendations for IT consulting companies.",
#     backstory="Strategic consultant specializing in security, modern tech, and domain-specific solutions.",
#     verbose=True,
#     allow_delegation=False,
#     llm=llm
# )
# email_specialist = Agent(
#     role="Email Specialist",
#     goal="Draft professional emails with analysis and recommendations.",
#     backstory="Communications expert crafting compelling business outreach emails.",
#     verbose=True,
#     allow_delegation=False,
#     llm=llm
# )
# # --- Streamlit Input ---
# st.header("Input Company Websites")
# website_input = st.text_input(
#     "Enter company website URLs (comma-separated)",
#     value="https://www.guvi.in/"
# )
# # Test SMTP Button
# st.header("SMTP Test (Optional)")
# if st.button("Test SMTP Connection (Sends to your email)"):
#     test_recipient = st.text_input("Your test email:", value=os.getenv("SENDER_EMAIL", ""))
#     if test_recipient:
#         test_subject = "SMTP Test from App"
#         test_body = "If you receive this, SMTP works!"
#         result = send_email(test_subject, test_body, test_recipient)
#         if result["success"]:
#             st.success("SMTP Test: SUCCESS")
#         else:
#             st.error(f"SMTP Test: FAILED - {result['error']}")
#     else:
#         st.warning("Enter your email for testing.")
# # Validate URLs
# def is_valid_url(url):
#     return url.startswith("http://") or url.startswith("https://")
# # Create tasks (unchanged)
# def create_tasks(website):
#     return [
#         Task(
#             description=(
#                 f"Analyze the website {website} to identify technologies used "
#                 "(frontend, backend, frameworks, hosting), assess design, "
#                 "and suggest improvements for security, latest tech, domain-specific software."
#             ),
#             expected_output="A markdown report with sections: Company Details, Technologies Used, Design Assessment, Pros and Cons, Suggestions.",
#             agent=researcher
#         ),
#         Task(
#             description=(
#                 f"Based on the analysis of {website}, provide tailored recommendations "
#                 "for security, latest technologies, and domain-specific software to improve the tech stack. "
#                 "Format as a markdown table."
#             ),
#             expected_output="A markdown table listing recommended tools/strategies, descriptions, and benefits.",
#             agent=recommendation_analyst
#         ),
#         Task(
#             description=(
#                 f"Draft a professional email for {website} summarizing the website analysis and recommendations, "
#                 "with a call to action for a consultation. Ensure the email is concise, professional, and avoids repetition of content. "
#                 "Use the following structure:\n"
#                 "- Greeting\n"
#                 "- Brief introduction of the analysis process\n"
#                 "- Website Analysis Summary (include overall score, strengths, weaknesses)\n"
#                 "- Recommendations (list key suggestions)\n"
#                 "- Call to Action (offer consultation)\n"
#                 "- Closing with signature\n"
#                 "Do not repeat any sections or sentences unnecessarily."
#             ),
#             expected_output=(
#                 "A professional email draft in markdown format with subject and body, "
#                 "following the specified structure without repeated content."
#             ),
#             agent=email_specialist
#         )
#     ]
# # --- Run Crew & Send Emails (updated to store drafts) ---
# def run_crew_and_send_emails(websites):
#     results = {}
#     email_status = {}
#     email_drafts = {} # Local for this run
#     email_collector_agent = EmailCollectorAgent(llm)
#     for website in websites:
#         with st.spinner(f"Analyzing {website}..."):
#             recipient = email_collector_agent.find_email(website)
#             log(f"Auto-detected recipient for {website}: {recipient or 'None'}")
#             # Run crew regardless
#             crew = Crew(
#                 agents=[researcher, recommendation_analyst, email_specialist],
#                 tasks=create_tasks(website),
#                 process=Process.sequential,
#                 verbose=True
#             )
#             try:
#                 result = crew.kickoff()
#                 email_draft_raw = crew.tasks[-1].output.raw if hasattr(crew.tasks[-1], 'output') and crew.tasks[-1].output else str(result)
               
#                 # Process draft
#                 subject_match = re.search(r'## Subject: (.*?)\n', email_draft_raw)
#                 subject = subject_match.group(1) if subject_match else f"Website Analysis for {website}"
#                 email_draft = deduplicate_email_content(email_draft_raw)
#                 signature = "\n\nBest Regards,\nSathish kumar\nIATT SOLUTIONS\n8870297829"
#                 full_email_body = email_draft + signature
               
#                 # Store processed draft
#                 email_drafts[website] = {"subject": subject, "body": full_email_body}
#                 st.session_state.email_drafts[website] = email_drafts[website] # Persist
               
#                 results[website] = {"tasks": crew.tasks, "result": result, "recipient": recipient}
#                 # Auto-send if recipient found
#                 if recipient:
#                     send_result = send_email(subject, full_email_body, recipient)
#                     email_status[website] = {"sent": send_result["success"], "reason": send_result["error"] if not send_result["success"] else None, "recipient": recipient}
#                 else:
#                     email_status[website] = {"sent": False, "reason": "No auto-email; use manual send below", "recipient": None}
#             except Exception as e:
#                 log(f"Crew execution failed for {website}: {e}")
#                 results[website] = None
#                 email_status[website] = {"sent": False, "reason": f"Crew error: {e}", "recipient": None}
#     return results, email_status, email_drafts
# # --- Manual Send Function ---
# def manual_send_email(website):
#     if website not in st.session_state.email_drafts:
#         st.error("No draft available. Run analysis first.")
#         return
   
#     draft = st.session_state.email_drafts[website]
#     manual_recipient = st.text_input(f"Manual Email for {website}:", key=f"manual_{website}")
   
#     col1, col2 = st.columns(2)
#     with col1:
#         if st.button(f"Send Manually to {manual_recipient or 'Enter Email'}", key=f"send_{website}"):
#             if not manual_recipient:
#                 st.warning("Enter an email address.")
#                 return
#             result = send_email(draft["subject"], draft["body"], manual_recipient)
#             if result["success"]:
#                 st.success(f"Manual email sent to {manual_recipient} for {website}!")
#                 # Update status
#                 if website in st.session_state.email_status:
#                     st.session_state.email_status[website] = {"sent": True, "reason": None, "recipient": manual_recipient}
#             else:
#                 st.error(f"Manual send failed: {result['error']}")
#     with col2:
#         if st.button("View Draft", key=f"view_{website}"):
#             st.markdown("### Email Draft")
#             st.markdown(f"**Subject:** {draft['subject']}")
#             st.markdown(draft['body'])
# # --- Streamlit Button ---
# if st.button("Analyze Websites and Send Emails"):
#     websites = [url.strip() for url in website_input.split(",") if url.strip()]
#     if not websites or not all(is_valid_url(url) for url in websites):
#         st.error("Invalid website URL(s). Must start with http:// or https://")
#     else:
#         st.session_state.analysis_results, st.session_state.email_status, _ = run_crew_and_send_emails(websites)
#         st.rerun() # Refresh to show manual options
# # Display results
# st.header("Analysis Results")
# for website, result_data in st.session_state.analysis_results.items():
#     with st.expander(f"Results for {website}"):
#         if result_data and result_data["result"]:
#             recipient = result_data.get("recipient", "Not found")
#             st.info(f"**Auto-Detected Email**: {recipient}")
           
#             for task in result_data["tasks"]:
#                 if hasattr(task, 'output') and task.output:
#                     st.markdown(f"**{task.agent.role} Output:**")
#                     st.markdown(task.output.raw)
           
#             status = st.session_state.email_status.get(website) or {}
#             if status.get("sent"):
#                 st.success("**Email Status**: Sent successfully")
#             else:
#                 reason = status.get("reason", "Unknown failure")
#                 st.warning(f"**Email Status**: {reason}")
#                 if "use manual send" in reason.lower():
#                     st.info("📧 Use the manual send option below.")
#                 manual_send_email(website) # Show manual input/button here
           
#             if status.get("reason") and "Auth failed" in str(status.get("reason", "")):
#                 st.warning("Fix: Use Gmail App Password (Google Account > Security > 2-Step Verification > App Passwords).")
#         else:
#             st.markdown("**No results available.**")
# # Clear Logs Button
# if st.button("Clear Logs"):
#     st.session_state.logs = []
#     st.rerun()
# # Display logs (now as a visible section, not expander, for better visibility)
# st.header("Logs")
# if st.session_state.logs:
#     for log_entry in st.session_state.logs[-50:]: # Last 50 for brevity
#         st.text(log_entry)
# else:
#     st.info("No logs yet. Run the analysis to generate logs.")

import os
from typing import List
from dotenv import load_dotenv
from langchain_community.embeddings import HuggingFaceEmbeddings
from langchain_community.vectorstores import FAISS
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_community.document_loaders import WebBaseLoader
from langchain_core.prompts import PromptTemplate
from langchain_groq import ChatGroq
from langchain_core.output_parsers import StrOutputParser
from pydantic import BaseModel, Field
from tenacity import retry, stop_after_attempt, wait_exponential
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
import re
import streamlit as st
import requests
from urllib.parse import urljoin, urlparse
import time
import traceback
import markdown
# =========================================================
# BASIC CONFIGURATION
# =========================================================
os.environ["USER_AGENT"] = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/119.0.0.0 Safari/537.36"
)
load_dotenv()
st.set_page_config(
    page_title="IAT SOLUTIONS - Website Analysis and Email Automation",
    layout="wide",
    page_icon="🌐",
)
# =========================================================
# CUSTOM CSS FOR CLEAN UI
# =========================================================
st.markdown(
    """
    <style>
        body {
            background-color: #f9fafc;
        }
        .main-title {
            text-align: left center;
            padding: 0px 0px 0px 300px;
            color: #1f77b4;
            font-size: 48px;
            font-weight: bold;
            margin-bottom: 5px;
        }
        .subtitle {
            text-align: center;
            color: #ff7f0e;
            font-size: 48px;
            margin-bottom: 20px;
        }
        .section-header {
            background-color: #1f77b4;
            color: white;
            padding: 10px;
            border-radius: 5px;
            font-size: 20px;
            margin-top: 20px;
        }
        .card {
            background-color: #ffffff;
            padding: 15px;
            border-radius: 10px;
            box-shadow: 1px 1px 6px rgba(0,0,0,0.1);
            margin-bottom: 10px;
        }
    </style>
    """,
    unsafe_allow_html=True,
)
# =========================================================
# HEADER
# =========================================================
header_col1, header_col2 = st.columns([1, 4])
with header_col1:
    logo_path = os.getenv("LOGO_PATH", r"C:\Users\sathish\OneDrive\Pictures\project-logo.png")
    if os.path.exists(logo_path):
        st.image(logo_path, width=150)
    else:
        st.warning("Logo file not found. Please check the path or set LOGO_PATH in .env.")
with header_col2:
    st.markdown("<div class='main-title'>IAT TECHNOLOGIES</div>", unsafe_allow_html=True)
    st.markdown(
        "<div class='subtitle'>Multi-Company Website Analysis & Email Automation</div>",
        unsafe_allow_html=True,
    )
st.markdown(
    "Analyze company websites (e.g., TCS, Infosys, GUVI), identify technologies, "
    "assess design quality, provide improvement suggestions, and automate professional outreach emails."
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
if "manual_recipient" not in st.session_state:
    st.session_state.manual_recipient = {}
def log(message):
    st.session_state.logs.append(message)
    print(message)
log(f"GROQ_API_KEY: {'Set' if os.getenv('GROQ_API_KEY') else 'Not set'}")
log(f"SENDER_EMAIL: {os.getenv('SENDER_EMAIL') if os.getenv('SENDER_EMAIL') else 'Not set'}")
log(f"SMTP_PASSWORD: {'Set' if os.getenv('SMTP_PASSWORD') else 'Not set'}")
log(f"USER_AGENT: {os.getenv('USER_AGENT')}")
# =========================================================
# LLM INITIALIZATION (With Hugging Face Fallback)
# =========================================================
def get_llm():
    # First, try Groq
    try:
        llm = ChatGroq(
            model="llama-3.1-8b-instant",
            temperature=0.1,
            api_key=os.getenv("GROQ_API_KEY"),
            max_retries=3,
            max_tokens=4096,
        )
        # Test the LLM
        test_response = llm.invoke("Test query: What is the capital of France?")
        if test_response and "Paris" in test_response.content.lower():
            log("Groq LLM initialized and tested successfully.")
            return llm
        else:
            raise ValueError("Groq test response invalid")
    except Exception as groq_e:
        log(f"Groq LLM initialization/test failed: {groq_e}. Falling back to Hugging Face local model.")

    # Fallback to Hugging Face local model
    try:
        from langchain_huggingface import HuggingFacePipeline
        from transformers import AutoTokenizer, AutoModelForCausalLM, pipeline

        # Use a lightweight model for faster inference (e.g., Mistral-7B or Phi-2; adjust based on hardware)
        model_name = "microsoft/DialoGPT-medium"  # Or "mistralai/Mistral-7B-Instruct-v0.1" for better quality but slower
        tokenizer = AutoTokenizer.from_pretrained(model_name)
        if tokenizer.pad_token is None:
            tokenizer.pad_token = tokenizer.eos_token

        model = AutoModelForCausalLM.from_pretrained(model_name)
        pipe = pipeline(
            "text-generation",
            model=model,
            tokenizer=tokenizer,
            max_new_tokens=512,  # Limit for speed
            temperature=0.1,
            do_sample=True,
            pad_token_id=tokenizer.eos_token_id,
        )

        llm_fallback = HuggingFacePipeline(pipeline=pipe)
        log("Hugging Face LLM fallback initialized successfully.")

        # Quick test
        test_prompt = "What is the capital of France?"
        test_response = llm_fallback.invoke(test_prompt)
        if "Paris" in test_response.lower():
            log("Hugging Face LLM test passed.")
        else:
            log("Hugging Face LLM test warning: Response may not be perfect, but proceeding.")

        return llm_fallback
Unable to process detailed RAG query. Generic analysis based on {website}:
## Company Details
- Company: Unknown (likely edtech/IT training from URL)
- Website: {website}
- Industry: IT Services & Consulting / EdTech
## Technologies Used
- Frontend: HTML/CSS/JS, likely React/Vue
- Backend: Node.js/Python/Django
- Hosting: AWS/Azure/Vercel
## Design Assessment
- Responsive: Likely yes
- SEO-Optimized: Moderate
- Modern: Uses modern frameworks
## Pros and Cons
- Pros: Functional, user-focused
- Cons: Potential outdated elements
## Suggestions
- **Security**: OWASP ZAP, Cloudflare WAF
- **Latest Tech**: WebAssembly, GenAI APIs
- **Domain-Specific**: Moodle/LMS integrations, SAP for enterprise
"""
# Predefined fallback emails
FALLBACK_EMAILS = {
    "https://www.tcs.com": "investor.relations@tcs.com",
    "https://www.infosys.com": "askus@infosys.com",
    "https://www.guvi.in": "cs@guvi.in",
    "https://guvi.in": "cs@guvi.in"
}
# Input schema for RAG tool
class RAGToolInput(BaseModel):
    sources: List[str] = Field(..., description="List of website URLs or sources to analyze.")
# --- RAG Analyzer Tool ---
class RAGAnalyzerTool:
    def __init__(self, llm=None):
        self.llm = llm

    def run(self, sources: List[str]) -> str:
        log(f"USER_AGENT in RAGAnalyzerTool: {os.environ.get('USER_AGENT')}")
        documents = []
        for source in sources:
            try:
                if source.startswith("http"):
                    loader = WebBaseLoader(
                        source, header_template={"User-Agent": os.environ.get("USER_AGENT")}
                    )
                    docs = loader.load()
                    documents.extend(docs)
                else:
                    log(f"Skipping invalid source: {source}")
                    continue
            except Exception as e:
                log(f"Error loading source {source}: {e}")
                continue
        if not documents:
            return FALLBACK_ANALYSIS.format(website=sources[0] if sources else "Unknown")
        try:
            text_splitter = RecursiveCharacterTextSplitter(chunk_size=500, chunk_overlap=100)
            splits = text_splitter.split_documents(documents)[:10]
            vectorstore = FAISS.from_documents(splits, HuggingFaceEmbeddings(model_name="all-MiniLM-L6-v2"))
            retriever = vectorstore.as_retriever(search_kwargs={"k": 3})
            website_url = sources[0]
            query = f"Analyze ONLY {website_url}. Tech stack, design quality, suggestions."
            context_docs = retriever.invoke(query)
            context = "\n\n".join([doc.page_content for doc in context_docs])[:800]
            if self.llm is None:
                analysis = FALLBACK_ANALYSIS.format(website=website_url)
            else:
                prompt = PromptTemplate(
                    template=(
                        f"URL: {website_url}\nContext: {{context}}\n\nQuestion: {{question}}\n\n"
                        "Short markdown: Company Details (URL), Technologies, Design, Pros/Cons, Suggestions. Under 300 words."
                    ),
                    input_variables=["context", "question"]
                )
                chain = prompt | self.llm | StrOutputParser()
                @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=4, max=10))
                def invoke_chain(chain, input_data):
                    response = chain.invoke(input_data)
                    if not response or len(response.strip()) < 100:
                        raise ValueError("Short LLM response - retrying...")
                    return response.strip()
                analysis = invoke_chain(chain, {"context": context, "question": query})
            log(f"RAG analysis length: {len(analysis)} chars")
            return analysis if analysis else FALLBACK_ANALYSIS.format(website=website_url)
        except Exception as e:
            log(f"RAG Error: {e}")
            return FALLBACK_ANALYSIS.format(website=sources[0] if sources else "Unknown")
# --- Enhanced Email Collector Agent ---
class EmailCollectorAgent:
    def __init__(self, llm):
        self.llm = llm
        self.session = requests.Session()
        self.session.headers.update({"User-Agent": os.environ.get("USER_AGENT", "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36")})
    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=2, max=5))
    def probe_contact_page(self, base_url: str, path: str) -> str:
        try:
            url = urljoin(base_url, path.lstrip('/'))
            response = self.session.get(url, timeout=10)
            if response.status_code == 200:
                return response.text
            return ""
        except Exception as e:
            log(f"Probe failed for {url}: {e}")
            return ""
    def find_email(self, base_url: str) -> str:
        log(f"Searching contacts for {base_url}...")
        contact_paths = [
            "/contact", "/contact/", "/contact-us", "/contacts", "/get-in-touch",
            "/about", "/about-us", "/support", "/help", "/info"
        ]
        domain = urlparse(base_url).netloc.replace("www.", "")
        content_sources = []
        for path in contact_paths:
            content = self.probe_contact_page(base_url, path)
            if content:
                content_sources.append(content)
                log(f"Found content at {path}")
            time.sleep(0.5)
        if not content_sources:
            try:
                response = self.session.get(base_url, timeout=10)
                content_sources.append(response.text)
                log("Fallback to homepage")
            except Exception as e:
                log(f"Homepage load failed: {e}")
                return ""
        full_content = "\n".join(content_sources)
        email_pattern = r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b'
        all_emails = re.findall(email_pattern, full_content)
        log(f"All emails found: {list(set(all_emails))}")
        business_keywords = ["info", "contact", "support", "relations", "sales", "team", "hello", "cs"]
        company_emails = []
        for email in set(all_emails):
            email_lower = email.lower()
            if f"@{domain}" in email_lower or f"@{domain.replace('.', '')}" in email_lower:
                log(f"Domain match: {email}")
                return email
            if any(keyword in email_lower for keyword in business_keywords):
                company_emails.append(email)
        if company_emails:
            selected = company_emails[0]
            log(f"Selected email: {selected} (keyword match)")
            return selected
        fallback_key = base_url.strip("/")
        fallback = FALLBACK_EMAILS.get(fallback_key, "")
        if fallback:
            log(f"Using fallback: {fallback}")
            return fallback
        log("No valid company email found – skipping auto-send.")
        return ""
# --- Markdown to HTML ---
def markdown_to_html(markdown_text):
    try:
        html = markdown.markdown(markdown_text, extensions=['extra', 'fenced_code', 'tables'])
        return f'<html><body>{html}</body></html>'
    except Exception as e:
        log(f"Markdown conversion error: {e}")
        html = markdown_text.replace('# ', '<h1>').replace('## ', '<h2>').replace('### ', '<h3>')
        html = html.replace('#### ', '<h4>').replace('##### ', '<h5>')
        html = html.replace('\n* ', '\n<ul><li>').replace('\n- ', '\n<ul><li>')
        html = html.replace('\n1. ', '\n<ol><li>').replace('\n', '<br>\n')
        html = re.sub(r'\[(.*?)\]\((.*?)\)', r'<a href="\2">\1</a>', html)
        html = html.replace('<ul><li>', '<ul><li>').replace('</ul>', '</ul>')
        return f'<html><body>{html}</body></html>'
# --- Deduplicate Email Content ---
def deduplicate_email_content(email_draft: str) -> str:
    lines = email_draft.split('\n')
    seen = set()
    deduplicated_lines = []
    for line in lines:
        if line.strip() and line not in seen:
            seen.add(line)
            deduplicated_lines.append(line)
    return '\n'.join(deduplicated_lines)
# --- Send Email ---
@retry(stop=stop_after_attempt(2), wait=wait_exponential(multiplier=1, min=2, max=5))
def send_email(subject, markdown_body, recipient_email):
    sender_email = os.getenv("SENDER_EMAIL")
    smtp_password = os.getenv("SMTP_PASSWORD")
    smtp_server = "smtp.gmail.com"
    smtp_port = 587
    if not all([sender_email, smtp_password, recipient_email]):
        error_msg = "Missing sender_email, password, or recipient."
        log(f"Send error: {error_msg}")
        return {"success": False, "error": error_msg}
    msg = MIMEMultipart('alternative')
    msg['Subject'] = subject
    msg['From'] = sender_email
    msg['To'] = recipient_email
    msg['Disposition-Notification-To'] = sender_email
    html_body = markdown_to_html(markdown_body)
    plain_part = MIMEText(markdown_body, 'plain')
    html_part = MIMEText(html_body, 'html')
    msg.attach(plain_part)
    msg.attach(html_part)
    try:
        with smtplib.SMTP(smtp_server, smtp_port) as server:
            server.starttls()
            server.login(sender_email, smtp_password)
            server.send_message(msg)
            log(f"Email sent successfully to {recipient_email}!")
            return {"success": True, "error": None}
    except smtplib.SMTPAuthenticationError as e:
        error_msg = f"Auth failed: {e}. Check App Password (if 2FA on)."
        log(error_msg)
        return {"success": False, "error": error_msg}
    except smtplib.SMTPRecipientsRefused as e:
        error_msg = f"Recipient {recipient_email} rejected: {e}."
        log(error_msg)
        return {"success": False, "error": error_msg}
    except Exception as e:
        error_msg = f"Send error to {recipient_email}: {e}\n{traceback.format_exc()}"
        log(error_msg)
        return {"success": False, "error": error_msg}
# --- LangChain Chains (Replacing CrewAI) ---
def create_researcher_chain(llm, rag_tool):
    if llm is None:
        def chain_func(website):
            return FALLBACK_ANALYSIS.format(website=website)
        return chain_func
    prompt = PromptTemplate(
        template=(
            "Analyze the website {website} to identify technologies used "
            "(frontend, backend, frameworks, hosting), assess design, "
            "and suggest improvements for security, latest tech, domain-specific software.\n\n"
            "Use the RAG tool output as context if available: {rag_context}\n\n"
            "Output: A markdown report with sections: Company Details, Technologies Used, Design Assessment, Pros and Cons, Suggestions."
        ),
        input_variables=["website", "rag_context"]
    )
    # First, run RAG
    def researcher_chain(website):
        rag_output = rag_tool.run([website])
        return prompt | llm | StrOutputParser().invoke({"website": website, "rag_context": rag_output})
    return researcher_chain

def create_recommendation_chain(llm):
    if llm is None:
        def chain_func(analysis):
            return "| Tool | Description | Benefit |\n|------|-------------|---------|\n| WAF | Firewall | Security |\n| WebAssembly | Modern JS | Performance |\n| SAP | ERP | Domain Fit |"
        return chain_func
    prompt = PromptTemplate(
        template=(
            "Based on the following website analysis: {analysis}\n\n"
            "Provide tailored recommendations for security, latest technologies, and domain-specific software to improve the tech stack. "
            "Format as a markdown table with columns: Tool/Strategy, Description, Benefits."
        ),
        input_variables=["analysis"]
    )
    return prompt | llm | StrOutputParser()

def create_email_chain(llm):
    if llm is None:
        def chain_func(website, analysis, recs):
            return f"## Subject: Quick Analysis for {website}\n\nDear Team,\n\nWe analyzed your site. Strengths: Modern design. Suggestions: Enhance security.\n\nLet's discuss!\n\nBest Regards,\nSathish kumar\nIAT SOLUTIONS\n8870297829"
        return chain_func
    prompt = PromptTemplate(
        template=(
            "Draft a professional email for {website} summarizing the website analysis and recommendations, "
            "with a call to action for a consultation. Ensure the email is concise, professional, and avoids repetition of content. \n\n"
            "Analysis: {analysis}\n\n"
            "Recommendations: {recs}\n\n"
            "Use the following structure:\n"
            "- Greeting\n"
            "- Brief introduction of the analysis process\n"
            "- Website Analysis Summary (include overall score, strengths, weaknesses)\n"
            "- Recommendations (list key suggestions)\n"
            "- Call to Action (offer consultation)\n"
            "- Closing\n"
            "Do not repeat any sections or sentences unnecessarily.\n\n"
            "Output in markdown with ## Subject: at the top."
        ),
        input_variables=["website", "analysis", "recs"]
    )
    return prompt | llm | StrOutputParser()

# Validate URLs
def is_valid_url(url):
    return url.startswith("http://") or url.startswith("https://")

# Signature
SIGNATURE = "\n\nBest Regards,\nSathish kumar\nIAT SOLUTIONS\n8870297829"

# --- Run Chains & Send Emails (Replacing Crew) ---
def run_chains_and_send_emails(websites, llm):
    results = {}
    email_status = {}
    email_drafts = {}
    rag_tool = RAGAnalyzerTool(llm)
    researcher_chain = create_researcher_chain(llm, rag_tool)
    recommendation_chain = create_recommendation_chain(llm)
    email_chain = create_email_chain(llm)
    email_collector_agent = EmailCollectorAgent(llm)
    if llm is None:
        log("No LLM: Using full fallback for all websites.")
        for website in websites:
            if not is_valid_url(website):
                log(f"Invalid URL: {website}")
                results[website] = None
                email_status[website] = {"sent": False, "reason": "Invalid URL", "recipient": None}
                continue
            recipient = email_collector_agent.find_email(website)
            log(f"Auto-detected recipient for {website}: {recipient or 'None'}")
            tool_output = FALLBACK_ANALYSIS.format(website=website)
            fallback_recs = "| Tool | Description | Benefit |\n|------|-------------|---------|\n| WAF | Firewall | Security |\n| WebAssembly | Modern JS | Performance |\n| SAP | ERP | Domain Fit |"
            fallback_email = f"## Subject: Quick Analysis for {website}\n\nDear Team,\n\nWe analyzed your site. Strengths: Modern design. Suggestions: Enhance security.\n\nLet's discuss!\n{SIGNATURE}"
            results[website] = {
                "tasks": [
                    {"role": "Researcher", "output": tool_output},
                    {"role": "Recommendation Analyst", "output": fallback_recs},
                    {"role": "Email Specialist", "output": fallback_email}
                ],
                "result": fallback_email,
                "recipient": recipient
            }
            email_drafts[website] = {"subject": f"Fallback Analysis for {website}", "body": fallback_email}
            st.session_state.email_drafts[website] = email_drafts[website]
            # Handle email sending
            if recipient:
                send_result = send_email(email_drafts[website]["subject"], email_drafts[website]["body"], recipient)
                email_status[website] = {"sent": send_result["success"], "reason": send_result["error"] if not send_result["success"] else None, "recipient": recipient}
            else:
                email_status[website] = {"sent": False, "reason": "Fallback: No auto-email; use manual", "recipient": None}
        return results, email_status, email_drafts
    for website in websites:
        with st.spinner(f"🔄 Analyzing {website}..."):
            if not is_valid_url(website):
                log(f"Invalid URL: {website}")
                results[website] = None
                email_status[website] = {"sent": False, "reason": "Invalid URL", "recipient": None}
                continue
            recipient = email_collector_agent.find_email(website)
            log(f"Auto-detected recipient for {website}: {recipient or 'None'}")
            try:
                # Run chains sequentially
                analysis = researcher_chain(website)
                recommendations = recommendation_chain.invoke({"analysis": analysis})
                email_draft_raw = email_chain.invoke({"website": website, "analysis": analysis, "recs": recommendations})
                # Process draft
                subject_match = re.search(r'## Subject: (.*?)\n', email_draft_raw)
                subject = subject_match.group(1).strip() if subject_match else f"Website Analysis for {website}"
                email_draft = deduplicate_email_content(email_draft_raw)
                full_email_body = email_draft + SIGNATURE
                # Store
                email_drafts[website] = {"subject": subject, "body": full_email_body}
                st.session_state.email_drafts[website] = email_drafts[website]
                results[website] = {
                    "tasks": [
                        {"role": "Website Researcher", "output": analysis},
                        {"role": "Recommendation Analyst", "output": recommendations},
                        {"role": "Email Specialist", "output": email_draft_raw}
                    ],
                    "result": full_email_body,
                    "recipient": recipient
                }
                # Auto-send if recipient found
                if recipient:
                    send_result = send_email(subject, full_email_body, recipient)
                    email_status[website] = {"sent": send_result["success"], "reason": send_result["error"] if not send_result["success"] else None, "recipient": recipient}
                else:
                    email_status[website] = {"sent": False, "reason": "No auto-email; use manual send below", "recipient": None}
            except Exception as e:
                log(f"Chain execution failed for {website}: {e}")
                # Fallback: Use tool output directly
                try:
                    tool_output = rag_tool.run([website])
                    fallback_recs = "| Tool | Description | Benefit |\n|------|-------------|---------|\n| WAF | Firewall | Security |\n| WebAssembly | Modern JS | Performance |\n| SAP | ERP | Domain Fit |"
                    fallback_email = f"## Subject: Quick Analysis for {website}\n\nDear Team,\n\nWe analyzed your site. Strengths: Modern design. Suggestions: Enhance security.\n\nLet's discuss!\n{SIGNATURE}"
                    results[website] = {
                        "tasks": [
                            {"role": "Website Researcher", "output": tool_output},
                            {"role": "Recommendation Analyst", "output": fallback_recs},
                            {"role": "Email Specialist", "output": fallback_email}
                        ],
                        "result": fallback_email,
                        "recipient": recipient
                    }
                    email_drafts[website] = {"subject": f"Fallback Analysis for {website}", "body": fallback_email}
                    st.session_state.email_drafts[website] = email_drafts[website]
                    if recipient:
                        send_result = send_email(email_drafts[website]["subject"], email_drafts[website]["body"], recipient)
                        email_status[website] = {"sent": send_result["success"], "reason": send_result["error"] if not send_result["success"] else None, "recipient": recipient}
                    else:
                        email_status[website] = {"sent": False, "reason": "Fallback: No auto-email; use manual", "recipient": None}
                except Exception as fallback_e:
                    log(f"Fallback failed: {fallback_e}")
                    results[website] = None
                    email_status[website] = {"sent": False, "reason": f"Full error: {e}", "recipient": None}
    return results, email_status, email_drafts
# =========================================================
# STREAMLIT INPUT SECTION
# =========================================================
st.markdown("<div class='section-header'>Step 1: Enter Company Websites</div>", unsafe_allow_html=True)
website_input = st.text_input(
    "Enter company website URLs (comma-separated):",
    value="https://www.guvi.in/",
)
# =========================================================
# SMTP TEST SECTION
# =========================================================
st.markdown("<div class='section-header'>Step 2: Test SMTP Connection (Optional)</div>", unsafe_allow_html=True)
smtp_col1, smtp_col2 = st.columns([3, 1])
with smtp_col1:
    test_recipient = st.text_input(
        "Enter your email for testing:",
        value=os.getenv("SENDER_EMAIL", ""),
    )
with smtp_col2:
    if st.button("Send Test Email"):
        if test_recipient:
            test_subject = "SMTP Test from IAT SOLUTIONS"
            test_body = "If you receive this, SMTP works correctly! 🚀"
            result = send_email(test_subject, test_body, test_recipient)
            if result["success"]:
                st.success("SMTP Test Successful! Check your inbox.")
            else:
                st.error(f"SMTP Test Failed: {result['error']}")
                st.info("💡 Fix: Use Gmail App Password (Google Account > Security > 2-Step Verification > App Passwords).")
        else:
            st.warning("Enter your email for testing.")
# =========================================================
# BUTTON TO RUN ANALYSIS
# =========================================================
st.markdown("<div class='section-header'>Step 3: Run Website Analysis & Email Automation</div>", unsafe_allow_html=True)
if st.button("Analyze and Send Emails", use_container_width=True):
    websites = [url.strip() for url in website_input.split(",") if url.strip()]
    if not websites:
        st.error("Enter at least one valid URL (must start with http:// or https://).")
    else:
        st.session_state.analysis_results, st.session_state.email_status, _ = run_chains_and_send_emails(websites, llm)
        st.success("Website analysis complete. Scroll down to review results.")
        st.rerun()
# =========================================================
# ANALYSIS RESULTS
# =========================================================
st.markdown("<div class='section-header'>Step 4: View Analysis Results & Email Drafts</div>", unsafe_allow_html=True)
if st.session_state.analysis_results:
    for website, result_data in st.session_state.analysis_results.items():
        with st.expander(f"Results for {website}", expanded=False):
            if result_data and result_data["result"]:
                recipient = result_data.get("recipient", "Not found")
                st.markdown(f"**Detected Contact Email:** {recipient}")
                status = st.session_state.email_status.get(website) or {}
                if status.get("sent"):
                    st.success("✅ Email sent successfully")
                else:
                    reason = status.get("reason", "Unknown failure")
                    st.warning(f"⚠️ Email Status: {reason}")
                # Task outputs
                for task in result_data.get("tasks", []):
                    role = task.get("role", "Unknown")
                    output = task.get("output", "")
                    st.markdown(f"**{role} Output:**")
                    st.markdown(output)
                # Email Draft if available
                if website in st.session_state.email_drafts:
                    draft = st.session_state.email_drafts[website]
                    with st.expander("📧 Email Draft Preview"):
                        st.markdown(f"**Subject:** {draft['subject']}")
                        st.markdown(draft['body'])
                # Manual Send Option
                if not status.get("sent") and website in st.session_state.email_drafts:
                    st.markdown("**Manual Send Option:**")
                    manual_recipient_key = f"manual_{website.replace('://', '_').replace('/', '_')}"
                    if manual_recipient_key not in st.session_state.manual_recipient:
                        st.session_state.manual_recipient[manual_recipient_key] = ""
                    manual_recipient = st.text_input(
                        "Enter recipient email manually:",
                        value=st.session_state.manual_recipient[manual_recipient_key],
                        key=manual_recipient_key
                    )
                    st.session_state.manual_recipient[manual_recipient_key] = manual_recipient
                    if st.button(f"Send Email Manually to {website}", key=f"manual_send_{website.replace('://', '_').replace('/', '_')}"):
                        if manual_recipient:
                            draft = st.session_state.email_drafts[website]
                            send_result = send_email(draft['subject'], draft['body'], manual_recipient)
                            if send_result["success"]:
                                st.session_state.email_status[website] = {"sent": True, "reason": None, "recipient": manual_recipient}
                                st.success(f"✅ Manual email sent successfully to {manual_recipient} for {website}")
                            else:
                                st.error(f"❌ Manual send failed: {send_result['error']}")
                                st.session_state.email_status[website] = {"sent": False, "reason": send_result["error"], "recipient": manual_recipient}
                            st.rerun()
                        else:
                            st.warning("Please enter a recipient email.")
            else:
                st.warning("No results available for this website.")
else:
    st.info("👆 Run the analysis above to see results here.")
# =========================================================
# LOGS SECTION
# =========================================================
st.markdown("<div class='section-header'>Application Logs</div>", unsafe_allow_html=True)
col_log1, col_log2 = st.columns([3, 1])
with col_log1:
    if st.button("Clear Logs", use_container_width=True):
        st.session_state.logs = []
        st.rerun()
with col_log2:
    pass
if st.session_state.logs:
    log_container = st.container(height=200)
    with log_container:
        for entry in st.session_state.logs[-50:]:
            st.text(entry)
else:
    st.info("No logs yet. Run the analysis to generate logs.")
# =========================================================
# FOOTER
# =========================================================
st.markdown(
    """
    <hr>
    <div style='text-align:center; color: gray;'>
        Developed by <b>IAT SOLUTIONS</b> | © 2025 All Rights Reserved
    </div>
    """,
    unsafe_allow_html=True,
)