# EMR Gossip Network

Build patient-medical record relationship graphs, use AI to automatically discover diagnosis/medication/examination contradictions across multiple records of the same patient across different times and departments, just like how gossip spreads in social networks. Use LLM to generate "gossip reports" to let contradictions surface on their own.

## Project Overview

This project solves the contradiction discovery problem in hospital medical record data. When the same patient visits at different times or in different departments, it is difficult for doctors to discover potential contradictions between medical records. This tool constructs a medical record relationship graph, combines rule-based detection and LLM semantic analysis to automatically discover these "gossips" and generate readable reports.

### Core Features

- **Medical Record Relationship Graph Construction**: Build relationship networks of patients, diagnoses, medications, and examinations
- **Temporal Contradiction Detection**: Discover time contradictions such as medications prescribed before diagnosis, surgeries before admission
- **Medication Contradiction Detection**: Discover drug contraindication combinations, dose accumulation, allergy conflicts, etc.
- **Cross-Department Contradiction Detection**: Discover contradictions of the same patient appearing in two different departments at the same time
- **LLM Semantic Analysis**: Use large language models to discover contradictions at the text semantic level
- **Gossip Report Generation**: Personified, gossip-style report output

### Tech Stack

- **Python**: Data processing, graph construction, LLM calls
- **TypeScript/Node.js**: CLI interface
- **NetworkX**: Graph data structures and algorithms
- **OpenAI / Anthropic Claude**: LLM semantic analysis

## Installation

### Prerequisites

- Python 3.10+
- Node.js 18+
- npm or yarn

### Step 1: Clone the Project

```bash
git clone <repository-url>
cd emr-gossip-network
```

### Step 2: Install Python Dependencies

```bash
# Create virtual environment (recommended)
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt
```

### Step 3: Install Node.js CLI Dependencies

```bash
cd cli
npm install
npm run build
cd ..
```

### Step 4: Configure Environment Variables

```bash
# Copy environment variable template
cp .env.example .env

# Edit .env to fill in your API keys
# LLM_PROVIDER=openai
# OPENAI_API_KEY=your_openai_api_key_here
```

### Step 5: Verify Installation

```bash
# Verify Python modules
python -c "from src.data.loader import load_csv; print('OK')"

# Verify CLI
./cli/dist/index.js --version
```

## Quick Start

### Step 1: Prepare EMR Data

Place your EMR data into CSV or JSON files with the required fields:

| Field | Description | Example |
|------|-------------|---------|
| patient_id | Patient unique identifier | P001 |
| diagnosis | Diagnosis (ICD-10 or Chinese) | J18.9 Pneumonia |
| medication | Medication name and dosage | Amoxicillin 500mg |
| timestamp | Visit timestamp | 2024-01-15 09:30 |
| department | Department name | Cardiology |

> See `data/sample_patients.csv` for sample data, and use `data/sample_config.yaml` to customize detection rules.

### Step 2: Run Contradiction Analysis

```bash
# Use Python CLI (console output)
python -m src.main --input data/sample_patients.csv

# Generate HTML report
python -m src.main --input data/sample_patients.csv --output report.html --format html

# Use TypeScript CLI
./cli/dist/index.js analyze data/sample_patients.csv --output report.json
```

### Step 3: Choose Output Format

| Format | Use Case | Command |
|--------|----------|---------|
| console | Quick view, direct terminal browsing | `--format console` |
| json | Programmatic processing, data export | `--format json` |
| markdown | Documentation archival, Git commit | `--format markdown` |
| html | Beautiful reports, sharing display | `--format html` |

### Step 4: Interpret Gossip Reports

The generated gossip report will display:

- **Gossip Source**: Which patients' records have contradictions
- **Contradiction Types**: Temporal, medication conflicts, cross-department conflicts
- **Gossip Details**: Specific contradiction descriptions and source records
- **Gossip Relationship Graph**: Visualization of patient-record-contradiction relationships
- **LLM Analysis** (if enabled): In-depth contradiction interpretation at the semantic level

