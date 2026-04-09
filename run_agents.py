import csv
import json
import os
import concurrent.futures
import requests
import sys
import time
from typing import Dict, Any, List
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter
import openpyxl

HF_API_KEY = "YOUR_HF_API_KEY_HERE"  # Replace with your actual Hugging Face API key

# --- Removed Mock AI to allow authentic API failures ---

def call_hf(model: str, system_prompt: str, user_prompt: str, product: Dict[str, str]) -> Dict[str, str]:
    url = "https://router.huggingface.co/v1/chat/completions"
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": system_prompt + "\n\nYou must strictly output valid JSON."},
            {"role": "user", "content": user_prompt}
        ],
        "max_tokens": 500,
        "temperature": 0.01
    }
    headers = {
        "Authorization": f"Bearer {HF_API_KEY}",
        "Content-Type": "application/json"
    }
    
    try:
        response = requests.post(url, json=payload, headers=headers, timeout=120)
        response.raise_for_status()
        
        resp_json = response.json()
        choices = resp_json.get("choices", [])
        if not choices:
            raise ValueError("No choices returned from HF API.")
            
        content = choices[0].get("message", {}).get("content", "")
        
        # Try finding JSON block
        start_idx = content.find('{')
        end_idx = content.rfind('}')
        if start_idx != -1 and end_idx != -1:
            return json.loads(content[start_idx:end_idx+1])
        return {"Parent Company": "Unknown", "Ownership": "Unknown", "Manufacturing": "Unknown", "Notes": "Failed to parse JSON."}
    except requests.exceptions.HTTPError as e:
        err_msg = f"HTTP Error: {e.response.status_code}"
        print(f"[{model}] {err_msg}")
        return {"Parent Company": "ERROR", "Ownership": "ERROR", "Manufacturing": "ERROR", "Notes": err_msg, "Source": ""}
    except requests.exceptions.RequestException as e:
        err_msg = f"Failed to connect: {e}"
        print(f"[{model}] {err_msg}")
        return {"Parent Company": "ERROR", "Ownership": "ERROR", "Manufacturing": "ERROR", "Notes": err_msg, "Source": ""}
    except Exception as e:
        return {"Parent Company": "ERROR", "Ownership": "ERROR", "Manufacturing": "ERROR", "Notes": f"Parsing Error: {str(e)}", "Source": ""}

def write_excel(rows, batch_num, start_idx, end_idx):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = f"Batch {batch_num} - Scored"

    headers = [
        'ID', 'Brand', 'Name',
        'P1 Parent', 'P1 Ownership', 'P1 Manufacturing', 'P1 Score', 'P1 Notes', 'P1 Source',
        'P2 Parent', 'P2 Ownership', 'P2 Manufacturing', 'P2 Score', 'P2 Notes', 'P2 Source',
        'Independence Check', 'Conflicts',
        'Final Parent', 'Final Ownership', 'Final Manufacturing', 'Final Canada Score'
    ]
    keys = [
        'id', 'brand', 'name',
        'p1_parent', 'p1_ownership', 'p1_manufacturing', 'p1_score', 'p1_notes', 'p1_source',
        'p2_parent', 'p2_ownership', 'p2_manufacturing', 'p2_score', 'p2_notes', 'p2_source',
        'independence_check', 'conflicts',
        'final_parent', 'final_ownership', 'final_manufacturing', 'final_canada_score'
    ]

    hdr_fill = PatternFill("solid", fgColor="1F4E79")
    hdr_font = Font(bold=True, color="FFFFFF", size=10)
    conflict_fill = PatternFill("solid", fgColor="FFD966")
    nonindep_fill = PatternFill("solid", fgColor="FF7043")
    verified_fill = PatternFill("solid", fgColor="E2EFDA")

    for ci, h in enumerate(headers, 1):
        c = ws.cell(row=1, column=ci, value=h)
        c.font = hdr_font; c.fill = hdr_fill
        c.alignment = Alignment(horizontal='center', vertical='center', wrap_text=True)

    col_widths = [5,18,30, 22,14,16,9,40,30, 22,14,16,9,40,30, 14,35, 22,14,16,14]
    for ci, w in enumerate(col_widths, 1):
        ws.column_dimensions[get_column_letter(ci)].width = w
    ws.row_dimensions[1].height = 30

    source_cols = {keys.index('p1_source') + 1, keys.index('p2_source') + 1}
    score_col = keys.index('final_canada_score') + 1

    for ri, row in enumerate(rows, 2):
        indep = row['independence_check']
        conf = row['conflicts']
        for ci, k in enumerate(keys, 1):
            val = row[k]
            c = ws.cell(row=ri, column=ci, value=val)
            c.alignment = Alignment(vertical='center', wrap_text=True)
            if indep == 'Fail': c.fill = nonindep_fill
            elif 'Conflict' in conf: c.fill = conflict_fill
            else: c.fill = verified_fill
        # Score cell colouring
        sc = ws.cell(row=ri, column=score_col)
        sc.font = Font(bold=True)
        s = row['final_canada_score']
        if s == 10: sc.fill = PatternFill("solid", fgColor="70AD47")
        elif s == 5: sc.fill = PatternFill("solid", fgColor="FFD966")
        else: sc.fill = PatternFill("solid", fgColor="FFDDC1")
        ws.row_dimensions[ri].height = 50

    ws.freeze_panes = "A2"

    # Summary sheet
    ws2 = wb.create_sheet("Summary")
    ws2['A1'] = f"CANADA List — Batch {batch_num} (Products {start_idx}–{end_idx})"
    ws2['A1'].font = Font(bold=True, size=13, color="1F4E79")
    ws2.merge_cells('A1:C1')
    summary = [
        ("", "", ""),
        ("Model", "Gemini 2.5 Flash API", ""),
        ("Total Products", len(rows), ""),
        ("✅ Verified", sum(1 for r in rows if r['conflicts'] == 'None'), ""),
        ("⚠️ Conflicts", sum(1 for r in rows if 'Conflict' in r['conflicts']), ""),
        ("❌ Non-Independent", sum(1 for r in rows if r['independence_check'] == 'Fail'), ""),
        ("", "", ""),
        ("Score 10/10", sum(1 for r in rows if r['final_canada_score'] == 10), ""),
        ("Score 5/10", sum(1 for r in rows if r['final_canada_score'] == 5), ""),
        ("Score 0/10", sum(1 for r in rows if r['final_canada_score'] == 0), ""),
    ]
    for ri, (a, b, c) in enumerate(summary, 2):
        ws2.cell(row=ri, column=1, value=a)
        ws2.cell(row=ri, column=2, value=b)
        ws2.cell(row=ri, column=3, value=c)
    ws2.column_dimensions['A'].width = 30
    ws2.column_dimensions['B'].width = 20

    fname = f"Well.ca_ProductList_Scored_Batch{batch_num}.xlsx"
    wb.save(fname)
    return fname

