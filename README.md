# Case Brief Summarizer and Updater

A LangChain + LangGraph system for automatically generating role-specific case briefs from juvenile justice case documents with mandatory human approval.

## Overview

This system processes case documents (notes, transcripts, assessments, reports) through a 7-node LangGraph pipeline to generate tailored briefs for different stakeholders:

- **Probation Officer (PO)**: Compliance and behavior focus
- **Clinician**: Mental health and therapeutic progress
- **Court**: Legal compliance and recommendations
- **Family**: Plain language, positive framing

All briefs include source citations and go through mandatory human review before distribution.

## Architecture

### LangGraph Pipeline (7 Nodes)

```
START → Ingest → De-identification → Summarize → Risk/Needs →
Brief Generation → Human Approval → Distribution → END
```

**Key Features:**
- Parent-child chunking (1500/300 tokens) for precise citations
- Map-reduce summarization for large document sets
- Dual-layer de-identification (NER + LLM)
- YLS/CMI risk/needs assessment framework
- Role-specific content and tone adaptation
- LangGraph `interrupt()` for mandatory human approval
- PostgreSQL checkpointing for workflow persistence

## Setup Instructions

### 1. Prerequisites

- Python 3.10 or higher
- PostgreSQL 14+ (for checkpointing)
- Tesseract OCR (for scanned documents)

### 2. Install Dependencies

```bash
# Clone or extract the project
cd "Langchain Case Brief Summarizer"

# Create virtual environment
python -m venv venv

# Activate virtual environment
# Windows:
venv\Scripts\activate
# Linux/Mac:
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Download spaCy model for NER
python -m spacy download en_core_web_trf
# Or use smaller model if transformer model fails:
python -m spacy download en_core_web_sm
```

### 3. Install Tesseract (for OCR)

**Windows:**
```bash
# Download and install from: https://github.com/UB-Mannheim/tesseract/wiki
# Add to PATH: C:\Program Files\Tesseract-OCR
```

**Linux:**
```bash
sudo apt-get install tesseract-ocr
```

**Mac:**
```bash
brew install tesseract
```

### 4. Configure Environment

```bash
# Copy example environment file
cp .env.example .env

# Edit .env and add your credentials:
# - ANTHROPIC_API_KEY (required)
# - PostgreSQL credentials (required for checkpointing)
```

**Minimum Required Configuration (.env):**
```env
ANTHROPIC_API_KEY=your_anthropic_api_key_here
POSTGRES_HOST=localhost
POSTGRES_PORT=5432
POSTGRES_DB=case_brief_db
POSTGRES_USER=postgres
POSTGRES_PASSWORD=your_password
```

### 5. Setup PostgreSQL Database

```bash
# Create database
createdb case_brief_db

# Tables will be created automatically on first run by PostgresSaver
```

## Usage

### Basic Usage

Process case documents and generate briefs:

```bash
python main.py \
  --case-id CASE123 \
  --files data/raw/case_notes.pdf data/raw/assessment.docx \
  --staff "John Doe"
```

The workflow will:
1. Ingest and process documents
2. Extract metadata and de-identify PII
3. Generate summaries with citations
4. Analyze risk/needs using YLS/CMI
5. Generate 4 role-specific briefs
6. **PAUSE for human review** (interrupt)
7. After approval, distribute to stakeholders

### Human Approval Workflow

The system pauses at the `human_approval` node and waits for staff review.

**In Production:**
- Staff reviews briefs in web UI
- Can approve, edit, or reject
- Workflow resumes after decision

**For Development/Testing:**
Use auto-approve mode (skips human review):
```bash
python main.py \
  --case-id CASE123 \
  --files test_document.pdf \
  --auto-approve
```

### Workflow Configurations

**Standard** (default): Full processing with human approval
```bash
python main.py --case-id CASE123 --files doc.pdf --config standard
```

**Testing**: Auto-approval enabled (DEV ONLY)
```bash
python main.py --case-id CASE123 --files doc.pdf --config testing
```

**Quick Summary**: Skip risk/needs analysis
```bash
python main.py --case-id CASE123 --files doc.pdf --config quick_summary
```

### Visualize Workflow

Generate Mermaid diagram of workflow:
```bash
python main.py --case-id CASE123 --files doc.pdf --visualize
```

## Output

### Generated Briefs

Briefs are saved to:
- **During Processing**: `data/processed/case_<id>/`
- **After Distribution**: `data/distributed_briefs/case_<id>/`
- **Archive**: `data/archived_briefs/case_<id>/`

Each brief includes:
- Case ID and generation timestamp
- Role-appropriate content and tone
- Source citations for all facts
- Approval metadata

### Logs

Application logs: `logs/case_brief_summarizer.log`

## Project Structure

