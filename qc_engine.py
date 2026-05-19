import os

# Disable PaddleOCR online model source check.
# This is important for offline use and prevents slow startup.
os.environ["PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK"] = "True"

import cv2

from ultralytics import YOLO
from paddleocr import PaddleOCR

from config_manager import CONFIG


class QCEngine:

    def __init__(self):

        self.model = YOLO(CONFIG["MODEL_PATH"])

        self.ocr_engine = PaddleOCR(
            lang=CONFIG["OCR_LANG"],
            ocr_version="PP-OCRv5",
            text_detection_model_name="PP-OCRv5_mobile_det",
            text_recognition_model_name="en_PP-OCRv5_mobile_rec",
            text_detection_model_dir=CONFIG["DET_MODEL_DIR"],
            text_recognition_model_dir=CONFIG["REC_MODEL_DIR"],
            use_doc_orientation_classify=False,
            use_doc_unwarping=False,
            use_textline_orientation=False
        )

    def preprocess_for_ocr(self, bgr):

        gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)

        _, th = cv2.threshold(
            gray,
            0,
            255,
            cv2.THRESH_BINARY + cv2.THRESH_OTSU
        )

        return th

    def crop_inner_roi(self, pad_img):

        h, w = pad_img.shape[:2]

        x1 = int(w * CONFIG["INNER_X1_RATIO"])
        x2 = int(w * CONFIG["INNER_X2_RATIO"])
        y1 = int(h * CONFIG["INNER_Y1_RATIO"])
        y2 = int(h * CONFIG["INNER_Y2_RATIO"])

        x1 = max(0, min(x1, w - 1))
        x2 = max(x1 + 1, min(x2, w))
        y1 = max(0, min(y1, h - 1))
        y2 = max(y1 + 1, min(y2, h))

        inner_roi = pad_img[y1:y2, x1:x2]

        return inner_roi

    def extract_digits(self, text):

        return "".join(ch for ch in text if ch.isdigit())

    def extract_year_code(self, text, reference=None):

        digits = self.extract_digits(text)

        # Best case: look for expected Reference first.
        # Example: reference = 25, OCR = 50-60H2#25# → digits = 5060225 → actual = 25
        if reference and reference in digits:
            return reference

        # Fallback supported year codes.
        # Add more here in the future if needed.
        supported_codes = ["25", "26", "27", "28", "29"]

        for code in supported_codes:
            if code in digits:
                return code

        return ""

    def extract_texts_from_paddle_result(self, result):

        texts = []

        if result is None:
            return texts

        try:
            for item in result:

                if hasattr(item, "rec_texts"):
                    rec_texts = getattr(item, "rec_texts", None)

                    if rec_texts:
                        texts.extend([str(x) for x in rec_texts if x is not None])

                elif isinstance(item, dict):

                    if "rec_texts" in item and item["rec_texts"]:
                        texts.extend([str(x) for x in item["rec_texts"] if x is not None])

                    elif "data" in item and item["data"]:
                        for d in item["data"]:
                            if isinstance(d, dict) and "text" in d:
                                texts.append(str(d["text"]))

                elif isinstance(item, list):

                    for sub in item:
                        if isinstance(sub, list) and len(sub) >= 2:
                            if isinstance(sub[1], (list, tuple)) and len(sub[1]) >= 1:
                                texts.append(str(sub[1][0]))

        except Exception:
            pass

        return texts

    def save_debug_images(self, pad, inner_roi, th, ocr_input):

        if pad is not None and pad.size > 0:
            cv2.imwrite("debug_pad.jpg", pad)

        if inner_roi is not None and inner_roi.size > 0:
            cv2.imwrite("debug_inner_roi.jpg", inner_roi)

        if th is not None and th.size > 0:
            cv2.imwrite("debug_threshold.jpg", th)

        if ocr_input is not None and ocr_input.size > 0:
            cv2.imwrite("debug_ocr_input.jpg", ocr_input)

    def inspect_frame(self, frame, reference):

        result = self.model.predict(
            source=frame,
            conf=CONFIG["YOLO_CONF"],
            verbose=False
        )[0]

        boxes = result.boxes

        if boxes is None or len(boxes) == 0:

            return {
                "success": False,
                "error": "NO_OBJECT_DETECTED"
            }

        best_box = None
        best_conf = 0

        for b in boxes:

            conf = float(b.conf[0])

            if conf < CONFIG["DET_MIN_CONF"]:
                continue

            if conf > best_conf:
                best_conf = conf
                best_box = b

        if best_box is None:

            return {
                "success": False,
                "error": "LOW_CONFIDENCE"
            }

        x1, y1, x2, y2 = best_box.xyxy[0].tolist()

        h_frame, w_frame = frame.shape[:2]

        x1 = max(0, min(int(x1), w_frame - 1))
        y1 = max(0, min(int(y1), h_frame - 1))
        x2 = max(x1 + 1, min(int(x2), w_frame))
        y2 = max(y1 + 1, min(int(y2), h_frame))

        pad = frame[y1:y2, x1:x2]

        if pad is None or pad.size == 0:

            return {
                "success": False,
                "error": "EMPTY_PAD"
            }

        inner_roi = self.crop_inner_roi(pad)

        if inner_roi is None or inner_roi.size == 0:

            return {
                "success": False,
                "error": "EMPTY_INNER_ROI"
            }

        th = self.preprocess_for_ocr(inner_roi)

        scale = 3.0
        ocr_input = cv2.resize(
            inner_roi,
            None,
            fx=scale,
            fy=scale,
            interpolation=cv2.INTER_LINEAR
        )

        self.save_debug_images(pad, inner_roi, th, ocr_input)

        result_ocr = self.ocr_engine.predict(ocr_input)

        texts = self.extract_texts_from_paddle_result(result_ocr)

        merged = "".join(texts)
        digits = self.extract_digits(merged)
        actual = self.extract_year_code(merged, reference=reference)

        if not actual:

            return {
                "success": False,
                "error": "OCR_YEAR_CODE_NOT_FOUND",
                "reference": reference,
                "actual": "",
                "det_conf": best_conf,
                "ocr_raw": merged,
                "ocr_digits": digits,
                "debug_pad": "debug_pad.jpg",
                "debug_inner_roi": "debug_inner_roi.jpg",
                "debug_threshold": "debug_threshold.jpg",
                "debug_ocr_input": "debug_ocr_input.jpg"
            }

        judgement = "OK" if actual == reference else "NG"

        return {
            "success": True,
            "reference": reference,
            "actual": actual,
            "judgement": judgement,
            "det_conf": best_conf,
            "ocr_raw": merged,
            "ocr_digits": digits,
            "frame": frame,
            "debug_pad": "debug_pad.jpg",
            "debug_inner_roi": "debug_inner_roi.jpg",
            "debug_threshold": "debug_threshold.jpg",
            "debug_ocr_input": "debug_ocr_input.jpg"
        }