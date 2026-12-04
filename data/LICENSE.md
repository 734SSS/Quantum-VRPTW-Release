# Dataset reuse notice — CC0-1.0

The original case-study CSVs are identified with the Dryad dataset:

Peng, Dongbo; Boriboonsomsin, Kanok; Barth, Matthew (2025). *Routing short-haul trucks under the uncertainties of travel time and service time*. Dryad. https://doi.org/10.5061/dryad.6hdr7srbv

Dryad metadata declares [Creative Commons Zero v1.0 Universal](https://creativecommons.org/publicdomain/zero/1.0/) ([machine-readable record](https://datadryad.org/api/v2/datasets/doi%3A10.5061%2Fdryad.6hdr7srbv)). See [Dryad reuse terms](https://datadryad.org/terms), sections 1 and 4. The CSVs contain anonymous node IDs, demands and matrices; no coordinates or contact fields are included.

`provenance.json` records the exact author-mirror revision and CSV SHA-256 matches, plus the source README match against the Dryad published digest. Automated Dryad ZIP download was blocked (403/401); no direct ZIP-byte match is claimed. This limitation is separate from the verified CSV identity and the explicit CC0 license declaration.

The cleaned files remove only CS nodes, preserving original values and directed matrix entries. `node_id_mapping.csv` records the transformation. The cleaned CSVs are derived from this dataset; this notice and citation apply to the data. A different related repository's MIT notice is not used for these files.

This dataset notice does not license the original project software or third-party Python packages. No paper PDF, benchmark archive, XLSX solution archive or third-party runtime is redistributed.
