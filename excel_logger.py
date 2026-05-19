import os
from datetime import datetime

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font
from openpyxl.utils import get_column_letter


class ExcelLogger:

    HEADERS = [
        "RunID",
        "Date",
        "Time",
        "Inspector",
        "TotalJudgement",
        "Judgement",
        "Model",
        "Extract",
        "Reference",
        "Actual",
        "Order",
        "QRCode",
        "Image"
    ]

    def __init__(self, base_folder="logs"):
        self.base_folder = base_folder
        os.makedirs(base_folder, exist_ok=True)

    def get_excel_path(self):
        year = datetime.now().strftime("%Y")
        year_folder = os.path.join(self.base_folder, year)
        os.makedirs(year_folder, exist_ok=True)

        return os.path.join(
            year_folder,
            f"AI_VISION_QC_Log_{year}.xlsx"
        )

    def ensure_workbook(self):
        path = self.get_excel_path()

        if not os.path.exists(path):
            wb = Workbook()
            ws = wb.active
            ws.title = "QC_LOG"
            ws.append(self.HEADERS)

            for cell in ws[1]:
                cell.font = Font(bold=True)

            ws.freeze_panes = "A2"

            for idx, _ in enumerate(self.HEADERS, start=1):
                ws.column_dimensions[get_column_letter(idx)].width = 18

            ws.column_dimensions["A"].width = 28
            ws.column_dimensions["L"].width = 60
            ws.column_dimensions["M"].width = 35

            wb.save(path)

        return path

    def append_row(self, row_data: dict):
        path = self.ensure_workbook()

        wb = load_workbook(path)
        ws = wb.active

        image_path = row_data.get("image_path", "")

        image_abs_path = ""
        if image_path:
            image_abs_path = os.path.abspath(image_path)

        row = [
            row_data.get("run_id", ""),
            row_data.get("date", ""),
            row_data.get("time", ""),
            row_data.get("inspector", ""),
            row_data.get("total_judgement", ""),
            row_data.get("judgement", ""),
            row_data.get("model", ""),
            row_data.get("extract", ""),
            row_data.get("reference", ""),
            row_data.get("actual", ""),
            row_data.get("order", ""),
            row_data.get("qr_code", ""),
            image_abs_path
        ]

        ws.append(row)

        last_row = ws.max_row

        if image_abs_path:
            cell = ws.cell(row=last_row, column=13)
            cell.hyperlink = image_abs_path
            cell.value = "OPEN IMAGE"
            cell.style = "Hyperlink"

        wb.save(path)
        return path