# ==========================================
# AGENT DEFINITIONS
# ==========================================

class Agent1_Assessor:
    """Agent 1 — Assessor #1: Assesses products using Gemini"""
    def __init__(self, instructions_file: str):
        with open(instructions_file, "r") as f:
            self.instructions = f.read()
            
    def run(self, product: Dict[str, str]) -> Dict[str, str]:
        prompt = f"Product to assess:\nBrand Name: {product.get('Brand Name')}\nCategory Name: {product.get('Category Name')}\nProduct Name: {product.get('Product Name')}"
        return call_hf("Qwen/Qwen2.5-72B-Instruct", self.instructions, prompt, product)

class Agent2_Scorer:
    """Agent 2 — Scorer: Scores each product using the information from Agent 1 (No AI)"""
    @staticmethod
    def run(assessor_output: Dict[str, str]) -> Dict[str, Any]:
        result = dict(assessor_output)
        score = 0
        if "canadian" in result.get("Ownership", "").lower(): score += 5
        if "canada" in result.get("Manufacturing", "").lower(): score += 5
        result["Score"] = min(10, score)
        return result

class Agent3_Assessor:
    """Agent 3 — Assessor #2: Performs same assessment using Gemini"""
    def __init__(self, instructions_file: str):
        with open(instructions_file, "r") as f:
            self.instructions = f.read()

    def run(self, product: Dict[str, str]) -> Dict[str, str]:
        prompt = f"Product to assess:\nBrand Name: {product.get('Brand Name')}\nCategory Name: {product.get('Category Name')}\nProduct Name: {product.get('Product Name')}"
        return call_hf("Qwen/Qwen2.5-72B-Instruct", self.instructions, prompt, product)

class Agent4_Scorer:
    """Agent 4 — Scorer: Scores each product using the information from Agent 3 (No AI)"""
    @staticmethod
    def run(assessor_output: Dict[str, str]) -> Dict[str, Any]:
        result = dict(assessor_output)
        score = 0
        if "canadian" in result.get("Ownership", "").lower(): score += 5
        if "canada" in result.get("Manufacturing", "").lower(): score += 5
        result["Score"] = min(10, score)
        return result

