// Offline tests for scripts/inat-scout.mjs. No network: fetch is stubbed.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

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

test('standalone scout covers the same 49 windows as the radar, independently of time zone', () => {
  const samples = JSON.parse(readFileSync(new URL('../src/eprs/hotspot-samples.json', import.meta.url), 'utf8'));
  const start = Date.UTC(2026, 11, 12);
  const seen = new Set();
  for (let i = 0; i < 49; i++) {
    const day = new Date(start + i * 86400000).toISOString().slice(0, 10);
    const sample = InatScout.dailyHotspot(day);
    assert.deepEqual(sample, samples[(48 + 17 * i) % 49]);
    const p = InatScout.PROFILES[`hotspot-${sample.id}`];
    assert.deepEqual(Object.values(p.box), sample.bbox);
    assert.equal(p.label, sample.sample);
    assert.equal(p.hotspot.name, sample.name);
    assert.equal(p.weight, 1.05);
    seen.add(sample.id);
  }
  assert.equal(seen.size, 49);
});

test('world includes one rotating sample after existing profiles, honors overrides and scope', async () => {
  const options = { delayMs: 0, until: '2026-12-12', detectors: ['off_season_flowering'],
    profiles: ['pnw', 'oregon', 'world', 'calcurrent'], enrichSounds: 0, enrichPhotos: 0 };
  const r = await InatScout.run(options);
  assert.deepEqual(r.config.profiles, [...options.profiles, 'hotspot-49']);
  assert.deepEqual(r.ran.map(x => x.profile), ['pnw', 'oregon', 'hotspot-49']);
  assert.equal(r.ran.at(-1).hotspot_sample.id, 49);
  const leads = r.leads.filter(l => l.taxon.id === 11);
  assert.deepEqual(leads.map(l => l.area_weight), [1.3, 1.15, 1.05]);
  for (const lead of leads) assert.ok(Math.abs(lead.score - 0.95 * lead.area_weight) <= 0.00051);
  assert.equal(leads[2].hotspot_sample.name, 'New Zealand');
  assert.match(InatScout.toMarkdown(r), /New Zealand, Fig. 4 no. 49.*sciadv.aeg8389/);
  assert.match(leads[2].links.query, /swlat=-37.35/);
  assert.equal((await InatScout.run({ ...options, profiles: ['oregon'] })).ran.length, 1);
  assert.equal((await InatScout.run({ ...options, rotateHotspot: false })).ran.length, 2);
  const custom = { ...InatScout.PROFILES.world, rotateHotspot: false };
  assert.equal((await InatScout.run({ ...options, profileOverrides: { world: custom } })).ran.length, 2);
  const fixed = await InatScout.run({ ...options, profiles: ['world', 'hotspot-26'] });
  assert.deepEqual(fixed.ran.map(x => x.profile), ['hotspot-26']);
  assert.ok(fixed.leads.every(l => l.key.endsWith(':hotspot-26')));
  const seen = fixed.leads.map(l => ({ date: options.until, key: l.key }));
  assert.equal((await InatScout.run({ ...options, profiles: ['hotspot-26'], seen })).leads.length, 0);
  const world = await InatScout.run({ profiles: ['world'], until: options.until, budget: 5,
    detectors: ['surge'], priorYears: 1, delayMs: 0 });
  assert.equal(world.ran[0].hotspot_sample.id, 49);
  assert.equal(world.ran[0].leads, 0);
});

test('the automatic sample leaves budget for local media checks', async () => {
  const r = await InatScout.run({ delayMs: 0, until: '2026-12-12', profiles: ['oregon', 'world'],
    detectors: ['oddity', 'surge'], oddityTerms: ['leucistic'], enrichSounds: 1, enrichPhotos: 1,
    priorYears: 1, budget: 9 });
  assert.ok(r.errors.some(e => e.includes('hotspot-49/surge: request budget spent')));
  assert.equal(r.requests_used, 9);
  assert.equal(r.leads[0].profile, 'oregon');
  assert.ok(r.leads[0].sound_seeds && r.leads[0].photo_seeds);
});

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

