# ChemDraw Knowledge MCP

Draw an editable ChemDraw reaction scheme, look up the depiction rules that apply to it, and audit the saved CDXML through one Model Context Protocol (MCP) server. The server combines the community CDXML toolkit with an IUPAC knowledge tree, scaffold alignment, and a desktop-independent Indigo reaction preview.

![Phenothiazine and its sulfoxide drawn with the same fused-ring orientation across the reaction arrow](docs/images/phenothiazine-sulfoxidation.png)

*Phenothiazine sulfoxidation.* Keeping the fused rings in the same orientation makes the change at sulfur easy to see.

## What the knowledge tree adds

The tree indexes **229 sections** of the IUPAC recommendations on chemical structure diagrams and stereochemistry. A lookup starts with the features of a molecule or drawing and returns applicable rule IDs, short guidance, exceptions, and links to the original sections. The agent can then request a particular source passage or publisher figure. Rule lookup and CDXML audits work offline. Fetching a source passage or publisher image requires internet access.

In the maintainer’s local test runs, this approach substantially reduced token use and improved the quality of generated figures. These are qualitative observations. For a reproducible measure of retrieval scope, `get_applicable_rules` returned **six records for each scheme shown here**, including guidance on fused rings for phenothiazine and charge placement for pyridine N-oxide. The repository includes no controlled token or image-quality benchmark.

![Pyridine N-oxidation with the positive charge on nitrogen and the negative charge on oxygen](docs/images/pyridine-n-oxidation.png)

*Pyridine N-oxidation.* The ring keeps its orientation while the product shows both formal charges. The scaffold check passed for both examples. In the source drawings, the enzyme labels above the arrows had only text anchors, so the audit left their clearance for visual review. Those labels are object `1134` in the phenothiazine scheme and `1062` in the pyridine scheme.

## Installation

Use Git and 64-bit Python 3.12. The following commands install the server and its pinned upstream toolkit into an isolated environment. Editable CDXML, rule lookup, audits, and Indigo previews run without desktop ChemDraw. Native PNG rendering requires an activated desktop ChemDraw installation.

**Windows PowerShell**

```powershell
git clone https://github.com/wadud-abbasi/chemdraw-knowledge-mcp.git
cd chemdraw-knowledge-mcp
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install .
$server = (Resolve-Path .\.venv\Scripts\chemdraw-knowledge-mcp.exe).Path
codex mcp add chemdraw-knowledge -- $server
```

**macOS or Linux**

```sh
git clone https://github.com/wadud-abbasi/chemdraw-knowledge-mcp.git
cd chemdraw-knowledge-mcp
python3.12 -m venv .venv
.venv/bin/python -m pip install .
codex mcp add chemdraw-knowledge -- "$PWD/.venv/bin/chemdraw-knowledge-mcp"
```

Open a new Codex session and ask it to call `get_applicable_rules` with `{"smiles":"c1ccccc1"}`. The result should include `GR-3.3.1`, the section on simple rings. In another MCP client, configure a single **stdio** server with the absolute path to the same executable as its command and an empty argument list. Use absolute paths for input and output drawings. On Windows, if native rendering cannot locate ChemDraw, set `CHEMDRAW_EXE` in the MCP server environment to the full path of the activated executable.

## Recommended skills

