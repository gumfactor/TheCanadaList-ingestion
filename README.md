# The CANADA List - Agentic Assessment Pipeline

This repository contains an autonomous workflow that processes raw product datasets from Well.ca. It uses parallel assessor pipelines via the Google Gemini API to assess product origins and score manufacturing and ownership structures.

## 💻 How to Run Locally

If you are running this natively on your workstation hardware (like macOS), follow these steps:

### 1. Install Dependencies

You only need `requests` for the API calls.

```bash
pip3 install requests
```

### 2. Configure API Key

Set your Google AI Studio Gemini API key in the environment before running the pipeline.

```bash
export GOOGLE_API_KEY=your_token_here
```

On Windows PowerShell:

```powershell
$env:GOOGLE_API_KEY = "your_token_here"
```

The pipeline currently uses `gemini-2.5-flash-lite` for Agent 1 and `gemini-3.1-flash-lite-preview` for Agent 3.
You can also set `GEMINI_API_KEY` instead of `GOOGLE_API_KEY`; the script accepts either name.

If you keep secrets outside the repo, you can also use the included PowerShell launcher with an external env file:

```powershell
.\run_with_gemini_env.ps1 -Batch 1
```

For a smaller smoke test, you can also specify batch size explicitly:

```powershell
.\run_with_gemini_env.ps1 -Batch 1 -BatchSize 3
```

By default it reads:

```text
C:\Users\100505118\Dev\Secrets\TheCanadaList\gemini.env
```

Example env file contents:

```env
GOOGLE_API_KEY=your_token_here
```

You can override the env file path if needed:

```powershell
.\run_with_gemini_env.ps1 -Batch 1 -EnvFile "C:\Users\100505118\Dev\Secrets\TheCanadaList\alternate.env"
```

### 3. Run the Supervisor

To execute a single batch (a chunk of 100 entries starting from where the batch index maps), use native Python. Results are appended one product at a time to `Well.ca_ProductList_Scored.csv`.

The current default input workbook for local testing is `Well.ca_ProductList_test.xlsx`.

```bash
# Run Batch 1
python3 run_agents.py 1
```

Products with pipeline conflicts or non-independent notes are left blank in the final output fields and must be reviewed manually.
Transient Gemini API failures such as `503` responses are retried automatically with short backoff.

---

## ☁️ Running Autonomously AFK on GitHub Actions

Your machine suspending itself overnight caused previous jobs to fatally drop connection. By migrating this codebase to **GitHub Actions**, you can force Microsoft's data center to run the 1.5–2 hour operation completely isolated in the cloud natively—even when your laptop is turned off!

### Step 1: Push Codes

Push `run_agents.py`, `Agent_*.md`, and `Well.ca_ProductList.xlsx` up to a private GitHub repository.

### Step 2: Establish the Workflow Action

Inside your GitHub repository, create this exact file structure: `.github/workflows/run-pipeline.yml`. Then populate it with this YAML configuration:

```yaml
name: 🇨🇦 Batch Product Evaluation Pipeline

# This triggers manually so you can launch it exactly when you are away from Keyboard.
on:
  workflow_dispatch:

jobs:
  evaluate-and-upload:
    runs-on: ubuntu-latest
    
    steps:
    - name: Check out repository
      uses: actions/checkout@v4

    - name: Set up Python
      uses: actions/setup-python@v4
      with:
        python-version: '3.10'

    - name: Install Libraries
      run: pip install requests

    - name: Set Gemini API Key
      run: echo "GOOGLE_API_KEY=${{ secrets.GOOGLE_API_KEY }}" >> $GITHUB_ENV

    - name: Fire Parallel Agents (Runs in Cloud!)
      # This loop sequentially processes Batch 1 through 10 smoothly.
      run: |
        for i in {1..10}
        do
           python run_agents.py $i
        done

    - name: Upload Output CSV to Cloud ☁️
      uses: actions/upload-artifact@v4
      with:
        name: Scored-Canada-CSV-Output
        path: Well.ca_ProductList_Scored.csv
        retention-days: 14
```

### Step 3: Trigger the Sequence

Navigate to the **"Actions"** tab on your GitHub UI, click on the **Batch Product Evaluation Pipeline** button on the left, and click **Run Workflow**.

That's it. GitHub will run the assessment batches in the cloud and upload the consolidated CSV artifact when the workflow completes.
