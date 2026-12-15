# Compare the export with recent work

Start from the brief. Keep the requested hook, form, album identity and rights
constraints. For anything left open, use a fresh draw and save its seed.

```sh
./scripts/eprs produce status --summary
./scripts/eprs produce brief --key new-song --format album
./scripts/eprs produce brief --key new-film --format long
./scripts/eprs produce brief --key new-cut --format short
```

Choose two sketches worth hearing. A useful contrast changes something the
audience can hear or see. For example, let a field recording answer the vocal
in one version and carry the lead rhythm in the other. For a Short, try a
photo comparison against a real-time demonstration. For a full film, spend
the second verse on a second test. Don't stretch a Short to fill the timeline.

## Check the tune before building the film

Keep the song's best section and a recent release at matched loudness.
Listen blind to the full-range files and a mono copy filtered to roughly
195 Hz–6.2 kHz. Ask a listener with audio access which line and which bass
figure they remember. Ask where the rhythm feels stiff. A transcript checks
words only. If the bass disappears, try space around the kick, a shorter
release, a clearer pluck or a parallel amp with upper harmonics. If the
tune disappears, rewrite it and listen again before arranging more bars.

Compare scored phrasing using standard Python. For the audio pass use
FFmpeg and a local Python environment containing NumPy and PyWORLD.
Use separate, isolated monophonic lead stems with a common start relative
to their own masters. Run the same check on isolated bass parts within
the detector's range (65–650 Hz). Low bass often falls outside it, so
compare the written bass notes and listen to the masters as well.

```sh
python3 scripts/compare_melodies.py --scores \
  songs/first/code/vocal-score.json songs/second/code/vocal-score.json
.eprs-local/voice-processing/bin/python scripts/compare_melodies.py \
  songs/first/stems/lead.wav songs/second/stems/lead.wav
```

The score pass counts initial rises, final falls and internal rests in
rows with at least two sung notes. A repeated habit can make different
tunes sound alike. Check whether those rows survived editing. The audio
pass estimates stable pitch runs of at least 80 ms, merges repeated notes
and splits at gaps of at least 350 ms. For each pair it gives the longest
shared sequence of at least four pitches up to transposition, ignoring
rhythm. Inputs are numbered from zero. Audition the reported times side by
side. Slides, octave errors and chance matches are common. No figure here
is a threshold for originality, replay value or permission to release.

## Compare actual files

Use a few recent releases of similar duration and orientation. Put the new
candidate first. The optional comparison tool samples four frames and up to
two ten-second windows per input. It reports the closest other input by
picture and sound separately. Input numbers start at zero. The result
includes hashes and sample times so the comparison can be repeated without
publishing filenames. It never plays the files.

These optional models run locally. The core install stays small. Use an
isolated Python 3.12 environment with NumPy, Torch, Transformers, Pillow and
librosa. For example, from the checkout with FFmpeg and FFprobe installed:

```sh
uv venv --python 3.12 .eprs-local/review
uv pip install --python .eprs-local/review/bin/python numpy torch 'transformers>=5.13,<6' pillow librosa huggingface_hub
```

If the existing sound event environment already has these dependencies,
substitute `.eprs-local/sound-event-detection/.venv/bin/python` in the
examples and skip creating another environment.

If you choose to install the models, use the official repositories below.
Read their terms and use their safetensors weights. To reproduce the tested
versions, run the relevant commands once with the Hugging Face CLI. An
existing local snapshot directory works directly, including a symlinked
Hugging Face cache snapshot. Skip downloads of models you already have.

```sh
.eprs-local/review/bin/hf download facebook/dinov2-small --revision ed25f3a31f01632728cabb09d1542f84ab7b0056 --include '*.json' '*.safetensors' --local-dir .eprs-local/models/dinov2-small
.eprs-local/review/bin/hf download MIT/ast-finetuned-audioset-10-10-0.4593 --revision f826b80d28226b62986cc218e5cec390b1096902 --include '*.json' '*.safetensors' --local-dir .eprs-local/models/ast
.eprs-local/review/bin/hf download Qwen/Qwen3-ASR-0.6B-hf --revision 7f1569a48a89f3e3f4dc3a5c9d28bddd903bc76c --include '*.json' '*.jinja' '*.safetensors' --local-dir .eprs-local/models/qwen3-asr-0.6b
```

Use only the options that match your files. For a WAV comparison omit
`--vision`. For silent video omit `--audio`. Keep results private.

```sh
HF_HUB_OFFLINE=1 .eprs-local/review/bin/python scripts/compare_renders.py \
  --vision .eprs-local/models/dinov2-small --audio .eprs-local/models/ast \
  "$CANDIDATE" "$RECENT_ONE" "$RECENT_TWO"
```

[Meta DINOv2 Small](https://huggingface.co/facebook/dinov2-small) compares
visual features. The whole frame is resized to a square to retain edge text.
[MIT AST](https://huggingface.co/MIT/ast-finetuned-audioset-10-10-0.4593)
compares audio features before the classification head. Unused classifier
weight messages are expected. Higher cosine within a single comparison means
closer sampled features. A shared species, title treatment, instrument,
recording or vocal can dominate. Never compare scores across models or set
a universal rejection threshold. Look at those cuts side by side and have
a listener review the sound. Record what was intentional and which passage
to revise in the existing song notes.

## Check the hook blind

First try a short excerpt without giving away the title or the lyrics.
[Qwen3-ASR](https://huggingface.co/Qwen/Qwen3-ASR-0.6B-hf) accepts sung
material. Keep transcripts under the ignored workspace.

```sh
HF_HUB_OFFLINE=1 .eprs-local/review/bin/python scripts/check_hook_words.py \
  --model .eprs-local/models/qwen3-asr-0.6b --start 0 --seconds 20 \
  "$HOOK_A" "$HOOK_B"
```

If the first word vanishes, compare the same line over a thinner backing
and with a clearer consonant. Compare with an independent transcription
or a listener. A recognizer can mishear a perfectly good take. It cannot
approve phrasing, vocal identity, humor or animal presence. For singing,
[measure the reference against the score](VOICE_REFERENCE.md). Obtain
permission for every voice and keep all private media on the machine.

## Close the loop

Use [the channel report](VIDEO_DISTRIBUTION.md#check-where-viewers-came-from)
to compare actual response at similar ages. A related Short should resolve
its own question and offer a specific reason to hear the full song.
