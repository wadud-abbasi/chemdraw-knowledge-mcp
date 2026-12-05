# IUPAC drawing rules

The `chemdraw-knowledge` MCP server exposes rule lookup, depiction checks and scaffold alignment alongside the drawing tools. Paths in tool calls resolve from the server's working directory. Use absolute CDXML paths when working across project folders.

## Rule retrieval

The NetworkX graph indexes the numbered, anchored sections of both web editions. Each entry has its original section ID, edition year, heading and source URL. Edges record document hierarchy, source hyperlinks, locally derived relationships, drawing features and exceptions. The five validators implement selected aspects of these sections. Lookup results identify reference entries and partial checks. The `LOCAL-` records describe project policies.

- `get_applicable_rules` accepts either `{"smiles":"c1ccccc1"}` or a `cdxml_path`. Benzene retrieves GR-3.3.1. CDXML also supplies reaction steps, wedges and labels.
- `get_iupac_rule` accepts `{"rule_id":"GR-3.3.1"}`. Set `include_source_excerpt` to fetch a short original passage.
- `search_iupac_rules` searches section IDs, titles, derived guidance and feature terms. `get_related_rules` returns typed edges, including contextual exceptions.
- `get_visual_examples` returns original figure links in source order. Add `"image_index":0` to retrieve the first original image. Use the linked section to see the author's caption and whether the image is a preferred drawing or a counterexample.

The index and audits work offline. Fetching a publisher image or source excerpt uses the network. The source editions are the [2008 structure drawing recommendations](https://iupac.qmul.ac.uk/drawing/drawing.html) and the [2006 stereochemistry recommendations](https://iupac.qmul.ac.uk/drawing/stereo.html).

## Drawing checks

| Tool | Evidence and scope |
| --- | --- |
| `validate_ring_geometry` | Edge lengths and signed turns of isolated 3–8 membered rings. Shared ring systems and larger rings have separate reference guidance. Local review thresholds are 15% deviation from median edge length and 10° turn error. |
| `validate_scaffold_orientation` | Rotation after removing translation and scale. Uses supplied or embedded atom correspondence, then a bounded RDKit scaffold search and 2D fit for single-partner steps. Flags rotations above 10°. Deformation, conflicting symmetric fits and uncertain partner selection require review. |
| `validate_stereobonds` | Narrow endpoint of solid and hashed wedges at perceived tetrahedral centers, and wedges between two such centers. Axial chirality, coordination geometry and intended absolute configuration need chemical review. |
| `validate_typography` | Baselines of explicit hydrogen counts, isotope prefixes and atomic charge signs in styled atom labels. Recognizes CDXML formula, subscript and superscript faces. |
| `validate_reaction_layout` | Missing arrow and participant references, degenerate straight arrows, and shaft clearance against linked object bounds. Uses a tenth of a bond length for clearance. Where text has only an anchor, its full extent is reported as unassessed. |
| `audit_cdxml` | Runs all five checks once on the same file. Returns rule IDs, source links, measured evidence and skipped object IDs. A pass describes the checks that ran. |

For a conformational drawing, pass `"contexts":{"1008":["conformation"]}` to the ring validator or audit. A fragment ID scopes the reason to its rings. The ring object's ID from the report scopes it to that ring alone. Use `get_related_rules` for supported exceptions. For scaffold rotation the object key is `reactant_id>product_id`.

## Keeping a product aligned

When building a new product, `align_product_to_scaffold` accepts a 2D reference MOL block, a product MOL block and zero-based RDKit atom-index pairs. It returns the aligned MOL block after checking mapped coordinates and isomeric identity on readback.

For existing drawings, `align_cdxml_scaffold` takes CDXML IDs. It rotates a simple product fragment around its centroid, preserves bond endpoints and wedge assignments, and writes an editable copy to a new path. Inspect label placement after rotating. Use the returned path in the next audit.

```json
{
  "cdxml_path": "scheme.cdxml",
  "output_path": "scheme-aligned.cdxml",
  "reactant_id": "100",
  "product_id": "200",
  "atom_map": [["101", "201"], ["102", "202"], ["103", "203"]]
}
```

For the audit or orientation check, pass the same fragment IDs and atom pairs in a `mappings` array. The IDs above are illustrative. Use the actual drawing's IDs.

## Maintenance

Follow the [installation instructions](../README.md#installation). From the checkout, rebuild the offline metadata with `python iupac_rules/build_index.py` and run the regression suite with `python -m unittest discover -s tests -v` in the installed environment.
