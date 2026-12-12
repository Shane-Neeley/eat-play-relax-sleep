// Offline tests for scripts/inat-scout.mjs. No network: fetch is stubbed.
import test from 'node:test';
import assert from 'node:assert/strict';

const taxon = (id, name, extra = {}) => ({
  id, name, rank: 'species', preferred_common_name: `${name} common`,
  iconic_taxon_name: 'Insecta', observations_count: 50, ancestor_ids: [1, id], ...extra,
});
const TAXA = [taxon(11, 'Aa'), taxon(12, 'Bb'), taxon(13, 'Cc', { iconic_taxon_name: 'Aves' })];
const obs = (id, t) => ({
  id, taxon: t, observed_on: '2026-12-05', created_at: '2026-12-06T23:40:00-08:00', place_guess: 'Somewhere, OR',
  geojson: { coordinates: [-122.6, 45.5] }, quality_grade: 'research', user: { login: `u${id % 3}` },
  faves_count: id % 7, photos: [{ url: 'https://example.org/square.jpg', license_code: 'cc-by', attribution: 'Field Photographer' }],
  sounds: [], description: 'A leucistic one at the feeder',
});

let calls = [];
globalThis.fetch = async (url) => {
  const u = new URL(url);
  const p = u.searchParams;
  calls.push(u.pathname + u.search);
  let body = { results: [] };
  if (u.pathname.endsWith('/observations/species_counts')) {
    const ids = p.get('taxon_id') ? p.get('taxon_id').split(',').map(Number) : null;
    const priorMonth = p.get('month') && p.get('d2');
    body = { results: TAXA.filter((t) => !ids || ids.includes(t.id)).map((t) => ({ count: priorMonth ? 0 : 60, taxon: t })) };
  } else if (u.pathname.endsWith('/observations/histogram')) {
    body = { results: { month_of_year: { 1: 0, 6: 20, 7: 15, 12: 1 } } };
  } else if (u.pathname.endsWith('/observations')) {
    body = { total_results: p.get('per_page') === '0' ? 0 : 3, results: TAXA.map((t, i) => obs(100 + i, t)) };
  }
  return { ok: true, status: 200, json: async () => body };
};

await import('../scripts/inat-scout.mjs');
const { InatScout } = globalThis;

