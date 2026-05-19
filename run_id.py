from datetime import datetime
import os


def generate_run_id(base_folder="logs"):
    """
    Generate unique RunID without creating empty RUN folders.

    Format:
    RUN_YYYYMMDD_HHMMSS_001

    It checks existing Excel log file to avoid duplicate RunID.
    """

    now = datetime.now()
    year = now.strftime("%Y")
    prefix = now.strftime("RUN_%Y%m%d_%H%M%S")

    year_folder = os.path.join(base_folder, year)
    excel_path = os.path.join(
        year_folder,
        f"AI_VISION_QC_Log_{year}.xlsx"
    )

    existing_run_ids = set()

    if os.path.exists(excel_path):
        try:
            from openpyxl import load_workbook

            wb = load_workbook(excel_path, read_only=True)
            ws = wb.active

            for row in ws.iter_rows(min_row=2, values_only=True):
                run_id = row[0]
                if run_id:
                    existing_run_ids.add(str(run_id))

            wb.close()

        except Exception:
            pass

    seq = 1

    while True:
        run_id = f"{prefix}_{seq:03d}"

        if run_id not in existing_run_ids:
            return run_id

        seq += 1