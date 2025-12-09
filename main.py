import os
from typing import List, Dict, Any
from dotenv import load_dotenv
from langchain_community.embeddings import HuggingFaceEmbeddings
from langchain_community.vectorstores import FAISS
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_community.document_loaders import WebBaseLoader
from langchain_core.prompts import PromptTemplate
from langchain_groq import ChatGroq
from langchain_core.output_parsers import StrOutputParser
from crewai import Agent, Task, Crew, Process
from crewai_tools.tools import RagTool
from tenacity import retry, stop_after_attempt, wait_exponential
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
import re
from fastapi import FastAPI, Body, HTTPException
from pydantic import BaseModel
import requests
from urllib.parse import urljoin, urlparse
import time
import traceback  # For better error logging
from typing import Optional

# Force USER_AGENT
os.environ["USER_AGENT"] = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/119.0.0.0 Safari/537.36"
)

# Load environment variables
load_dotenv()

# Custom logging (print for now, can be enhanced)
def log(message):
    print(message)

# Display environment variables (masked)
log(f"GROQ_API_KEY: {'Set' if os.getenv('GROQ_API_KEY') else 'Not set'}")
log(f"SENDER_EMAIL: {os.getenv('SENDER_EMAIL') if os.getenv('SENDER_EMAIL') else 'Not set'}")
log(f"SMTP_PASSWORD: {'Set' if os.getenv('SMTP_PASSWORD') else 'Not set'}")
log(f"USER_AGENT: {os.getenv('USER_AGENT')}")

# Initialize LLM
def get_llm():
    try:
        llm = ChatGroq(
            model="groq/llama-3.1-8b-instant",
            temperature=0.2,
            api_key=os.getenv("GROQ_API_KEY"),
            max_retries=3,
            max_tokens=1000
        )
        log("LLM initialized successfully.")
        return llm
    except Exception as e:
        log(f"LLM initialization failed: {e}")
        raise HTTPException(status_code=500, detail="LLM unavailable. Check GROQ_API_KEY and quota.")

llm = get_llm()

# Test LLM (optional)
try:
    test_response = llm.invoke("Test query: What is the capital of France?")
    log(f"LLM Test Response: {test_response.content[:50]}...")
except Exception as e:
    log(f"LLM Test Failed: {e}")

# Fallback analysis
FALLBACK_ANALYSIS = """
# Fallback Analysis for {website}
Unable to process detailed RAG query. Generic analysis:
## Company Details
- Company: Unknown
- Website: {website}
- Industry: IT Services & Consulting
## Technologies Used
- Frontend: HTML/CSS/JS, likely React
- Backend: Java/Node.js
- Hosting: AWS/Azure
## Design Assessment
- Responsive: Likely yes
- SEO-Optimized: Moderate
- Modern: Likely uses basic frameworks
## Pros and Cons
- Pros: Functional design, enterprise-grade
- Cons: Limited SEO, potential security gaps
## Suggestions
- **Security**: OWASP ZAP, Cloudflare WAF
- **Latest Tech**: WebAssembly, GenAI APIs
- **Domain-Specific**: SAP S/4HANA, Salesforce
"""

# Predefined fallback emails (updated with verified guvi)
FALLBACK_EMAILS = {
    "https://www.tcs.com": "investor.relations@tcs.com",
    "https://www.infosys.com": "askus@infosys.com",
    "https://www.guvi.in": "cs@guvi.in",  # Verified from /contact/
    "https://guvi.in": "cs@guvi.in"  # Handle without www
}

