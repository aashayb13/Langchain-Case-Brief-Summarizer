# Quick Start Guide

Get up and running with the Case Brief Summarizer in 5 minutes.

## Prerequisites

- Python 3.10+
- PostgreSQL 14+ (running locally or accessible)
- Anthropic API key

## 1. Install Dependencies

```bash
# Create and activate virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install all dependencies
pip install -r requirements.txt

# Download spaCy NER model
python -m spacy download en_core_web_sm
```

## 2. Configure Environment

```bash
# Copy environment template
cp .env.example .env

# Edit .env and set your API key
# Minimum required:
#   ANTHROPIC_API_KEY=your_key_here
#   POSTGRES_PASSWORD=your_postgres_password
```

## 3. Setup Database

```bash
# Create PostgreSQL database
createdb case_brief_db

# Tables will be created automatically on first run
```

## 4. Run Example

```bash
# Run the example script (creates sample document and processes it)
python example_usage.py
```

This will:
- Create a sample case document
- Run it through the full pipeline
- Generate 4 role-specific briefs
- Simulate human approval
- Distribute and archive the briefs

## 5. Process Your Own Documents

```bash
# Process real case documents
python main.py \
  --case-id CASE123 \
  --files path/to/case_note.pdf path/to/assessment.docx \
  --staff "Your Name"

# The workflow will pause for human review
# In production, staff would review in web UI
# For testing, use --auto-approve flag
```

## Common Commands

### View Workflow Diagram
```bash
python main.py --case-id TEST --files test.txt --visualize
```

### Testing Mode (Auto-Approve)
```bash
python main.py --case-id TEST --files test.txt --auto-approve
```

### Check Logs
```bash
tail -f logs/case_brief_summarizer.log
```

## Troubleshooting

### "spaCy model not found"
```bash
python -m spacy download en_core_web_sm
```

### "PostgreSQL connection failed"
Check that PostgreSQL is running:
```bash
pg_isready
```

### "ANTHROPIC_API_KEY not set"
Edit `.env` and add your API key:
```
ANTHROPIC_API_KEY=sk-ant-api03-...
```

## Next Steps

1. **Read the full README.md** for detailed documentation
2. **Review IMPLEMENTATION_MAPPING.md** to see how requirements are implemented
3. **Explore the code** starting with `src/graphs/workflow.py`
4. **Customize settings** in `.env` for your use case

## Support

- Logs: `logs/case_brief_summarizer.log`
- Documentation: `README.md`
- Specification: `02_Case_Brief_Summarizer_Updater.md`
- Implementation details: `IMPLEMENTATION_MAPPING.md`
