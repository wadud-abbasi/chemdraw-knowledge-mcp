"""Read source CDXML coordinates without generating a new depiction."""
from dataclasses import dataclass
from functools import cached_property
import math
from pathlib import Path
from xml.etree import ElementTree as ET

import networkx as nx
from rdkit import Chem


def numbers(value):
    try:
        result = tuple(map(float, (value or "").split()))
    except ValueError:
        return ()
    return result if all(map(math.isfinite, result)) else ()


def point(value):
    coords = numbers(value)
    return complex(*coords[:2]) if len(coords) >= 2 else None


WEDGES = {"WedgeBegin", "WedgeEnd", "WedgedHashBegin", "WedgedHashEnd",
          "HollowWedgeBegin", "HollowWedgeEnd"}
ORDERS = {"1": Chem.BondType.SINGLE, "2": Chem.BondType.DOUBLE, "3": Chem.BondType.TRIPLE,
          "1.5": Chem.BondType.AROMATIC}


@dataclass
class Fragment:
    element: ET.Element

    def __post_init__(self):
        self.id = self.element.get("id")
        self.atoms = {a.attrib["id"]: a for a in self.element.findall("n")}
        self.ids = list(self.atoms)
        self.coords = {k: point(a.get("p")) for k, a in self.atoms.items()}
        self.graph = nx.Graph()
        self.graph.add_nodes_from(self.atoms)
        self.bonds = self.element.findall("b")
        for bond in self.bonds:
            a, b = bond.get("B"), bond.get("E")
            if a not in self.atoms or b not in self.atoms or a == b or self.graph.has_edge(a, b):
                raise ValueError(f"Invalid bond endpoints in fragment {self.id}: {a}, {b}")
            self.graph.add_edge(a, b, bond=bond)

    @cached_property
    def rings(self):
        # Removing bridges leaves connected ring systems. A simple cyclic component
        # has degree two everywhere. Spiro, fused and bridged systems fail that test.
        cyclic = self.graph.copy()
        cyclic.remove_edges_from(list(nx.bridges(self.graph)))
        simple, shared = [], []
        for component in nx.connected_components(cyclic):
            if len(component) < 3:
                continue
            sub = cyclic.subgraph(component)
            if all(degree == 2 for _, degree in sub.degree()):
                simple.append(nx.cycle_basis(sub, root=min(component))[0])
            else:
                shared.append(sorted(component))
        return simple, shared

    @cached_property
    def mol(self):
        molecule = Chem.RWMol()
        indices = {}
        for key, node in self.atoms.items():
            if node.get("NodeType", "Element") != "Element":
                raise ValueError("Abbreviated or non-element node requires review.")
            atom = Chem.Atom(int(node.get("Element", "6")))
            atom.SetFormalCharge(int(node.get("Charge", "0")))
            atom.SetIsotope(int(node.get("Isotope", "0")))
            if "NumHydrogens" in node.attrib:
                atom.SetNumExplicitHs(int(node.attrib["NumHydrogens"]))
                atom.SetNoImplicit(True)
            if node.get("Radical"):
                raise ValueError("Radical representation requires review.")
            indices[key] = molecule.AddAtom(atom)
        for bond in self.bonds:
            order = bond.get("Order", "1")
            if order not in ORDERS:
                raise ValueError(f"Unsupported bond order {order}")
            molecule.AddBond(indices[bond.attrib["B"]], indices[bond.attrib["E"]], ORDERS[order])
        result = molecule.GetMol()
        Chem.SanitizeMol(result)
        return result

    @cached_property
    def centers(self):
        return {self.ids[s.centeredOn] for s in Chem.FindPotentialStereo(self.mol)
                if s.type == Chem.StereoType.Atom_Tetrahedral}


class Drawing:
    def __init__(self, path):
        self.path = Path(path).resolve(strict=True)
        self.root = ET.parse(self.path).getroot()
        for el in self.root.iter():
            el.tag = el.tag.rsplit("}", 1)[-1]
        if self.root.tag != "CDXML":
            raise ValueError("Expected a CDXML document.")
        self.parents = {c: p for p in self.root.iter() for c in p}
        self.by_id = {}
        for page in self.root.iter("page"):
            for el in page.iter():
                key = el.get("id")
                if key:
                    if key in self.by_id:
                        raise ValueError(f"Duplicate CDXML object id {key}")
                    self.by_id[key] = el
        self.fragments = {}
        for el in self.root.iter("fragment"):
            if el.find("n") is not None and not any(p.tag == "fragment" for p in self.ancestors(el)):
                frag = Fragment(el)
                if frag.id is None:
                    raise ValueError("Missing fragment id.")
                self.fragments[frag.id] = frag
        self.steps = list(self.root.iter("step"))
        self.arrows = [el for el in self.root.iter() if el.tag == "arrow" or
                       (el.tag == "graphic" and el.get("GraphicType") == "Line" and el.get("ArrowType"))]

    def ancestors(self, element):
        while element in self.parents:
            element = self.parents[element]
            yield element

    def features(self):
        features = set()
        if self.steps:
            features.add("reaction_step")
        if self.arrows:
            features.add("arrow")
        for frag in self.fragments.values():
            rings, shared = frag.rings
            if shared:
                features.add("shared_ring")
            for ring in rings:
                features.add("isolated_small_ring" if len(ring) <= 8 else "large_ring")
            for node in frag.atoms.values():
                if node.find("t") is not None:
                    features.add("atom_label")
                if node.get("Isotope"):
                    features.add("isotope")
                if node.get("Charge", "0") != "0":
                    features.add("charge")
            for bond in frag.bonds:
                if bond.get("Display") in WEDGES:
                    features.add("stereobond")
                if bond.get("Display") == "Wavy":
                    features.add("wavy_bond")
                if bond.get("Order") == "2":
                    features.add("double_bond")
        return features
