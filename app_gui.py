import sys
from datetime import datetime

import cv2
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QImage, QPixmap, QColor, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QApplication,
    QWidget,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QHBoxLayout,
    QGridLayout,
    QLineEdit,
    QComboBox,
    QMessageBox,
    QTableWidget,
    QTableWidgetItem,
    QHeaderView,
    QAbstractItemView,
)

from qr_parser import parse_qr
from qc_engine import QCEngine
from run_id import generate_run_id
from image_saver import ImageSaver
from excel_logger import ExcelLogger


class AIQCApp(QWidget):

    def __init__(self):
        super().__init__()

        self.setWindowTitle("AI VISION QC - Phase 2 MVP")
        self.resize(1200, 700)

        self.engine = None
        self.cap = None
        self.timer = QTimer()
        self.timer.timeout.connect(self.update_camera)

        self.current_frame = None

        self.parsed_qr = None
        self.run_id = None
        self.current_order = 1
        self.quantity = 0
        self.records = []

        self.image_saver = ImageSaver()
        self.excel_logger = ExcelLogger()

        self.is_inspecting = False

        self.build_ui()
        self.setup_shortcuts()

    def build_ui(self):
        main_layout = QHBoxLayout()

        left_layout = QVBoxLayout()
        right_layout = QVBoxLayout()

        self.camera_label = QLabel("Camera Preview")
        self.camera_label.setAlignment(Qt.AlignCenter)
        self.camera_label.setStyleSheet("background-color: black; color: white;")
        self.camera_label.setMinimumSize(600, 450)
        self.camera_label.setFocusPolicy(Qt.NoFocus)

        left_layout.addWidget(self.camera_label)

        form_layout = QGridLayout()

        self.qr_input = QLineEdit()
        self.qr_input.setPlaceholderText("Scan QR Code here")
        self.qr_input.returnPressed.connect(self.handle_qr_enter)

        self.quantity_combo = QComboBox()
        self.quantity_combo.addItems(["1", "5", "10"])

        self.inspector_combo = QComboBox()
        self.inspector_combo.addItems(["M1", "M2", "M3"])

        self.model_label = QLabel("-")
        self.extract_label = QLabel("-")
        self.reference_label = QLabel("-")
        self.run_id_label = QLabel("-")

        self.start_button = QPushButton("START")
        self.start_button.clicked.connect(self.start_qc)

        self.inspect_button = QPushButton("INSPECT / SPACEBAR")
        self.inspect_button.clicked.connect(self.inspect_current_order)
        self.inspect_button.setEnabled(False)

        form_layout.addWidget(QLabel("QRCode"), 0, 0)
        form_layout.addWidget(self.qr_input, 0, 1, 1, 3)

        form_layout.addWidget(QLabel("Quantity"), 1, 0)
        form_layout.addWidget(self.quantity_combo, 1, 1)

        form_layout.addWidget(QLabel("Inspector"), 1, 2)
        form_layout.addWidget(self.inspector_combo, 1, 3)

        form_layout.addWidget(QLabel("Model"), 2, 0)
        form_layout.addWidget(self.model_label, 2, 1)

        form_layout.addWidget(QLabel("Extract"), 2, 2)
        form_layout.addWidget(self.extract_label, 2, 3)

        form_layout.addWidget(QLabel("Reference"), 3, 0)
        form_layout.addWidget(self.reference_label, 3, 1)

        form_layout.addWidget(QLabel("RunID"), 3, 2)
        form_layout.addWidget(self.run_id_label, 3, 3)

        form_layout.addWidget(self.start_button, 4, 0, 1, 2)
        form_layout.addWidget(self.inspect_button, 4, 2, 1, 2)

        self.table = QTableWidget()
        self.table.setColumnCount(5)
        self.table.setHorizontalHeaderLabels([
            "Order",
            "Ref",
            "Act",
            "Judgement",
            "IMG"
        ])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)

        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setFocusPolicy(Qt.NoFocus)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)

        self.status_label = QLabel("Status: Waiting")
        self.total_label = QLabel("Total: -")
        self.total_label.setStyleSheet("font-size: 24px; font-weight: bold;")

        self.save_button = QPushButton("SAVE")
        self.save_button.clicked.connect(self.save_to_excel)
        self.save_button.setEnabled(False)

        self.reset_button = QPushButton("RESET")
        self.reset_button.clicked.connect(self.reset_all)

        right_layout.addLayout(form_layout)
        right_layout.addWidget(self.table)
        right_layout.addWidget(self.status_label)
        right_layout.addWidget(self.total_label)
        right_layout.addWidget(self.save_button)
        right_layout.addWidget(self.reset_button)

        main_layout.addLayout(left_layout, 1)
        main_layout.addLayout(right_layout, 1)

        self.setLayout(main_layout)
        self.setFocusPolicy(Qt.StrongFocus)

    def setup_shortcuts(self):
        self.space_shortcut = QShortcut(QKeySequence(Qt.Key_Space), self)
        self.space_shortcut.setContext(Qt.ApplicationShortcut)
        self.space_shortcut.activated.connect(self.inspect_current_order)

        # Do NOT bind Enter to inspect.
        # QR scanners often send QRCode + Enter.

    def handle_qr_enter(self):
        qr_text = self.qr_input.text().strip()

        if not qr_text:
            self.status_label.setText("Status: QR input is empty")
            return

        try:
            preview = parse_qr(qr_text)

            self.model_label.setText(preview["model"])
            self.extract_label.setText(preview["extract"])
            self.reference_label.setText(preview["reference"])

            self.status_label.setText("Status: QR scanned - Press START")

        except Exception as e:
            self.status_label.setText("Status: QR Error")
            QMessageBox.warning(self, "QR Error", str(e))

        self.setFocus()

    def start_qc(self):
        qr_text = self.qr_input.text().strip()

        try:
            self.parsed_qr = parse_qr(qr_text)
        except Exception as e:
            QMessageBox.warning(self, "QR Error", str(e))
            return

        self.quantity = int(self.quantity_combo.currentText())
        self.current_order = 1
        self.records = []
        self.run_id = generate_run_id()

        self.model_label.setText(self.parsed_qr["model"])
        self.extract_label.setText(self.parsed_qr["extract"])
        self.reference_label.setText(self.parsed_qr["reference"])
        self.run_id_label.setText(self.run_id)

        self.setup_table()

        self.status_label.setText("Status: Loading AI model...")
        QApplication.processEvents()

        if self.engine is None:
            self.engine = QCEngine()

        if self.cap is None:
            self.cap = cv2.VideoCapture(0)

        if not self.cap.isOpened():
            QMessageBox.critical(self, "Camera Error", "Cannot open camera")
            return

        self.timer.start(30)

        self.status_label.setText("Status: Ready - Press Spacebar or INSPECT")
        self.save_button.setEnabled(False)
        self.inspect_button.setEnabled(True)
        self.total_label.setText("Total: -")

        self.setFocus()

    def setup_table(self):
        self.table.setRowCount(self.quantity)

        for i in range(self.quantity):
            order_item = QTableWidgetItem(str(i + 1))
            ref_item = QTableWidgetItem(self.parsed_qr["reference"])
            act_item = QTableWidgetItem("")
            judgement_item = QTableWidgetItem("Waiting")
            img_item = QTableWidgetItem("")

            order_item.setFlags(order_item.flags() & ~Qt.ItemIsEditable)
            ref_item.setFlags(ref_item.flags() & ~Qt.ItemIsEditable)
            act_item.setFlags(act_item.flags() & ~Qt.ItemIsEditable)
            judgement_item.setFlags(judgement_item.flags() & ~Qt.ItemIsEditable)
            img_item.setFlags(img_item.flags() & ~Qt.ItemIsEditable)

            self.table.setItem(i, 0, order_item)
            self.table.setItem(i, 1, ref_item)
            self.table.setItem(i, 2, act_item)
            self.table.setItem(i, 3, judgement_item)
            self.table.setItem(i, 4, img_item)

    def update_camera(self):
        if self.cap is None:
            return

        ok, frame = self.cap.read()

        if not ok:
            return

        self.current_frame = frame

        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        h, w, ch = rgb.shape

        qimg = QImage(rgb.data, w, h, ch * w, QImage.Format_RGB888)
        pixmap = QPixmap.fromImage(qimg)

        self.camera_label.setPixmap(
            pixmap.scaled(
                self.camera_label.width(),
                self.camera_label.height(),
                Qt.KeepAspectRatio
            )
        )

    def inspect_current_order(self):
        if self.is_inspecting:
            return

        self.is_inspecting = True

        try:
            if self.current_frame is None:
                QMessageBox.warning(self, "Warning", "Camera frame is not ready")
                return

            if self.parsed_qr is None:
                QMessageBox.warning(self, "Warning", "Please START first")
                return

            if self.current_order > self.quantity:
                QMessageBox.information(self, "Done", "All orders completed")
                return

            self.status_label.setText(f"Status: Inspecting Order {self.current_order}...")
            QApplication.processEvents()

            reference = self.parsed_qr["reference"]

            result = self.engine.inspect_frame(
                self.current_frame,
                reference
            )

            print(result)

            if not result["success"]:
                self.status_label.setText(f"Status: ERROR - {result['error']}")
                QMessageBox.warning(
                    self,
                    "Inspection Error",
                    f"{result['error']}\nPlease adjust part and press Spacebar again."
                )
                return

            judgement = result["judgement"]
            order = self.current_order

            image_path = self.image_saver.save_result_image(
                self.current_frame,
                self.run_id,
                order,
                judgement
            )

            now = datetime.now()

            row_data = {
                "run_id": self.run_id,
                "date": now.strftime("%Y-%m-%d"),
                "time": now.strftime("%H:%M:%S"),
                "inspector": self.inspector_combo.currentText(),
                "total_judgement": "",
                "judgement": judgement,
                "model": self.parsed_qr["model"],
                "extract": self.parsed_qr["extract"],
                "reference": result["reference"],
                "actual": result["actual"],
                "order": order,
                "qr_code": self.parsed_qr["qr_code"],
                "image_path": image_path
            }

            self.records.append(row_data)

            row_index = order - 1

            self.table.setItem(row_index, 2, QTableWidgetItem(result["actual"]))
            self.table.setItem(row_index, 3, QTableWidgetItem(judgement))
            self.table.setItem(row_index, 4, QTableWidgetItem("OPEN IMAGE"))

            if judgement == "OK":
                self.table.item(row_index, 3).setBackground(QColor("#C6EFCE"))
            else:
                self.table.item(row_index, 3).setBackground(QColor("#FFC7CE"))

            self.status_label.setText(
                f"Status: Order {order} completed - {judgement}"
            )

            self.current_order += 1

            if self.current_order > self.quantity:
                self.calculate_total()
                self.save_button.setEnabled(True)
                self.inspect_button.setEnabled(False)
                self.status_label.setText("Status: Completed - Please SAVE")

        finally:
            self.is_inspecting = False
            self.setFocus()

    def calculate_total(self):
        has_ng = any(record["judgement"] == "NG" for record in self.records)

        total = "NG" if has_ng else "OK"

        self.total_label.setText(f"Total: {total}")

        if total == "OK":
            self.total_label.setStyleSheet(
                "font-size: 24px; font-weight: bold; color: green;"
            )
        else:
            self.total_label.setStyleSheet(
                "font-size: 24px; font-weight: bold; color: red;"
            )

        for record in self.records:
            record["total_judgement"] = total

    def save_to_excel(self):
        if len(self.records) != self.quantity:
            QMessageBox.warning(
                self,
                "Incomplete",
                "Inspection is not completed yet"
            )
            return

        try:
            for record in self.records:
                self.excel_logger.append_row(record)

        except PermissionError:
            QMessageBox.warning(
                self,
                "Excel File Open",
                "Please close the Excel file first.\n\n"
                "The log file is currently being used by Excel."
            )

            self.status_label.setText(
                "Status: Please close Excel file before saving"
            )

            self.setFocus()
            return

        except Exception as e:
            QMessageBox.warning(
                self,
                "Save Error",
                str(e)
            )

            self.status_label.setText("Status: Save failed")
            self.setFocus()
            return

        QMessageBox.information(self, "Saved", "Saved to Excel successfully")
        self.save_button.setEnabled(False)
        self.status_label.setText("Status: Saved")

        self.setFocus()

    def reset_all(self):
        self.records = []
        self.current_order = 1
        self.parsed_qr = None
        self.run_id = None
        self.quantity = 0

        self.table.setRowCount(0)
        self.model_label.setText("-")
        self.extract_label.setText("-")
        self.reference_label.setText("-")
        self.run_id_label.setText("-")
        self.total_label.setText("Total: -")
        self.total_label.setStyleSheet("font-size: 24px; font-weight: bold;")
        self.status_label.setText("Status: Reset")
        self.save_button.setEnabled(False)
        self.inspect_button.setEnabled(False)

        self.setFocus()

    def closeEvent(self, event):
        if self.timer.isActive():
            self.timer.stop()

        if self.cap is not None:
            self.cap.release()

        event.accept()


if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = AIQCApp()
    window.show()
    sys.exit(app.exec())