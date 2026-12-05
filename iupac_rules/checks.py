"""Individual tests produce evidence scoped to CDXML object IDs."""
import cmath
import math
import re
from statistics import median

from .drawing import WEDGES, numbers, point
from .graph import GRAPH, targets


class Check:
    def __init__(self, name, contexts=None):
        self.name = name
        self.contexts = contexts or {}
        self.checked = 0
        self.findings = []
        self.skipped = []

    def skip(self, obj, reason):
        self.skipped.append(dict(object=obj, reason=reason))

    def flag(self, rule, obj, message, **evidence):
        reasons = set(self.contexts.get(obj, [])) & set(targets(rule, "exception"))
        if reasons:
            self.skip(obj, "Declared exception: " + ", ".join(sorted(reasons)))
            return
        node = GRAPH.nodes[rule]
        self.findings.append(dict(rule=rule, authority=node["authority"], source=node["source"],
                                  object=obj, message=message, evidence=evidence))

    def report(self):
        status = ("findings" if self.findings else "needs_review" if self.skipped
                  else "pass" if self.checked else "not_applicable")
        return dict(check=self.name, status=status, evaluated=self.checked,
                    findings=self.findings, skipped=self.skipped)


def ring_geometry(doc, contexts):
    check = Check("validate_ring_geometry", contexts)
    limits = GRAPH.nodes["GR-3.3.1"]["implementation"]
    for frag in doc.fragments.values():
        rings, _ = frag.rings
        for ring in rings:
            if len(ring) > limits["max_atoms"]:
                continue
            pts = [frag.coords[k] for k in ring]
            obj = frag.id + "/" + ",".join(sorted(ring))
            if None in pts:
                check.skip(obj, "Missing ring coordinates.")
                continue
            if set(contexts.get(frag.id, []) + contexts.get(obj, [])) & set(targets("GR-3.3.1", "exception")):
                check.skip(obj, "Declared perspective or conformational context.")
                continue
            edges = [pts[(i + 1) % len(pts)] - p for i, p in enumerate(pts)]
            lengths = [abs(z) for z in edges]
            check.checked += 1
            if min(lengths) == 0:
                check.flag("GR-3.3.1", obj, "Ring has coincident adjacent atoms.", atom_ids=ring)
                continue
            turns = [math.degrees(cmath.phase(z / edges[i-1])) for i, z in enumerate(edges)]
            ideal = math.copysign(360 / len(ring), sum(turns))
            angle_error = max(abs(a-ideal) for a in turns)
            length_error = max(abs(x/median(lengths)-1) for x in lengths)
            if angle_error > limits["max_turn_error_deg"] or length_error > limits["max_relative_edge_error"]:
                check.flag("GR-3.3.1", obj, "Review the ring outline and any intended perspective.",
                           atom_ids=ring, max_turn_error_deg=round(angle_error, 2),
                           max_relative_length_error=round(length_error, 3),
                           project_limits=limits)
    return check.report()


def stereobonds(doc, contexts):
    check = Check("validate_stereobonds", contexts)
    for frag in doc.fragments.values():
        for b in frag.bonds:
            display = b.get("Display", "")
            if display not in WEDGES:
                continue
            obj = b.get("id", frag.id)
            if "perspective" in contexts.get(frag.id, []) + contexts.get(obj, []):
                check.skip(obj, "Declared perspective drawing.")
                continue
            try:
                centers = frag.centers
            except (ValueError, RuntimeError) as exc:
                check.skip(obj, str(exc))
                continue
            narrow, wide = b.attrib["B"], b.attrib["E"]
            if display.endswith("End"):
                narrow, wide = wide, narrow
            if narrow not in centers and wide not in centers:
                check.skip(obj, "Neither endpoint is a perceived tetrahedral center. Review the intended convention.")
                continue
            check.checked += 1
            if narrow not in centers:
                check.flag("ST-0.3", obj, "The perceived stereocenter is at the wide end.",
                           narrow=narrow, wide=wide)
            elif wide in centers:
                check.flag("ST-0.5", obj, "The wedge connects two potential stereocenters.",
                           narrow=narrow, wide=wide)
    return check.report()


