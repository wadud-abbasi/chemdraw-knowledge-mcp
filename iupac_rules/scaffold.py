"""Mapped orientation measurement in the actual drawing and constrained RDKit depiction."""
import math
import cmath

import numpy as np
from rdkit import Chem
from rdkit.Chem import rdDepictor, rdFMCS

from .checks import Check
from .graph import GRAPH


def verified_pairs(left, right, pairs):
    if len(pairs) < 2 or any(len(p) != 2 for p in pairs):
        raise ValueError("Supply at least two reference/product atom pairs.")
    a, b = zip(*pairs)
    if len(set(a)) != len(a) or len(set(b)) != len(b):
        raise ValueError("Atom mapping must be one-to-one.")
    for x, y in pairs:
        if x not in left.atoms or y not in right.atoms:
            raise ValueError("Atom map refers to an atom outside its fragment.")
        if left.atoms[x].get("Element", "6") != right.atoms[y].get("Element", "6"):
            raise ValueError("Atom mapping changes an element.")
        if left.atoms[x].get("Isotope", "0") != right.atoms[y].get("Isotope", "0"):
            raise ValueError("Atom mapping changes an isotope.")
    if not all(any((other in left.graph[x] and mapped in right.graph[y])
                   for other, mapped in pairs) for x, y in pairs):
        raise ValueError("Every mapped atom must have a conserved mapped neighbor.")
    return list(pairs)


class SearchBudget(rdFMCS.MCSProgress):
    """Bound search by callback count so results do not depend on CPU speed."""
    def __init__(self):
        super().__init__()
        self.remaining = 1200

    def __call__(self, progress, params):
        self.remaining -= 1
        return self.remaining > 0


def common_maps(left, right):
    small, large = sorted((left, right), key=lambda f: len(f.ids))
    matches = large.mol.GetSubstructMatches(small.mol, uniquify=False, maxMatches=65)
    if matches:
        if len(matches) > 64:
            raise ValueError("Too many symmetric matches. Supply atom correspondence.")
        for match in matches:
            pairs = [(small.ids[i], large.ids[j]) for i, j in enumerate(match)]
            yield pairs if small is left else [(b, a) for a, b in pairs]
        return
    if len(large.ids) > 96:
        raise ValueError("Supply a mapping for large fragments.")
    params = rdFMCS.MCSParameters()
    params.ProgressCallback = SearchBudget()
    params.BondCompareParameters.RingMatchesRingOnly = True
    params.BondCompareParameters.CompleteRingsOnly = True
    params.AtomCompareParameters.MatchIsotope = True
    params.StoreAll = True
    result = rdFMCS.FindMCS([left.mol, right.mol], params)
    if result.canceled or result.numAtoms < max(3, math.ceil(len(small.ids) / 2)):
        raise ValueError("No supported common scaffold within search budget. Supply an atom map.")
    queries = result.degenerateSmartsQueryMolDict
    if len(queries) != 1:
        raise ValueError("Multiple maximal scaffold choices. Supply an atom map.")
    query = next(iter(queries.values()))
    limits = dict(uniquify=False, maxMatches=65)
    first = left.mol.GetSubstructMatches(query, **limits)
    second = right.mol.GetSubstructMatches(query, **limits)
    if max(len(first), len(second)) > 64 or len(first) * len(second) > 512:
        raise ValueError("Too many scaffold embeddings. Supply an atom map.")
    for a in first:
        for b in second:
            yield [(left.ids[i], right.ids[j]) for i, j in zip(a, b)]


def automatic_pairs(left, right, step):
    for attr in ("ReactionStepAtomMap", "ReactionStepAtomMapManual", "ReactionStepAtomMapAuto"):
        ids = step.get(attr, "").split()
        if len(ids) % 2:
            raise ValueError(f"Odd number of IDs in {attr}.")
        pairs = [(a, b) for a, b in zip(ids[::2], ids[1::2]) if a in left.atoms and b in right.atoms]
        if pairs:
            return verified_pairs(left, right, pairs), attr
    fits = []
    for pairs in common_maps(left, right):
        if len(pairs) < 2:
            continue
        try:
            verified_pairs(left, right, pairs)
            angle, error = measure(left, right, pairs)
        except ValueError:
            continue
        fits.append((error, angle, pairs))
    if not fits:
        raise ValueError("No rigid 2D fit to a conserved scaffold. Supply or review the mapping.")
    best_error, best_angle, best_pairs = min(fits)
    for error, angle, _ in fits:
        delta = abs((angle - best_angle + 180) % 360 - 180)
        if error <= best_error + 0.02 and delta > 3:
            raise ValueError("Equally plausible scaffold mappings imply different rotations. Supply atom IDs.")
    return best_pairs, "inferred from topology and rigid 2D fit"


def measure(left, right, pairs):
    src = [left.coords[a] for a, _ in pairs]
    dst = [right.coords[b] for _, b in pairs]
    if None in src or None in dst:
        raise ValueError("Mapped atoms lack 2D coordinates.")
    x, y = np.array(src), np.array(dst)
    x, y = x-x.mean(), y-y.mean()
    xx, yy = np.vdot(x, x).real, np.vdot(y, y).real
    if min(xx, yy) <= 1e-10:
        raise ValueError("Mapped coordinates have no extent.")
    # Positive scaling and translation are irrelevant to a drawing's orientation.
    factor = np.vdot(x, y)/xx
    residual = np.linalg.norm(y-factor*x)/math.sqrt(yy)
    if residual > GRAPH.nodes["LOCAL-ORIENTATION"]["implementation"]["max_fit_residual"]:
        raise ValueError(f"Scaffold is deformed or reflected (normalized fit residual {residual:.3f}).")
    return math.degrees(cmath.phase(factor)), float(residual)


