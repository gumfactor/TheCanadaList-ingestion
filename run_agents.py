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

GOOGLE_API_KEY = os.environ.get("GOOGLE_API_KEY") or os.environ.get("GEMINI_API_KEY")
XLSX_MAIN_NS = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
XLSX_REL_NS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
PACKAGE_REL_NS = "http://schemas.openxmlformats.org/package/2006/relationships"
XML_NAMESPACES = {"a": XLSX_MAIN_NS}
OUTPUT_FILE = "Well.ca_ProductList_Scored.csv"
GEMINI_API_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
AGENT_1_MODEL = "gemini-2.5-flash-lite"
AGENT_3_MODEL = "gemini-3.1-flash-lite-preview"
GEMINI_REQUEST_TIMEOUT_SECONDS = 120
GEMINI_MAX_RETRIES = 3
GEMINI_RETRYABLE_STATUS_CODES = {429, 500, 502, 503, 504}
RESULT_FIELDNAMES = [
    "id", "brand", "name",
    "p1_parent", "p1_ownership", "p1_manufacturing", "p1_score", "p1_notes",
    "p2_parent", "p2_ownership", "p2_manufacturing", "p2_score", "p2_notes",
    "independence_check", "conflicts",
    "final_parent", "final_ownership", "final_manufacturing", "final_canada_score",
]

# --- Removed Mock AI to allow authentic API failures ---

def extract_gemini_text(response_json: Dict[str, Any]) -> str:
    candidates = response_json.get("candidates", [])
    if not candidates:
        raise ValueError("No candidates returned from Gemini API.")

    parts = candidates[0].get("content", {}).get("parts", [])
    text_chunks = [part.get("text", "") for part in parts if part.get("text")]
    if not text_chunks:
        raise ValueError("Gemini API returned no text parts.")
    return "".join(text_chunks)


def call_gemini(model: str, system_prompt: str, user_prompt: str, product: Dict[str, str]) -> Dict[str, str]:
    if not GOOGLE_API_KEY:
        raise RuntimeError("GOOGLE_API_KEY or GEMINI_API_KEY environment variable is not set.")

    url = GEMINI_API_URL.format(model=model)
    payload = {
        "systemInstruction": {
            "parts": [
                {"text": system_prompt + "\n\nReturn valid JSON only."}
            ]
        },
        "contents": [
            {
                "role": "user",
                "parts": [
                    {"text": user_prompt}
                ]
            }
        ],
        "generationConfig": {
            "temperature": 0.1,
            "maxOutputTokens": 500,
            "responseMimeType": "application/json"
        }
    }
    headers = {
        "Content-Type": "application/json"
    }

    for attempt in range(1, GEMINI_MAX_RETRIES + 1):
        try:
            response = requests.post(
                url,
                params={"key": GOOGLE_API_KEY},
                json=payload,
                headers=headers,
                timeout=GEMINI_REQUEST_TIMEOUT_SECONDS,
            )
            response.raise_for_status()

            resp_json = response.json()
            content = extract_gemini_text(resp_json)

            start_idx = content.find('{')
            end_idx = content.rfind('}')
            if start_idx != -1 and end_idx != -1:
                return json.loads(content[start_idx:end_idx+1])
            return {"Parent Company": "Unknown", "Ownership": "Unknown", "Manufacturing": "Unknown", "Notes": "Failed to parse JSON."}
        except requests.exceptions.HTTPError as e:
            status_code = e.response.status_code if e.response is not None else "unknown"
            err_msg = f"HTTP Error: {status_code}"
            print(f"[{model}] {err_msg}")
            if status_code in GEMINI_RETRYABLE_STATUS_CODES and attempt < GEMINI_MAX_RETRIES:
                backoff_seconds = 5 * attempt
                print(f"[{model}] Retrying in {backoff_seconds}s (attempt {attempt + 1}/{GEMINI_MAX_RETRIES})")
                time.sleep(backoff_seconds)
                continue
            return {"Parent Company": "ERROR", "Ownership": "ERROR", "Manufacturing": "ERROR", "Notes": err_msg}
        except requests.exceptions.RequestException as e:
            err_msg = f"Failed to connect: {e}"
            print(f"[{model}] {err_msg}")
            if attempt < GEMINI_MAX_RETRIES:
                backoff_seconds = 5 * attempt
                print(f"[{model}] Retrying in {backoff_seconds}s (attempt {attempt + 1}/{GEMINI_MAX_RETRIES})")
                time.sleep(backoff_seconds)
                continue
            return {"Parent Company": "ERROR", "Ownership": "ERROR", "Manufacturing": "ERROR", "Notes": err_msg}
        except Exception as e:
            return {"Parent Company": "ERROR", "Ownership": "ERROR", "Manufacturing": "ERROR", "Notes": f"Parsing Error: {str(e)}"}