test('latitude_creep flags a watch species far above earlier years after allowing for effort', async (t) => {
  const wrasse = taxon(102081, 'Halichoeres semicinctus', { iconic_taxon_name: 'Actinopterygii', preferred_common_name: 'Rock Wrasse' });
  const navanax = taxon(49848, 'Navanax inermis', { iconic_taxon_name: 'Mollusca' });
  const dolphin = taxon(98531, 'Coryphaena hippurus', { iconic_taxon_name: 'Actinopterygii' });
  const star = taxon(49699, 'Pisaster ochraceus', { iconic_taxon_name: 'Animalia' });
  const at = (id, login, lat, extra = {}) => ({ ...obs(id, wrasse), user: { login }, geojson: { coordinates: [-121.9, lat] }, ...extra });
  t.mock.method(globalThis, 'fetch', async (url) => {
    const u = new URL(url);
    const p = u.searchParams;
    const central = p.get('swlat') === '34.5';
    const year = Number((p.get('d2') || '').slice(0, 4));
    if (u.pathname.endsWith('species_counts')) {
      const results = [{ taxon: star, count: year === 2026 ? 3600 : year === 2016 ? 300 : 2000 }];
      if (central) {
        const w = year === 2026 ? 22 : year === 2016 ? 4 : 0;
        if (w) results.push({ taxon: wrasse, count: w });
        results.push({ taxon: navanax, count: year === 2026 ? 63 : year === 2019 ? 18 : 2 });
        results.push({ taxon: dolphin, count: year === 2026 ? 5 : 4 });
      }
      return { ok: true, status: 200, json: async () => ({ results }) };
    }
    const sample = [at(1, 'diver1', 36.61), at(2, 'diver2', 36.6), at(3, 'diver3', 35.37), at(4, 'diver4', 37.2, { geoprivacy: 'obscured' })];
    return { ok: true, status: 200, json: async () => ({ total_results: sample.length, results: sample }) };
  });
  const r = await InatScout.run({ profiles: ['calcurrent'], delayMs: 0, until: '2026-12-11', enrichSounds: 0, enrichPhotos: 0 });
  assert.equal(r.errors.length, 0, r.errors.join('; '));
  assert.deepEqual(r.leads.map((l) => l.key), ['latitude_creep:102081:calcurrent:central']);
  const [lead] = r.leads;
  assert.match(lead.title, /Rock Wrasse.*22 research-grade records from Point Conception to the Oregon line in 90 days/);
  assert.match(lead.title, /at most 4 in the same days of any of the previous 10 years \(2016\)/);
  assert.equal(lead.metrics.effort_adjusted_index, null);
  assert.equal(lead.metrics.window, '2026-09-13..2026-12-11');
  assert.equal(lead.metrics.by_year['2016'], 4);
  assert.equal(lead.metrics.northernmost_lat, 36.61);
  assert.equal(lead.metrics.observers, 4);
  assert.ok(lead.caveats.some((c) => c.includes('(2016) had too little effort')));
  assert.ok(lead.caveats.some((c) => c.includes('hidden locations')));
  assert.equal(r.requests_used, 2 * 11 + 1);
  assert.match(InatScout.toMarkdown(r), /by_year=2016:4 .*2026:22/);
});

test('latitude_creep skips excluded taxa and needs a watch list', async (t) => {
  t.mock.method(globalThis, 'fetch', async () => ({ ok: true, status: 200, json: async () => ({ results: [] }) }));
  const watch = { taxa: [102081], reference: [49699], bands: [{ id: 'x', label: 'X', box: { swlat: 1, swlng: 1, nelat: 2, nelng: 2 } }] };
  const skipped = await InatScout.run({ profiles: ['calcurrent'], profileOverrides: { calcurrent: { ...InatScout.PROFILES.calcurrent, watch } }, exclude: [102081], delayMs: 0, until: '2026-12-11' });
  assert.equal(skipped.requests_used, 0);
  const bare = await InatScout.run({ profiles: ['bare'], profileOverrides: { bare: { label: 'Bare', weight: 1, detectors: ['latitude_creep'] } }, delayMs: 0, until: '2026-12-11' });
  assert.equal(bare.errors.length, 0);
  assert.equal(bare.requests_used, 0);
});

test('latitude_creep requires comparable surveys and retains the parent taxon for subspecies', async (t) => {
  const sub = taxon(111, 'Aa bb cc', { rank: 'subspecies', ancestor_ids: [1, 11] });
  const watch = { taxa: [11], reference: [12], bands: [{ id: 'coast', label: 'X', box: {} }] };
  const options = {
    profiles: ['calcurrent'], profileOverrides: { calcurrent: { ...InatScout.PROFILES.calcurrent, watch } },
    delayMs: 0, until: '2026-12-12', creepYears: 1, enrichSounds: 0, enrichPhotos: 0,
  };
  let prior = 9;
  t.mock.method(globalThis, 'fetch', async (url) => {
    const u = new URL(url);
    const recent = u.searchParams.get('d2') === options.until;
    const results = u.pathname.endsWith('species_counts')
      ? [{ taxon: sub, count: recent ? 10 : 2 }, { taxon: TAXA[1], count: recent ? 100 : prior }]
      : [obs(101, sub)];
    return { ok: true, status: 200, json: async () => ({ results }) };
  });
  assert.deepEqual((await InatScout.run(options)).leads, []);
  prior = 50;
  const result = await InatScout.run(options);
  assert.deepEqual(result.errors, []);
  const [lead] = result.leads;
  assert.equal(lead.taxon.id, 11);
  assert.match(lead.links.query, /taxon_id=11&/);
  assert.equal(lead.metrics.effort_adjusted_index, 2.5);
  assert.match(lead.caveats.join(' '), /fixed band/);
  for (const bad of [{ creepYears: Infinity }, { creepDays: 0 }]) {
    const invalid = await InatScout.run({ ...options, ...bad });
    assert.match(invalid.errors.join(' '), /positive integer/);
    assert.equal(invalid.requests_used, 0);
  }
});
