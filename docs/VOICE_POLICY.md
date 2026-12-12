# EPRS voice-source policy

**Effective 2026-08-29 — hard rule:** EPRS must never use macOS `say`, any
Apple system TTS command, or any built-in Mac system voice (including Samantha,
Alex, and the other bundled voices). This is a permanent production
prohibition, not a preference or a fallback.

When a release needs a voice, use one of these routes instead:

- a Hugging Face TTS or singing checkpoint whose code, weights, license, and
  local reproducibility have been checked; or
- Shane's explicitly authorized cloned voice, kept outside the public repo and
  accompanied by a private consent/provenance record. For score-conditioned
  singing, compare the performance as sung against the appropriate EPRS
  autotune treatment. Keep the best delivery for the part, including an
  intentionally hard-tuned character. Preserve the key, scale, targets,
  preset and sidecar for each correction. Speech used as singing still
  requires an authored melody and documented pitch processing.

Every voice-bearing candidate must preserve the raw cue, rendered/tuned cue,
model or clone provenance, checkpoint/source hash, version, license, consent
boundary, exact settings, and review decision. Do not imitate a named artist
or present a cloned voice as one. Keep the evidence in local EPRS release records. Check the finished
performance against [the disclosure guide](PUBLICATION.md#ai-and-altered-content-labels).
A sung clone and a spoken dub can require different decisions. See the
[one-minute recording and pitch check](VOICE_REFERENCE.md) before rendering.

Older EPRS notes and releases may accurately mention macOS Samantha because
they predate this rule. Those references are archival history only and must
not be copied into a new arrangement, adapter, release, or public metadata.
