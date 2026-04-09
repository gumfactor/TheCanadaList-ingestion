# The CANADA List - Agentic Assessment Pipeline

This repository contains an autonomous workflow that processes raw product datasets from Well.ca. It relies on extremely sophisticated parallel AI agents via Hugging Face Serverless Inference to assess product origins and definitively score their manufacturing and ownership structures.

## 💻 How to Run Locally

If you are running this natively on your workstation hardware (like macOS), follow these steps:

### 1. Install Dependencies
You only need `requests` (for the API calls) and `openpyxl` (for generating native stylized Excel outputs).
```bash
pip3 install requests openpyxl
```

### 2. Configure Token (Optional)
The script currently comes statically tied to your read-only Hugging Face Token inside `run_agents.py`. Ensure that token remains active. Wait roughly 10 seconds between evaluations inside the file so you don't hit "Too Many Requests" caps!

### 3. Run the Supervisor
To execute a single batch (a chunk of 100 entries starting from where the batch index maps), use native Python. Background execution (e.g. `nohup`) is heavily recommended!
```bash
# Run Batch 1
python3 run_agents.py 1
```

### 4. Merge Data
Once all expected batches finish and you have multiple `.xlsx` sheets scattered in your directory, compile them together.
```bash
python3 merge_batches.py
```

---

## ☁️ Running Autonomously AFK on GitHub Actions

Your machine suspending itself overnight caused previous jobs to fatally drop connection. By migrating this codebase to **GitHub Actions**, you can force Microsoft's data center to run the 1.5–2 hour operation completely isolated in the cloud natively—even when your laptop is turned off!

### Step 1: Push Codes
Push `run_agents.py`, `merge_batches.py`, `Agent_*.md`, and `Well.ca_ProductList.xlsx` up to a Private GitHub repository. 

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
      run: pip install requests openpyxl

    - name: Fire Parallel Agents (Runs in Cloud!)
      # This loop sequentially processes Batch 1 through 10 smoothly.
      run: |
        for i in {1..10}
        do
           python run_agents.py $i
        done

    - name: Consolidate Results
      run: python merge_batches.py

    - name: Upload Output XLSX to Cloud ☁️
      # This step captures the final Master and Batch files instantly before the server shuts down.
      uses: actions/upload-artifact@v4
      with:
        name: Scored-Canada-Excel-Outputs
        path: |
          Well.ca_ProductList_Scored_Complete.xlsx
          Well.ca_ProductList_Scored_Batch*.xlsx
        retention-days: 14
```

### Step 3: Trigger the Sequence
Navigate to the **"Actions"** tab on your GitHub UI, click on the **Batch Product Evaluation Pipeline** button on the left, and click **Run Workflow**.

That's it! GitHub will spin up a headless Ubuntu Server virtually, download openpyxl, run the Hugging Face AI pipeline for hours, and compile your data. When you return home, you'll see a green checkmark next to the run. Simply click it, and scroll to the bottom where you'll see the **"Scored-Canada-Excel-Outputs"** zip file! All of your finalized `.xlsx` sheets will be permanently buffered on GitHub's cloud waiting for you!
