"""
Image Batch Loader by Steve Lasmin

A ComfyUI custom node that loads images sequentially from a folder,
cycling back to the first image when the end is reached.
Outputs the loaded image along with its width and height as strings.

Credits: https://boosty.to/stevelasmin | real.eclipse@gmail.com
"""

import os
import threading
import torch
import numpy as np
from PIL import Image

_lock = threading.Lock()

# Persistent state keyed by node unique_id (survives across queue executions)
_counters = {}          # unique_id -> next image index
_last_prompt_ids = {}  # unique_id -> last prompt id processed
_results = {}          # unique_id -> (prompt_id, image_tensor, width_str, height_str, filename)
_fallback_counter = 0    # only used if prompt is somehow not available


class ImageBatchLoaderSteveLasmin:
    """
    Loads images sequentially from a folder, cycling back to the first image
    when the end is reached. Outputs the loaded image along with width and
    height as strings.

    Credits: https://boosty.to/stevelasmin | real.eclipse@gmail.com
    """

    DESCRIPTION = (
        "Loads images sequentially from a folder with wrap-around cycling. "
        "Returns the loaded image + width and height as STRING outputs. "
        "Useful for batch processing where dimensions need to be passed as text."
    )

    INPUT_TOOLTIPS = {
        "folder_path": (
            "Absolute path to the folder containing images. "
            "Supported formats: PNG, JPG, JPEG, WEBP, BMP, GIF, TIFF, TIF."
        ),
        "reset_counter": (
            "When enabled, resets the internal counter to 0 so the next queue "
            "item starts from the first image again."
        ),
    }

    OUTPUT_TOOLTIPS = {
        "image": "The loaded image as a ComfyUI IMAGE tensor [B, H, W, C].",
        "width": "Width of the loaded image in pixels (returned as STRING).",
        "height": "Height of the loaded image in pixels (returned as STRING).",
    }

    def __init__(self):
        pass

    @classmethod
    def INPUT_TYPES(s):
        return {
            "required": {
                "folder_path": ("STRING", {
                    "default": "",
                    "multiline": False,
                    "tooltip": "Absolute path to the folder containing images"
                }),
                "reset_counter": ("BOOLEAN", {
                    "default": False,
                    "tooltip": "Reset counter to start from the first image again"
                }),
            },
            "hidden": {
                "unique_id": "UNIQUE_ID",
                "prompt": "PROMPT",
                "extra_pnginfo": "EXTRA_PNGINFO",
            },
        }

    RETURN_TYPES = ("IMAGE", "STRING", "STRING")
    RETURN_NAMES = ("image", "width", "height")
    FUNCTION = "load_next_image"
    CATEGORY = "Steve Lasmin/image"

    @classmethod
    def IS_CHANGED(cls, folder_path, reset_counter, unique_id=None, prompt=None, extra_pnginfo=None, **kwargs):
        """
        Return a value that is unique per queue item but stable within one.
        id(prompt) gives exactly that: the same dict object is reused for all
        calls inside one prompt execution, but a new dict is created for the
        next queue item.
        """
        global _fallback_counter
        if prompt is not None:
            prompt_id = id(prompt)
        else:
            with _lock:
                _fallback_counter += 1
                prompt_id = _fallback_counter
        return prompt_id

    def load_next_image(self, folder_path, reset_counter, unique_id=None, prompt=None, extra_pnginfo=None, **kwargs):
        # --- Derive the same prompt_id that IS_CHANGED used ---
        if prompt is not None:
            prompt_id = id(prompt)
            use_cache = True
        else:
            prompt_id = None
            use_cache = False

        state_key = unique_id if unique_id is not None else folder_path

        # --- Path validation ---
        if not folder_path:
            raise ValueError("Folder path is empty.")
        if not os.path.isdir(folder_path):
            raise ValueError(
                f"Folder path does not exist or is not a directory: {folder_path}"
            )

        # --- Collect image files ---
        valid_extensions = (
            ".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif", ".tiff", ".tif"
        )
        files = sorted(
            f
            for f in os.listdir(folder_path)
            if f.lower().endswith(valid_extensions)
        )
        if not files:
            raise ValueError(f"No valid images found in folder: {folder_path}")

        with _lock:
            # If we already loaded an image for this exact prompt execution,
            # return the cached result. This prevents the counter from drifting
            # when ComfyUI calls the node multiple times per queue item.
            if use_cache and state_key in _results:
                cached_prompt_id, cached_img, cached_w, cached_h, cached_name = _results[state_key]
                if cached_prompt_id == prompt_id:
                    print(
                        f"[ImageBatchLoader] CACHE HIT → {cached_name} | "
                        f"dims={cached_w}x{cached_h} | node={state_key}"
                    )
                    return (cached_img, cached_w, cached_h)

            # New prompt execution (or cache disabled) — actually load
            _last_prompt_ids[state_key] = prompt_id

            if reset_counter or state_key not in _counters:
                _counters[state_key] = 0

            idx = _counters[state_key] % len(files)
            _counters[state_key] += 1

        # --- Load image ---
        img_path = os.path.join(folder_path, files[idx])
        img = Image.open(img_path)
        img = img.convert("RGB")
        width, height = img.size

        # Convert to ComfyUI IMAGE tensor: [batch, height, width, channels]
        img_array = np.array(img).astype(np.float32) / 255.0
        img_tensor = torch.from_numpy(img_array)[None,]

        width_str = str(width)
        height_str = str(height)

        # Cache the result so duplicate calls in the same prompt return the same image
        with _lock:
            _results[state_key] = (prompt_id, img_tensor, width_str, height_str, files[idx])

        print(
            f"[ImageBatchLoader] LOAD → {files[idx]} | idx={idx} | "
            f"dims={width}x{height} | node={state_key}"
        )
        return (img_tensor, width_str, height_str)


NODE_CLASS_MAPPINGS = {
    "ImageBatchLoaderSteveLasmin": ImageBatchLoaderSteveLasmin
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "ImageBatchLoaderSteveLasmin": "Image Batch Loader by Steve Lasmin"
}
