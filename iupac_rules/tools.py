"""Depiction rule lookups, scaffold alignment and CDXML audit tools."""
import base64
import json
from urllib.request import urlopen
from typing_extensions import TypedDict

from mcp.types import CallToolResult, ImageContent, TextContent
from rdkit import Chem

from iupac_rules.align_cdxml import align_cdxml_scaffold
from iupac_rules.checks import reaction_layout, ring_geometry, stereobonds, typography
from iupac_rules.drawing import Drawing
from iupac_rules.graph import (GRAPH, applicable, get_iupac_rule, get_related_rules,
                               get_visual_examples as example_index, search_iupac_rules)
from iupac_rules.scaffold import align_product_to_scaffold, scaffold_orientation


def get_visual_examples(rule_id: str, image_index: int | None = None) -> CallToolResult:
    """List publisher figure URLs, or retrieve one original GIF by its zero-based index."""
    index = example_index(rule_id)
    if image_index is None:
        return CallToolResult(content=[TextContent(type="text", text=json.dumps(index))],
                              structuredContent=index)
    if not 0 <= image_index < len(index["images"]):
        raise ValueError(f"Choose an image index from 0 to {len(index['images']) - 1}.")
    url = index["images"][image_index]
    with urlopen(url, timeout=15) as response:
        data = response.read()
    if not data.startswith((b"GIF87a", b"GIF89a")):
        raise ValueError("The publisher did not return a GIF for this figure.")
    image = ImageContent(type="image", data=base64.b64encode(data).decode(), mimeType="image/gif")
    return CallToolResult(content=[image], structuredContent={
        "id": index["id"], "source": url, "section": index["section"],
    })


class ScaffoldMap(TypedDict):
    reactant_id: str
    product_id: str
    atom_map: list[tuple[str, str]]


def validate_contexts(contexts):
    for obj, reasons in (contexts or {}).items():
        for r in reasons:
            if r not in GRAPH or GRAPH.nodes[r]["kind"] != "context":
                raise ValueError(f"Unknown exception {r!r} on {obj}. See get_related_rules.")
    return contexts or {}


def get_applicable_rules(cdxml_path: str | None = None, smiles: str | None = None) -> dict:
    """Detect features from a CDXML drawing or SMILES. SMILES describes topology only."""
    if bool(cdxml_path) == bool(smiles):
        raise ValueError("Provide exactly one of cdxml_path and smiles.")
    if cdxml_path:
        features = Drawing(cdxml_path).features()
    else:
        mol = Chem.MolFromSmiles(smiles)
        if mol is None:
            raise ValueError("Invalid SMILES.")
        features = set()
        info = mol.GetRingInfo()
        for ring in info.AtomRings():
            if any(info.NumAtomRings(i) > 1 for i in ring):
                features.add("shared_ring")
            else:
                features.add("isolated_small_ring" if len(ring) <= 8 else "large_ring")
        for atom in mol.GetAtoms():
            if atom.GetFormalCharge():
                features.add("charge")
            if atom.GetIsotope():
                features.add("isotope")
            if atom.GetAtomicNum() not in (1, 6):
                features.add("atom_label")
            if atom.GetChiralTag() != Chem.ChiralType.CHI_UNSPECIFIED:
                features.add("stereobond")
        if any(b.GetBondType() == Chem.BondType.DOUBLE for b in mol.GetBonds()):
            features.add("double_bond")
    return {"features": sorted(features), "rules": applicable(features)}


def validate_ring_geometry(cdxml_path: str, contexts: dict[str, list[str]] | None = None) -> dict:
    """Measure isolated 3-8 membered rings. Scope exceptions to fragment ID or reported ring object."""
    return ring_geometry(Drawing(cdxml_path), validate_contexts(contexts))


def validate_scaffold_orientation(cdxml_path: str, mappings: list[ScaffoldMap] | None = None,
                                  contexts: dict[str, list[str]] | None = None) -> dict:
    """Measure rigid rotations. Map CDXML atom IDs as [reactant, product]. Context key is reactant>product."""
    return scaffold_orientation(Drawing(cdxml_path), validate_contexts(contexts), mappings)


def validate_stereobonds(cdxml_path: str, contexts: dict[str, list[str]] | None = None) -> dict:
    """Check wedge direction and connections between potential tetrahedral centers."""
    return stereobonds(Drawing(cdxml_path), validate_contexts(contexts))


def validate_typography(cdxml_path: str) -> dict:
    """Inspect explicit atom-label hydrogen counts, isotope prefixes and charge signs, including CDXML faces."""
    return typography(Drawing(cdxml_path), {})


def validate_reaction_layout(cdxml_path: str) -> dict:
    """Check reaction arrow references, shaft length and clearance from linked structures and annotations."""
    return reaction_layout(Drawing(cdxml_path), {})


def audit_cdxml(cdxml_path: str, mappings: list[ScaffoldMap] | None = None,
                contexts: dict[str, list[str]] | None = None) -> dict:
    """Run all five checks and return object-level evidence, unassessed cases and applicable rules."""
    doc = Drawing(cdxml_path)
    contexts = validate_contexts(contexts)
    checks = [ring_geometry(doc, contexts), scaffold_orientation(doc, contexts, mappings),
              stereobonds(doc, contexts), typography(doc, contexts), reaction_layout(doc, contexts)]
    statuses = {c["status"] for c in checks}
    status = next(s for s in ("findings", "needs_review", "pass", "not_applicable") if s in statuses)
    return {"file": str(doc.path), "status": status, "scope": "implemented depiction checks",
            "applicable_rules": applicable(doc.features()), "checks": checks,
            "finding_count": sum(len(c["findings"]) for c in checks),
            "skipped_count": sum(len(c["skipped"]) for c in checks)}


def register_tools(server):
    """Register the depiction tools beside the toolkit's drawing tools."""
    for handler in (get_iupac_rule, search_iupac_rules, get_related_rules, get_visual_examples,
                    get_applicable_rules, validate_ring_geometry, validate_scaffold_orientation,
                    validate_stereobonds, validate_typography, validate_reaction_layout,
                    audit_cdxml, align_product_to_scaffold, align_cdxml_scaffold):
        server.tool()(handler)
