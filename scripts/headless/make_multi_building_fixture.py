"""Ticket 08 (docs/agent/semantic-hierarchy): synthesize a multi-building
CityGML 3 file by duplicating the Railway LoD3 Building-only fixture's
single <bldg:Building> cityObjectMember N times, each with every gml:id
suffixed to stay unique (the source fixture has no xlink:href references,
so no cross-reference remapping is needed - verified separately).

Used only to measure import-time/instancing behaviour at city scale
(open question 3 in README.md); not a correctness fixture.

    python3 scripts/headless/make_multi_building_fixture.py \\
      test_files/Building/Railway_Scene_LoD3_CityGML3_Building_only.gml \\
      /tmp/multi_building_N50.gml 50
"""
import re
import sys


def main():
    src_path, out_path, n = sys.argv[1], sys.argv[2], int(sys.argv[3])
    text = open(src_path, encoding="utf-8").read()

    m = re.search(
        r"(<(?:core:)?cityObjectMember>.*?</(?:core:)?cityObjectMember>)", text, re.DOTALL
    )
    assert m, "could not find a single core:cityObjectMember block to duplicate"
    member_block = m.group(1)

    def _suffix_ids(block, i):
        return re.sub(r'gml:id="([^"]+)"', lambda mm: f'gml:id="{mm.group(1)}_B{i}"', block)

    copies = "\n".join(_suffix_ids(member_block, i) for i in range(n))
    out_text = text[: m.start()] + copies + text[m.end():]

    with open(out_path, "w", encoding="utf-8") as f:
        f.write(out_text)

    print(f"wrote {out_path}: {n} buildings, {len(out_text)} bytes ({len(out_text)/1024/1024:.2f} MB)")


main()
