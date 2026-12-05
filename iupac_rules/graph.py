"""Offline, source-linked depiction graph. Policy overlays are maintained here."""
import json
import re
from functools import lru_cache
from pathlib import Path
from urllib.parse import urljoin
from urllib.request import urlopen

import networkx as nx

from .build_index import plain, sections

DATA = json.loads(Path(__file__).with_name("sections.json").read_text("utf-8"))
GRAPH = nx.MultiDiGraph()
for key, row in DATA.items():
    GRAPH.add_node(key, kind="section", authority="IUPAC", **row)

# Feature and exception edges are derived locally. Only 'references' edges
# originate from hyperlinks in the source text.
def describe(key, features, summary, validator=None, exceptions=(), related=()):
    node = GRAPH.nodes[key]
    node.update(summary=summary, validator=validator)
    for feature in features.split():
        GRAPH.add_node(feature, kind="feature")
        GRAPH.add_edge(feature, key, relation="applies_to")
    for reason in exceptions:
        GRAPH.add_node(reason, kind="context")
        GRAPH.add_edge(key, reason, relation="exception")
    for rule in related:
        GRAPH.add_edge(key, rule, relation="related")


for key, row in DATA.items():
    if "." in key:
        GRAPH.add_edge(key, key.rsplit(".", 1)[0], relation="part_of")
    for target in row["references"]:
        GRAPH.add_edge(key, target, relation="references")

for key, title, source in [
    ("LOCAL-ORIENTATION", "Shared scaffold orientation across a reaction", "GR-3"),
    ("LOCAL-LAYOUT", "Reaction arrow and annotation clearance", "GR-0.1"),
]:
    GRAPH.add_node(key, kind="policy", authority="Project", title=title,
                   source=DATA[source]["source"], year=None, figures=[])
    GRAPH.add_edge(key, source, relation="background")

describe("GR-3.3.1", "isolated_small_ring benzene cyclohexane",
         "Prefer a regular polygon for an isolated three- through eight-membered ring.",
         "validate_ring_geometry", ("conformation", "haworth_projection", "configuration_emphasis",
                                    "overlap_avoidance"),
         ("GR-3.4", "GR-3.5", "GR-4.2", "GR-4.3", "GR-4.3.6", "ST-3.1"))
describe("GR-3.3.2", "large_ring", "Use a reentrant outline for an isolated ring of nine or more atoms.")
describe("GR-3.3.3", "shared_ring", "Consider how the component rings meet at their common bond.")
describe("GR-3.3.4", "shared_ring", "Consult the bridge geometry when drawing a bridged system.")
describe("GR-2.1.1", "atom_label", "Set the count on an explicit hydrogen label as a subscript.",
         "validate_typography")
describe("GR-2.1.3", "isotope", "Place the isotope mass at the upper left of the element symbol.",
         "validate_typography")
describe("GR-5.1", "charge", "Show an atomic charge as a raised label associated with the atom.",
         "validate_typography")
describe("ST-0.3", "stereobond", "Place the narrow end of a wedge at the center whose configuration it describes.",
         "validate_stereobonds", ("perspective",), ("ST-0.5", "ST-1.3"))
describe("ST-0.5", "stereobond", "Prefer an alternative bond when a wedge would connect two stereocenters.",
         "validate_stereobonds", ("unavoidable_connection",))
describe("ST-0.4", "wavy_bond", "Consult the conventions for a bond depicting unspecified configuration.")
describe("ST-4.1", "double_bond", "Use the placement of substituents to convey double-bond geometry.")
describe("LOCAL-ORIENTATION", "reaction_step", "Compare corresponding scaffold atoms between reaction partners.",
         "validate_scaffold_orientation", ("intentional_reorientation",))
describe("LOCAL-LAYOUT", "reaction_step arrow", "Test the reaction shaft, its linked partners and its annotations for layout conflicts.",
         "validate_reaction_layout")

GRAPH.nodes["GR-3.3.1"]["implementation"] = {"max_turn_error_deg": 10, "max_relative_edge_error": 0.15,
                                             "min_atoms": 3, "max_atoms": 8}
