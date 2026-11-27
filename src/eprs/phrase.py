"""Score-level phrase diagnostics: actual events, not track names or bar counts.

These are arrangement prompts, not a taste classifier. A repeating dance groove
can be intentional; the renderer cannot tell whether it feels good.
"""
from .beat import Beat, expanded_steps, track_active


def analyze_phrases(beat: Beat) -> dict:
    bars = [[] for _ in range(beat.bars)]
    low_end = [0.0] * beat.bars
    lanes = [[] for _ in range(beat.bars)]
    ignored = {'start_bar', 'end_bar', 'every_bars', 'humanize_ms'}
    for track in beat.tracks:
        timbre = tuple(sorted((key, value) for key, value in track.options.items() if key not in ignored))
        for bar in range(beat.bars):
            if track_active(track, bar * beat.steps_per_bar, beat.steps_per_bar):
                # Long authored timelines are not a static loop merely because
                # they share a track. Compare their actual bar contents.
                lane_steps = track.steps
                if len(lane_steps) > 4 * beat.steps_per_bar:
                    start = bar * beat.steps_per_bar
                    lane_steps = [track.steps[i % len(track.steps)]
                                  for i in range(start, start + beat.steps_per_bar)]
                lanes[bar].append((track.kind, timbre, tuple(lane_steps)))
        for step, token in enumerate(expanded_steps(track, beat.total_steps)):
            if token in {'.', '-', '~'} or not track_active(track, step, beat.steps_per_bar):
                continue
            bar, position = divmod(step, beat.steps_per_bar)
            bars[bar].append((track.kind, timbre, position, token))
            if track.kind == 'kick' or track.options.get('voice') == 'bass':
                low_end[bar] += float(track.options.get('gain', '1'))
    signatures = [tuple(sorted(bar)) for bar in bars]
    loops = []
    covered = set()
    for start in range(beat.bars):
        if start in covered:
            continue
        best = None
        for period in range(1, 5):
            end = start + period
            if end > beat.bars:
                continue
            while end < beat.bars and signatures[end] == signatures[start + (end - start) % period]:
                end += 1
            length = end - start
            if length >= max(8, 3 * period) and (best is None or length > best[1] - start):
                best = (period, end)
        if best:
            period, end = best
            loops.append({'start_bar': start + 1, 'end_bar': end, 'cycle_bars': period,
                          'advice': 'Keep the hook, change the answer or leave a breath before the next landing.'})
            covered.update(range(start, end))
    unchanged_lanes = []
    start = 0
    for end in range(1, beat.bars + 1):
        if end == beat.bars or sorted(lanes[end]) != sorted(lanes[start]):
            if end - start >= 8:
                unchanged_lanes.append({'start_bar': start + 1, 'end_bar': end})
            start = end
    landings = []
    for index in range(1, beat.bars):
        before, after = low_end[index - 1:index + 1]
        if after > 0 and after >= max(.5, before * 1.5):
            landings.append({'bar': index + 1, 'previous_low_end_weight': round(before, 3),
                             'low_end_weight': round(after, 3), 'after_bass_free_bar': before == 0})
    return {'unchanged_cycles': loops, 'unchanged_lanes': unchanged_lanes, 'low_end_landings': landings,
            'events_per_bar': [len(bar) for bar in bars],
            'boundary': 'Authored events only; random timing jitter and renamed tracks do not count as development. Landings are candidates, not proof of a satisfying drop.'}
