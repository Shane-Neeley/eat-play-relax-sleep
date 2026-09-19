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