```
Langchain Case Brief Summarizer/
├── main.py                          # Entry point
├── requirements.txt                 # Dependencies
├── .env.example                     # Environment template
├── README.md                        # This file
│
├── src/
│   ├── config/
│   │   ├── __init__.py
│   │   └── settings.py              # Configuration management
│   │
│   ├── loaders/
│   │   ├── __init__.py
│   │   └── document_loaders.py      # Document ingestion pipeline
│   │
│   ├── tools/
│   │   ├── __init__.py
│   │   └── deidentification.py      # PII detection and sensitivity classification
│   │
│   ├── nodes/                       # LangGraph nodes
│   │   ├── __init__.py
│   │   ├── ingest_node.py
│   │   ├── deidentification_node.py
│   │   ├── summarize_node.py
│   │   ├── risk_needs_node.py
│   │   ├── brief_generation_node.py
│   │   ├── human_approval_node.py
│   │   └── distribution_node.py
│   │
│   ├── graphs/
│   │   ├── __init__.py
│   │   └── workflow.py              # LangGraph workflow definition
│   │
│   └── utils/
│       ├── __init__.py
│       ├── state.py                 # State schema
│       └── logging_config.py        # Logging setup
│
├── data/
│   ├── raw/                         # Input documents
│   ├── processed/                   # Intermediate outputs
│   ├── distributed_briefs/          # Distributed briefs
│   └── archived_briefs/             # Archived briefs
│
├── logs/                            # Application logs
└── tests/                           # Unit tests
```

## API Key Requirements

### Anthropic API Key (Required)

Get your API key from: https://console.anthropic.com/

The system uses:
- **Claude Sonnet 4.5**: Primary model for summarization and brief generation
- **Claude Haiku**: Fallback model for simple extractions (metadata, PII detection)

**Cost Optimization:**
- Haiku is used for metadata extraction to reduce costs
- Sonnet is used for complex summarization and role-specific generation

## Advanced Configuration

### Customize Chunking

Edit `.env`:
```env
PARENT_CHUNK_SIZE=1500      # Context for summaries
CHILD_CHUNK_SIZE=300        # Precision for citations
CHUNK_OVERLAP=100
```

### Customize Reading Level

For family briefs:
```env
FAMILY_BRIEF_MAX_GRADE_LEVEL=8.0
```

### Model Selection

```env
PRIMARY_LLM_MODEL=claude-sonnet-4-5-20250929
FALLBACK_LLM_MODEL=claude-3-5-haiku-20241022
```

## Troubleshooting

### Issue: spaCy model not found
```bash
python -m spacy download en_core_web_trf
# Or use smaller model:
python -m spacy download en_core_web_sm
```

### Issue: PostgreSQL connection failed
- Verify PostgreSQL is running: `pg_isready`
- Check credentials in `.env`
- Ensure database exists: `createdb case_brief_db`

### Issue: OCR not working
- Install Tesseract: See setup instructions
- Verify installation: `tesseract --version`
- Add to PATH if on Windows

### Issue: API rate limits
- Reduce batch size
- Use Haiku for more operations
- Add retry logic with exponential backoff (built-in via `tenacity`)

## Testing

Run with test documents:

```bash
# Create test document
echo "Test case note for Case 123. Youth attended counseling session on 2024-01-15." > data/raw/test.txt

# Run workflow
python main.py --case-id TEST001 --files data/raw/test.txt --auto-approve
```

## Security and Privacy

**Critical Security Features:**

1. **Dual-layer De-identification**
   - NER-based PII detection (spaCy)
   - LLM-based sensitivity classification
   - Secondary scan before distribution

2. **Role-based Access Control**
   - Family briefs: PUBLIC level only
   - PO briefs: PUBLIC + STAFF
   - Clinician: PUBLIC + STAFF + CLINICAL
   - Court: All levels including COURT_ONLY

3. **Mandatory Human Review**
   - LangGraph `interrupt()` requires approval
   - Staff verifies accuracy and appropriateness
   - Audit trail of all approvals

4. **Data Encryption**
   - Configure at PostgreSQL level
   - Encrypt logs and archives
   - Secure API key storage

## Production Deployment

### Requirements

1. **Web UI for Human Review**
   - Build React frontend for brief review
   - WebSocket for real-time updates
   - Inline editing capabilities

2. **System Integrations**
   - Case management system API
   - Email service (SendGrid/AWS SES)
   - Court portal integration
   - Family portal

3. **Monitoring**
   - Application performance monitoring
   - Error tracking (Sentry)
   - Workflow analytics dashboard

4. **Compliance**
   - JJDPA confidentiality
   - HIPAA (clinical info)
   - FERPA (school records)
   - State juvenile record laws

## Support

For issues or questions:
- Review logs: `logs/case_brief_summarizer.log`
- Check specification: `02_Case_Brief_Summarizer_Updater.md`
- Verify environment: `.env` configuration

## License

Internal use only. Ensure compliance with all applicable juvenile justice confidentiality laws.