### Step 5: Export Relationship Graph (Optional)

```bash
# Export GEXF format (can be opened with Gephi)
python -m src.main --input data/sample_patients.csv --export-gexf graph.gexf

# Or use TypeScript CLI
./cli/dist/index.js graph --export graph.gexf --input data/sample_patients.csv
```

## Command Line Arguments

### Python CLI

```bash
python -m src.main [options]
```

| Parameter | Required | Description | Example |
|-----------|----------|-------------|---------|
| `--input INPUT` | Yes | Input data path (file, directory, or database connection string) | `--input data/patients.csv` |
| `--output OUTPUT` | No | Output report path (default outputs to console) | `--output report.html` |
| `--format FORMAT` | No | Output format: `json`/`markdown`/`html`/`console` (default console) | `--format html` |
| `--llm LLM` | No | LLM provider: `openai`/`anthropic`/`local`/`none` (default openai) | `--llm anthropic` |
| `--gossip-tone TONE` | No | Gossip tone: `light`/`medium`/`heavy`/`serious` (default medium) | `--gossip-tone heavy` |
| `--config CONFIG` | No | Config file path (default `data/sample_config.yaml`) | `--config myconfig.yaml` |
| `--export-gexf PATH` | No | Export GEXF format relationship graph path | `--export-gexf output.gexf` |
| `--verbose` | No | Show detailed logs (including DEBUG info) | `--verbose` |
| `--no-progress` | No | Hide progress bar | `--no-progress` |

**Advanced Parameters:**

```bash
# Batch analyze entire directory
python -m src.main --input data/ --output batch_report/

# Specify LLM model
python -m src.main --input data/sample.csv --llm openai --openai-model gpt-4-turbo

# Disable LLM, use rule detection only (offline mode)
python -m src.main --input data/sample.csv --llm none
```

### TypeScript CLI

```bash
./cli/dist/index.js <command> [options]
```

**Commands:**

| Command | Description |
|---------|-------------|
| `analyze <input>` | Analyze EMR data file |
| `report [options]` | Generate gossip report |
| `graph [options]` | Export relationship graph |
| `version` | Show version number |
| `help [command]` | Show help information |

**Global Options:**

| Option | Description | Example |
|--------|-------------|---------|
| `-o, --output <path>` | Output file path | `-o report.html` |
| `-f, --format <type>` | Output format | `--format json` |
| `-t, --tone <tone>` | Gossip tone | `--tone heavy` |
| `-v, --verbose` | Verbose output | `-v` |

**Usage Examples:**

```bash
# Analyze data
./cli/dist/index.js analyze data/sample_patients.csv -o result.json -f json

# Generate HTML report
./cli/dist/index.js report --input data/sample.csv -o report.html -f html --tone light

# Export relationship graph
./cli/dist/index.js graph --input data/sample.csv --export graph.gexf

# Pipe input
cat data/sample.csv | ./cli/dist/index.js analyze
```

## Report Output Examples

### HTML Report

The generated HTML report contains the following areas:

1. **Gossip Overview Card**: Shows total contradictions detected, distribution by type
2. **Gossip Relationship Graph**: D3.js interactive relationship network, showing patient-diagnosis-medication connections
3. **Contradiction Timeline**: Collapsible timeline view, grouped by patient
4. **Detailed Gossip List**:
   - Contradiction type tags (temporal/medication/department/semantic)
   - Severity (critical/warning/info)
   - Involved record summaries
   - LLM analysis conclusions (if enabled)
5. **Gossip Atmosphere Indicator**: Shows overall data quality score

### JSON Output Example

```json
{
  "summary": {
    "total_contradictions": 3,
    "critical": 1,
    "warning": 1,
    "info": 1
  },
  "contradictions": [
    {
      "id": "CTR-001",
      "type": "temporal",
      "severity": "critical",
      "patient_id": "P003",
      "description": "Medication \"Insulin\" was prescribed 3 days before diagnosis \"Hypoglycemia\"",
      "involved_records": ["R001", "R002"]
    }
  ]
}
```

