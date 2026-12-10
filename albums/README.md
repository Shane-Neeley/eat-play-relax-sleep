# Album distribution

`albums/` is the small, private handoff surface for finished releases. Full
production work stays under `songs/`.

Do not symlink or copy a complete song workspace into an album. Do not put
drafts, stems, prompts, recipes, research, raw recordings, account details,
tax information, or credentials here.

## Folder contract

Keep every album and track shallow:

```text
albums/<album-slug>/
  README.md
  album.json
  <song-slug>/
    README.md
    <song-slug>.wav
    <song-slug>.mp4       # optional; for video delivery, not required by DSPs
    artwork.png
    metadata.json
```

Each track folder should contain only:

- the approved lossless WAV;
- the approved video, when one exists;
- square release artwork;
- minimal distribution metadata and checksums;
- a short human-readable README.

The canonical song workspace remains `songs/<song-slug>/`. If a release needs
to be revised, revise and approve it there, then replace the album handoff as a
new verified snapshot.

## Spotify release routes

Use one distributor per release. Choose by the budget, the primary artist on each track, and how much of submission the agent can handle. Recheck pricing and eligibility against the final tracklist. [Spotify provider directory](https://artists.spotify.com/providers)

1. **RouteNote Free for a $0 release.** There is no upfront or annual fee. The artist receives 85% of the net revenue RouteNote collects. An agent can prepare the files and credits for the web form. Each track can have its own primary artist, and every track primary artist must also appear in the album artist list. Allow time for moderation and store delivery before setting a date. [Pricing](https://support.routenote.com/kb-article/how-much-does-routenote-cost/) · [Artist credits](https://support.routenote.com/kb-article/do-i-need-to-add-a-primary-artist-in-album-details/) · [Current queue](https://support.routenote.com/kb-article/how-long-will-i-be-waiting-for-my-release-to-go-live/)
2. **ONCE for the fewest manual steps.** Its agent connector can upload local assets, save a draft, quote the fee, submit an approved album, and check Spotify delivery. Track-level primary artists can differ from the album artist. Base pricing is one credit per human-recorded track and two per AI-classified track, at $1 per credit before pack discounts. [Agent workflow](https://docs.once.app/mcp) · [Artist fields](https://docs.once.app/mcp/schema) · [Pricing](https://once.app/pricing)
3. **LANDR or DistroKid for a recurring catalog with a common artist.** Both require at least one artist on every track. LANDR starts at $24/year. DistroKid lists $24.99/year for Musician and $44.99/year for Musician Plus with a custom release date. Check the actual credits before choosing either. [LANDR plans](https://www.landr.com/digital-distribution) · [LANDR credit rules](https://support.landr.com/hc/en-us/articles/19678641450775-Can-I-release-under-Various-Artists-when-using-LANDR) · [DistroKid plans](https://distrokid.com/pricing/) · [DistroKid credit rules](https://support.distrokid.com/hc/en-us/articles/1500006478301-Understanding-Artist-Roles)

For a conventional pay-per-release upload, CD Baby lists $14.99 per album and screens for AI-generated content. For repeated catalog deliveries, Too Lost offers CSV import after support enables it, and LabelGrid offers a paid distribution API. Revisit bulk delivery when several releases are ready. [CD Baby pricing](https://cdbaby.com/pricing) · [Content rules](https://support.cdbaby.com/hc/en-us/articles/41589514049037-Content-Policy-Rules) · [Too Lost CSV](https://help.toolost.com/hc/en-us/articles/9298256399508-How-Do-I-Bulk-Upload-Releases) · [LabelGrid API plans](https://labelgrid.com/pricing/)

## Required metadata

Before submission, `album.json` and each track's `metadata.json` must agree on:

- album, track title, artist name, track number, and release type;
- release date, genre, language, and explicit-content status;
- songwriter, producer, performer, and other real credits;
- copyright and phonographic-copyright lines;
- confirmed composition, recording, sample, voice, image, and artwork rights;
- WAV, artwork, and optional video filenames with SHA-256 checksums;
- ISRC and UPC/EAN, left `null` until assigned or verified.

A folder with blank credits, an unconfirmed rights field, or no release date is
organized for distribution but is not ready to submit.

## Release checks

1. Listen to the approved master from beginning to end.
2. Prefer a lossless 24-bit PCM WAV at the project's sample rate unless the
   selected distributor's current specification says otherwise.
3. Verify square artwork at 3000×3000 pixels or larger and confirm artwork
   rights.
4. Verify titles, artist spelling, track order, credits, explicit status, and
   release date across every file.
5. Confirm that every sample, synthetic voice, animal recording, and visual
   asset is cleared for the intended commercial release.
6. Run the local EPRS distribution check described in
   [`docs/DISTRIBUTION.md`](../docs/DISTRIBUTION.md).
7. Submit through one distributor and save its release ID, assigned ISRC/UPC,
   destinations, date, and receipt outside the immutable media files.
8. Inspect Spotify, Apple Music, YouTube Music, and the artist-page mapping
   after delivery.

## YouTube and direct sales

The distributor delivers audio to DSPs. Continue using the CashForClankers
YouTube channel for full videos, visual albums, and discovery. Bandcamp can be
added later for direct album sales, downloads, liner notes, and bonus files;
it does not replace Spotify/Apple distribution.

Do not enable YouTube Content ID automatically. The music is already published
on CashForClankers, so Content ID can claim the channel's own videos unless the
distributor supports allowlisting and the channel is configured correctly.

## Account boundary

Keep distributor login, payout, tax, identity, recovery, and two-factor details
in the account or password manager—not in Git or album metadata. External
submission and payment require explicit authorization; a locally complete
album folder is not proof that the release was submitted or distributed.
