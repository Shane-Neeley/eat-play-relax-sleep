# YouTube Analytics growth readback

CashForClankers growth decisions should use channel-owner Analytics, not a
public `viewCount` sum or the Google Cloud API-service metrics page. Public
starts and qualified attention are different signals.

## Daily audience review

Before ranking stories, scripting, composing or rendering for CashForClankers,
do this in the existing private brief, plan or scout notes. Research roles
recommend a change within their remit. Producers apply it to the actual cut.

1. Check [Studio Insights](https://studio.youtube.com/channel/UCB_OXphbchcTTNGHuBRbXqw/analytics/hub_overview)
   with existing read access. Review the last 48 hours for momentum, the last
   seven complete days against the preceding seven, and the 28-day leaders.
   Check Research, search terms or a dated public source for something viewers
   might care about today. Distinguish audience interest from a spike in
   wildlife observations. Cite the signal or label a guess. Reuse a current
   private readout when available, refreshing for new releases. If blocked,
   use the report below or the latest dated local channel plan. Name missing
   data and proceed with a hypothesis. Keep private metrics out of public copy.
2. Revisit the last test for this format. Compare a standout with a weaker
   peer and the recent median at similar time since public release. Record
   titles or IDs, dates, sample size and actual views. Separate Shorts from
   songs and account for exposure and upload bursts. Check engaged views,
   stayed to watch and percentage viewed for Shorts, impressions, click-through
   rate, opening retention and watch time for songs where available. Mark
   immature or unmatched results inconclusive. Never infer a first-day total
   from lifetime views. Inspect the actual opening and payoff where possible.
   Which choice might explain the difference? What else could explain it?
3. Pitch two options. Carry one useful feature of a winner into a fresh story.
   Also draw a wildcard at random from eligible unused leads, sounds or visual
   ideas, or follow a hunch about today. Give it a real chance to win even
   without trend evidence. Vary the bets across producers and slots. Keep
   scientific verification, rights, quality, claims and holds intact.
4. Before making anything, write why this pick wins, what stays, what changes
   and which metric should improve against which baseline. Test one main
   change per format, such as showing the action before asking the question
   or singing the title over the first bass phrase. Check it survived the edit.
   Leave the video ID and test together in existing private notes. On later
   runs revisit comparable first-day and seven-day results as they mature.
   Decide whether to keep, revise, drop or wait. Small samples guide experiments.

## Read-only local report

The bounded helper prints a JSON report and never uploads, edits metadata, or
starts OAuth:

```bash
uv run scripts/youtube_analytics_report.py \
  --start-date 2026-08-01 --end-date 2026-08-28
```

For bounded single-video audience retention, repeat `--retention-video` (up
to ten IDs). The helper requests the segmented retention report and remains
read-only:

```bash
uv run scripts/youtube_analytics_report.py \
  --start-date 2026-08-23 --end-date 2026-08-30 \
  --retention-video rVODlMNRArU
```

Retention rows are keyed by `elapsedVideoTimeRatio` and include
`audienceWatchRatio`, `relativeRetentionPerformance`, `startedWatching`,
`stoppedWatching`, and `totalSegmentImpressions`. YouTube requires the
retention report to target one video per query, so the CLI bounds repeated IDs
to keep quota use predictable.

It requires the existing YouTube token to contain
`https://www.googleapis.com/auth/yt-analytics.readonly`. If it does not, the
helper stops and asks for the approved one-time YouTube auth flow; it never
silently broadens access or fabricates unavailable fields. Keep the token
outside the repository.

The report preserves a channel summary (`views`, `engagedViews`, estimated
minutes watched, and subscribers gained) plus up to 50 per-video rows with
average duration and percentage viewed. Record the date window and exact
output in a private growth note before drawing a conclusion.

The JSON keeps the requested `start_date` and `end_date`. The `daily` table
contains the channel summary metrics by day. `daily_row_bounds.first` and
`.last` identify the earliest and latest returned dates, or `null` when
there are no daily rows. Quote the latest observed date alongside the requested
window. Dates can be absent inside the range, and per-video and retention
queries have their own availability. [YouTube Analytics date semantics](https://developers.google.com/youtube/analytics/reference/reports/query#endDate)

## Decision rule

- For Shorts, pair views with engaged views, stayed-to-watch/swiped-away,
  average percentage viewed, and subscribers per 1,000 engaged views.
- For long-form, pair impressions and CTR with first-30-second retention,
  average percentage viewed, watch minutes per impression, returning viewers,
  and subscribers per 1,000 views.
- Compare matched formats over a fixed seven-day window. A title or thumbnail
  is a win only when qualified attention improves with the click signal; raw
  views alone are not a win.
- While regular viewers are scarce, make one clear experiment at a time: a
  concrete title/thumbnail promise, a first-two-second musical payoff, or a
  distinct guitar-playable/process-series format. Do not respond to weak
  conversion with near-duplicate upload bursts.

## Current Studio snapshot (2026-08-29)

The authenticated Studio view for Aug 1–28 shows 1,067 channel views (+42%),
5.3 watch hours (+37%), and +2 subscribers (33% below the prior period).
Shorts contributed 735 views but only 267 engaged views, with 33.5% staying to
watch and 66.5% swiping away. Long-form showed 4.8K impressions, 3.0% CTR,
and 0:37 average view duration. Monthly audience was 335: 97.9% new viewers,
2.1% casual, and under 0.1% regular. Treat these as a discovery-without-habit
signal: strengthen the first seconds and build a repeatable series before
increasing volume.
