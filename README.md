# RoamPace road data

Offline road graphs used by the RoamPace (隨心漫步) Android app for "follow roads" route planning.
Routes are calculated on the phone; this repository only hosts the data files.

| Region | Data date | Download size | Folder |
| --- | --- | --- | --- |
| Taiwan | 2026-12-22 | 30 MB (83 MB unpacked) | `taiwan/` |
| Singapore | 2026-12-22 | 5 MB (12 MB unpacked) | `singapore/` |
| Malaysia | 2026-12-22 | 57 MB (168 MB unpacked) | `malaysia/` |
| Thailand | 2026-12-22 | 114 MB (309 MB unpacked) | `thailand/` |
| Vietnam | 2026-12-22 | 113 MB (312 MB unpacked) | `vietnam/` |
| Portugal | 2026-12-22 | 65 MB (196 MB unpacked) | `portugal/` |
| Philippines | 2026-12-22 | 57 MB (166 MB unpacked) | `philippines/` |

## Large countries (one branch each, split by region)

| Country | Data date | Regions | Total download | Branch |
| --- | --- | --- | --- | --- |
| Brazil | 2026-12-25 | 9 | 134 MB | [`brazil`](../../tree/brazil) |
| France | 2026-12-25 | 13 | 146 MB | [`france`](../../tree/france) |
| Germany | 2026-12-25 | 16 | 141 MB | [`germany`](../../tree/germany) |
| Indonesia | 2026-12-25 | 6 | 65 MB | [`indonesia`](../../tree/indonesia) |
| Japan | 2026-12-25 | 9 | 105 MB | [`japan`](../../tree/japan) |
| Spain | 2026-12-25 | 15 | 99 MB | [`spain`](../../tree/spain) |
| United Kingdom | 2026-12-25 | 12 | 73 MB | [`uk`](../../tree/uk) |
| United States | 2026-12-25 | 50 | 546 MB | [`usa`](../../tree/usa) |

These use the compact `rpk-xz` format (`tools/build_regions.cpp`), unpacked to `.rpg` on the phone. Region borders: Natural Earth (public domain).

`regions.json` lists every region with its bounding box, a 0.1° coverage map, file parts and SHA-256 checksums.
The parts are one split xz file: join them in order, then `xz -d` to get the `.rpg` graph.

`tools/build_roads.py` rebuilds a graph from an OpenStreetMap `.osm.pbf` extract
(`pip install osmium numpy scipy`); `tools/publish_regions.py` splits and indexes it.

## License and attribution

Map data © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright),
available under the [Open Database License (ODbL) 1.0](https://opendatacommons.org/licenses/odbl/1-0/).
The `.rpg` files are a derived database and are distributed under the same ODbL terms.