def typography(doc, contexts):
    check = Check("validate_typography", contexts)
    for frag in doc.fragments.values():
        for key, atom in frag.atoms.items():
            for label in atom.findall("t"):
                runs = label.findall("s")
                text = "".join(run.text or "" for run in runs)
                if not text:
                    check.skip(key, "Explicit atom label has no styled text.")
                    continue
                faces = []
                for run in runs:
                    face = int(run.get("face", label.get("face", doc.root.get("LabelFace", "96"))))
                    faces.extend([face & 96] * len(run.text or ""))
                check.checked += 1
                patterns = [("GR-2.1.1", r"H([0-9]+)", 32)]
                if atom.get("Isotope"):
                    patterns.append(("GR-2.1.3", r"^([0-9]+)(?=[A-Z])", 64))
                if atom.get("Charge", "0") != "0":
                    patterns.append(("GR-5.1", r"([+\-−]+)$", 64))
                    if abs(int(atom.attrib["Charge"])) > 1:
                        patterns.append(("GR-5.1", r"([0-9]+)(?=[+\-−]$)", 64))
                for rule, pattern, expected in patterns:
                    for match in re.finditer(pattern, text):
                        # Face 96 is ChemDraw's automatic chemical formula formatting.
                        if any(face not in (expected, 96) for face in faces[slice(*match.span(1))]):
                            check.flag(rule, key, "Check the baseline of the marked label characters.",
                                       label=text, characters=match[1], expected_face=expected)
    return check.report()


def segment_hits_box(start, end, box, pad):
    # Clip the shaft against an axis-aligned bounding box (in page units).
    lo, hi = 0.0, 1.0
    for a, b, x, y in ((start.real, end.real, box[0], box[2]),
                        (start.imag, end.imag, box[1], box[3])):
        x, y = min(x, y)-pad, max(x, y)+pad
        if a == b:
            if not x <= a <= y:
                return False
        else:
            cuts = sorted(((x-a)/(b-a), (y-a)/(b-a)))
            lo, hi = max(lo, cuts[0]), min(hi, cuts[1])
            if lo > hi:
                return False
    return True


def reaction_layout(doc, contexts):
    check = Check("validate_reaction_layout", contexts)
    arrows = {a.get("id"): a for a in doc.arrows}
    linked = {}
    for step in doc.steps:
        ids = step.get("ReactionStepArrows", "").split()
        if not ids:
            check.flag("LOCAL-LAYOUT", step.get("id"), "Reaction step has no linked arrow.")
        for key in ids:
            if key not in arrows:
                check.flag("LOCAL-LAYOUT", step.get("id"), "Step references a missing arrow.", target=key)
            linked.setdefault(key, []).append(step)
    for key, arrow in arrows.items():
        head, tail = point(arrow.get("Head3D")), point(arrow.get("Tail3D"))
        bb = numbers(arrow.get("BoundingBox"))
        if None in (head, tail) and arrow.tag == "graphic" and len(bb) == 4:
            head, tail = complex(*bb[:2]), complex(*bb[2:])
        if None in (head, tail) or arrow.get("AngularSize", "0") not in {"0", "0.0"}:
            check.skip(key, "Curved or unspecified arrow geometry.")
            continue
        check.checked += 1
        if abs(head-tail) < 1e-6:
            check.flag("LOCAL-LAYOUT", key, "Arrow endpoints coincide.")
            continue
        pad = GRAPH.nodes["LOCAL-LAYOUT"]["implementation"]["clearance_in_bond_lengths"]
        pad *= float(doc.root.get("BondLength", 14.4))
        # Only reaction arrows have a defined set of intended participants.
        for step in linked.get(key, []):
            for attr in ("ReactionStepReactants", "ReactionStepProducts", "ReactionStepObjectsAboveArrow",
                         "ReactionStepObjectsBelowArrow"):
                for target in step.get(attr, "").split():
                    el = doc.by_id.get(target)
                    if el is None:
                        check.flag("LOCAL-LAYOUT", key, "Unresolved step object.", target=target, role=attr)
                        continue
                    box = numbers(el.get("BoundingBox"))
                    if len(box) != 4 and target in doc.fragments:
                        pts = list(doc.fragments[target].coords.values())
                        if pts and None not in pts:
                            box = (min(p.real for p in pts), min(p.imag for p in pts),
                                   max(p.real for p in pts), max(p.imag for p in pts))
                    if len(box) != 4:
                        anchor = point(el.get("p"))
                        if el.tag == "t" and anchor is not None:
                            anchor_box = (anchor.real, anchor.imag, anchor.real, anchor.imag)
                            if segment_hits_box(tail, head, anchor_box, pad):
                                check.flag("LOCAL-LAYOUT", key, "Annotation anchor is on or near the shaft.",
                                           target=target, role=attr)
                        check.skip(target, "Object bounds unavailable for arrow-clearance check.")
                        continue
                    if segment_hits_box(tail, head, box, pad):
                        check.flag("LOCAL-LAYOUT", key, "Arrow shaft approaches or intersects object bounds.",
                                   target=target, role=attr, clearance=round(pad, 3))
    return check.report()
