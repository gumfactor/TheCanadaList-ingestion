import openpyxl
from copy import copy

def merge_excel_files(file_list, output_file):
    master_wb = openpyxl.Workbook()
    master_ws = master_wb.active
    master_ws.title = "Canada List - Master Scored"
    
    current_row = 1
    
    for i, file in enumerate(file_list):
        print(f"Reading {file}...")
        try:
            wb = openpyxl.load_workbook(file)
        except Exception as e:
            print(f"Failed to load {file}: {e}")
            continue
            
        ws_name = [s for s in wb.sheetnames if "Scored" in s][0]
        ws = wb[ws_name]
        
        for row_index, row in enumerate(ws.iter_rows()):
            if i > 0 and row_index == 0:
                continue # Skip headers for subsequent files
                
            for cell in row:
                new_cell = master_ws.cell(row=current_row, column=cell.column, value=cell.value)
                if cell.has_style:
                    new_cell.font = copy(cell.font)
                    new_cell.border = copy(cell.border)
                    new_cell.fill = copy(cell.fill)
                    new_cell.number_format = copy(cell.number_format)
                    new_cell.protection = copy(cell.protection)
                    new_cell.alignment = copy(cell.alignment)
                if cell.hyperlink:
                    new_cell.hyperlink = copy(cell.hyperlink)
            
            # Copy row height
            if ws.row_dimensions[row_index+1].height:
                master_ws.row_dimensions[current_row].height = ws.row_dimensions[row_index+1].height
                
            current_row += 1
            
        # Inherit column widths from the first file
        if i == 0:
            for col in ws.column_dimensions:
                master_ws.column_dimensions[col].width = ws.column_dimensions[col].width
                
        master_ws.freeze_panes = "A2"
        wb.close()
        
    master_wb.save(output_file)
    print(f"Successfully merged all batches into {output_file}!")

if __name__ == "__main__":
    files = [f"Well.ca_ProductList_Scored_Batch{i}.xlsx" for i in range(1, 11)]
    merge_excel_files(files, "Well.ca_ProductList_Scored_Complete.xlsx")
