import csv
import json
import os
import concurrent.futures
import requests
import sys
import time
import xml.etree.ElementTree as ET
from typing import Dict, Any, Iterator, List, Tuple
from zipfile import ZipFile
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter
import openpyxl

HF_API_KEY = os.environ.get("HF_API_KEY")
XLSX_MAIN_NS = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
XLSX_REL_NS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
PACKAGE_REL_NS = "http://schemas.openxmlformats.org/package/2006/relationships"
XML_NAMESPACES = {"a": XLSX_MAIN_NS}

# --- Removed Mock AI to allow authentic API failures ---

def call_hf(model: str, system_prompt: str, user_prompt: str, product: Dict[str, str]) -> Dict[str, str]:
    if not HF_API_KEY:
        raise RuntimeError("HF_API_KEY environment variable is not set.")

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


def excel_ref_to_index(cell_ref: str) -> int:
    letters = "".join(char for char in cell_ref if char.isalpha())
    index = 0
    for char in letters:
        index = index * 26 + (ord(char.upper()) - ord("A") + 1)
    return index - 1


def load_shared_strings(zip_file: ZipFile) -> List[str]:
    if "xl/sharedStrings.xml" not in zip_file.namelist():
        return []

    root = ET.fromstring(zip_file.read("xl/sharedStrings.xml"))
    shared_strings = []
    for string_item in root.findall("a:si", XML_NAMESPACES):
        value = "".join(node.text or "" for node in string_item.iterfind(".//a:t", XML_NAMESPACES))
        shared_strings.append(value)
    return shared_strings


def resolve_first_sheet_path(zip_file: ZipFile) -> str:
    workbook_root = ET.fromstring(zip_file.read("xl/workbook.xml"))
    first_sheet = workbook_root.find("a:sheets/a:sheet", XML_NAMESPACES)
    if first_sheet is None:
        raise ValueError("Workbook does not contain any worksheets.")

    relation_id = first_sheet.attrib.get(f"{{{XLSX_REL_NS}}}id")
    if not relation_id:
        raise ValueError("Unable to resolve the first worksheet relationship.")

    relationships_root = ET.fromstring(zip_file.read("xl/_rels/workbook.xml.rels"))
    for relation in relationships_root.findall(f"{{{PACKAGE_REL_NS}}}Relationship"):
        if relation.attrib.get("Id") == relation_id:
            target = relation.attrib["Target"].lstrip("/")
            return target if target.startswith("xl/") else f"xl/{target}"

    raise ValueError("Unable to locate the first worksheet in the workbook.")


def extract_cell_value(cell: ET.Element, shared_strings: List[str]) -> str:
    cell_type = cell.attrib.get("t")
    if cell_type == "inlineStr":
        return "".join(node.text or "" for node in cell.iterfind(".//a:t", XML_NAMESPACES))

    value = cell.find("a:v", XML_NAMESPACES)
    if value is None or value.text is None:
        return ""

    raw_value = value.text
    if cell_type == "s":
        string_index = int(raw_value)
        return shared_strings[string_index] if string_index < len(shared_strings) else ""
    if cell_type == "b":
        return "TRUE" if raw_value == "1" else "FALSE"
    return raw_value


def iter_sheet_rows(file_path: str) -> Iterator[Dict[int, str]]:
    with ZipFile(file_path) as zip_file:
        shared_strings = load_shared_strings(zip_file)
        sheet_path = resolve_first_sheet_path(zip_file)

        with zip_file.open(sheet_path) as sheet_file:
            for _, element in ET.iterparse(sheet_file, events=("end",)):
                if element.tag != f"{{{XLSX_MAIN_NS}}}row":
                    continue

                row_values = {}
                for cell in element.findall("a:c", XML_NAMESPACES):
                    cell_ref = cell.attrib.get("r", "")
                    if not cell_ref:
                        continue
                    row_values[excel_ref_to_index(cell_ref)] = extract_cell_value(cell, shared_strings)

                yield row_values
                element.clear()


def load_products(file_path: str, batch_num: int, batch_size: int) -> Tuple[List[Dict[str, str]], int, int]:
    rows = iter_sheet_rows(file_path)
    header_row = next(rows, None)
    if header_row is None:
        raise ValueError("Input workbook is empty.")

    headers_by_index = {
        index: str(value).strip().lower()
        for index, value in header_row.items()
        if value is not None and str(value).strip()
    }

    required_headers = {
        "Brand Name": "brand",
        "Category Name": "category",
        "Product Name": "name",
    }
    required_indices = {}
    missing_headers = []
    for output_name, expected_header in required_headers.items():
        matched_index = next(
            (index for index, header in headers_by_index.items() if header == expected_header),
            None,
        )
        if matched_index is None:
            missing_headers.append(expected_header)
            continue
        required_indices[output_name] = matched_index

    if missing_headers:
        missing = ", ".join(sorted(missing_headers))
        raise ValueError(f"Input workbook is missing required column(s): {missing}")

    start_index = (batch_num - 1) * batch_size + 1
    end_index = start_index + batch_size - 1

    products = []
    for product_index, row in enumerate(rows, start=1):
        if product_index < start_index:
            continue
        if product_index > end_index:
            break

        products.append({
            field_name: str(row.get(column_index, "") or "")
            for field_name, column_index in required_indices.items()
        })

    return products, start_index, end_index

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
    if not HF_API_KEY:
        print("[Supervisor] Error: HF_API_KEY environment variable is not set.")
        exit(1)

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
    try:
        products, start_idx, end_idx = load_products(input_file, batch_num, batch_size)
    except ValueError as error:
        print(f"[Supervisor] Error: {error}")
        exit(1)

    if not products:
        print("[Supervisor] No products found in this batch.")
        return

    results = []
    for i, product in enumerate(products):
        global_id = start_idx + i
        res = supervisor.orchestrate(global_id, product)
        results.append(res)
        time.sleep(9)  # Strict 13 RPM Rate limiting to dodge the 15 RPM free tier cap
        
    print(f"[Supervisor] Saving Batch {batch_num} Excel workbook...")
    fname = write_excel(results, batch_num, start_idx, end_idx)
    print(f"[Supervisor] Done. Saved to {fname}")

if __name__ == "__main__":
    batch = int(sys.argv[1]) if len(sys.argv) > 1 else 1
    main(batch_num=batch)
