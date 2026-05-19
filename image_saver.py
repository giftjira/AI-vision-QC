import os
import cv2
from datetime import datetime


class ImageSaver:

    def __init__(self, base_folder="images"):

        self.base_folder = base_folder

    def save_result_image(self, frame, run_id, order, judgement):

        year = datetime.now().strftime("%Y")

        folder = os.path.join(
            self.base_folder,
            year,
            run_id
        )

        os.makedirs(folder, exist_ok=True)

        filename = f"ORDER_{order:02d}_{judgement}.jpg"

        full_path = os.path.join(folder, filename)

        cv2.imwrite(full_path, frame)

        return full_path