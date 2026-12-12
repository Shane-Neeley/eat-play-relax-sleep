# SoulX-Singer in EPRS

SoulX-Singer is the project’s score-conditioned singing lane. It is a zero-shot singing voice synthesis model: a short consented voice prompt supplies timbre, while a manually authored score supplies lyrics, phonemes, timing, and note targets. `control=score` makes the model synthesize a new sung performance around the requested notes; it is not the same operation as correcting an existing take with autotune.

The project uses the official Soul-AILab checkpoint and inference code locally:

- Code: `Soul-AILab/SoulX-Singer`, Apache-2.0, local commit `81aeb3ae772c70093c3de74dc23c92d983801ae4`.
- SVS checkpoint SHA-256: `447eaf41f91a6b6659d55e9ec3c9b809221724fb8592aebaec35a23751a5b500`.
- Config SHA-256: `d164c978dde6f57e1075bc21ef5f9b7b27895267f35b735cebe863418492be38`.
- Official sources: <https://github.com/Soul-AILab/SoulX-Singer> and <https://huggingface.co/Soul-AILab/SoulX-Singer>.

## How the local route works

1. Derive a 24 kHz mono prompt directly from the consented original human recording. Prefer measured word alignment and a comfortable vocal range. The older Raon-derived prompt is historical comparison material, not the default: it adds an unnecessary synthetic generation. Keep the private reference outside the song workspace; record its fingerprint and derived prompt lineage locally.
2. Write prompt metadata as one segment containing `time`, word-level `duration`, `text`, `phoneme`, `note_pitch`, and `note_type` fields.
3. Write target score metadata with the same fields. `note_pitch` uses MIDI note numbers; `0` is a rest. Keep the number and order of duration, phoneme, pitch, and note-type tokens identical.
4. Run the official CLI with `--control score`, an explicit phoneset, and the local MPS device. The output is a 24 kHz mono WAV.
5. Keep the raw generated render, score JSON, prompt lineage, model/config hashes, and a disclosure that this is synthetic score-conditioned singing. EPRS mixes resample the generated stem to the song’s 48 kHz clock without silently tuning, compressing, or normalizing it.

The reusable invocation is:

```bash
PYTHONPATH=.eprs-local/SoulX-Singer \
  .eprs-local/qwen3-tts/bin/python -m cli.inference \
  --device mps \
  --model_path .eprs-local/SoulX-Singer/pretrained_models/SoulX-Singer/model.pt \
  --config .eprs-local/SoulX-Singer/pretrained_models/SoulX-Singer/config.yaml \
  --prompt_wav_path <prompt.wav> \
  --prompt_metadata_path <prompt.json> \
  --target_metadata_path <target.json> \
  --phoneset_path .eprs-local/SoulX-Singer/soulxsinger/utils/phoneme/phone_set.json \
  --save_dir <generated-dir> \
  --auto_shift --pitch_shift 0 --control score
```

On this Mac, the local external checkout uses a small untracked compatibility patch in `soulxsinger/utils/audio_utils.py`: SoundFile plus torchaudio resampling is used instead of the TorchCodec-backed loader because the installed TorchCodec build does not match the available FFmpeg runtime. This is local environment state, not a project source change.

## Current project examples

- Natural Signal baseline: `songs/shane-s-natural-signal/audio/soulx-singer-v1/`.
- Howl Back prompt and score: `songs/howl-back/audio/soulx-singer-v1/`.
- Rhymed Chicko/Cuckoo story render: `songs/howl-back/audio/soulx-singer-v1/generated/chicko-rhymes/generated.wav`.
- Mix recipe: `songs/howl-back/code/howl-back-chicko-rhymes-mix.json`.

For Howl Back, the score is deliberately hand-aligned and note-led. The coyote recordings are not used as lyric or intent evidence; they are preserved iNaturalist sounds placed as call prompts, while the human response is authored in the score.

## Version watchlist

