# ![ChemDraw Knowledge MCP](docs/images/taxol-paper-to-chemdraw.png)

Hu, Y.-J.; Gu, C.-C.; Wang, X.-F.; Min, L.; Li, C.-C. Asymmetric Total Synthesis of Taxol. *J. Am. Chem. Soc.* **2021**, *143* (42), 17862–17870. [DOI: 10.1021/jacs.1c09637](https://doi.org/10.1021/jacs.1c09637)

The poster follows Sun and Ding’s Scheme 1. The ChemDraw window shows the editable route, and the PowerPoint slide shows the conversion of **2** to **3**. [Scheme 1, p. 4828](https://sioc-journal.cn/Jwk_yjhx/EN/article/downloadArticleFile.do?attachType=PDF&id=348942#page=2)

This MCP server creates and checks editable ChemDraw files (`.cdxml`). Pair it with the `chemdraw` skill to reconstruct reactions from paper figures or photos of hand-drawn schemes.

## Installation

Install Git, 64-bit Python 3.12, and an MCP client. The commands below register the server with Codex. Desktop ChemDraw is optional for the server test and required for native ChemDraw rendering.

```sh
git clone https://github.com/wadud-abbasi/chemdraw-knowledge-mcp.git
cd chemdraw-knowledge-mcp
```

**Windows PowerShell**

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install .
$server = (Resolve-Path .\.venv\Scripts\chemdraw-knowledge-mcp.exe).Path
codex mcp add chemdraw-knowledge -- $server
```

**macOS or Linux**

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install .
codex mcp add chemdraw-knowledge -- "$PWD/.venv/bin/chemdraw-knowledge-mcp"
```

For another MCP client, set the transport to `stdio` and use the absolute path to the installed `chemdraw-knowledge-mcp` executable as the command.

```mermaid
flowchart LR
    Skills["Optional ChemDraw skills"] -. guide .-> Client["Codex or another MCP client"]
    Client -->|stdio| Server["Local server in .venv"]
    Server --> Rules["Bundled IUPAC index"]
    Server --> Drawing["Editable .cdxml file"]
    Server -. native rendering .-> Desktop["Activated ChemDraw"]
```

## First test run

From the repository directory, run the command for your platform. It starts the installed server, draws a temporary CDXML file, and audits it. A successful run ends with `OK`.

| Platform | Command |
| --- | --- |
| Windows PowerShell | `.\.venv\Scripts\python.exe -m unittest discover -s tests -p test_server.py -v` |
| macOS or Linux | `.venv/bin/python -m unittest discover -s tests -p test_server.py -v` |

```mermaid
sequenceDiagram
    participant T as Test client
    participant S as Installed server
    participant F as Temporary folder
    T->>S: Connect and list tools
    T->>S: Look up rules and example links
    T->>S: Request a drawing
    S->>F: Write CDXML
    T->>S: Audit the saved file
    S->>F: Read CDXML
    S-->>T: Return drawing checks
```

## Try a reaction image

Install **chemdraw** for image reconstruction. Its **chemdraw-figures** companion provides publication-style references. The upstream installer installs both. Run these commands from beside the server checkout using Python 3.12.

```sh
git clone https://github.com/ZiChenWang114514/chemdraw-skill.git
git -C chemdraw-skill checkout --detach 07c76c4b8af1bf8efff79c87efbb96911cd02e2e
python chemdraw-skill/scripts/install.py --agent agents --apply
```

Set `CHEMDRAW_MCP_PYTHON` in the agent’s environment to the absolute path of the server’s virtual-environment Python. Open a new session, attach a reaction photo or the [sample reaction image](docs/images/phenothiazine-sulfoxidation.png), and ask:

> Rebuild this reaction as editable ChemDraw objects. Save it as `reaction.cdxml` in my workspace, compare the bonds and labels with the image, and flag anything unclear.

Open `reaction.cdxml` in ChemDraw to edit the structures or copy a step into PowerPoint. The skill’s default image-recognition command sends structure crops to a hosted DECIMER service. [Image reconstruction guide](https://github.com/ZiChenWang114514/chemdraw-skill/blob/07c76c4b8af1bf8efff79c87efbb96911cd02e2e/skill/chemdraw/references/image-visual-review.md)

## IUPAC sources

The knowledge tree indexes these two IUPAC HTML editions, prepared for publication by Jonathan Brecher and for the web by G. P. Moss.

- [Graphical Representation Standards for Chemical Structure Diagrams (2008)](https://iupac.qmul.ac.uk/drawing/drawing.html)
- [Graphical Representation of Stereochemical Configuration (2006)](https://iupac.qmul.ac.uk/drawing/stereo.html)

[Rule lookup and audit reference](iupac_rules/README.md)

## Credits and license

Hiu Fung Kevin Lee created the original CDXML toolkit. Zichen Wang maintains the community toolkit and created both ChemDraw skills. [Original toolkit](https://github.com/leehiufung911/cdxml-toolkit) · [Skills and upstream licenses](https://github.com/ZiChenWang114514/chemdraw-skill/blob/07c76c4b8af1bf8efff79c87efbb96911cd02e2e/LICENSE)

Abdul Wadud Abbasi maintains this server integration and its knowledge-tree code under the [MIT License](LICENSE).