# --- RAG Analyzer Tool ---
class RAGAnalyzerTool(RagTool):
    name: str = "RAG Website Analyzer"
    description: str = "Analyzes website content for technologies, design completeness, and improvement suggestions."

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=4, max=10))
    def load_web_content(self, loader):
        return loader.load()

    def _run(self, sources: List[str]) -> str:
        log(f"USER_AGENT in RAGAnalyzerTool: {os.environ.get('USER_AGENT')}")
        documents = []
        for source in sources:
            try:
                if source.startswith("http"):
                    loader = WebBaseLoader(
                        source, header_template={"User-Agent": os.environ.get("USER_AGENT")}
                    )
                    docs = self.load_web_content(loader)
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
            query = (
                "Analyze the website to identify technologies used (frontend, backend, frameworks, hosting), "
                "assess if the design is complete (responsive, SEO-optimized, modern), and suggest improvements "
                "for security (e.g., WAF), latest tech (e.g., WebAssembly), and domain-specific software (e.g., SAP for IT consulting)."
            )
            context_docs = retriever.invoke(query)
            context = "\n\n".join([doc.page_content for doc in context_docs])[:1000]
            prompt = PromptTemplate(
                template=(
                    "Context: {context}\n\nQuestion: {question}\n\nProvide a structured analysis in markdown format with sections: "
                    "Company Details, Technologies Used, Design Assessment, Pros and Cons, Suggestions (security, latest tech, domain-specific software). "
                    "Keep response concise (under 500 words)."
                ),
                input_variables=["context", "question"]
            )
            chain = prompt | llm | StrOutputParser()

            @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=4, max=10))
            def invoke_chain(chain, input_data):
                response = chain.invoke(input_data)
                if not response or response.strip() == "":
                    raise ValueError("Empty LLM response - retrying...")
                return response

            analysis = invoke_chain(chain, {"context": context, "question": query})
            return analysis if analysis else FALLBACK_ANALYSIS.format(website=sources[0] if sources else "Unknown")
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

        # Common contact paths (added /contact/ explicitly)
        contact_paths = [
            "/contact", "/contact/", "/contact-us", "/contacts", "/get-in-touch",
            "/about", "/about-us", "/support", "/help", "/info"
        ]

        domain = urlparse(base_url).netloc.replace("www.", "")  # e.g., 'guvi.in'
        content_sources = []

        # Probe each path
        for path in contact_paths:
            content = self.probe_contact_page(base_url, path)
            if content:
                content_sources.append(content)
                log(f"Found content at {path}")
            time.sleep(0.5)

        # Fallback: Homepage
        if not content_sources:
            try:
                response = self.session.get(base_url, timeout=10)
                content_sources.append(response.text)
                log("Fallback to homepage")
            except Exception as e:
                log(f"Homepage load failed: {e}")
                return ""

        # Extract & log all emails for debug
        full_content = "\n".join(content_sources)
        email_pattern = r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b'
        all_emails = re.findall(email_pattern, full_content)
        log(f"All emails found: {list(set(all_emails))}")  # Debug: Print all

        # Filter business
        business_keywords = ["info", "contact", "support", "relations", "sales", "team", "hello", "cs"]
        company_emails = []
        for email in set(all_emails):
            email_lower = email.lower()
            if f"@{domain}" in email_lower or f"@{domain.replace('.', '')}" in email_lower:  # Flexible domain
                log(f"Domain match: {email}")
                return email
            if any(keyword in email_lower for keyword in business_keywords):
                company_emails.append(email)

        if company_emails:
            selected = company_emails[0]
            log(f"Selected email: {selected} (keyword match)")
            return selected

        # Fallback
        fallback_key = base_url.strip("/")
        fallback = FALLBACK_EMAILS.get(fallback_key, "")
        if fallback:
            log(f"Using fallback: {fallback}")
            return fallback
        log("No valid company email found – skipping auto-send.")
        return ""

# --- Markdown to HTML ---
def markdown_to_html(markdown_text):
    # Basic conversion (improve if needed with markdown lib)
    html = markdown_text.replace('# ', '<h1>').replace('## ', '<h2>').replace('### ', '<h3>')
    html = html.replace('\n* ', '\n<li>').replace('\n', '<br>\n')
    html = re.sub(r'\[(.*?)\]\((.*?)\)', r'<a href="\2">\1</a>', html)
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

# --- Send Email (with retry & better logging) ---
from tenacity import retry, stop_after_attempt, wait_exponential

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

# --- Agents ---
researcher = Agent(
    role="Website Researcher",
    goal="Analyze websites for technologies, design completeness, and improvement suggestions.",
    backstory="Expert web analyst skilled in identifying tech stacks and design quality.",
    verbose=True,
    allow_delegation=False,
    tools=[RAGAnalyzerTool()],
    llm=llm
)
recommendation_analyst = Agent(
    role="Recommendation Analyst",
    goal="Provide tailored tech and software recommendations for IT consulting companies.",
    backstory="Strategic consultant specializing in security, modern tech, and domain-specific solutions.",
    verbose=True,
    allow_delegation=False,
    llm=llm
)
email_specialist = Agent(
    role="Email Specialist",
    goal="Draft professional emails with analysis and recommendations.",
    backstory="Communications expert crafting compelling business outreach emails.",
    verbose=True,
    allow_delegation=False,
    llm=llm
)

# Validate URLs
def is_valid_url(url):
    return url.startswith("http://") or url.startswith("https://")

