"""Lossless Unicode inputs and typed JSON/XML output. Files are published only after a complete write."""
from __future__ import annotations

import base64
import json
import os
import re
import tempfile
from pathlib import Path
from xml.etree import ElementTree as ET


def input_text(path: Path) -> str:
    """Preserve physical CR/LF positions and remove only an optional UTF-8 file signature."""
    return path.read_bytes().decode("utf-8-sig")


def xml_node(tag: str, obj) -> ET.Element:
    """Represent lists, objects and scalars faithfully, including XML-forbidden control characters."""
    node=ET.Element(tag)
    if isinstance(obj, dict):
        node.set("type","object")
        for key,val in obj.items():
            if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_.-]*",key):
                child=xml_node(key,val)
            else:
                child=xml_node("field",val)
                child.set("key64",base64.b64encode(key.encode()).decode())
            node.append(child)
    elif isinstance(obj,(list,tuple)):
        node.set("type","array")
        for val in obj:
            node.append(xml_node("item",val))
    elif isinstance(obj,str):
        node.set("type","string")
        if re.search("[\x00-\x08\x0b-\x0d\x0e-\x1f\ufffe\uffff]",obj):
            node.set("encoding","base64-utf8")
            node.text=base64.b64encode(obj.encode()).decode()
        else:
            node.text=obj
    else:
        node.set("type","null" if obj is None else "boolean" if isinstance(obj,bool) else "number")
        node.text=json.dumps(obj,allow_nan=False)
    return node


def save(path: Path, data: dict, fmt: str, overwrite: bool=False) -> None:
    """Publish via rename on Windows or exclusive hard link on POSIX; release partial temp files on errors."""
    if path.exists() and not overwrite:
        raise FileExistsError(f"Output already exists: {path}")
    path.parent.mkdir(parents=True,exist_ok=True)
    name=None
    try:
        with tempfile.NamedTemporaryFile(dir=path.parent,delete=False,mode="wb") as f:
            name=Path(f.name)
            if fmt=="xml":
                ET.ElementTree(xml_node("halliday",data)).write(f,encoding="utf-8",xml_declaration=True)
            else:
                for part in json.JSONEncoder(ensure_ascii=False,allow_nan=False,indent=1).iterencode(data):
                    f.write(part.encode("utf-8"))
        if overwrite:
            os.replace(name,path)
        elif os.name=="nt":
            os.rename(name,path)
        else:
            os.link(name,path)
    finally:
        if name is not None:
            name.unlink(missing_ok=True)
