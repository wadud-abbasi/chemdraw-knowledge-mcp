# ChemDraw projects

Use the consolidated `chemdraw-knowledge` MCP server when drawing or reviewing chemical structures in this workspace. Call `get_applicable_rules` with the molecule or scheme, and use `get_iupac_rule` or `get_visual_examples` for the relevant recommendations and exceptions.

For reaction products, carry the conserved atom IDs through layout. Use `align_product_to_scaffold` when generating a mapped product from MOL blocks, or `align_cdxml_scaffold` to correct a rigid rotation in an existing scheme. Run `audit_cdxml` on the saved candidate. If the audit reports ambiguous correspondence, provide the known mapping. If it reports a perspective exception or unavailable geometry, identify the affected object in the review.

[Tool inputs, examples and coverage](iupac_rules/README.md)