GRAPH.nodes["LOCAL-ORIENTATION"]["implementation"] = {"max_rotation_deg": 10, "max_fit_residual": 0.15}
GRAPH.nodes["LOCAL-LAYOUT"]["implementation"] = {"clearance_in_bond_lengths": 0.10}

def rule_key(key):
    key = key.strip().upper()
    if key not in GRAPH or GRAPH.nodes[key]["kind"] not in ("section", "policy"):
        raise ValueError(f"Unknown rule ID: {key}")
    return key


def targets(key, relation):
    return sorted({b for _, b, e in GRAPH.out_edges(key, data=True) if e["relation"] == relation})


@lru_cache(maxsize=2)
def source_excerpts(url):
    with urlopen(url, timeout=15) as response:
        markup = response.read().decode("utf-8")
    result = {}
    for key, _, _, body in sections(markup):
        for line in body.splitlines():
            if line.strip() and not line.lstrip().startswith(("<tr", "<td", "<center", "<table")):
                words = plain(line).split()
                if len(words) >= 5:
                    result[key] = " ".join(words[:24]) + (" …" if len(words) > 24 else "")
                    break
    return result


def get_iupac_rule(rule_id: str, include_source_excerpt: bool = False) -> dict:
    """Retrieve a section by ID. Optionally fetch a short excerpt from the original edition."""
    key = rule_key(rule_id)
    node = GRAPH.nodes[key]
    result = dict(id=key, title=node["title"], authority=node["authority"], year=node["year"],
                category=GRAPH.nodes[key.split(".")[0]]["title"],
                source=node["source"], derived_guidance=node.get("summary"),
                coverage="partial_check" if node.get("validator") else "reference",
                project_parameters=node.get("implementation", {}),
                related_rules=targets(key, "related") + targets(key, "references"),
                validator=node.get("validator"), exceptions=targets(key, "exception"),
                applies_to=sorted(a for a, _, e in GRAPH.in_edges(key, data=True)
                                  if e["relation"] == "applies_to"))
    if include_source_excerpt and node["authority"] == "IUPAC":
        result["source_excerpt"] = source_excerpts(node["source"].split("#")[0]).get(key)
    return result


def get_related_rules(rule_id: str) -> dict:
    """Return typed graph edges, including source references, hierarchy and contextual exceptions."""
    key = rule_key(rule_id)
    outgoing = [{"relation": e["relation"], "target": b} for _, b, e in GRAPH.out_edges(key, data=True)]
    incoming = [{"relation": "has_subsection", "target": a} for a, _, e in GRAPH.in_edges(key, data=True)
                if e["relation"] == "part_of"]
    return {"id": key, "edges": sorted(outgoing + incoming, key=lambda e: (e["relation"], e["target"]))}


def get_visual_examples(rule_id: str) -> dict:
    """Retrieve original figure URLs in source order. The section link supplies captions and context."""
    key = rule_key(rule_id)
    node = GRAPH.nodes[key]
    return {"id": key, "section": node["source"],
            "images": [urljoin(node["source"], path) for path in node["figures"]]}


def search_iupac_rules(query: str, limit: int = 15) -> list[dict]:
    """Search section IDs, titles, curated synonyms, exceptions and derived recommendations."""
    if not query.strip() or not 1 <= limit <= 250:
        raise ValueError("Provide a search term and limit between 1 and 250.")
    words = set(re.findall(r"[a-z0-9]+", query.lower()))
    hits = []
    for key, node in GRAPH.nodes(data=True):
        if node["kind"] not in ("section", "policy"):
            continue
        row = get_iupac_rule(key)
        terms = " ".join([key, row["title"], row["derived_guidance"] or "",
                          *row["applies_to"], *row["exceptions"]]).lower()
        score = len(words.intersection(re.findall(r"[a-z0-9]+", terms)))
        if key.lower() == query.strip().lower():
            score += 100
        if score:
            hits.append((-score, key, row))
    return [item[2] for item in sorted(hits)[:limit]]


def applicable(features):
    keys = {key for feature in features if feature in GRAPH
            for key in targets(feature, "applies_to")}
    return [get_iupac_rule(key) for key in sorted(keys)]
