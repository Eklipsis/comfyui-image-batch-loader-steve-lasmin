"""
Image Batch Loader by Steve Lasmin

A ComfyUI custom node that loads images sequentially from a folder,
cycling back to the first image when the end is reached.
Outputs the loaded image along with its width and height as strings.

Credits: https://boosty.to/stevelasmin | real.eclipse@gmail.com
"""

from .image_batch_loader_steve_lasmin import NODE_CLASS_MAPPINGS, NODE_DISPLAY_NAME_MAPPINGS

WEB_DIRECTORY = "./js"

__all__ = ["NODE_CLASS_MAPPINGS", "NODE_DISPLAY_NAME_MAPPINGS"]