def scaffold_orientation(doc, contexts, mappings=None):
    check = Check("validate_scaffold_orientation", contexts)
    measurements = []
    def compare(left_id, right_id, pairs, step):
        obj = f"{left_id}>{right_id}"
        if left_id not in doc.fragments or right_id not in doc.fragments:
            check.skip(obj, "Reaction participant is unresolved or is not a single fragment.")
            return
        left, right = doc.fragments[left_id], doc.fragments[right_id]
        try:
            if pairs is None:
                mapping, method = automatic_pairs(left, right, step)
            else:
                mapping, method = verified_pairs(left, right, pairs), "supplied"
            angle, residual = measure(left, right, mapping)
        except (ValueError, RuntimeError) as exc:
            check.skip(obj, str(exc))
            return
        check.checked += 1
        measurements.append(dict(object=obj, clockwise_degrees=round(angle, 2), mapping_method=method,
                                 atom_map=mapping, normalized_fit_residual=round(residual, 4)))
        limit = GRAPH.nodes["LOCAL-ORIENTATION"]["implementation"]["max_rotation_deg"]
        if abs(angle) > limit:
            check.flag("LOCAL-ORIENTATION", obj, "Conserved atoms are rotated in the product.",
                       clockwise_degrees=round(angle, 2), project_limit_degrees=limit,
                       fit_residual=round(residual, 4), atom_map=mapping)

    supplied = {}
    if doc.arrows and not doc.steps and not mappings:
        check.skip("drawing", "No reaction step metadata. Supply the fragment pair and atom map.")
    for mapping in mappings or []:
        key = mapping["reactant_id"], mapping["product_id"]
        if key in supplied:
            raise ValueError("Duplicate fragment pair in mappings.")
        supplied[key] = mapping["atom_map"]
    for step in doc.steps:
        reactants = step.get("ReactionStepReactants", "").split()
        products = step.get("ReactionStepProducts", "").split()
        if len(reactants) == len(products) == 1:
            pair = reactants[0], products[0]
            compare(*pair, supplied.pop(pair, None), step)
        elif not any(a in reactants and b in products for a,b in supplied):
            check.skip(step.get("id"), "Supply the corresponding fragments for this multi-participant step.")
    for (a, b), pairs in supplied.items():
        compare(a, b, pairs, None)
    return {**check.report(), "measurements": measurements}


def align_product_to_scaffold(reference_molblock: str, product_molblock: str,
                              atom_map: list[tuple[int, int]]) -> dict:
    """Generate an aligned product MOL block from an existing 2D reference and zero-based atom pairs."""
    ref = Chem.MolFromMolBlock(reference_molblock, removeHs=False)
    prod = Chem.MolFromMolBlock(product_molblock, removeHs=False)
    if ref is None or prod is None or not ref.GetNumConformers() or ref.GetConformer().Is3D():
        raise ValueError("Supply valid MOL blocks with a 2D reference.")
    if len(atom_map) < 2 or any(len(set(col)) != len(col) for col in zip(*atom_map)):
        raise ValueError("Specify at least two one-to-one atom pairs.")
    for a, b in atom_map:
        if not (0 <= a < ref.GetNumAtoms() and 0 <= b < prod.GetNumAtoms()):
            raise ValueError("Atom index out of range.")
        if ref.GetAtomWithIdx(a).GetAtomicNum() != prod.GetAtomWithIdx(b).GetAtomicNum():
            raise ValueError("Mapped elements differ.")
        if ref.GetAtomWithIdx(a).GetIsotope() != prod.GetAtomWithIdx(b).GetIsotope():
            raise ValueError("Mapped isotopes differ.")
    for a, b in atom_map:
        if not any(ref.GetBondBetweenAtoms(a, i) and prod.GetBondBetweenAtoms(b, j)
                   for i, j in atom_map if a != i):
            raise ValueError("Each mapped atom must have a conserved mapped neighbor.")
    positions = ref.GetConformer().GetPositions()[[a for a, _ in atom_map], :2]
    if len(np.unique(positions, axis=0)) != len(positions):
        raise ValueError("Reference contains coincident mapped atoms.")
    identity = Chem.MolToSmiles(prod)
    params = rdDepictor.ConstrainedDepictionParams()
    params.adjustMolBlockWedging = True
    rdDepictor.GenerateDepictionMatching2DStructure(prod, ref, atom_map, -1, params)
    block = Chem.MolToMolBlock(prod)
    saved = Chem.MolFromMolBlock(block, removeHs=False)
    if saved is None or Chem.MolToSmiles(saved) != identity:
        raise ValueError("Aligned product failed chemical identity or stereo readback.")
    actual = saved.GetConformer().GetPositions()[[b for _, b in atom_map], :2]
    error = float(np.max(np.linalg.norm(actual-positions, axis=1)))
    if error > 0.001:
        raise ValueError("Mapped coordinates failed readback.")
    return {"product_molblock": block, "atom_map": atom_map, "max_coordinate_error": error,
            "verified_isomeric_smiles": identity}