def classify_ownership(ownership: str, parent_company: str, notes: str) -> str:
    text = " ".join([ownership, parent_company, notes]).lower()
    if "error" in text:
        return "error"

    foreign_markers = [
        "foreign", "american", "u.s.", "usa", "us-owned", "international", "multinational",
        "german", "french", "british", "uk", "japanese", "swiss", "chinese", "australian",
        "mexican", "european",
    ]
    if "canadian" in text and "foreign-owned" not in text:
        return "canadian"
    if any(marker in text for marker in foreign_markers):
        return "foreign"
    return "unknown"


def classify_manufacturing(manufacturing: str, notes: str) -> str:
    text = " ".join([manufacturing, notes]).lower()
    if "error" in text:
        return "error"

    if any(marker in text for marker in ["predominantly", "primarily", "mostly", "majority"]) and "canad" in text:
        return "predominantly_canadian"

    some_markers = ["some canadian", "partially", "partly", "mixed", "some materials", "some sourced", "some manufacturing"]
    if any(marker in text for marker in some_markers) and "canad" in text:
        return "some_canadian"

    modest_markers = ["co-pack", "copack", "co pack", "limited canadian", "modest", "small amount", "small-scale local"]
    if any(marker in text for marker in modest_markers) and "canad" in text:
        return "modest_canadian"

    canadian_markers = ["made in canada", "manufactured in canada", "produced in canada", "canadian made", "canadian-manufactured"]
    if any(marker in text for marker in canadian_markers):
        return "canadian"

    if "canadian" in text or "canada" in text:
        return "some_canadian"

    foreign_markers = ["made abroad", "manufactured abroad", "imported", "made in china", "made in usa", "made in the usa", "foreign"]
    if any(marker in text for marker in foreign_markers):
        return "foreign"

    return "unknown"


def calculate_canada_score(assessor_output: Dict[str, str]) -> str | int:
    ownership_class = classify_ownership(
        assessor_output.get("Ownership", ""),
        assessor_output.get("Parent Company", ""),
        assessor_output.get("Notes", ""),
    )
    manufacturing_class = classify_manufacturing(
        assessor_output.get("Manufacturing", ""),
        assessor_output.get("Notes", ""),
    )

    if "error" in (ownership_class, manufacturing_class):
        return ""

    if ownership_class == "canadian":
        if manufacturing_class == "canadian":
            return 10
        if manufacturing_class == "predominantly_canadian":
            return 9
        if manufacturing_class == "some_canadian":
            return 8
        return 7

    if ownership_class == "foreign":
        if manufacturing_class == "canadian":
            return 6
        if manufacturing_class == "predominantly_canadian":
            return 5
        if manufacturing_class == "some_canadian":
            return 4
        if manufacturing_class == "modest_canadian":
            return 3
        if manufacturing_class == "foreign":
            return 2
        return 1

    if manufacturing_class == "canadian":
        return 5
    if manufacturing_class == "predominantly_canadian":
        return 4
    if manufacturing_class == "some_canadian":
        return 3
    if manufacturing_class == "modest_canadian":
        return 2
    return 1


def validate_output_file(filename: str):
    if not os.path.isfile(filename) or os.path.getsize(filename) == 0:
        return

    with open(filename, newline='', encoding='utf-8') as existing_file:
        reader = csv.reader(existing_file)
        existing_header = next(reader, None)

    if existing_header != RESULT_FIELDNAMES:
        raise ValueError(
            f"Existing output file '{filename}' has an incompatible header. Rename or remove it before rerunning with the new schema."
        )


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
        return call_gemini(AGENT_1_MODEL, self.instructions, prompt, product)

class Agent2_Scorer:
    """Agent 2 — Scorer: Scores each product using the information from Agent 1 (No AI)"""
    @staticmethod
    def run(assessor_output: Dict[str, str]) -> Dict[str, Any]:
        result = dict(assessor_output)
        result["Score"] = calculate_canada_score(result)
        return result