# Create tasks
def create_tasks(website):
    return [
        Task(
            description=(
                f"Analyze the website {website} to identify technologies used "
                "(frontend, backend, frameworks, hosting), assess design, "
                "and suggest improvements for security, latest tech, domain-specific software."
            ),
            expected_output="A markdown report with sections: Company Details, Technologies Used, Design Assessment, Pros and Cons, Suggestions.",
            agent=researcher
        ),
        Task(
            description=(
                f"Based on the analysis of {website}, provide tailored recommendations "
                "for security, latest technologies, and domain-specific software to improve the tech stack. "
                "Format as a markdown table."
            ),
            expected_output="A markdown table listing recommended tools/strategies, descriptions, and benefits.",
            agent=recommendation_analyst
        ),
        Task(
            description=(
                f"Draft a professional email for {website} summarizing the website analysis and recommendations, "
                "with a call to action for a consultation. Ensure the email is concise, professional, and avoids repetition of content. "
                "Use the following structure:\n"
                "- Greeting\n"
                "- Brief introduction of the analysis process\n"
                "- Website Analysis Summary (include overall score, strengths, weaknesses)\n"
                "- Recommendations (list key suggestions)\n"
                "- Call to Action (offer consultation)\n"
                "- Closing with signature\n"
                "Do not repeat any sections or sentences unnecessarily."
            ),
            expected_output=(
                "A professional email draft in markdown format with subject and body, "
                "following the specified structure without repeated content."
            ),
            agent=email_specialist
        )
    ]

# --- Run Crew & Send Emails ---
def run_crew_and_send_emails(websites: List[str]) -> Dict[str, Any]:
    results = {}
    email_status = {}
    email_drafts = {}  # Local for this run
    email_collector_agent = EmailCollectorAgent(llm)
    for website in websites:
        recipient = email_collector_agent.find_email(website)
        log(f"Auto-detected recipient for {website}: {recipient or 'None'}")
        # Run crew regardless
        crew = Crew(
            agents=[researcher, recommendation_analyst, email_specialist],
            tasks=create_tasks(website),
            process=Process.sequential,
            verbose=True
        )
        try:
            result = crew.kickoff()
            email_draft_raw = crew.tasks[-1].output.raw if hasattr(crew.tasks[-1], 'output') and crew.tasks[-1].output else str(result)

            # Process draft
            subject_match = re.search(r'## Subject: (.*?)\n', email_draft_raw)
            subject = subject_match.group(1) if subject_match else f"Website Analysis for {website}"
            email_draft = deduplicate_email_content(email_draft_raw)
            signature = "\n\nBest Regards,\nSathish kumar\nIATT SOLUTIONS\n8870297829"
            full_email_body = email_draft + signature

            # Store processed draft
            email_drafts[website] = {"subject": subject, "body": full_email_body}

            results[website] = {"tasks": [task.output.raw for task in crew.tasks if hasattr(task, 'output') and task.output], "result": str(result), "recipient": recipient}
            # Auto-send if recipient found
            if recipient:
                send_result = send_email(subject, full_email_body, recipient)
                email_status[website] = {"sent": send_result["success"], "reason": send_result["error"] if not send_result["success"] else None, "recipient": recipient}
            else:
                email_status[website] = {"sent": False, "reason": "No auto-email; use manual send endpoint", "recipient": None}
        except Exception as e:
            log(f"Crew execution failed for {website}: {e}")
            results[website] = None
            email_status[website] = {"sent": False, "reason": f"Crew error: {e}", "recipient": None}
    return {"analysis_results": results, "email_status": email_status, "email_drafts": email_drafts}

# Pydantic models
class WebsitesRequest(BaseModel):
    websites: List[str]

class SMTPTestRequest(BaseModel):
    recipient: str

class ManualSendRequest(BaseModel):
    website: str
    recipient: str
    subject: str
    body: str

# FastAPI app
app = FastAPI(
    title="IATT SOLUTIONS Multi-Company Website Analysis and Email Automation API",
    description="Analyze company websites, identify technologies, assess design, provide suggestions, and send emails.",
    version="1.0.0"
)

@app.post("/analyze", response_model=Dict[str, Any])
def analyze_websites(request: WebsitesRequest):
    if not request.websites or not all(is_valid_url(url) for url in request.websites):
        raise HTTPException(status_code=400, detail="Invalid website URL(s). Must start with http:// or https://")
    try:
        return run_crew_and_send_emails(request.websites)
    except Exception as e:
        log(f"Analysis failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/test-smtp")
def test_smtp(request: SMTPTestRequest):
    try:
        test_subject = "SMTP Test from App"
        test_body = "If you receive this, SMTP works!"
        result = send_email(test_subject, test_body, request.recipient)
        if result["success"]:
            return {"success": True, "message": "SMTP Test: SUCCESS"}
        else:
            raise HTTPException(status_code=400, detail=f"SMTP Test: FAILED - {result['error']}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/send-manual")
def send_manual_email(request: ManualSendRequest):
    try:
        result = send_email(request.subject, request.body, request.recipient)
        if result["success"]:
            return {"success": True, "message": f"Manual email sent to {request.recipient} for {request.website}!"}
        else:
            raise HTTPException(status_code=400, detail=f"Manual send failed: {result['error']}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

# Note: Email drafts are returned in /analyze response. Use them in /send-manual requests for stateless operation.

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)