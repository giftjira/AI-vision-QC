import cv2
from datetime import datetime

from qr_parser import parse_qr
from qc_engine import QCEngine
from run_id import generate_run_id
from image_saver import ImageSaver
from excel_logger import ExcelLogger


TEST_QR = "https://club.Panasonic.jp/r/?v=1&h=EH-NE8N-W&s=51006"


def main():

    parsed = parse_qr(TEST_QR)

    print("QR Parsed:")
    print(parsed)

    engine = QCEngine()

    cap = cv2.VideoCapture(0)

    if not cap.isOpened():
        raise RuntimeError("Cannot open camera")

    saver = ImageSaver()
    logger = ExcelLogger()

    run_id = generate_run_id()

    order = 1

    while True:

        ok, frame = cap.read()

        if not ok:
            break

        cv2.imshow("TEST QC", frame)

        key = cv2.waitKey(1) & 0xFF

        if key == 27:
            break

        if key == 32:

            result = engine.inspect_frame(
                frame,
                parsed["reference"]
            )

            print(result)

            if result["success"]:

                image_path = saver.save_result_image(
                    frame,
                    run_id,
                    order,
                    result["judgement"]
                )

                now = datetime.now()

                row_data = {
                    "run_id": run_id,
                    "date": now.strftime("%Y-%m-%d"),
                    "time": now.strftime("%H:%M:%S"),
                    "inspector": "TEST",
                    "total_judgement": "",
                    "judgement": result["judgement"],
                    "model": parsed["model"],
                    "extract": parsed["extract"],
                    "reference": result["reference"],
                    "actual": result["actual"],
                    "order": order,
                    "qr_code": parsed["qr_code"],
                    "image_path": image_path
                }

                logger.append_row(row_data)

                order += 1

                print("Saved to Excel")

            else:
                print("ERROR:", result["error"])

    cap.release()
    cv2.destroyAllWindows()


if __name__ == "__main__":
    main()