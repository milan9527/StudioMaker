"""Outlines of the design pictures. Usage: mask.py picture mask [picture mask ...]"""
import sys

from PIL import Image
from rembg import new_session, remove

session = new_session("isnet-general-use")
for source, target in zip(sys.argv[1::2], sys.argv[2::2]):
    remove(Image.open(source).convert("RGB"), session=session, only_mask=True).save(target)
