# Local audio search by description

DigUp can help BestRobot look for a sound by description rather than a filename. For EPRS, the potential benefit is finding candidate field recordings, older stems or spoken production notes, then opening the relevant moment for review. It is retrieval, not composition, transcription, species identification, beat analysis or an audibility gate.

The canonical [shared skill](../../../bestrobot-github/setup-mac/.agents/skills/digup/SKILL.md) and [version/setup receipt](../../../bestrobot-github/setup-mac/.agents/skills/digup/references/setup.md) own the installed v0.6.1 workflow. [FRM's tool note](../../frm-kb/tools/local-file-search.md) records successful PDF/photo/code tests. No EPRS production configuration, coordinator, source library database or release workflow was replaced.

## Audio experiment — October 13, 2026

BestRobot tested three byte-preserved copies of existing documented references: Western Honey Bee observation 382485089/sound 2076712 (10 seconds); Hairy Woodpecker observation 392991823/sound 2127356 (14 seconds); Gray Wolf observation 400494698/sound 2162391 (22 seconds). Identity here comes from existing source sidecars, not new listening or classifier proof. The original source licenses and attribution remain authoritative.

1. Raw copies: DigUp indexed the woodpecker but skipped bee and wolf as “silent or too short.” File duration inspection showed they were not short; low amplitude was a suspected cause, not an upstream diagnosis.
2. Separate derived WAVs with +38 dB bee/+20 dB wolf gain: all three indexed. Originals unchanged. Neutral names source-a/b/c reduced filename cues. This supports an amplitude-related indexing limitation on these inputs.
3. Default “wolf howling” and “insect buzzing and humming” searches returned no matches.
4. Diagnostic `--zgate 0` (weaker acceptance, not a production recommendation): wolf query ranked documented wolf first, cosine 0.647 versus woodpecker 0.636; buzzing query incorrectly ranked wolf 0.649 ahead of bee 0.645. Neither is a convincing discrimination result. Returned timestamp 0 only; long-file timestamp accuracy remains untested.

Conclusion: audio indexing works, but semantic retrieval is not reliable enough on this tiny sample to select EPRS source material automatically. Do not advertise an audio quality win from the stronger PDF/photo/code results. No listening was performed in this experiment and no source was approved for a song or release.

## Useful bounded next use

Treat search as an optional shortlist alongside the [sound library](LIBRARY.md). Choose an explicit authorized source/stem folder and a separate local index; do not scan all songs, private voice references or FINAL archives by default. Preserve a mapping from derived search copies to original paths, source IDs, licenses and exact transformation. Try known-answer queries across a larger varied set, record misses and compare effort with tags/manual browsing before integrating into production.

After any hit, follow [animal audio release review](ANIMAL_AUDIO_RELEASE.md): inspect the immutable original, verify source identity/rights, audition the exact window with actual listening or an audio-capable review, then inspect its audibility in the mix. Embedding similarity is not presence, intent or permission. Search indexes remain local; indexing grants no publishing or reuse authority.

Test artifacts are private operator files under the workspace `tmp/digup-review/`, `tmp/digup-audio/` and `tmp/digup-audio-gain/`; agent indexes are `eprs-audio` and `eprs-audio-gain`. They are not EPRS masters or release packages.