| Skill | When to install it |
| --- | --- |
| [chemdraw](https://github.com/ZiChenWang114514/chemdraw-skill/tree/07c76c4b8af1bf8efff79c87efbb96911cd02e2e/skill/chemdraw) | Start here for creating and editing structures, generating reaction schemes, and checking saved figures. |
| [chemdraw-figures](https://github.com/ZiChenWang114514/chemdraw-skill/tree/07c76c4b8af1bf8efff79c87efbb96911cd02e2e/skill/chemdraw-figures) | Add this companion for publication figures. It provides 97 editable examples with source DOIs and measured journal and research-group styles. |

The upstream installer installs both skills. From a directory beside this checkout, run the following with Python 3.12. The `agents` target installs to the user’s shared Agent Skills directory. Omit `--apply` to preview the destinations.

```sh
git clone https://github.com/ZiChenWang114514/chemdraw-skill.git
git -C chemdraw-skill checkout --detach 07c76c4b8af1bf8efff79c87efbb96911cd02e2e
python chemdraw-skill/scripts/install.py --agent agents --apply
```

For the skill’s command-line helpers, set `CHEMDRAW_MCP_PYTHON` in the agent’s environment to this checkout’s absolute `.venv/Scripts/python.exe` (Windows) or `.venv/bin/python` (macOS/Linux). The skills can then use the installed server’s toolkit. Specialized workflows such as Office embedding and spectral analysis have additional dependencies described in the [upstream installation guide](https://github.com/ZiChenWang114514/chemdraw-skill/blob/07c76c4b8af1bf8efff79c87efbb96911cd02e2e/docs/guide.md).

## Working with a reaction scheme

1. Call `get_applicable_rules` on the molecule’s SMILES or the scheme’s CDXML. Request an individual recommendation with `get_iupac_rule` or its illustrated examples with `get_visual_examples`.
2. Carry conserved atom IDs through layout. Use `align_product_to_scaffold` for mapped MOL blocks. For an existing CDXML product that has rotated, `align_cdxml_scaffold` writes an aligned copy.
3. Run `audit_cdxml` on the saved file. It checks ring geometry, scaffold orientation, stereobonds, typography, and reaction layout. If correspondence is ambiguous, pass the known atom map. Review skipped objects and applicable exceptions.
4. Use `render_cdxml_files` for a native ChemDraw render, then inspect the PNG. For a quick reaction preview without desktop ChemDraw, `preview_reaction_png` uses Indigo and may rearrange structures or omit annotations.

The rule reference includes JSON inputs, mapping conventions, local thresholds, and the scope of each validator. [Rule and audit reference](iupac_rules/README.md)

## Development

After installation, run `.venv/Scripts/python -m unittest discover -s tests -v` on Windows or `.venv/bin/python -m unittest discover -s tests -v` on macOS/Linux. The tests cover drawing checks, mapped alignment, and a drawing-to-audit round trip through the stdio server. After editing server code, reinstall with the environment’s `python -m pip install .` before running the installed-server test.

## Credits and licensing

The original server integration, knowledge-tree code, and validators in this repository are available under the [MIT License](LICENSE). Dependencies, the upstream skills, and IUPAC source material retain their own terms.

- **Hiu Fung Kevin Lee** created the original CDXML toolkit that powers structure and reaction handling. [Original cdxml-toolkit](https://github.com/leehiufung911/cdxml-toolkit)
- **Zichen Wang (ZiChenWang114514)** maintains the community toolkit and created the **chemdraw** and **chemdraw-figures** skills. Original toolkit code carries Lee’s MIT license. Wang’s community additions carry PolyForm Strict 1.0.0, and the upstream project specifies CC BY-NC-ND 4.0 for its authored documentation and related materials. The installer fetches the toolkit from upstream. [ChemDraw Skill licensing](https://github.com/ZiChenWang114514/chemdraw-skill/blob/07c76c4b8af1bf8efff79c87efbb96911cd02e2e/LICENSE) · [Toolkit notices](https://github.com/ZiChenWang114514/chemdraw-skill/blob/07c76c4b8af1bf8efff79c87efbb96911cd02e2e/toolkit/NOTICE.md)
- **IUPAC** published the depiction recommendations, prepared for publication by **Jonathan Brecher**, with web editions prepared by **G. P. Moss**. Each indexed rule links to the original. The validators and local layout thresholds are this project’s implementation. [Structure diagrams (2008)](https://iupac.qmul.ac.uk/drawing/drawing.html) · [Stereochemistry (2006)](https://iupac.qmul.ac.uk/drawing/stereo.html)
- **Abdul Wadud Abbasi** maintains this integration, the depiction knowledge tree, and the drawing audits. The two PNGs above are selected outputs from local pharmaceutical chemistry test runs.