class Agent3_Assessor:
    """Agent 3 — Assessor #2: Performs same assessment using Gemini"""
    def __init__(self, instructions_file: str):
        with open(instructions_file, "r") as f:
            self.instructions = f.read()

    def run(self, product: Dict[str, str]) -> Dict[str, str]:
        prompt = f"Product to assess:\nBrand Name: {product.get('Brand Name')}\nCategory Name: {product.get('Category Name')}\nProduct Name: {product.get('Product Name')}"
        return call_gemini(AGENT_3_MODEL, self.instructions, prompt, product)

class Agent4_Scorer:
    """Agent 4 — Scorer: Scores each product using the information from Agent 3 (No AI)"""
    @staticmethod
    def run(assessor_output: Dict[str, str]) -> Dict[str, Any]:
        result = dict(assessor_output)
        result["Score"] = calculate_canada_score(result)
        return result

class Agent5_ConflictIdentifier:
    """Agent 5 — Conflict Identifier: Compares outputs from the two pipelines and flags entries"""
    @staticmethod
    def run(idx: int, product: Dict[str, str], r1: Dict[str, Any], r3: Dict[str, Any]) -> Dict[str, Any]:
        identical_notes = (r1["Notes"].strip().lower() == r3["Notes"].strip().lower())
        indep = "Fail" if identical_notes else "Pass"
        conflicts = []
        if r1["Parent Company"] != r3["Parent Company"]:
            conflicts.append("Parent Company")
        if r1["Ownership"] != r3["Ownership"]:
            conflicts.append("Ownership")
        if r1["Manufacturing"] != r3["Manufacturing"]:
            conflicts.append("Manufacturing")
        if r1["Score"] != r3["Score"]:
            conflicts.append("Score")

        conflict_messages = []
        if conflicts:
            conflict_messages.append("Conflict: " + ", ".join(conflicts))
        if identical_notes:
            conflict_messages.append("Non-Independent")

        review_required = bool(conflicts) or identical_notes
        conf_str = "; ".join(conflict_messages) if conflict_messages else "None"
        
        return {
            'id': idx, 
            'brand': product["Brand Name"], 
            'name': product["Product Name"],
            'p1_parent': r1["Parent Company"], 'p1_ownership': r1["Ownership"],
            'p1_manufacturing': r1["Manufacturing"], 'p1_score': r1["Score"], 'p1_notes': r1["Notes"],
            'p2_parent': r3["Parent Company"], 'p2_ownership': r3["Ownership"],
            'p2_manufacturing': r3["Manufacturing"], 'p2_score': r3["Score"], 'p2_notes': r3["Notes"],
            'independence_check': indep, 'conflicts': conf_str,
            'final_parent': '' if review_required else r1['Parent Company'],
            'final_ownership': '' if review_required else r1['Ownership'],
            'final_manufacturing': '' if review_required else r1['Manufacturing'],
            'final_canada_score': '' if review_required else r1['Score']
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
        validate_output_file(filename)
        file_exists = os.path.isfile(filename) and os.path.getsize(filename) > 0
        with open(filename, mode='a', newline='', encoding='utf-8') as f:
            writer = csv.DictWriter(f, fieldnames=RESULT_FIELDNAMES)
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
    if not GOOGLE_API_KEY:
        print("[Supervisor] Error: GOOGLE_API_KEY or GEMINI_API_KEY environment variable is not set.")
        exit(1)
        
    supervisor = Agent6_Supervisor()
    
    input_file = "Well.ca_ProductList_test.xlsx"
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

    review_required_count = 0
    for i, product in enumerate(products):
        global_id = start_idx + i
        res = supervisor.orchestrate(global_id, product)
        supervisor.save_to_csv(OUTPUT_FILE, res)
        if res['conflicts'] != 'None' or res['independence_check'] == 'Fail':
            review_required_count += 1
        time.sleep(9)  # Strict 13 RPM Rate limiting to dodge the 15 RPM free tier cap

    verified_count = len(products) - review_required_count
    print(f"[Supervisor] Done. Appended {len(products)} products to {OUTPUT_FILE}")
    print(f"[Supervisor] Verified: {verified_count} | Review required: {review_required_count}")

if __name__ == "__main__":
    batch = int(sys.argv[1]) if len(sys.argv) > 1 else 1
    batch_size = int(sys.argv[2]) if len(sys.argv) > 2 else 100
    main(batch_num=batch, batch_size=batch_size)
