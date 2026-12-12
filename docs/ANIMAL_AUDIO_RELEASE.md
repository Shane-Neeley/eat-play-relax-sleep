# Real animal audio in animal songs

Every animal-themed EPRS song must contain real animal audio from iNaturalist
or another documented recording source. Artwork, species labels and synthesis
can accompany it; they cannot replace it. New producer claims require an
explicit `animal_audio.required` boolean. Declaring a subject truthfully remains
the producer's responsibility; software does not infer every taxon from prose.
Historical run records retain their old contract, not permission to use the
old exception for new animal songs.

When `required` is true, the producer package checks each declared recording's
hash, a hash-bound source review, and a short natural passage against the final
master. Use a clear passage at unchanged speed/pitch for this correspondence
check; additional transformed appearances may surround it. The comparison
requires 0.25–10 seconds within the reviewed raw window, positive signal energy,
correlation of at least 0.85 and a bounded RMS ratio. This is an objective
presence check, not a species classifier, legal clearance or enjoyment score.
Heavily processed audio that cannot pass this check needs a clear natural
appearance or a future lineage-aware check; do not weaken it just to package.

The clear natural passage is only the release anchor, not the whole musical job.
For animal-source songs, avoid one-time cameo placement. Plan multiple
recognizable animal appearances across the form. When the recording supports
it, make derivative slices with explicit processing and use them as a rhythmic
or percussion layer; multiple animals may hold different roles such as low
call, knock, ratchet, carrier or response. Keep at least one verified raw-window
appearance clear enough for source identity while letting surrounding repeats,
gates, chops and loops do musical work.

```json
{
  "animal_audio": {
    "required": true,
    "sources": [{
      "source": {"path": "references/external-audio/call.wav", "sha256": "ACTUAL_HASH"},
      "review": {"path": "notes/animal-review.json", "sha256": "ACTUAL_HASH"},
      "presence": {"source_start": 1, "master_start": 1, "duration": 5}
    }]
  }
}
```

The review binds `source.path`/`sha256`, `source_kind: real-animal-recording`,
`raw_window_seconds: [start, end]`, `reviewer`, `method`, `identity_basis`,
`source_url`, `license` and `license_url`. Store full creator/attribution and
rights evidence in the original sidecar and release credits. The package check
requires these declarations but cannot independently adjudicate their truth or
license compatibility. Existing source and rights workflows still apply.

Credible source documentation can establish the stated identity while waveform
review guides pauses, envelopes and boundaries. Classifiers are optional and
may be wrong. Say which evidence supports which claim; never record a waveform
inspection as human listening or infer meaning from an acoustic pattern.

The Same Hands, New Fire revision demonstrates this with the complete
Fedurek et al. chimp pant-hoot recording, credited under CC BY 4.0. An original
synthetic study answers the recorded gesture; it does not impersonate it.

## September 20 repair: presence is not correlation

The blackbird release selected a 0.15–1.15 s window dominated by low-frequency
energy, then embedded it quietly. Source correlation can confirm a copy of
static just as readily as a call. It cannot establish animal presence.

Start with several alternatives (sound-level rights checked, native-rate raw
previews, no denoising or normalization to disguise the source):

```sh
./scripts/eprs inaturalist candidates 9744 --song songs/MY-SONG \
  --out notes/animal-auditions-01 --limit 4
./scripts/eprs inaturalist audit references/inaturalist-audio/ROLE/FILE.m4a \
  --song songs/MY-SONG --profile bird
```

`candidates` reads one page with [iNaturalist Agent](https://github.com/Shane-Neeley/inaturalist-agent)
when `inat-agent` is on PATH, or the [direct API](https://api.inaturalist.org/v1/docs/)
on a standalone install. An agent error stops the search. An empty page stays empty.

For a fresh set, add `--seed 742` with your own seed. The shuffle runs after
checking each sound’s rights. It draws from different observations before
returning for a second sound from the same one. Without a seed, EPRS keeps
the provider’s order. Use `--page 2` through `--page 50` to look further back
when results exist. Use a new output directory for each comparison.
The same seed replays the draw only on the same input page. Keep
`auditions.json` and the frozen files for the actual IDs, credits and hashes.

The observer and recording creator can differ. EPRS rechecks the individual
sound when it freezes the file. CC BY without a creator credit stays private,
including older files that were marked ready on the license alone. Preserve
the recording’s own credit even on observations with a withheld date or observer.

No good window means find another recording, not select a fallback noise window.
A ranked candidate is not an extraction instruction: composers must receive an
explicit source start/end window, and the window must come from a separate
source-use verification before it is treated as a verified animal passage.
Aves automatically uses FFT background subtraction over 1–7.5 kHz, spectral
flatness and neighboring-frame support. Install the optional `bioacoustic` extra
explicitly if absent. This bird profile is deliberately unsuitable for low owl
hoots, mammal calls or hydrophones: use `--profile generic` and the appropriate
behavior detector/model. Generic audit remains a triage aid, not permission.
This profile can miss quiet, broadband, continuous or overlapping calls; it can
also rank tonal machinery. Model/listening review remains essential.

Compare a complete phrase and surrounding context with the short candidate.
An optional existing Perch installation can run `scripts/classify_bird_windows.py`;
its logits are uncalibrated, not probabilities. Preserve model/input hashes and
actual output. Never promote a model's rank alone to certainty.

Source review may also include:

```json
{
  "call_review": {
    "animal_audible": true,
    "method": "human-listening",
    "description": "ACTUAL review of the declared raw window; describe the call"
  },
  "mix_review": {
    "master_sha256": "ACTUAL_FINAL_MASTER_HASH",
    "animal_audible": true,
    "method": "human-listening",
    "description": "ACTUAL in-context review of the declared master passage"
  }
}
```

These are optional attestation fields, not template approval. Only fill them
after that review happens. For `audio-model`, each block additionally needs
`model` and `evidence: {"path": "notes/actual-model-output.json", "sha256": "ACTUAL_HASH"}`.
Evidence must remain bound to the audio and reviewed window. No text-only agent
may impersonate listening. If no perceptual reviewer is available, the package
preserves a release warning and publishes the documented source with its
objective correspondence/level checks; missing or mismatched source bytes still
fail the release. Uncertainty about exact species can be disclosed.

The correspondence check now decodes at 24 kHz, preserving high bird frequencies
previously discarded at 8 kHz. It also rejects a correlated component below
−42 dBFS. This conservative floor catches near-inaudible copies; it is not a
universal perceptual loudness target. Make a clear natural solo/call-and-response
appearance when possible, duck competing parts, and verify the final mix when a
perceptual reviewer is available. Source and master reviews are distinct when
present; changing the master marks a previous mix attestation stale but does not
block a release that still passes the objective source correspondence and level
checks.
