# Website Analysis System

Comprehensive website analysis tool that generates detailed company profile reviews with technology detection, security assessment, PDF reports, and automated email outreach.

## Features

- 🔍 **Deep Website Analysis** - Detect 50+ technologies (Frontend, Backend, Cloud, CMS, Security)
- 📄 **Professional PDF Reports** - Multi-page reports with executive summary and recommendations
- 🔒 **Security Assessment** - Comprehensive security scoring and vulnerability detection
- 📊 **Performance Metrics** - Website performance analysis and optimization suggestions
- 📧 **Email Automation** - Auto-detect emails and send reports with PDF attachments
- 📥 **Excel Integration** - Upload/download Excel files for batch processing
- 🎯 **JSON Export** - Structured JSON output for all analyses

## Tech Stack

- **Python 3.8+**
- **Streamlit** - Web interface
- **FastAPI** - REST API (optional)
- **LangChain + Groq** - LLM-powered analysis
- **ReportLab** - PDF generation
- **Pandas** - Excel processing
- **BeautifulSoup** - Web scraping

## Installation

### 1. Clone the repository

```bash
git clone <your-repo-url>
cd website_analyse
```

### 2. Create virtual environment

```bash
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Set up environment variables

Create a `.env` file in the root directory:

```env
GROQ_API_KEY=your_groq_api_key_here
SENDER_EMAIL=your_email@gmail.com
SMTP_PASSWORD=your_gmail_app_password
OPENAI_API_KEY=your_openai_key_here  # Optional
```

**Important:** 
- For Gmail, use an [App Password](https://support.google.com/accounts/answer/185833) (not your regular password)
- Get Groq API key from [console.groq.com](https://console.groq.com)

## Usage

### Run Streamlit App

```bash
streamlit run app_enhanced.py
```

The app will open at `http://localhost:8501`

### Basic Workflow

1. **Input URLs** - Enter website URLs manually or upload Excel file
2. **Analyze** - Click "Analyze Websites & Generate Reports"
3. **View Results** - See comprehensive analysis with scores and metrics
4. **Download** - Get PDF reports, JSON data, or Excel export
5. **Email** - Auto-send or manually send reports to companies

## Project Structure

```
website_analyse/
├── app_enhanced.py          # Main Streamlit application
├── app.py                   # Original app (backup)
├── utils.py                 # Technology detection utilities
├── pdf_generator.py         # PDF report generation
├── excel_utils.py           # Excel processing
├── requirements.txt         # Python dependencies
├── .env                     # Environment variables (not in git)
├── .gitignore              # Git ignore rules
└── README.md               # This file
```

## Key Modules

### `app_enhanced.py`
Main application with Streamlit UI, analysis orchestration, and user interface.

### `utils.py`
- Technology detection (50+ frameworks)
- CMS identification
- Hosting provider detection
- Security analysis
- Performance scoring

### `pdf_generator.py`
Professional PDF report generation with:
- Executive summary
- Technology breakdown
- Security assessment
- Recommendations
- Implementation roadmap

### `excel_utils.py`
- Read URLs from Excel files
- Export results to formatted Excel
- Sample template generation

## API Endpoints (Optional FastAPI)

If using FastAPI backend:

- `POST /api/v1/analyze` - Analyze single website
- `POST /api/v1/analyze/batch` - Batch analysis
- `POST /api/v1/upload/excel` - Upload Excel file
- `GET /api/v1/download/pdf/{id}` - Download PDF report
- `GET /api/v1/download/json/{id}` - Download JSON results
- `POST /api/v1/email/send` - Send email with PDF

## Configuration

### Email Settings

Update `.env` with your SMTP credentials:

```env
SENDER_EMAIL=your_email@gmail.com
SMTP_PASSWORD=your_app_password
```

### LLM Settings

The app uses Groq's Llama 3.1 by default. To change:

```python
# In app_enhanced.py, modify get_llm() function
llm = ChatGroq(
    model="llama-3.1-8b-instant",  # Change model here
    temperature=0.1,
    api_key=os.getenv("GROQ_API_KEY"),
)
```

## Sample Output

### JSON Structure

```json
{
  "company_name": "Example Corp",
  "company_url": "https://example.com",
  "overall_score": "8.5/10",
  "technologies_found": {
    "frontend": ["React", "Bootstrap"],
    "backend": ["Node.js"],
    "cloud": ["AWS", "Cloudflare"]
  },
  "security_analysis": "...",
  "pros": ["Modern stack", "HTTPS enabled"],
  "cons": ["Missing security headers"],
  "suggestions": ["Implement WAF", "Add CSP headers"]
}
```

## Troubleshooting

### LLM Errors

If Groq API fails, the app falls back to template-based analysis. Check:
- API key is valid
- Rate limits not exceeded
- Internet connection

### Email Sending Fails

Common issues:
- Using regular password instead of App Password
- 2FA not enabled on Gmail
- SMTP blocked by firewall

### Excel Upload Issues

Ensure Excel file has a column named `company_url` or `url`.

## Contributing

1. Fork the repository
2. Create feature branch (`git checkout -b feature/amazing-feature`)
3. Commit changes (`git commit -m 'Add amazing feature'`)
4. Push to branch (`git push origin feature/amazing-feature`)
5. Open Pull Request

## License

MIT License - feel free to use for commercial or personal projects.

## Support

For issues or questions:
- Email: susi230498@gmail.com
- Phone: +91 8870297829

## Roadmap

- [ ] React + FastAPI conversion
- [ ] Database integration (PostgreSQL)
- [ ] User authentication
- [ ] Scheduled analysis
- [ ] API rate limiting
- [ ] Docker deployment
- [ ] Cloud deployment (AWS/Azure)

## Acknowledgments

- Groq for LLM API
- Streamlit for the amazing framework
- LangChain for LLM orchestration
- ReportLab for PDF generation

---

**Version:** 2.0  
**Last Updated:** December 2025
