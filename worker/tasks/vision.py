import os
from pathlib import Path
from typing import Any

import cv2
import numpy as np
import onnxruntime as ort
from PIL import Image


def inspect_runtime_capabilities() -> dict[str, Any]:
    """Report CV/AI runtime status without triggering large pretrained model downloads."""
    models_dir = Path(os.getenv("AETHER_MODELS_DIR", "./models"))
    return {
        "opencv_version": cv2.__version__,
        "numpy_version": np.__version__,
        "pillow_version": Image.__version__,
        "onnxruntime_providers": ort.get_available_providers(),
        "models_dir": str(models_dir),
        "models_dir_exists": models_dir.exists(),
    }
