import math
from pathlib import Path
import tempfile
import unittest
from xml.etree import ElementTree as ET

from rdkit import Chem
from rdkit.Chem import rdDepictor

from iupac_rules import tools as api
from iupac_rules.graph import DATA, GRAPH, get_visual_examples


class DrawingTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name, "input.cdxml")
        self.root = ET.Element("CDXML", BondLength="10")
        self.page = ET.SubElement(self.root, "page", id="1")

    def save(self):
        ET.ElementTree(self.root).write(self.path, encoding="utf-8")
        return str(self.path)

    def fragment(self, key, coords, edges, elements=()):
        frag = ET.SubElement(self.page, "fragment", id=str(key))
        ids = []
        for i, (x, y) in enumerate(coords):
            ids.append(str(key+i+1))
            z = elements[i] if i < len(elements) else 6
            ET.SubElement(frag, "n", id=ids[i], p=f"{x:.6f} {y:.6f}", Element=str(z))
        for i, (a, b) in enumerate(edges):
            ET.SubElement(frag, "b", id=str(key+len(ids)+i+1), B=ids[a], E=ids[b])
        return frag, ids

    def test_graph(self):
        for node in GRAPH.nodes.values():
            self.assertIn("kind", node)
        self.assertGreater(len(DATA), 200)
        self.assertEqual(api.get_iupac_rule("ST-0.3")["year"], 2006)
        self.assertEqual(api.search_iupac_rules("benzene")[0]["id"], "GR-3.3.1")
        self.assertEqual(get_visual_examples("GR-3.3.1")["images"][0].split("/")[-1], "GR331a.gif")
        related = api.get_related_rules("GR-3.3.1")["edges"]
        self.assertIn(dict(relation="exception", target="conformation"), related)
        for smiles, expected in [("c1ccccc1", "GR-3.3.1"), ("C1CCCCCCCC1", "GR-3.3.2"),
                                 ("c1cccc2ccccc12", "GR-3.3.3")]:
            self.assertIn(expected, [r["id"] for r in api.get_applicable_rules(smiles=smiles)["rules"]])

    def test_rings(self):
        coords = [(10*math.cos(i*math.pi/3), 10*math.sin(i*math.pi/3)) for i in range(6)]
        frag, _ = self.fragment(10, coords, [(i,(i+1)%6) for i in range(6)])
        self.assertEqual(api.validate_ring_geometry(self.save())["status"], "pass")
        frag.find("n").set("p", "21 0")
        self.assertEqual(api.validate_ring_geometry(self.save())["findings"][0]["rule"], "GR-3.3.1")
        self.assertEqual(api.validate_ring_geometry(self.save(), {"10": ["conformation"]})["status"], "needs_review")

    def test_orientation_and_editable_copy(self):
        left, ids = self.fragment(10, [(0,0),(10,0),(10,10)], [(0,1),(1,2)], [8,6,7])
        right, targets = self.fragment(30, [(50,0),(50,10),(40,10)], [(0,1),(1,2)], [8,6,7])
        label = ET.SubElement(right.find("n"), "t", p="49 1", BoundingBox="47 -2 55 3")
        ET.SubElement(label, "s", face="0").text = "OH"
        ET.SubElement(self.page, "step", id="90", ReactionStepReactants="10", ReactionStepProducts="30")
        pairs = list(zip(ids, targets))
        path = self.save()
        before = self.path.read_bytes()
        result = api.validate_scaffold_orientation(path)
        self.assertAlmostEqual(result["findings"][0]["evidence"]["clockwise_degrees"], 90)
        target = str(self.path.with_name("aligned.cdxml"))
        api.align_cdxml_scaffold(path, target, "10", "30", pairs)
        self.assertEqual(self.path.read_bytes(), before)
        self.assertEqual(api.validate_scaffold_orientation(target)["status"], "pass")
        self.assertEqual(ET.parse(target).find(".//s").text, "OH")
        with self.assertRaises(ValueError):
            api.align_cdxml_scaffold(path, target, "10", "30", pairs)

    def test_symmetric_ring_has_no_unique_rotation(self):
        coords = [(10*math.cos(i*math.pi/3), 10*math.sin(i*math.pi/3)) for i in range(6)]
        edges = [(i,(i+1)%6) for i in range(6)]
        _, a = self.fragment(10, coords, edges)
        _, b = self.fragment(30, [(x+50,y) for x,y in coords], edges)
        ET.SubElement(self.page,"step",id="90",ReactionStepReactants="10",ReactionStepProducts="30")
        path = self.save()
        self.assertEqual(api.validate_scaffold_orientation(path)["status"], "needs_review")
        result = api.validate_scaffold_orientation(path, [dict(reactant_id="10", product_id="30", atom_map=list(zip(a,b)))])
        self.assertEqual(result["status"], "pass")

    def test_stereobond_narrow_end(self):
        f, _ = self.fragment(10, [(0,0),(-1,0),(0,1),(1,0),(0,-1)],
                             [(0,1),(0,2),(0,3),(0,4)], [6,9,17,35,53])
        bond = f.find("b")
        bond.set("Display", "WedgedHashBegin")
        self.assertEqual(api.validate_stereobonds(self.save())["status"], "pass")
        bond.set("Display", "WedgedHashEnd")
        self.assertEqual(api.validate_stereobonds(self.save())["findings"][0]["rule"], "ST-0.3")

    def test_label_faces(self):
        f, _ = self.fragment(10, [(0,0)], [], [7])
        n = f.find("n")
        n.set("Charge","1")
        t = ET.SubElement(n, "t")
        ET.SubElement(t, "s", face="0").text = "NH"
        count = ET.SubElement(t, "s", face="0")
        count.text = "4"
        sign = ET.SubElement(t, "s", face="0")
        sign.text = "+"
        self.assertEqual(len(api.validate_typography(self.save())["findings"]), 2)
        count.set("face", "32")
        sign.set("face", "64")
        self.assertEqual(api.validate_typography(self.save())["status"], "pass")

    def test_layout(self):
        arrow = ET.SubElement(self.page,"arrow", id="10", Tail3D="0 0 0", Head3D="15 0 0")
        label = ET.SubElement(self.page,"t", id="11", BoundingBox="5 -2 9 2")
        ET.SubElement(self.page,"step",id="12",ReactionStepArrows="10",ReactionStepObjectsAboveArrow="11")
        self.assertEqual(api.validate_reaction_layout(self.save())["findings"][0]["evidence"]["target"], "11")
        label.set("BoundingBox","5 -8 9 -3")
        self.assertEqual(api.validate_reaction_layout(self.save())["status"], "pass")
        arrow.set("Head3D","0 0 0")
        self.assertEqual(api.validate_reaction_layout(self.save())["status"], "findings")

    def test_mapped_rdkit_product_stereo(self):
        ref, prod = (Chem.MolFromSmiles(s) for s in ("C[C@H](O)F", "C[C@H](OC)F"))
        for mol in (ref, prod):
            rdDepictor.Compute2DCoords(mol)
        record = api.align_product_to_scaffold(Chem.MolToMolBlock(ref), Chem.MolToMolBlock(prod),
                                                [(0,0),(1,1),(2,2),(3,4)])
        self.assertLess(record["max_coordinate_error"], 0.001)
        self.assertEqual(record["verified_isomeric_smiles"], Chem.MolToSmiles(prod))