Checked 2026-08-19 before the Howl Back render. The official repository currently documents both score/F0-controlled SVS and a newer SoulX-Singer-SVC route for audio-to-audio singing voice conversion. The Hugging Face model page currently exposes both `model.pt` and `model-svc.pt`. The GitHub Releases page has no tagged releases, so “latest” must be determined from the official repository and model history rather than a release number.

Before every new singing pass:

1. Check the official GitHub README/commit history and the official Hugging Face model files.
2. Record any changed code commit, checkpoint checksum, config checksum, or new SVC/SVS capability in the song manifest.
3. Run a small A/B test on diction, note accuracy, timbre continuity, breath/phrase transitions, and artifacts before promoting a new version.
4. Preserve the current render as the comparison baseline; never replace it merely because a newer file exists.

The watchlist is intentionally a documented review gate, not an automatic downloader or publisher. No model update, upload, master, or YouTube publication is performed automatically.

## Open alternatives to audition

Keep SoulX for a new melody in a consented voice. Choose a comparison by the
musical job. These are upstream capabilities, untested in EPRS. Approximate
GitHub stars on December 12, 2026 indicate interest only.

| Candidate | What to try | Mac support and caveats |
| --- | --- | --- |
| [Seed-VC](https://github.com/Plachtaa/seed-vc) · [weights](https://huggingface.co/Plachta/Seed-VC) · 3,900 stars | Convert a dry sung guide with the 44.1 kHz F0-conditioned v1 model. Compare phrasing against SoulX-SVC. The newer v2 targets voice and accent conversion. | Apple Silicon instructions exist, but upstream is archived. Code and model card specify GPL-3.0. Review redistribution terms before bundling. |
| [Scylla’s Band](https://github.com/lowkeytea/scyllasband) · [weights](https://huggingface.co/spybyscript/scyllasband) · 67 stars | Audition a scored English harmony or comic reply. V4 sings in 14 built-in voices and has no custom cloning input. | Early adoption. macOS Core ML bundles require a matching v4 runtime. Code and weights specify Apache-2.0. |
| [RVC](https://github.com/RVC-Project/Retrieval-based-Voice-Conversion-WebUI/blob/main/docs/en/README.en.md) · [weights](https://huggingface.co/lj1995/VoiceConversionWebUI/tree/main) · 39,600 stars | Train a recurring voice for guide-track conversion. Upstream suggests at least ten minutes of clean speech. | Current instructions target x64. Verify Apple Silicon support before training. Code and model repository specify MIT. Avoid flagged archives and check individual assets separately. |

Use `scripts/check_voice_models.py` for an opt-in metadata comparison. Watch
for maintained Apple Silicon builds, changes to weight licenses and new
singing controls. Before commercial use, check every dependency, checkpoint
and voice permission. Compare the same short phrase dry and tuned in the mix.

## Efficient phrase revisions

`scripts/render_soulx.py --phrase-cache <private-local-directory>` caches verified
float WAV phrases. Revisions reuse unchanged acoustic scores with the same seed,
reference, checkpoint, config, runtime Python/phoneset hashes and Torch version.
Changing an absolute placement or label can reuse a take; changing a note,
duration, phoneme, seed or inference dependency cannot. Seeds remain `seed +
phrase index`, so inserting/reordering phrases may intentionally invalidate later
takes. Cache misses lazily load the model once; an all-hit run skips model load.
Each new output directory still contains every phrase and a complete manifest,
including per-phrase hit status and elapsed time. Corrupt cache entries are misses.

Keep the cache private and outside public Git. It contains cloned audio, even
though its metadata stores only hashes. This is a performance optimization,
not evidence of voice likeness; retain raw/tuned comparisons and review diction
and delivery in the full arrangement. Opting out preserves uncached behavior.

## Consent and disclosure

Only the user’s consented local voice prompt is used for these project renders. Do not use SoulX-Singer to impersonate another person without authorization. Any public candidate should disclose that the lead is synthetic score-conditioned singing using a consented voice timbre prompt, and should keep animal-source attribution/provenance beside the release assets.
