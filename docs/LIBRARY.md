# Progressive sound library

A library grows out of making music. Search what you already have; find or
record what the next song needs; keep it so the next project can discover it.
EPRS uses Python's built-in SQLite and ordinary audio files. There is no server,
account, model, vector database, prescribed genre, or required album structure.

## Start small

Run from your project root, or supply `eprs library --root /path/to/project`.
The first command creates an empty local database as needed.

```sh
eprs library search "gentle percussion"
eprs library need "Three soft stone taps with clean decay" \
  --song songs/my-song --goal "quiet acoustic introduction"
eprs library add /path/to/taps.wav --title "Soft stone taps" \
  --tag stone --tag percussion --tag soft \
  --song songs/my-song --role "rim candidate" \
  --goal "quiet acoustic introduction" \
  --license cc0 --attribution "Recorder name"
```

The add result contains a full SHA-256 `id`. Use the actual returned ID in later
commands. Supply the actual license and contributor; omission means unknown,
not owned or cleared. For your own recordings, record the real ownership and
participant permission evidence in `--metadata provenance.json` rather than
claiming an open license you have not chosen. The metadata must be a JSON object.
`--metadata` is authoritative and takes precedence over the simple
`--license`, `--attribution`, and `--url` flags.

```sh
eprs library show SOUND_ID
eprs library tag SOUND_ID dry close-mic
eprs library link SOUND_ID --song songs/another-song \
  --role "reference" --goal "an intimate rhythm section"
eprs library needs
eprs library fulfill NEED_ID SOUND_ID
```

`add --need NEED_ID` can also resolve a need during intake. Resolving a need
means a candidate was found; it does not approve that sound for a recording.
`needs --all` includes resolved entries. Song links are reference notes, not
assertions that a sound is audible in a master. A goal can stand alone with no
song, so a field-recording expedition, Foley session, or future album can have
its own search vocabulary. Repeatable tags are free-form, lowercased, and
additive. Repeated intake keeps the first title and adds new evidence; it never
erases existing curation.

## Each song can enrich the library

1. Search by sound, role, goal, or tag before looking elsewhere.
2. Write a need when the sound is missing. Use your normal recording, acquisition,
   or generation workflow; the library itself does not fetch arbitrary URLs.
3. Add the resulting audio with provenance and its intended song/role. Identical
   bytes share one object even when files have different names or providers.
4. Review the actual source, make new derivatives, and follow the existing
   source selection and clearance workflows. `show` gives the immutable local
   file path for reference; never process that file in place.
5. Link later songs to the same ID. Import newly frozen song references after
   a session with `scan --workspace songs/my-song`.

For iNaturalist, the existing intake command can add to the shared library in
the same operation:

```sh
eprs inaturalist sound OBSERVATION_ID --sound-id SOUND_ID \
  --song songs/my-song --role "forest call" --library-root .
```

The song must be inside that project root. The original song-local download
and its sidecar are preserved, then a hash-verified copy is added to the library.
A library error does not erase a successful download; fix the reported problem
and rerun, or use `library scan --workspace songs/my-song`. The flag is optional
so existing scripts keep their current behavior. Other providers, local Foley,
instruments, ambiences and original synthesized material use `library add`.

## Bring existing work along

```sh
# Incrementally scan canonical song workspaces under songs/.
eprs library scan

# Limit intake to one or several explicitly supplied workspaces.
eprs library scan --workspace songs/my-song --workspace path/to/shared-intake

eprs library search "stone" --tag percussion --limit 20
eprs library search --song songs/my-song
eprs library check
eprs library export > /path/to/private-backup/library.json
```

The scanner reads existing `eprs.inaturalist-audio/v1`,
`eprs.external-audio/v1`, and `eprs.recording/v1` sidecars under the designated
reference/raw directories. Explicit workspaces need a `song.json`; ordinary
`add` does not. Expected hashes must match before copying. A scan preserves
successful imports and reports each rejected reference; it returns a nonzero
CLI status if any failed. Repeated scans do not duplicate sounds or provenance.
Nothing is inferred from filenames alone. Derived stems/masters are not swept
in automatically; add useful originals or derivatives deliberately, retaining
lineage in their metadata.

Search is case-insensitive literal substring matching across titles, tags,
provenance JSON, linked roles, goals and notes. Optional exact tag/song filters
narrow it. Results contain IDs and library-relative object paths; `show` gives
full details. Default limit is 50, maximum 1000. This intentionally simple search
works without embeddings; it does not claim acoustic similarity.

