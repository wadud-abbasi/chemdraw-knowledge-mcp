# ChemDraw Knowledge MCP

[![The Taxol reaction poster, based on Scheme 1 on page 4828, points to the same route open in ChemDraw Professional with structures and annotations selected.](docs/images/taxol-paper-to-chemdraw.png)](https://sioc-journal.cn/Jwk_yjhx/EN/article/downloadArticleFile.do?attachType=PDF&id=348942#page=2)

**Turn a reaction on paper into a figure you can edit.** Start with a photo of a hand-drawn reaction, a scanned scheme, or a figure from a paper. The `chemdraw` skill guides image recognition and reconstruction. This MCP server provides the drawing, alignment, and audit tools. Open the resulting **`.cdxml`** in ChemDraw to change a bond, move an arrow, or hide a reagent before exporting the figure.

[Install the server](#installation) · [Get the skills](#recommended-skills) · [Explore the drawing checks](iupac_rules/README.md)

## From a figure to a teaching resource

| For professors | For students |
| --- | --- |
| Pull one transformation from a crowded paper figure. Enlarge the intermediate, move the conditions above the arrow, and export a PNG for your lecture slides. Keep the CDXML for next semester’s edits. | Turn a notebook photo into a reaction card. Hide the reagent or product for the front, then export the completed scheme for the back. |

**Try it with your own image.** After setup, attach a photo or paper figure to your agent and ask:

> Rebuild the attached reaction as editable ChemDraw CDXML. Compare each bond, wedge, charge, and label with the source and flag anything you cannot read. Save the complete scheme, then make a flashcard copy with the product hidden.

For multi-step schemes, the skill works from individual structure crops and reconstructs the arrows, conditions, and labels. Check the saved drawing against the original before using it in class. The skill’s default DECIMER command sends structure crops to a hosted recognition service. [Image reconstruction guide](https://github.com/ZiChenWang114514/chemdraw-skill/blob/07c76c4b8af1bf8efff79c87efbb96911cd02e2e/skill/chemdraw/references/image-visual-review.md)

### Inside the Taxol banner

The poster follows **Scheme 1 on printed page 4828** of Dongyu Sun and Hanfeng Ding’s *Asymmetric Total Synthesis of Taxol*, *Chinese Journal of Organic Chemistry* **2021**, *41*, 4827–4829. The arrow leads to the supplied ChemDraw Professional screenshot. Its blue selections show that individual structures and annotations can be edited. [View the source page (PDF, p. 2)](https://sioc-journal.cn/Jwk_yjhx/EN/article/downloadArticleFile.do?attachType=PDF&id=348942#page=2) · [Highlight and figure listing](https://doi.org/10.6023/cjoc202100089)

The original synthesis was reported by Hu, Y.-J.; Gu, C.-C.; Wang, X.-F.; Min, L.; Li, C.-C. *Asymmetric Total Synthesis of Taxol*. *Journal of the American Chemical Society* **2021**, *143* (42), 17862–17870. [Original research article](https://doi.org/10.1021/jacs.1c09637)

## What the knowledge tree adds

The tree indexes **229 sections** of the IUPAC recommendations on chemical structure diagrams and stereochemistry. A lookup starts with the features of a molecule or drawing and returns relevant guidance, exceptions, and links. Rule lookup and CDXML audits work offline. The agent can fetch a source passage or publisher figure when it needs more context.

![Phenothiazine and its sulfoxide with the fused rings aligned across the reaction arrow](docs/images/phenothiazine-sulfoxidation.png)

For **phenothiazine sulfoxidation**, `get_applicable_rules` returned six records, including guidance on fused rings. The scaffold check passed. The enzyme label (object `1134`) had only a text anchor in the source file, so the audit left its arrow clearance for visual review.

In the maintainer’s local test runs, retrieving just the applicable guidance substantially reduced token use and improved figure quality. These observations are qualitative. The six-record result measures retrieval scope.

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

<details>
<summary><strong>macOS or Linux</strong></summary>


```sh
git clone https://github.com/wadud-abbasi/chemdraw-knowledge-mcp.git
cd chemdraw-knowledge-mcp
python3.12 -m venv .venv
.venv/bin/python -m pip install .
codex mcp add chemdraw-knowledge -- "$PWD/.venv/bin/chemdraw-knowledge-mcp"
```

</details>

Open a new Codex session and ask it to call `get_applicable_rules` with `{"smiles":"c1ccccc1"}`. The result should include `GR-3.3.1`, the section on simple rings. In another MCP client, configure a single **stdio** server with the absolute path to the same executable as its command and an empty argument list. Use absolute paths for input and output drawings. On Windows, if native rendering cannot locate ChemDraw, set `CHEMDRAW_EXE` in the MCP server environment to the full path of the activated executable.

## Recommended skills

| Skill | When to install it |
| --- | --- |
| [chemdraw](https://github.com/ZiChenWang114514/chemdraw-skill/tree/07c76c4b8af1bf8efff79c87efbb96911cd02e2e/skill/chemdraw) | Install this for image and handwriting reconstruction, editable reaction schemes, and saved-figure review. |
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
- **Abdul Wadud Abbasi** maintains this integration, the depiction knowledge tree, and the drawing audits. The phenothiazine example comes from a local pharmaceutical chemistry test run. The Taxol banner combines the supplied poster and ChemDraw screenshot. Source publications are credited above.
