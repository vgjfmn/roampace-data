# RoamPace road data

Offline road graphs used by the RoamPace (隨心漫步) Android app for "follow roads" route planning.
Routes are calculated on the phone; this repository only hosts the data files.

| Region | Data date | Download size | Files |
| --- | --- | --- | --- |
| Taiwan | 2026-12-22 | 55.8 MB (110 MB unpacked) | `taiwan/taiwan.rpg.gz.00` – `.02` |

`regions.json` lists every region with its bounding box, file parts and SHA-256 checksums.
The parts are a split gzip file: join them in order, then gunzip to get the `.rpg` graph.

`tools/build_roads.py` rebuilds a graph from an OpenStreetMap `.osm.pbf` extract
(`pip install osmium numpy scipy`).

## License and attribution

Map data © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright),
available under the [Open Database License (ODbL) 1.0](https://opendatacommons.org/licenses/odbl/1-0/).
The `.rpg` files are a derived database and are distributed under the same ODbL terms.
