# Blackbird source and phrase repair — 2026-09-20

Shane reported no audible blackbird and an arrangement that kept extending
instead of dropping. Treat that listener feedback as the outcome; the prior
technical/form pass did not establish musical success.

## Findings

- Original source audit selected 0.15–1.15 s. Its strongest measured bin was
  180 Hz and low/mid ratio 0.999. The old scoring rewarded rumble-like energy.
- Sample normalization targeted 0.25 peak and track gain was 0.05–0.06, roughly
  −38 to −36.5 dBFS before stereo panning, renderer normalization and mastering.
  This is a score calculation, not a final-master loudness measurement.
- Correlation proved that the chosen recording fragment was copied; it could
  equally prove a copy of noise. It did not establish an audible animal call.
- Six chord patterns contain 13–15 steps against a 16-step bar. They drifted
  through the intended pocket, but the old alignment check ignored short patterns.
- Bars 5–16 and 35–44 keep the same underlying lanes/patterns without development.
  A form checker counted sections, not whether the wait paid off.

## Changes

`animal_candidates.py` and the `inaturalist candidates` CLI compare several
sound-level rights-compatible recordings, freeze originals and export untreated
context auditions. `source_audit.py` automatically uses background-relative
bird-band FFT scoring for Aves; generic analysis remains for other sources.
Noise, stationary tones and isolated clicks are regression negatives, with a
quiet chirp over louder rumble as a positive synthetic localization test.

`animal_presence.py` now separates source call review, 24 kHz correspondence,
a minimum correlated level and final-master audibility review. A disclaimer
cannot substitute for animal presence. Human/model attestations remain claims;
model output must be hash-bound to the audio and cover the declared window.

`phrase.py` and quality v3 expose repeated cycles, unchanged lanes, candidate
low-end landings and short-pattern drift. Old v1/v2 reports retain their original
interpretation. Two executable rhythm studies compare earlier and later drops;
no claim of superior taste comes from these diagnostics.

The producer contract and animal-audio documentation supersede the previous
call-window warning exception. Species uncertainty remains separate from the
requirement for an actual audible animal.

## Real-file evidence and limits

Local evidence lives in `songs/blackbird-finds-the-pulse/notes/repair-20260920/`.
The new audit ranks a later window around 4.75–5.83 s. Existing Perch v2 ONNX
ranked red-winged blackbird first for surrounding 3.5–8.5 s and 6.5–11.5 s
passages, fourth for the original one-second cut, and second for the new short
cut. This disagreement motivated complete-context audition exports. Logits are
not calibrated probabilities; this is model classification, not human listening.
No source or final-mix listening attestation was invented.

A live intake run retrieved three recordings and produced three review previews
per recording. All remain candidates, not automatic approvals. The published
track and FINAL package were not altered. These changes repair the pipeline;
they do not claim that the old song has now been remade or republished.

Two 27.69-second scores (29.09-second renders including tails) were decoded and
level-matched by constant gain to approximately −18 LUFS for comparison. Their
low-end arrivals are at bars 3 and 5, with a return at bar 10. They are instrumental
rhythm studies, with no animal substituted by synthesis. See PHRASE_CRAFT.md.

## Verification

Full Python suite: 433 tests, 10 optional skips. JavaScript: 5/5 passed.
Repository Ruff and configured ty checks passed. All nine live context audition
WAVs and both rhythm-study renders decoded; preview hashes and original source
checksum verified. No human audition or automatic species approval claimed.