test('runs every detector without network and ranks leads', async () => {
  calls = [];
  const r = await InatScout.run({ delayMs: 0, until: '2026-12-08' });
  assert.equal(r.errors.length, 0, r.errors.join('; '));
  assert.ok(r.leads.length > 0);
  const scores = r.leads.map((l) => l.score);
  assert.deepEqual(scores, [...scores].sort((a, b) => b - a));
  assert.ok(r.requests_used <= InatScout.DEFAULTS.budget);
  assert.match(InatScout.toMarkdown(r), /# Field scout · 2026-12-08/);
});

test('preserves the local upload day and renders older examples without inventing a date', async () => {
  const r = await InatScout.run({ delayMs: 0, until: '2026-12-08', profiles: ['oregon'], detectors: ['off_season'] });
  const lead = r.leads.find((l) => l.sample);
  assert.ok(lead);
  assert.equal(lead.sample.created_on, '2026-12-06');
  const single = { ...r, leads: [lead] };
  assert.match(InatScout.toMarkdown(single), /observed 2026-12-05 · uploaded 2026-12-06/);
  lead.sample.created_on = lead.sample.observed_on;
  assert.doesNotMatch(InatScout.toMarkdown(single), /uploaded /);
  delete lead.sample.created_on;
  assert.match(InatScout.toMarkdown(single), /observed 2026-12-05/);
  assert.doesNotMatch(InatScout.toMarkdown(single), /uploaded /);
});

test('respects the request budget and reports it', async () => {
  const r = await InatScout.run({ delayMs: 0, until: '2026-12-08', budget: 5 });
  assert.ok(r.requests_used <= 5);
  assert.ok(r.errors.some((e) => /budget/.test(e)));
});

test('skips leads seen within the cooldown and excluded taxa', async () => {
  const first = await InatScout.run({ delayMs: 0, until: '2026-12-08', profiles: ['oregon'] });
  const seen = first.leads.map((l) => ({ key: l.key, date: '2026-12-01' }));
  const again = await InatScout.run({ delayMs: 0, until: '2026-12-08', profiles: ['oregon'], seen });
  assert.equal(again.leads.length, 0);
  assert.ok(again.skipped_in_cooldown > 0);
  const excluded = await InatScout.run({ delayMs: 0, until: '2026-12-08', profiles: ['oregon'], exclude: [11, 12, 13] });
  assert.equal(excluded.leads.length, 0);
});

test('thresholds come from options', async () => {
  const strict = await InatScout.run({ delayMs: 0, until: '2026-12-08', profiles: ['pnw'], detectors: ['surge'], thresholds: { surgeIndex: 1e9 } });
  assert.equal(strict.leads.length, 0);
});

test('a zero baseline and hidden sites do not imply a mortality multiplier or a cluster', async (t) => {
  t.mock.method(globalThis, 'fetch', async (url) => {
    const u = new URL(url);
    const p = u.searchParams;
    const current = p.get('d2') === '2026-12-09';
    const sample = { ...obs(101, TAXA[0]), taxon_geoprivacy: 'private' };
    const credited = { ...sample.photos[0], id: 222 };
    sample.photos = [{ ...credited, id: 111, attribution: 'Photo licensed CC-BY' }, credited];
    const count = p.has('term_value_id') ? (current ? 6 : 0) : 10;
    const results = u.pathname.endsWith('species_counts') ? [{ taxon: TAXA[0], count }] : [sample];
    return { ok: true, status: 200, json: async () => ({ results }) };
  });
  const r = await InatScout.run({ profiles: ['oregon'], detectors: ['die_off'], delayMs: 0, until: '2026-12-09' });
  assert.equal(r.errors.length, 0);
  const [lead] = r.leads;
  assert.match(lead.title, /6 dead-annotated records/);
  assert.match(lead.title, /no dead-annotated records in \d+ matched prior windows/);
  assert.doesNotMatch(lead.title, /cluster|times|\dx/);
  assert.equal(lead.metrics.largest_cluster, 0);
  for (const field of ['lat', 'lng', 'place', 'description']) assert.equal(lead.sample[field], null);
  assert.equal(lead.photo_seeds.examples[0].place, null);
  assert.equal(lead.photo_seeds.own_photo_reusable, false);
  assert.equal(lead.photo_seeds.examples[0].photo_id, 222);
  // An archived report can have a license-only flag from the earlier scout.
  lead.photo_seeds.own_photo_reusable = true;
  lead.photo_seeds.examples[0].attribution = '';
  assert.match(InatScout.toMarkdown(r), /example photo needs a rights check/);
  assert.ok(lead.caveats.some((c) => c.includes('same animal')));
});

test('scout redacts sensitive observations including the related media examples', async (t) => {
  const sound = { id: 1, file_url: 'https://example.org/1.mp3', file_content_type: 'audio/mpeg', license_code: 'cc0' };
  const sample = { ...obs(100, TAXA[0]), sounds: [sound] };
  t.mock.method(globalThis, 'fetch', async () => ({
    ok: true, json: async () => ({ total_results: 1, results: [sample] }),
  }));
  for (const flags of [{ taxon: { ...TAXA[0], threatened: true } }, { coordinates_obscured: true }, { sensitive: true }]) {
    Object.assign(sample, { taxon: TAXA[0], coordinates_obscured: false, sensitive: false }, flags);
    const r = await InatScout.run({ profiles: ['oregon'], detectors: ['oddity'], oddityTerms: ['leucistic'], delayMs: 0, until: '2026-12-09' });
    const [lead] = r.leads;
    assert.equal(lead.sample.obscured, true);
    for (const key of ['lat', 'lng', 'place', 'description', 'user', 'observed_on', 'created_on']) assert.equal(lead.sample[key], null);
    assert.equal(lead.metrics.observed_on, null);
    assert.equal(lead.photo_seeds.examples[0].place, null);
    assert.equal(lead.sound_seeds.examples[0].place, null);
    assert.doesNotMatch(InatScout.toMarkdown(r), /Somewhere|feeder|2026-12-05/);
  }
});

test('sound examples require visible credited media and do not count observation matches as recordings', async (t) => {
  const sound = { id: 10, file_url: 'https://example.org/1.mp3', file_content_type: 'audio/mpeg', license_code: 'cc-by', attribution: 'Field Recordist' };
  const rejected = [
    { hidden: true }, { attribution: '' }, { attribution: 'Sound licensed CC-BY' }, { license_code: 'cc-by-nc' },
    { file_url: 'http://example.org/file' }, { file_url: null }, { file_content_type: 'image/png' },
  ].map((changes, i) => ({ ...sound, id: i + 1, ...changes }));
  const sample = { ...obs(100, TAXA[0]), sounds: rejected };
  t.mock.method(globalThis, 'fetch', async () => ({
    ok: true, json: async () => ({ total_results: 42, results: [sample] }),
  }));
  const scout = () => InatScout.run({ profiles: ['oregon'], detectors: ['oddity'], oddityTerms: ['leucistic'], delayMs: 0, until: '2026-12-09' });
  const empty = await scout();
  assert.deepEqual(empty.leads[0].sound_seeds, { matching_observations: 42, reusable_recordings: 0, examples: [] });
  assert.match(InatScout.toMarkdown(empty), /42 observations matched .*no checked example/);
  sample.sounds.push(sound);
  const r = await scout();
  const seeds = r.leads[0].sound_seeds;
  assert.equal(seeds.reusable_recordings, 1);
  assert.match(InatScout.toMarkdown(r), /42 observations matched .*\[sound 10\].*Field Recordist/);
  // Archived reports omitted visibility and used reusable_recordings for the query count.
  delete seeds.matching_observations;
  seeds.reusable_recordings = 42;
  assert.doesNotMatch(InatScout.toMarkdown(r), /42 CC0|\[sound 10\]/);
});

test('seasonal leads use the advertised month even across year boundaries', async (t) => {
  const sample = { ...obs(100, TAXA[0]), observed_on: '2026-12-30' };
  const starts = [];
  t.mock.method(globalThis, 'fetch', async (url) => {
    const u = new URL(url);
    const p = u.searchParams;
    if (p.has('d1')) starts.push(p.get('d1'));
    const results = u.pathname.endsWith('species_counts')
      ? [{ taxon: TAXA[0], count: p.has('month') ? (p.has('d2') ? 0 : 1) : 100 }]
      : u.pathname.endsWith('histogram') ? { month_of_year: { 1: 1, 12: 99 } } : [sample];
    return { ok: true, json: async () => ({ results }) };
  });
  const scout = () => InatScout.run({ profiles: ['oregon'], detectors: ['off_season', 'off_season_flowering'], delayMs: 0, until: '2027-01-02' });
  assert.equal((await scout()).leads.length, 0);
  sample.observed_on = '2027-01-01';
  const r = await scout();
  assert.equal(r.leads.length, 2);
  assert.ok(starts.length > 0 && starts.every((date) => date === '2027-01-01'));
  for (const lead of r.leads) {
    assert.match(lead.title, /in January.*before 2027/);
    assert.equal(lead.metrics.window, '2027-01-01..2027-01-02');
    assert.match(lead.links.query, /d1=2027-01-01/);
  }
});

test('one HTTP 429 stops further requests across the run', async (t) => {
  const transport = t.mock.method(globalThis, 'fetch', async () => ({ ok: false, status: 429 }));
  const r = await InatScout.run({ profiles: ['oregon', 'world'], delayMs: 0 });
  assert.equal(transport.mock.callCount(), 1);
  assert.ok(r.errors.some((e) => e.includes('429')));
});
