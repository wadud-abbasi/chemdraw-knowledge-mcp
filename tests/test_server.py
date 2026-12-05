"""Exercise both tool families through the installed stdio server."""
import json
from pathlib import Path
import sys
import tempfile
import unittest

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


class ServerTests(unittest.IsolatedAsyncioTestCase):
    async def test_shared_endpoint(self):
        with tempfile.TemporaryDirectory() as folder:
            # Run outside the source tree to check the packaged rules index.
            process = StdioServerParameters(command=sys.executable,
                                           args=["-m", "chemdraw_server"], cwd=folder)
            async with stdio_client(process) as (reader, writer):
                async with ClientSession(reader, writer) as client:
                    await client.initialize()
                    names = {tool.name for tool in (await client.list_tools()).tools}
                    self.assertTrue({"draw_molecule", "render_cdxml_files", "preview_reaction_png",
                                     "get_applicable_rules", "align_product_to_scaffold",
                                     "align_cdxml_scaffold", "audit_cdxml"} <= names)
                    lookup = await client.call_tool("get_applicable_rules", {"smiles": "c1ccccc1"})
                    self.assertIn("GR-3.3.1", lookup.content[0].text)
                    examples = await client.call_tool("get_visual_examples", {"rule_id": "GR-3.3.1"})
                    self.assertEqual(json.loads(examples.content[0].text)["id"], "GR-3.3.1")

                    drawing = Path(folder, "benzene.cdxml")
                    result = await client.call_tool("draw_molecule", {
                        "mol_json": {"smiles": "c1ccccc1"}, "output_path": str(drawing),
                    })
                    self.assertTrue(drawing.is_file(), result.content)
                    audit = await client.call_tool("audit_cdxml", {"cdxml_path": str(drawing)})
                    self.assertIn("validate_ring_geometry", audit.content[0].text)
