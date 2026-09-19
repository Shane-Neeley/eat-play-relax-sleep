# Album development inventory

For an incrementally growing shared sound collection, use the
[SQLite sound library](LIBRARY.md). This album command remains a frozen
editorial snapshot and does not require or modify that database.

Build a new read-only inventory of every canonical song, one album's actual
handoff folders (including legacy nested metadata), and frozen audio references:

```sh
PYTHONPATH=src uv run --locked python scripts/build_album_library.py \
  --album ALBUM_SLUG --library .eprs-local/LIBRARY_WORKSPACE \
  --out notes/ALBUM_SLUG/inventory-DATE
```

`--library` is optional and repeatable; it points to an existing EPRS workspace
inside the root. `--root` defaults to the current directory. The output directory
must be new. Keep editorial decisions in a separate master list and update its
snapshot links deliberately, so a scan never erases curation.

The snapshot contains `catalog.json`, `SONG_POOL.md`, and `SOUND_INVENTORY.md`.
Stable IDs are `song:<slug>` and `<provider>:<sound-id>`. It discovers album
favorites through the existing producer catalog. Album membership, manifest
status and missing canonical song matches are separate evidence; none means a
song is selected for the final release. Unrendered ideas belong in a separate
backlog, not hundreds of empty song directories.

The sound index reads `eprs.inaturalist-audio/v1` records and optional
`eprs.external-audio/v1` records under `references/external-audio/`. An external
record supplies `source.provider`, `source.url`, optional `source.kind` and
`source.taxon`; `sound.id`, `sound.url`, `sound.attribution`, `sound.license_code`
and `sound.license_url`; and `output.path` (workspace-relative) and
`output.sha256`. Preserve retrieval date, format probe and saved source-page
license evidence as well. Provider names should be lowercase stable slugs.
The scanner is an index, not a downloader or proof that custom metadata is true.

Every indexed copy is hashed. Duplicates retain all paths; conflicting metadata,
missing files and changed bytes are exposed. No record becomes eligible for
source use merely because its license is compatible. The scanner does not
interpret existing listening attestations: inspect song audits and lineage before
selection. It does not move originals, change manifests, renumber tracks, modify
handoffs or upload anything. Generated inventories can contain private project
paths and should remain under ignored `notes/` or `.eprs-local/`.

See [producer workflow](PRODUCER.md) for song development and
[distribution](DISTRIBUTION.md) for the eventual finalized album handoff.
