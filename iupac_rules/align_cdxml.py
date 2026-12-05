"""Rotate a mapped product in place on the page, writing a new editable CDXML file."""
import cmath
import math
import os
from pathlib import Path
from tempfile import NamedTemporaryFile

from lxml import etree

from .drawing import Drawing, numbers
from .scaffold import measure, verified_pairs


def align_cdxml_scaffold(cdxml_path: str, output_path: str, reactant_id: str, product_id: str,
                         atom_map: list[tuple[str, str]]) -> dict:
    """Write a new CDXML with a rigidly rotated product. Use CDXML atom IDs and a simple 2D fragment."""
    doc = Drawing(cdxml_path)
    target = Path(output_path).resolve()
    if target.suffix.lower() != ".cdxml" or target.exists():
        raise ValueError("Provide a new .cdxml destination.")
    if reactant_id == product_id or not {reactant_id, product_id} <= doc.fragments.keys():
        raise ValueError("Select distinct reactant and product fragment IDs.")
    left, right = doc.fragments[reactant_id], doc.fragments[product_id]
    pairs = verified_pairs(left, right, atom_map)
    angle, residual = measure(left, right, pairs)
    if any(z is None for z in right.coords.values()):
        raise ValueError("Every product atom needs 2D coordinates.")
    # Rotate about the product centroid; translation, scale, wedge ends, atom and
    # bond identities, and relative label offsets remain part of the source drawing.
    center = sum(right.coords.values()) / len(right.coords)
    rotation = cmath.exp(-1j * math.radians(angle))
    parser = etree.XMLParser(load_dtd=False, resolve_entities=False, no_network=True, remove_blank_text=False)
    tree = etree.parse(str(doc.path), parser)
    product = tree.xpath("//*[local-name()='fragment' and @id=$id]", id=product_id)[0]
    for el in product.iter():
        tag = etree.QName(el).localname
        if tag not in {"fragment", "n", "b", "t", "s"} or (tag == "fragment" and el is not product):
            raise ValueError("Nested fragments or extra graphic objects require a manual layout edit.")
        if any(k in el.attrib for k in ("xyz", "RotationAngle", "CurvePoints", "Head3D", "Tail3D",
                                        "Transform", "Transform3D", "Center3D")):
            raise ValueError("Unsupported spatial attributes on the product.")
    product.attrib.pop("BoundingBox", None)
    for atom in product.xpath("./*[local-name()='n']"):
        old = right.coords[atom.attrib["id"]]
        new = center + rotation * (old-center)
        offset = new-old
        for el in atom.iter():
            for prop, size in (("p", 2), ("BoundingBox", 4)):
                if prop in el.attrib:
                    coords = numbers(el.attrib[prop])
                    if len(coords) != size:
                        raise ValueError(f"Unsupported {prop} geometry.")
                    el.set(prop, " ".join(f"{v + (offset.real if i % 2 == 0 else offset.imag):.6f}"
                                           for i, v in enumerate(coords)))
    for bond in product.xpath("./*[local-name()='b']"):
        bond.attrib.pop("BoundingBox", None)
    # Validate the serialized copy before publishing. A concurrent writer wins
    # without either caller overwriting the other's destination.
    with NamedTemporaryFile(dir=target.parent, suffix=".cdxml", delete=False) as tmp:
        staged = Path(tmp.name)
    try:
        tree.write(str(staged), xml_declaration=True, encoding="UTF-8")
        saved = Drawing(staged)
        after, _ = measure(saved.fragments[reactant_id], saved.fragments[product_id], pairs)
        if abs(after) > 0.01:
            raise ValueError("Serialized product failed the mapped orientation check.")
        if os.name == "nt":
            os.rename(staged, target)
        else:
            os.link(staged, target)
    finally:
        staged.unlink(missing_ok=True)
    return {"output_path": str(target), "clockwise_degrees_before": round(angle, 4),
            "clockwise_degrees_after": round(after, 4), "normalized_fit_residual": round(residual, 4)}
