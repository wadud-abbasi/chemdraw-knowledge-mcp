"""One stdio endpoint for ChemDraw, reaction previews and depiction guidance."""

from pathlib import Path

from cdxml_toolkit.mcp_runtime.mcp_server import build_server
from indigo import Indigo
from indigo.renderer import IndigoRenderer

from iupac_rules.tools import register_tools

server = build_server(profile="full")
register_tools(server)


@server.tool()
def preview_reaction_png(cdxml_path: str, output_path: str) -> str:
    """Draw an Indigo PNG preview of a single CDXML reaction. The depiction
    may rearrange structures and omit free text, conditions and styling.
    Use render_cdxml_files for a native ChemDraw rendering.
    """
    source = Path(cdxml_path).resolve(strict=True)
    target = Path(output_path).resolve()
    if source.suffix.lower() != ".cdxml" or target.suffix.lower() != ".png":
        raise ValueError("Expected a .cdxml source and a .png destination.")
    indigo = Indigo()
    renderer = IndigoRenderer(indigo)
    reaction = indigo.loadReactionFromFile(str(source))
    if not reaction.countReactants() or not reaction.countProducts():
        raise ValueError("Indigo could not identify both sides of this reaction.")
    indigo.setOption("render-output-format", "png")
    indigo.setOption("render-background-color", "1,1,1")
    indigo.setOption("render-bond-length", 48)
    png = renderer.renderToBuffer(reaction)
    with target.open("xb") as stream:
        stream.write(png)
    return str(target)


def main():
    server.run(transport="stdio")


if __name__ == "__main__":
    main()