## Storage, integrity and portability

```text
.eprs-local/library/
  library.sqlite3
  objects/<first-two-hash-characters>/<sha256>.<audio-extension>
```

The database has five small tables: sounds, provenance, tags, links and needs.
Its schema version is SQLite `user_version=1`; unsupported newer versions are
refused. Metadata stores relative object/song paths. Source evidence is retained
verbatim and may contain private paths or credits. JSON export includes all
sounds and needs, not just the search limit, and is for inspection/backup, not
a replacement for the audio files. No JSON restore command is supplied yet.

Audio stays outside SQLite. Intake verifies a byte-for-byte copy and native
format; it does not trim, resample, normalize or alter the source. Library
objects must be treated as immutable. Concurrent writers serialize through
SQLite transactions. Interrupted intake may leave an unregistered immutable
object; a repeated identical add verifies and reuses it. `check` catches missing
or altered registered bytes; it does not silently repair them. Search results
are catalog data, not fresh integrity checks.

Move or back up the whole `.eprs-local/library/` directory while producers are
idle. Keep the relative `songs/` layout if song links must remain valid. This
private directory is already ignored by EPRS Git rules. Public repository code
and docs carry the feature; users' audio, databases, licenses, performer notes,
and exports do not become public examples automatically.

Provenance records accumulate instead of overwriting one another. If two
sources describe identical bytes differently, both records remain available
for review. Different encodings or edits have different hashes; the library
does not collapse perceptually similar audio. A compatible license, a tag, a
resolved need, or a hash match never substitutes for audible-window review,
performer consent, derivative lineage, or release clearance.

Use [album snapshots](ALBUM_LIBRARY.md) for album editorial inventories and
[production](PRODUCER.md) for arranging songs. The library works independently
of either a particular album or a particular sound provider.

## Structural interpretation notes

Keep questions about call families, continuous variation and model features in
linked research notes. [The structural-interpretation review](research/structural-interpretation-20260907.md)
traces BSFs and relevant animal-audio papers and proposes a controlled offline
experiment. Use a sound ID plus a goal/role/note link today; no embedding database
or model install is required. Research-candidate tags do not assert that a
structure was detected. Measurements and model results belong in separate
artifacts, leaving original provenance intact.

## Review selected sounds together

Build a private, portable listening page from explicit IDs. It copies the
original bytes without transcoding, carries their provenance, and refuses to
replace an existing output directory:

```sh
uv run --locked python scripts/build_sound_review.py \
  --root . --id SOUND_ID --id ANOTHER_SOUND_ID \
  --out .eprs-local/reviews/my-gesture-study
```

Open the resulting `index.html` locally. Listen at normal gain, mark raw start
and end times, choose a listening decision, and describe what was heard.
Structural observations (timing, contour, repetitions, background) and authored
musical responses have separate fields. Download the JSON before closing;
there is no autosave, import command, database mutation, or remote service.
Browser support depends on the original codec; use a local audio editor if it
cannot play an original. Keep the entire bundle private because its provenance
may contain private context and the audio retains its original rights.

Exports use `eprs.sound-review-draft/v1`, keyed by source SHA-256. Candidate
windows must be finite and inside the recording. Reviewed decisions require a
reviewer and listening notes; unreviewed fields cannot silently export as a
reviewed decision. Every record retains `source_use_eligible: false`. These are
draft observations, not an automated identity decision or release approval.

For iNaturalist source use, reconcile an actual human listening decision with
the existing audit and `eprs inaturalist verify-window` workflow. That workflow
requires a window inside a ranked audit candidate; a draft window outside one
is not automatically compatible. Do not convert an uncertain/rejected record
or an automated test into a human attestation. Attach the saved draft path to a
library goal with `eprs library link SOUND_ID --goal "gesture study" --note ...`.

## Reuse relationships, not just labels

A [structure study](STRUCTURE_STUDIES.md) can bind a sound to a preserved
contour, spacing pattern or texture and a declared sonic goal. Use ordinary
`link` notes for study paths and needs for missing variations. Keep biological
claims out of convenience tags. Add useful authored sounds progressively;
record parent hashes and transformations for derivatives.

Animal-themed songs must use real animal recordings. See the [release
contract](ANIMAL_AUDIO_RELEASE.md): source documentation establishes the
stated identity, waveform review guides edits, and the final master must
contain the declared recording. Classifier scores are optional corroboration.