## Configuration File Guide

The system supports two configuration methods:

### Method 1: YAML Configuration File

Copy `data/sample_config.yaml` as a template:

```yaml
# Enable/disable various detections
detection:
  temporal:
    enabled: true
    medication_before_diagnosis_days: 7
  department_conflict:
    enabled: true
    max_departments_per_day: 2
  medication:
    enabled: true
    check_drug_interactions: true

# Gossip tone
gossip:
  tone: "medium"  # light / medium / heavy / serious

# LLM configuration
llm:
  provider: "openai"
  model: "gpt-4"
```

### Method 2: .env Environment Variables

```bash
LLM_PROVIDER=openai
OPENAI_API_KEY=your_key_here
OPENAI_MODEL=gpt-4
LOG_LEVEL=INFO
DEFAULT_GOSSIP_TONE=medium
DEFAULT_OUTPUT_FORMAT=console
```

### Configuration Priority

Environment variables > Command line arguments > YAML config file > Default values

## FAQ

**Q: How to fix "No module named 'src'" error?**

```bash
# Ensure running from project root
cd emr-gossip-network
python -m src.main --input data/sample_patients.csv

# Or add project root to PYTHONPATH
export PYTHONPATH="${PWD}:${PYTHONPATH}"
```

**Q: How to fix LLM API call failures?**

1. Check if API key in `.env` is correct
2. Confirm network can access OpenAI/Anthropic API
3. Use `--llm none` to disable LLM, use rule detection only
4. Or configure `--llm local` to use local models (e.g., Ollama)

**Q: How to handle large amounts of data (>100k records)?**

```bash
# Use batch mode with config optimization
python -m src.main --input big_data/ --config data/sample_config.yaml --verbose

# Or process in batches
python -m src.main --input data/batch1.csv --output report1.json
python -m src.main --input data/batch2.csv --output report2.json
```

**Q: How to detect only specific types of contradictions?**

Edit `data/sample_config.yaml`, disable detection modules you don't need:

```yaml
detection:
  temporal:
    enabled: true
  medication:
    enabled: false  # Disable medication detection
  department_conflict:
    enabled: false  # Disable department conflict detection
  semantic:
    enabled: false  # Disable LLM semantic detection
```

**Q: The gossip relationship graph in HTML report won't display?**

Ensure opening the report on a web server (to avoid cross-origin restrictions under file:// protocol):

```bash
# Python built-in server
cd output
python -m http.server 8000
# Visit http://localhost:8000/report.html
```

**Q: How to use in CI/CD environment?**

```bash
# Set offline mode (no API key needed)
python -m src.main --input data/sample.csv --llm none --output result.json --format json

# Verify exit code
echo $?  # 0 means success
```

## Project Structure

```
emr-gossip-network/
├── src/                    # Python source code
│   ├── data/               # Data loading and parsing
│   ├── graph/              # Relationship graph construction
│   ├── detection/          # Contradiction detection rules
│   ├── reports/            # Report generation
│   ├── llm/                # LLM call wrapper
│   └── main.py             # Main program entry
├── cli/                    # TypeScript CLI
│   └── src/
├── templates/              # HTML templates
├── data/                   # Sample data
└── tests/                  # Unit tests
```

## Development

```bash
# Run Python tests
pytest tests/

# Run TypeScript tests
cd cli && npm test

# Code linting
ruff check src/
```

## License

MIT License

---

## Support the Author

If you find this project helpful, feel free to buy me a coffee! ☕

![Buy Me a Coffee](buymeacoffee.png)

**Buy me a coffee (crypto)**

| Chain | Address |
|-------|---------|
| BTC | `bc1qc0f5tv577z7yt59tw8sqaq3tey98xehy32frzd` |
| ETH / USDT | `0x3b7b6c47491e4778157f0756102f134d05070704` |
| SOL | `6Xuk373zc6x6XWcAAuqvbWW92zabJdCmN3CSwpsVM6sd` |