class Agent5_ConflictIdentifier:
    """Agent 5 — Conflict Identifier: Compares outputs from the two pipelines and flags entries"""
    @staticmethod
    def run(idx: int, product: Dict[str, str], r1: Dict[str, Any], r3: Dict[str, Any]) -> Dict[str, Any]:
        identical_notes = (r1["Notes"].strip().lower() == r3["Notes"].strip().lower())
        indep = "Fail" if identical_notes else "Pass"
        
        conflicts = []
        if r1["Ownership"] != r3["Ownership"]: conflicts.append("Ownership")
        if r1["Manufacturing"] != r3["Manufacturing"]: conflicts.append("Manufacturing")
        if r1["Score"] != r3["Score"]: conflicts.append("Score")
        
        conf_str = "Conflict: " + ", ".join(conflicts) if conflicts else "None"
        if identical_notes:
            conf_str = "Non-Independent"
            
        def resolve(v1, v2):
            if v1 == v2: return v1
            for v in [v1, v2]:
                if v.lower() not in ("unknown", ""): return v
            return f"CONFLICT ({v1} vs {v2})"
            
        final_s = r1["Score"] if "Conflict" not in conf_str else min(r1["Score"], r3["Score"])
        
        return {
            'id': idx, 
            'brand': product["Brand Name"], 
            'name': product["Product Name"],
            'p1_parent': r1["Parent Company"], 'p1_ownership': r1["Ownership"],
            'p1_manufacturing': r1["Manufacturing"], 'p1_score': r1["Score"], 'p1_notes': r1["Notes"],
            'p1_source': r1.get('Source', ''),
            'p2_parent': r3["Parent Company"], 'p2_ownership': r3["Ownership"],
            'p2_manufacturing': r3["Manufacturing"], 'p2_score': r3["Score"], 'p2_notes': r3["Notes"],
            'p2_source': r3.get('Source', ''),
            'independence_check': indep, 'conflicts': conf_str,
            'final_parent': resolve(r1['Parent Company'], r3['Parent Company']),
            'final_ownership': resolve(r1['Ownership'], r3['Ownership']),
            'final_manufacturing': resolve(r1['Manufacturing'], r3['Manufacturing']),
            'final_canada_score': final_s
        }

class Agent6_Supervisor:
    """Agent 6 — Supervisor Agent: Assists with workflow orchestration and managing logging/output"""
    def __init__(self):
        try:
            self.agent1 = Agent1_Assessor("Agent_1_Assessor.md")
            self.agent3 = Agent3_Assessor("Agent_3_Assessor.md")
        except FileNotFoundError:
            print("[Supervisor] Error: Missing assessor instruction MD files.")
            exit(1)

    @staticmethod
    def save_to_csv(filename: str, row_dict: Dict[str, Any]):
        file_exists = os.path.isfile(filename)
        with open(filename, mode='a', newline='', encoding='utf-8') as f:
            writer = csv.DictWriter(f, fieldnames=row_dict.keys())
            if not file_exists:
                writer.writeheader()
            writer.writerow(row_dict)

    def orchestrate(self, idx: int, product: Dict[str, str]) -> Dict[str, Any]:
        print(f"[Supervisor] Processing item #{idx}: {product['Product Name']}")
        
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as executor:
            future_1 = executor.submit(self.agent1.run, product)
            future_3 = executor.submit(self.agent3.run, product)
            
            res_1 = future_1.result()
            res_3 = future_3.result()

        scored_1 = Agent2_Scorer.run(res_1)
        scored_3 = Agent4_Scorer.run(res_3)
        
        result_dict = Agent5_ConflictIdentifier.run(idx, product, scored_1, scored_3)
        return result_dict

def main(batch_num=1, batch_size=100):
    try:
        import openpyxl
    except ImportError:
        print("[Supervisor] Error: openpyxl is not installed.")
        exit(1)
        
    supervisor = Agent6_Supervisor()
    
    input_file = "Well.ca_ProductList.xlsx"
    if not os.path.isfile(input_file):
        print(f"[Supervisor] File '{input_file}' not found.")
        exit(1)

    print(f"[Supervisor] Reading {input_file} Batch {batch_num}...")
    wb = openpyxl.load_workbook(input_file, read_only=True)
    ws = wb.active
    
    start_row = 2 + (batch_num - 1) * batch_size
    end_row = start_row + batch_size - 1

    products = []
    # Values represent: row[2]=Product, row[7]=Category, row[14]=Brand based on run_batch_ollama.py
    for i, row in enumerate(ws.iter_rows(min_row=2, values_only=True)):
        global_idx = i + 1
        if global_idx < (batch_num - 1) * batch_size + 1: continue
        if global_idx > (batch_num - 1) * batch_size + batch_size: break
        
        products.append({
            'Brand Name': str(row[14]) if row[14] else '', 
            'Category Name': str(row[7]) if row[7] else '', 
            'Product Name': str(row[2]) if row[2] else ''
        })
    wb.close()

    if not products:
        print("[Supervisor] No products found in this batch.")
        return

    results = []
    for i, product in enumerate(products):
        global_id = start_row - 1 + i
        res = supervisor.orchestrate(global_id, product)
        results.append(res)
        time.sleep(9)  # Strict 13 RPM Rate limiting to dodge the 15 RPM free tier cap
        
    print(f"[Supervisor] Saving Batch {batch_num} Excel workbook...")
    fname = write_excel(results, batch_num, start_row - 1, end_row - 1)
    print(f"[Supervisor] Done. Saved to {fname}")

if __name__ == "__main__":
    batch = int(sys.argv[1]) if len(sys.argv) > 1 else 1
    main(batch_num=batch)
