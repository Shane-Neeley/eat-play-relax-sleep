// iNaturalist field anomaly scout for CashForClankers and EPRS.
//
// Finds observations that break a pattern: animals active in the wrong month,
// plants flowering out of season, first records for an area, poleward records,
// spikes in dead animals, write-ups describing unusual individuals, rarely
// documented species, and seasonal peaks in coastal records. It
// ranks leads. A person or agent still verifies each one.
//
// No dependencies. Runs two ways:
//   Node 18+:  node scripts/inat-scout.mjs --profiles pnw,oregon,world \
//                --until 2026-12-08 --out .eprs-local/scout/2026-12-08 \
//                --ledger .eprs-local/scout/ledger.jsonl
//   Browser:   evaluate this file in a page on https://api.inaturalist.org, then
//                InatScout.start({ profiles: ['pnw', 'oregon', 'world'] })
//                InatScout.status()        // poll until state is "done"
//                InatScout.markdown()      // the report
//
// See docs/FIELD_SCOUT.md for what each detector means and what it cannot show.
(() => {
  const VERSION = '1.7.0';
  const API = 'https://api.inaturalist.org/v1';
  const WEB = 'https://www.inaturalist.org/observations';
  const DAY = 86400000;
  const HOTSPOT_STUDY = 'https://doi.org/10.1126/sciadv.aeg8389';
  // Embedded for single-file browser workers. Refresh with scripts/sync_hotspot_samples.py.
  const HOTSPOT_SAMPLES = [
    {"id": 1, "name": "California Floristic Province", "sample": "Marin and Sonoma, California", "bbox": [37.85, -123.2, 38.65, -122.4]},
    {"id": 2, "name": "North American Coastal Plain", "sample": "Tallahassee and surroundings, Florida", "bbox": [30.2, -84.8, 30.75, -83.9]},
    {"id": 3, "name": "Appalachian Mountains", "sample": "Blue Ridge near Asheville, North Carolina", "bbox": [35, -83.3, 36.2, -81.7]},
    {"id": 4, "name": "Madrean Pine Oak Woodlands", "sample": "Sierra Madre Occidental near Creel, Mexico", "bbox": [27.5, -107.85, 27.95, -107.4]},
    {"id": 5, "name": "Caribbean Islands", "sample": "Puerto Rico", "bbox": [17.9, -67.3, 18.55, -65.2]},
    {"id": 6, "name": "Mesoamerica", "sample": "Chiriquí highlands, Panama", "bbox": [8.35, -82.95, 9, -82.1]},
    {"id": 7, "name": "Guiana Highlands Forests", "sample": "Gran Sabana, Venezuela", "bbox": [4.5, -62.5, 6.5, -60.8]},
    {"id": 8, "name": "Tumbes Choco Magdalena", "sample": "Esmeraldas lowlands, Ecuador", "bbox": [0.5, -79.6, 0.9, -79.3]},
    {"id": 9, "name": "Amazon Basin", "sample": "Iquitos and surroundings, Peru", "bbox": [-4.35, -73.9, -3.15, -72.6]},
    {"id": 10, "name": "Cerrado", "sample": "Brasília and surroundings, Brazil", "bbox": [-16.35, -48.55, -15.25, -47.3]},
    {"id": 11, "name": "Tropical Andes", "sample": "Medellín and central Antioquia, Colombia", "bbox": [5.65, -76.15, 6.95, -74.95]},
    {"id": 12, "name": "Atlantic Forest", "sample": "Serra dos Órgãos near Teresópolis, Brazil", "bbox": [-22.6, -43.45, -22, -42.6]},
    {"id": 13, "name": "Chilean Winter Rainfall and Valdivian Forests", "sample": "Valdivia and Los Ríos, Chile", "bbox": [-40.45, -73.55, -39.2, -72.05]},
    {"id": 14, "name": "Mediterranean Basin", "sample": "Montseny and inland Catalonia, Spain", "bbox": [41.55, 1.8, 42.05, 2.65]},
    {"id": 15, "name": "Western European Coastal Forest", "sample": "Caen and inland Normandy, France", "bbox": [48.8, -1.15, 49.25, -0.1]},
    {"id": 16, "name": "Alps-Pyrenees-Rhodope Mountains", "sample": "Tyrol near Innsbruck, Austria", "bbox": [46.85, 10.9, 47.65, 11.95]},
    {"id": 17, "name": "Caucasus", "sample": "Greater Caucasus near Kazbegi, Georgia", "bbox": [42.1, 43.7, 42.9, 45.3]},
    {"id": 18, "name": "Guinean Forests of West Africa", "sample": "Kakum and surroundings, Ghana", "bbox": [5.3, -1.7, 5.9, -1.25]},
    {"id": 19, "name": "Eastern Afromontane", "sample": "Central Kenyan highlands", "bbox": [-1.35, 36.2, 0.25, 37.8]},
    {"id": 20, "name": "Irano-Anatolian", "sample": "Alborz Mountains north of Tehran, Iran", "bbox": [35.86, 51.3, 36.1, 51.85]},
    {"id": 21, "name": "Congo Basin", "sample": "Kisangani and surroundings, DR Congo", "bbox": [0.4, 25.05, 0.53, 25.2]},
    {"id": 22, "name": "Horn of Africa", "sample": "Hargeisa region", "bbox": [9, 43.2, 10.2, 44.9]},
    {"id": 23, "name": "Zambezian-Okavango Wetlands", "sample": "Central Okavango Delta, Botswana", "bbox": [-19.55, 22.75, -19.38, 22.9]},
    {"id": 24, "name": "Succulent Karoo", "sample": "Namaqualand near Springbok, South Africa", "bbox": [-29.85, 17.75, -29.55, 17.95]},
    {"id": 25, "name": "Coastal Forests of Eastern Africa", "sample": "Kilifi hinterland, Kenya", "bbox": [-3.75, 39.65, -3.5, 39.75]},
    {"id": 26, "name": "Cape Floristic Region", "sample": "Overberg, South Africa", "bbox": [-34.5, 19.4, -34, 20]},
    {"id": 27, "name": "Maputaland Pondoland Albany", "sample": "Durban hinterland, South Africa", "bbox": [-29.85, 30.7, -29.55, 30.95]},
    {"id": 28, "name": "Madagascar and the Indian Ocean Islands", "sample": "Andasibe and central eastern Madagascar", "bbox": [-19.65, 47.95, -18.1, 49.1]},
    {"id": 29, "name": "Mountains of Central Asia", "sample": "Tian Shan south of Almaty, Kazakhstan", "bbox": [42.8, 76.4, 43.15, 77.75]},
    {"id": 30, "name": "Himalaya", "sample": "Kathmandu Valley and foothills, Nepal", "bbox": [27.35, 84.9, 28.15, 85.95]},
    {"id": 31, "name": "Hengduan Mountains", "sample": "Lijiang and surroundings, China", "bbox": [26.7, 99.9, 27.3, 100.35]},
    {"id": 32, "name": "Sichuan Basin", "sample": "Chengdu Plain, China", "bbox": [30.3, 103.95, 30.95, 104.7]},
    {"id": 33, "name": "Qinling-Daba Mountains", "sample": "Qinling south of Xi’an, China", "bbox": [33.6, 108.65, 33.85, 109.05]},
    {"id": 34, "name": "Yunnan-Guizhou Plateau", "sample": "Guiyang and surroundings, China", "bbox": [26.25, 106.15, 26.95, 107.25]},
    {"id": 35, "name": "Japan", "sample": "Kyoto and Lake Biwa, Japan", "bbox": [34.65, 135.3, 35.55, 136.35]},
    {"id": 36, "name": "Indian Shield and Sri Lanka", "sample": "Central highlands of Sri Lanka", "bbox": [6.65, 80.25, 7.65, 81.25]},
    {"id": 37, "name": "Ganges-Brahmaputra River Floodplains", "sample": "Brahmaputra Valley near Guwahati, India", "bbox": [26.15, 91.3, 26.5, 92.1]},
    {"id": 38, "name": "Indo-Burma", "sample": "Chiang Mai and surroundings, Thailand", "bbox": [18.1, 98.05, 19.55, 99.65]},
    {"id": 39, "name": "Nanling Mountains", "sample": "Nanling near Shaoguan, China", "bbox": [24.4, 112.45, 25.65, 114.25]},
    {"id": 40, "name": "Philippines", "sample": "Southern Luzon near Laguna, Philippines", "bbox": [13.9, 120.85, 14.7, 121.85]},
    {"id": 41, "name": "Penghu-Taiwan-Ryukyu Islands", "sample": "Northern Taiwan", "bbox": [24.5, 120.95, 25.35, 122]},
    {"id": 42, "name": "Polynesia Micronesia", "sample": "Central Oʻahu, Hawaiʻi", "bbox": [21.4, -158.05, 21.56, -157.95]},
    {"id": 43, "name": "Sundaland", "sample": "Sabah near Mount Kinabalu, Malaysia", "bbox": [5.45, 116, 6.65, 117.25]},
    {"id": 44, "name": "Wallacea", "sample": "North Sulawesi near Manado, Indonesia", "bbox": [0.7, 124, 1.85, 125.3]},
    {"id": 45, "name": "Melanesian Islands", "sample": "Eastern Highlands, Papua New Guinea", "bbox": [-6.95, 144.85, -5.65, 146.4]},
    {"id": 46, "name": "Southwest Australia", "sample": "Perth and Darling Range, Australia", "bbox": [-32.4, 115.8, -31.6, 116.5]},
    {"id": 47, "name": "Forests of East Australia", "sample": "Brisbane and hinterland, Australia", "bbox": [-27.7, 152.8, -27.35, 153.07]},
    {"id": 48, "name": "New Caledonia", "sample": "Southern Grande Terre, New Caledonia", "bbox": [-22.4, 165.5, -21.5, 167]},
    {"id": 49, "name": "New Zealand", "sample": "Auckland and Waitākere Ranges, New Zealand", "bbox": [-37.35, 174.35, -36.4, 175.3]}
  ];

  function dailyHotspot(until) {
    // Same 17-step rotation as the Python radar. Map numbers carry no rank.
    const n = HOTSPOT_SAMPLES.length;
    const day = Date.parse(until + 'T00:00:00Z') / DAY;
    if (!Number.isInteger(day)) throw new Error('Expected a YYYY-MM-DD end date');
    return HOTSPOT_SAMPLES[((day * 17) % n + n) % n];
  }
  const MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July',
    'August', 'September', 'October', 'November', 'December'];
  const RG = { quality_grade: 'research', captive: 'false', verifiable: 'true' };
  const VERIFIABLE = { captive: 'false', verifiable: 'true' };
  const SEASONAL_FAUNA = ['Insecta', 'Arachnida', 'Amphibia', 'Reptilia', 'Mollusca'];
  const EDGE_FAUNA = ['Aves', 'Insecta', 'Amphibia', 'Reptilia', 'Mammalia',
    'Actinopterygii', 'Mollusca', 'Arachnida'];
  const CHARISMATIC = new Set(['Aves', 'Mammalia', 'Amphibia', 'Reptilia',
    'Actinopterygii', 'Mollusca']);
  const ODDITY_TERMS = ['leucistic', 'albino', 'melanistic', 'erythristic',
    'xanthochromic', 'gynandromorph', 'hybrid', 'aberrant', 'deformed',
    'two-headed', 'vagrant', 'range extension', 'first record', 'never seen'];

  const PROFILES = {
    pnw: {
      label: 'Portland metro, SW Washington, western Gorge, northern Willamette Valley',
      box: { swlat: 44.75, swlng: -123.4, nelat: 45.95, nelng: -121.65 },
      weight: 1.3,
      detectors: ['surge', 'off_season', 'off_season_flowering', 'first_for_area'],
    },
    oregon: {
      label: 'Oregon',
      place_id: 10,
      weight: 1.15,
      detectors: ['surge', 'off_season', 'off_season_flowering', 'first_for_area',
        'die_off', 'oddity', 'rare_record'],
    },
    world: {
      label: 'Worldwide',
      weight: 1,
      rotateHotspot: true,
      detectors: ['die_off', 'oddity', 'rare_record'],
    },
    calcurrent: {
      label: 'California Current north of Point Conception',
      weight: 1.1,
      detectors: ['latitude_creep'],
      watch: {
        // Watch list for seasonal counts: argonaut,
        // southern opalescent nudibranch, bigscale goatfish, threadfin jack, dolphinfish,
        // Humboldt squid, green, olive ridley and loggerhead turtles, pyrosome, California
        // aglaja, Spanish shawl, Hilton's aeolid, California yellowtail, smooth hammerhead,
        // Guadalupe fur seal, purple-striped sea nettle, Kellet's whelk, spiny lobster,
        // giant seahorse, blue-footed and Nazca boobies, California moray, rock wrasse,
        // California chromodorid, white-speckled dorid, Cortez rainbow wrasse, Munk's devil
        // ray, Pacific barracuda, pelagic red crab, garibaldi, halfmoon.
        taxa: [253674, 494603, 188160, 1360076, 98531, 123962, 39659, 39670, 39665, 51108,
          49848, 194495, 48724, 1316790, 56765, 41746, 69839, 125663, 61371, 102824, 3786,
          56768, 317127, 102081, 469723, 467284, 49493, 105924, 47262, 1426070, 53693, 105388],
        // Intertidal reporting proxies: ochre star, aggregating anemone,
        // California mussel, purple shore crab, purple urchin, gooseneck barnacle.
        reference: [49699, 52564, 62806, 48342, 48035, 48786],
        bands: [
          { id: 'central', label: 'Point Conception to the Oregon line', box: { swlat: 34.5, swlng: -126, nelat: 42, nelng: -119 } },
          { id: 'north', label: 'Oregon to Alaska', box: { swlat: 42, swlng: -170, nelat: 62, nelng: -122 } },
        ],
      },
    },
  };

  for (const { id, name, sample, bbox } of HOTSPOT_SAMPLES) {
    const [swlat, swlng, nelat, nelng] = bbox;
    PROFILES[`hotspot-${id}`] = {
      label: sample, box: { swlat, swlng, nelat, nelng }, weight: 1.05,
      hotspot: { id, name, sample, study_url: HOTSPOT_STUDY },
      detectors: ['surge', 'off_season_flowering'],
    };
  }

  const DEFAULTS = {
    profiles: ['pnw', 'oregon', 'world', 'calcurrent'],
    rotateHotspot: true,
    until: null,          // YYYY-MM-DD, default today (UTC)
    days: 8,              // recent window for most detectors
    dieOffDays: 14,
    oddityDays: 21,
    priorYears: 5,
    creepDays: 90,        // latitude_creep compares a season, not a week
    creepYears: 10,
    budget: 450,          // hard cap on API requests per run
    delayMs: 1300,        // iNaturalist asks for about one request per second; other agents share the IP
    timeoutMs: 30000,     // abandon a hung request, then retry it once
    userAgent: 'CashForClankers-field-scout/1.0 (+https://www.youtube.com/@CashForClankers)',
    cooldownDays: 21,     // skip a lead key reported within this many days
    seen: [],             // [{ key, date }] from earlier runs
    exclude: [],          // taxon ids already planned elsewhere
    enrichSounds: 12,     // check reusable sounds for the top N animal leads
    enrichPhotos: 12,     // find CC0/CC BY photos for the top N leads so videos can show the real thing
    maxLeads: 40,
    // Tuning knobs. The weekly method review adjusts these through
    // .eprs-local/scout/config.json instead of editing code.
    thresholds: {
      surgeMinCount: 5, surgeIndex: 4,
      offSeasonShare: 0.02, offSeasonMinBase: 40, floweringMinBase: 25,
      firstMaxPrior: 2,
      dieOffLocalMin: 3, dieOffWorldMin: 12, dieOffIndex: 2,
      rareMaxTotal: 120, rareGapYears: 8,
      creepMinCount: 3, creepFold: 2, creepIndex: 2, creepMinRefShare: 0.1,
    },
    oddityTerms: ODDITY_TERMS,
    profileOverrides: {}, // e.g. { fortrock: { label, box, weight, detectors } }
  };

  const iso = (t) => new Date(t).toISOString().slice(0, 10);
  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
  const round = (x, n = 2) => Math.round(x * 10 ** n) / 10 ** n;
  const clamp = (x, lo = 0, hi = 1) => Math.max(lo, Math.min(hi, x));
  const chunk = (xs, n) => xs.reduce((a, x, i) => (i % n ? a[a.length - 1].push(x) : a.push([x]), a), []);
  const isBrowser = typeof window !== 'undefined' || typeof importScripts === 'function';

  function client(cfg, log) {
    let last = 0;
    let used = 0;
    let limit = cfg.budget;
    let throttleError = null;
    async function get(path, params = {}) {
      if (throttleError) throw throttleError;
      if (used >= limit) throw Object.assign(new Error('request budget spent'), { budget: true });
      const wait = last + cfg.delayMs - Date.now();
      if (wait > 0) await sleep(wait);
      const qs = new URLSearchParams();
      for (const [k, v] of Object.entries(params)) {
        if (v !== undefined && v !== null && v !== '') qs.set(k, String(v));
      }
      const headers = isBrowser ? {} : { 'User-Agent': cfg.userAgent };
      for (let attempt = 0; ; attempt += 1) {
        last = Date.now();
        used += 1;
        const ctl = typeof AbortController === 'function' ? new AbortController() : null;
        const timer = ctl ? setTimeout(() => ctl.abort(), cfg.timeoutMs) : null;
        try {
          const res = await fetch(`${API}${path}?${qs}`, { headers, signal: ctl ? ctl.signal : undefined });
          if (res.status === 429) {
            throttleError = Object.assign(new Error(`iNaturalist returned 429 for ${path}`), { throttled: true });
            throw throttleError;
          }
          if (res.status >= 500 && attempt === 0) throw Object.assign(new Error(`HTTP ${res.status}`), { retry: true });
          if (!res.ok) throw new Error(`HTTP ${res.status} for ${path}`);
          return await res.json();
        } catch (e) {
          const transient = e.retry || e.name === 'AbortError' || e.name === 'TypeError';
          if (attempt > 0 || !transient || e.throttled || used >= limit) throw e;
          log(`retrying ${path} after ${e.message}`);
          await sleep(5000);
        } finally {
          if (timer) clearTimeout(timer);
        }
      }
    }
    return { get, used: () => used, reserve: (count) => { limit = cfg.budget - count; } };
  }

  const areaParams = (p) => (p.place_id ? { place_id: p.place_id } : p.box ? { ...p.box } : {});
  const webUrl = (params) => `${WEB}?${new URLSearchParams(Object.entries(params)
    .filter(([, v]) => v !== undefined && v !== null && v !== '').map(([k, v]) => [k, String(v)]))}`;

  function taxonInfo(t) {
    if (!t) return null;
    return {
      id: t.id, name: t.name, common: t.preferred_common_name || null, rank: t.rank,
      iconic: t.iconic_taxon_name || null, inat_total: t.observations_count ?? null,
      threatened: t.threatened ?? null, endemic: t.endemic ?? null, introduced: t.introduced ?? null,
      wiki: t.wikipedia_url || null,
    };
  }

  function hiddenLocation(o) {
    return Boolean(o.sensitive || o.obscured || o.coordinates_obscured || o.taxon?.threatened)
      || [o.geoprivacy, o.taxon_geoprivacy].some((v) => v != null && v !== 'open');
  }

  function obsInfo(o) {
    const obscured = hiddenLocation(o);
    let lat = null;
    let lng = null;
    if (!obscured && o.geojson && Array.isArray(o.geojson.coordinates)) [lng, lat] = o.geojson.coordinates;
    else if (!obscured && typeof o.location === 'string') [lat, lng] = o.location.split(',').map(Number);
    const photo = (o.photos || []).find((ph) => !ph.hidden && ph.url);
    return {
      id: o.id, url: `https://www.inaturalist.org/observations/${o.id}`,
      observed_on: o.observed_on || (o.time_observed_at || '').slice(0, 10) || null,
      created_on: o.created_at_details?.date || (o.created_at || '').slice(0, 10) || null,
      place: obscured ? null : o.place_guess || null, lat, lng, obscured, quality: o.quality_grade,
      user: o.user ? o.user.login : null, faves: o.faves_count || 0,
      photo: photo && photo.url ? photo.url.replace('/square.', '/medium.') : null,
      photo_license: photo ? photo.license_code || 'all rights reserved' : null,
      photo_attribution: photo?.attribution || null,
      sounds: (o.sounds || []).length,
      description: !obscured && o.description ? o.description.replace(/\s+/g, ' ').slice(0, 240) : null,
    };
  }

  // Sum species_counts rows into the requested species ids, folding subspecies in.
  function countsFor(results, ids) {
    const want = new Set(ids);
    const out = new Map(ids.map((id) => [id, 0]));
    for (const r of results || []) {
      const lineage = [r.taxon.id, ...(r.taxon.ancestor_ids || [])];
      const hit = lineage.find((id) => want.has(id));
      if (hit !== undefined) out.set(hit, out.get(hit) + r.count);
    }
    return out;
  }

  async function countsByIds(c, base, ids) {
    const total = new Map(ids.map((id) => [id, 0]));
    for (const part of chunk(ids, 120)) {
      const res = await c.get('/observations/species_counts', { ...base, taxon_id: part.join(','), per_page: 500 });
      for (const [id, n] of countsFor(res.results, part)) total.set(id, total.get(id) + n);
    }
    return total;
  }

  function windows(cfg, until, days) {
    const end = new Date(until);
    const out = [];
    for (let k = 0; k <= cfg.priorYears; k += 1) {
      const e = new Date(Date.UTC(end.getUTCFullYear() - k, end.getUTCMonth(), end.getUTCDate()));
      const s = new Date(e.getTime() - (days - 1) * DAY);
      out.push({ year: e.getUTCFullYear(), d1: iso(s), d2: iso(e) });
    }
    return out; // out[0] is the current window
  }

  async function windowSpecies(c, base, d1, d2, iconic) {
    const res = await c.get('/observations/species_counts', {
      ...base, d1, d2, per_page: 500, iconic_taxa: iconic ? iconic.join(',') : undefined,
    });
    return (res.results || []).filter((r) => r.taxon.rank === 'species')
      .map((r) => ({ count: r.count, taxon: r.taxon }));
  }

  async function sampleObs(c, params, n = 30) {
    const res = await c.get('/observations', { ...params, per_page: n, order_by: 'observed_on', order: 'desc' });
    return (res.results || []).map(obsInfo);
  }

  function observerStats(obs) {
    const users = new Set(obs.map((o) => o.user).filter(Boolean));
    const days = new Set(obs.filter((o) => o.user && o.observed_on).map((o) => `${o.user}|${o.observed_on}`));
    return { observers: users.size, observer_days: days.size };
  }

  function pickSample(obs) {
    return obs.find((o) => o.quality === 'research' && !o.obscured && o.photo)
      || obs.find((o) => o.photo) || obs[0] || null;
  }

  // ---------- detectors ----------

  // Window count well above the same window in earlier years, after allowing for
  // the overall growth in iNaturalist reporting in the area.
  async function surge(ctx, p) {
    const { c, cfg } = ctx;
    const base = { ...areaParams(p), ...RG };
    const wins = windows(cfg, ctx.until, cfg.days);
    const now = await windowSpecies(c, base, wins[0].d1, wins[0].d2);
    const cands = now.filter((r) => r.count >= ctx.th.surgeMinCount && !ctx.skip(r.taxon.id)).slice(0, 240);
    if (!cands.length) return [];
    const ids = cands.map((r) => r.taxon.id);
    const effort = [];
    const prior = new Map(ids.map((id) => [id, 0]));
    for (const w of wins) {
      const tot = await c.get('/observations', { ...base, d1: w.d1, d2: w.d2, per_page: 0 });
      effort.push(tot.total_results || 0);
      if (w === wins[0]) continue;
      const m = await countsByIds(c, { ...base, d1: w.d1, d2: w.d2 }, ids);
      for (const [id, n] of m) prior.set(id, prior.get(id) + n);
    }
    const effortNow = effort[0] || 1;
    const effortPrior = effort.slice(1).reduce((a, b) => a + b, 0) || 1;
    const flagged = [];
    for (const r of cands) {
      const before = prior.get(r.taxon.id);
      const index = (r.count / effortNow) / ((before + 0.5) / effortPrior);
      if (index >= ctx.th.surgeIndex) flagged.push({ r, before, index });
    }
    flagged.sort((a, b) => b.index - a.index);
    const leads = [];
    for (const f of flagged.slice(0, 8)) {
      const obs = await sampleObs(c, { ...base, taxon_id: f.r.taxon.id, d1: wins[0].d1, d2: wins[0].d2 });
      const st = observerStats(obs);
      const t = taxonInfo(f.r.taxon);
      const caveats = [];
      if (st.observers <= 1) caveats.push('One observer made every report; this may be one person\'s effort, not the animal.');
      if (st.observer_days <= 2) caveats.push('Few observer-days; one event or bioblitz can do this.');
      leads.push(makeLead(ctx, p, 'surge', t, pickSample(obs), {
        strength: clamp(Math.log2(f.index) / 5) * (st.observers >= 3 ? 1 : 0.6),
        title: `${name(t)} reports jumped in ${p.label}: ${f.r.count} in ${cfg.days} days vs ${f.before} in the same days of the previous ${cfg.priorYears} years combined`,
        metrics: { window: `${wins[0].d1}..${wins[0].d2}`, count: f.r.count, prior_same_window: f.before, effort_now: effortNow, effort_prior: effortPrior, effort_adjusted_index: round(f.index, 1), ...st },
        caveats,
        checks: ['Look for a bioblitz, tide event or project behind the cluster.', 'Check a second source (eBird, state agency, local list) for the same signal.'],
        links: { query: webUrl({ ...base, taxon_id: t.id, d1: wins[0].d1, d2: wins[0].d2 }) },
      }));
    }
    return leads;
  }

  // Species active (or flowering) in a month that holds a tiny share of their
  // all-time regional records, or no earlier records at all.
  async function offSeason(ctx, p, flowering) {
    const { c, cfg } = ctx;
    const until = new Date(ctx.until);
    const month = until.getUTCMonth() + 1;
    // The headline, evidence and comparison month must cover the same days.
    const monthStart = Date.UTC(until.getUTCFullYear(), month - 1, 1);
    const d1 = iso(Math.max(monthStart, until.getTime() - (cfg.days - 1) * DAY));
    const d2 = iso(until);
    const term = flowering ? { term_id: 12, term_value_id: 13 } : {};
    const base = { ...areaParams(p), ...RG, ...term };
    const now = await windowSpecies(c, base, d1, d2, flowering ? ['Plantae'] : SEASONAL_FAUNA);
    const cands = now.filter((r) => !ctx.skip(r.taxon.id)).slice(0, 360);
    if (!cands.length) return [];
    const ids = cands.map((r) => r.taxon.id);
    const all = await countsByIds(c, base, ids);
    const inMonth = await countsByIds(c, { ...base, month }, ids);
    const priorMonth = await countsByIds(c, { ...base, month, d2: `${until.getUTCFullYear() - 1}-12-31` }, ids);
    const minBase = flowering ? ctx.th.floweringMinBase : ctx.th.offSeasonMinBase;
    const flagged = [];
    for (const r of cands) {
      const total = all.get(r.taxon.id);
      const m = inMonth.get(r.taxon.id);
      const pm = priorMonth.get(r.taxon.id);
      if (total < minBase || !m) continue;
      const share = m / total;
      if (share <= ctx.th.offSeasonShare || pm === 0) flagged.push({ r, total, m, pm, share });
    }
    flagged.sort((a, b) => (b.pm === 0) - (a.pm === 0) || a.share - b.share);
    const leads = [];
    const kind = flowering ? 'off_season_flowering' : 'off_season';
    for (const f of flagged.slice(0, 8)) {
      const hist = await c.get('/observations/histogram', { ...base, taxon_id: f.r.taxon.id, interval: 'month_of_year' });
      const h = (hist.results && hist.results.month_of_year) || {};
      const peak = Object.entries(h).sort((a, b) => b[1] - a[1])[0];
      const obs = (await sampleObs(c, { ...base, taxon_id: f.r.taxon.id, d1, d2 }, 10))
        .filter((o) => o.observed_on >= d1 && o.observed_on <= d2);
      if (!obs.length) continue;
      const t = taxonInfo(f.r.taxon);
      const verb = flowering ? 'flowering' : 'recorded';
      const first = f.pm === 0;
      leads.push(makeLead(ctx, p, kind, t, pickSample(obs), {
        strength: first ? 0.95 : clamp(Math.log10(1 / Math.max(f.share, 0.0005)) / 3) * clamp(f.r.count / 3 + 0.4),
        title: first
          ? `${name(t)} ${verb} in ${MONTHS[month - 1]}: no ${MONTHS[month - 1]} research-grade records in ${p.label} before ${until.getUTCFullYear()} among ${f.total}`
          : `${name(t)} ${verb} in ${MONTHS[month - 1]}: only ${round(100 * f.share, 1)}% of ${f.total} ${p.label} records fall in this month (peak: ${peak ? MONTHS[Number(peak[0]) - 1] : '?'})`,
        metrics: { window: `${d1}..${d2}`, count: f.r.count, month_all_years: f.m, month_before_this_year: f.pm, all_time: f.total, share_in_month: round(f.share, 4), month_of_year: h },
        caveats: [
          'Reporting effort grows each year, so a first record can reflect more people looking.',
          ...(flowering ? ['Flowering comes from community annotations, which cover a minority of records; check the photo shows open flowers and a wild plant.'] : ['Check life stage: larvae, nymphs and overwintering adults can be normal in winter.']),
        ],
        checks: ['Open the observation and confirm the ID and date.', 'Find a published phenology or flight season for the species in this region.', 'Look for recent warm spells or other weather that could explain it.'],
        links: { query: webUrl({ ...base, taxon_id: t.id, d1, d2 }), month_profile: webUrl({ ...base, taxon_id: t.id }) },
      }));
    }
    return leads;
  }

  // First research-grade record for the area, then a poleward check worldwide.
  async function firstForArea(ctx, p) {
    const { c, cfg } = ctx;
    const until = new Date(ctx.until);
    const d1 = iso(until.getTime() - (cfg.days - 1) * DAY);
    const d2 = iso(until);
    const base = { ...areaParams(p), ...RG };
    const now = await windowSpecies(c, base, d1, d2, EDGE_FAUNA);
    const cands = now.filter((r) => !ctx.skip(r.taxon.id));
    if (!cands.length) return [];
    const ids = cands.map((r) => r.taxon.id);
    const before = await countsByIds(c, { ...base, d2: iso(until.getTime() - cfg.days * DAY) }, ids);
    const flagged = cands.map((r) => ({ r, prior: before.get(r.taxon.id) }))
      .filter((f) => f.prior <= ctx.th.firstMaxPrior).sort((a, b) => a.prior - b.prior || b.r.count - a.r.count);
    const leads = [];
    for (const f of flagged.slice(0, 10)) {
      const obs = await sampleObs(c, { ...base, taxon_id: f.r.taxon.id, d1, d2 }, 20);
      const located = obs.filter((o) => o.lat !== null);
      const north = located.sort((a, b) => b.lat - a.lat)[0];
      let poleward = null;
      if (north && north.lat > 0) {
        const res = await c.get('/observations', {
          ...RG, taxon_id: f.r.taxon.id, swlat: round(north.lat - 0.001, 4), nelat: 90,
          swlng: -180, nelng: 180, d2: iso(new Date(north.observed_on).getTime() - DAY), per_page: 0,
        });
        poleward = res.total_results === 0;
      }
      const st = observerStats(obs);
      const t = taxonInfo(f.r.taxon);
      const titleBits = [];
      titleBits.push(f.prior === 0 ? `first research-grade iNaturalist record for ${p.label}` : `only ${f.prior} earlier research-grade record${f.prior === 1 ? '' : 's'} in ${p.label}`);
      if (poleward) titleBits.push('and farther north than any earlier research-grade record worldwide');
      leads.push(makeLead(ctx, p, 'first_for_area', t, pickSample(obs) || north, {
        strength: (f.prior === 0 ? 0.85 : 0.55) + (poleward ? 0.35 : 0),
        title: `${name(t)}: ${titleBits.join(' ')}`,
        metrics: { window: `${d1}..${d2}`, count: f.r.count, prior_in_area: f.prior, poleward_record: poleward, northernmost_lat: north ? north.lat : null, ...st },
        caveats: [
          'iNaturalist is not a range map. Museum, eBird and agency records may already include this species here.',
          ...(t.inat_total !== null && t.inat_total < 500 ? ['Few iNaturalist records exist worldwide, so a "first" here is weak evidence of range change.'] : []),
          ...(obs.some((o) => o.obscured) ? ['Records with hidden locations were excluded from the poleward check.'] : []),
        ],
        checks: ['Search the state records committee, eBird or a regional checklist for earlier records.', 'Rule out escaped, released or transported animals.', 'Ask whether recent weather or currents could carry it here.'],
        links: { query: webUrl({ ...base, taxon_id: t.id, d1, d2 }), before: webUrl({ ...base, taxon_id: t.id }) },
      }));
    }
    return leads;
  }

  // Dead-annotated records far above the same window in earlier years.
  async function dieOff(ctx, p) {
    const { c, cfg } = ctx;
    const local = Boolean(p.place_id || p.box);
    const base = { ...areaParams(p), ...VERIFIABLE };
    const dead = { term_id: 17, term_value_id: 19 };
    const wins = windows(cfg, ctx.until, cfg.dieOffDays);
    const now = await windowSpecies(c, { ...base, ...dead }, wins[0].d1, wins[0].d2);
    const minDead = local ? ctx.th.dieOffLocalMin : ctx.th.dieOffWorldMin;
    const cands = now.filter((r) => r.count >= minDead && !ctx.skip(r.taxon.id)).slice(0, 120);
    if (!cands.length) return [];
    const ids = cands.map((r) => r.taxon.id);
    const deadPrior = new Map(ids.map((id) => [id, 0]));
    const allPrior = new Map(ids.map((id) => [id, 0]));
    let allNow = new Map();
    for (const w of wins) {
      const a = await countsByIds(c, { ...base, d1: w.d1, d2: w.d2 }, ids);
      if (w === wins[0]) { allNow = a; continue; }
      const d = await countsByIds(c, { ...base, ...dead, d1: w.d1, d2: w.d2 }, ids);
      for (const id of ids) { deadPrior.set(id, deadPrior.get(id) + d.get(id)); allPrior.set(id, allPrior.get(id) + a.get(id)); }
    }
    const flagged = [];
    for (const r of cands) {
      const id = r.taxon.id;
      const meanPrior = deadPrior.get(id) / cfg.priorYears;
      const shareNow = r.count / Math.max(allNow.get(id), r.count);
      const sharePrior = (deadPrior.get(id) + 0.5) / (allPrior.get(id) + 1);
      const index = shareNow / sharePrior;
      if (r.count >= 3 * (meanPrior + 1) && index >= ctx.th.dieOffIndex) flagged.push({ r, meanPrior, shareNow, sharePrior, index });
    }
    flagged.sort((a, b) => b.r.count * Math.log2(b.index) - a.r.count * Math.log2(a.index));
    const leads = [];
    for (const f of flagged.slice(0, 6)) {
      const obs = await sampleObs(c, { ...base, ...dead, taxon_id: f.r.taxon.id, d1: wins[0].d1, d2: wins[0].d2 }, 100);
      const grid = new Map();
      for (const o of obs) {
        if (o.lat === null) continue;
        const k = `${Math.round(o.lat * 2) / 2},${Math.round(o.lng * 2) / 2}`;
        grid.set(k, [...(grid.get(k) || []), o]);
      }
      const cluster = [...grid.values()].sort((a, b) => b.length - a.length)[0] || [];
      const st = observerStats(obs);
      const t = taxonInfo(f.r.taxon);
      const historical = f.meanPrior > 0
        ? `${round(f.r.count / f.meanPrior, 1)} times the matched-window mean`
        : `no dead-annotated records in ${cfg.priorYears} matched prior windows`;
      const location = cluster.length > 1 && cluster[0].place ? `; largest sampled cluster near ${cluster[0].place}` : '';
      leads.push(makeLead(ctx, p, 'die_off', t, pickSample(cluster.length ? cluster : obs), {
        strength: clamp(Math.log2(f.index) / 4) * clamp(f.r.count / 15 + 0.35) * (st.observers >= 3 ? 1 : 0.6),
        title: `${f.r.count} dead-annotated records of ${name(t)} in ${cfg.dieOffDays} days${local ? ` in ${p.label}` : ''}; ${historical}${location}`,
        metrics: { window: `${wins[0].d1}..${wins[0].d2}`, dead_now: f.r.count, dead_mean_prior_years: round(f.meanPrior, 1), dead_share_now: round(f.shareNow, 3), dead_share_prior: round(f.sharePrior, 3), largest_cluster: cluster.length, ...st },
        caveats: ['Several observers may document the same animal. Check independent evidence before counting individuals.', 'Roadkill and beach-survey projects change effort quickly.', 'Molts and shells are sometimes annotated as dead.', 'Dead annotations cover only part of the records.'],
        checks: ['Look for an agency notice: avian flu, a fish kill, a harmful algal bloom, a marine heatwave, a storm or a freeze.', 'Check whether one survey project produced the cluster.', 'Do not show identifiable carcass photos without care; use illustration where possible.'],
        links: { query: webUrl({ ...base, ...dead, taxon_id: t.id, d1: wins[0].d1, d2: wins[0].d2 }) },
      }));
    }
    return leads;
  }

  // Observer write-ups that describe an unusual individual or record.
  async function oddity(ctx, p) {
    const { c, cfg } = ctx;
    const until = new Date(ctx.until);
    const d1 = iso(until.getTime() - (cfg.oddityDays - 1) * DAY);
    const base = { ...areaParams(p), ...VERIFIABLE };
    const seenObs = new Set();
    const hits = [];
    for (const term of cfg.oddityTerms) {
      const res = await c.get('/observations', { ...base, q: term, search_on: 'description', d1, d2: iso(until), per_page: 20, order_by: 'votes', order: 'desc' });
      for (const o of res.results || []) {
        if (seenObs.has(o.id) || !o.taxon || ctx.skip(o.taxon.id)) continue;
        const text = (o.description || '').toLowerCase();
        const at = text.indexOf(term);
        if (at < 0) continue;
        if (/\b(not|no|isn't|non)\b[\s-]*$/.test(text.slice(Math.max(0, at - 8), at))) continue;
        seenObs.add(o.id);
        hits.push({ o, term });
      }
    }
    hits.sort((a, b) => (b.o.faves_count || 0) - (a.o.faves_count || 0)
      || (b.o.quality_grade === 'research') - (a.o.quality_grade === 'research'));
    return hits.slice(0, 8).map(({ o, term }) => {
      const t = taxonInfo(o.taxon);
      const info = obsInfo(o);
      return makeLead(ctx, p, 'oddity', t, info, {
        key: `oddity:${o.id}`,
        strength: 0.35 + clamp((o.faves_count || 0) / 25, 0, 0.4) + (o.quality_grade === 'research' ? 0.1 : 0),
        title: `Observer describes a ${term} ${name(t)} (${info.place || p.label})`,
        metrics: { term, faves: o.faves_count || 0, quality: o.quality_grade, observed_on: info.obscured ? null : info.observed_on },
        caveats: ['This is the observer\'s description, not a community finding. Lighting and wear often mimic color mutations.'],
        checks: ['Read the full write-up and comments.', 'Ask an expert or compare with documented cases before saying the term on screen.'],
        links: { query: webUrl({ ...base, q: term, search_on: 'description', d1 }) },
      });
    });
  }

  // Popular recent records of species that iNaturalist has almost never seen,
  // with the gap since the previous research-grade record.
  async function rareRecord(ctx, p) {
    const { c, cfg } = ctx;
    const until = new Date(ctx.until);
    const d1 = iso(until.getTime() - (cfg.days - 1) * DAY);
    const base = { ...areaParams(p), ...RG };
    const res = await c.get('/observations', { ...base, d1, d2: iso(until), per_page: 200, order_by: 'votes', order: 'desc' });
    const byTaxon = new Map();
    for (const o of res.results || []) {
      if (!o.taxon || o.taxon.rank !== 'species' || ctx.skip(o.taxon.id)) continue;
      if ((o.taxon.observations_count || 0) > ctx.th.rareMaxTotal) continue;
      if (!byTaxon.has(o.taxon.id)) byTaxon.set(o.taxon.id, o);
    }
    const cands = [...byTaxon.values()].sort((a, b) => (b.faves_count || 0) - (a.faves_count || 0)).slice(0, 14);
    const leads = [];
    for (const o of cands) {
      const info = obsInfo(o);
      if (!info.observed_on) continue;
      const prior = await c.get('/observations', { ...RG, taxon_id: o.taxon.id, d2: iso(new Date(info.observed_on).getTime() - DAY), per_page: 1, order_by: 'observed_on', order: 'desc' });
      const n = prior.total_results || 0;
      const lastPrior = n ? (prior.results[0] && prior.results[0].observed_on) : null;
      const gapYears = lastPrior ? (new Date(info.observed_on) - new Date(lastPrior)) / (365.25 * DAY) : null;
      const t = taxonInfo(o.taxon);
      let title;
      let strength;
      if (n === 0) { title = `First research-grade iNaturalist record ever of ${name(t)} (${info.place || p.label})`; strength = 0.9; }
      else if (gapYears !== null && gapYears >= ctx.th.rareGapYears) { title = `${name(t)} documented again after ${round(gapYears, 0)} years without a research-grade iNaturalist record (${info.place || p.label})`; strength = 0.8; }
      else { title = `${name(t)}: one of only ${t.inat_total} iNaturalist records worldwide (${info.place || p.label})`; strength = 0.45; }
      leads.push(makeLead(ctx, p, 'rare_record', t, info, {
        strength: strength + clamp((o.faves_count || 0) / 40, 0, 0.2),
        title,
        metrics: { prior_research_grade: n, last_prior: info.obscured ? null : lastPrior, gap_years: gapYears === null ? null : round(gapYears, 1), inat_total: t.inat_total, faves: o.faves_count || 0 },
        caveats: ['Rarely recorded on iNaturalist often means rarely photographed or hard to identify, not rare in nature.'],
        checks: ['Check GBIF and the literature for the true record history.', 'Confirm identifiers are specialists for this group.'],
        links: { query: webUrl({ taxon_id: t.id, quality_grade: 'research' }) },
      }));
    }
    return leads;
  }

  // Compare the same season in fixed coastal bands. Resident records are a
  // rough proxy for reporting effort. These counts cannot detect movement.
  async function latitudeCreep(ctx, p) {
    const { c, cfg, th } = ctx;
    const w = p.watch || {};
    const taxa = (w.taxa || []).filter((id) => !ctx.skip(id));
    const ref = w.reference || [];
    if (!taxa.length || !ref.length || !(w.bands || []).length) return [];
    for (const key of ['creepYears', 'creepDays']) {
      if (!Number.isSafeInteger(cfg[key]) || cfg[key] < 1) throw new Error(`${key} must be a positive integer`);
    }
    const ids = [...new Set([...taxa, ...ref])];
    const wins = windows({ priorYears: cfg.creepYears }, ctx.until, cfg.creepDays);
    const flagged = [];
    for (const band of w.bands) {
      const years = [];
      for (const win of wins) {
        const m = await countsByIds(c, { ...RG, ...band.box, d1: win.d1, d2: win.d2 }, ids);
        years.push({ ...win, m, ref: ref.reduce((a, id) => a + m.get(id), 0) });
      }
      const [now, ...prior] = years;
      if (!now.ref) continue;
      const comparable = prior.filter((y) => y.ref > 0 && y.ref >= th.creepMinRefShare * now.ref);
      if (!comparable.length) continue;
      for (const id of taxa) {
        const n = now.m.get(id);
        if (n < th.creepMinCount) continue;
        const top = prior.reduce((a, y) => (!a || y.m.get(id) > a.m.get(id) ? y : a), null);
        const priorMax = top ? top.m.get(id) : 0;
        if (n < th.creepFold * priorMax) continue;
        const best = Math.max(0, ...comparable.map((y) => y.m.get(id) / y.ref));
        const index = best > 0 ? (n / now.ref) / best : null;
        if (index !== null && index < th.creepIndex) continue;
        flagged.push({ id, band, n, now, prior, comparable, priorMax, priorMaxYear: priorMax ? top.year : null, index });
      }
    }
    flagged.sort((a, b) => (b.index ?? 1e6) - (a.index ?? 1e6) || b.n - a.n);
    const leads = [];
    for (const f of flagged.slice(0, 6)) {
      const res = await c.get('/observations', { ...RG, ...f.band.box, taxon_id: f.id, d1: f.now.d1, d2: f.now.d2, per_page: 50, order_by: 'observed_on', order: 'desc' });
      const raw = res.results || [];
      const obs = raw.map(obsInfo);
      const located = obs.filter((o) => o.lat !== null);
      const north = located.reduce((a, o) => (!a || o.lat > a.lat ? o : a), null);
      const st = observerStats(obs);
      const own = raw.find((o) => o.taxon && o.taxon.id === f.id);
      const t = taxonInfo(own && own.taxon) || { id: f.id, name: `taxon ${f.id}`, common: null, iconic: null };
      const byYear = Object.fromEntries([f.now, ...f.prior].map((y) => [y.year, y.m.get(f.id)]));
      const before = f.priorMax
        ? `at most ${f.priorMax} in the same days of any of the previous ${cfg.creepYears} years (${f.priorMaxYear})`
        : `none in the same days of the previous ${cfg.creepYears} years`;
      const adjusted = f.index === null ? '' : `; ${round(f.index, 1)} times the highest earlier ratio to resident records`;
      const topExcluded = f.priorMaxYear && !f.comparable.some((y) => y.year === f.priorMaxYear);
      leads.push(makeLead(ctx, p, 'latitude_creep', t, pickSample(obs) || north, {
        key: `latitude_creep:${f.id}:${p.id}:${f.band.id}`,
        strength: (f.index === null ? 0.9 : clamp(Math.log2(f.index) / 4 + 0.35)) * (st.observers >= 3 ? 1 : 0.6),
        title: `${name(t)} in a coastal survey band: ${f.n} research-grade records from ${f.band.label} in ${cfg.creepDays} days vs ${before}${adjusted}`,
        metrics: { window: `${f.now.d1}..${f.now.d2}`, band: f.band.id, count: f.n, prior_max: f.priorMax, prior_max_year: f.priorMaxYear, by_year: byYear, reference_now: f.now.ref, comparable_years: f.comparable.length, effort_adjusted_index: f.index === null ? null : round(f.index, 1), northernmost_lat: north ? round(north.lat, 2) : null, ...st },
        caveats: [
          'One fish at a dive site or one stranded turtle can generate many records. The sample covers up to 50 recent reports.',
          'Higher counts in a fixed band do not establish a range shift. Intertidal reports may track diving or offshore survey effort poorly.',
          ...(topExcluded ? [`The best earlier year (${f.priorMaxYear}) had too little effort in this band to compare, so the effort index leaves it out.`] : []),
          ...(obs.some((o) => o.obscured) ? ['Records with hidden locations were left out of the northernmost latitude.'] : []),
          'The watch list is hand-picked. A species that is not on it cannot show up here.',
        ],
        checks: ['Count individuals: compare photos, dates and sites for the same animal.', 'Check GBIF museum and survey records, and drop absence rows: survey datasets such as PISCO list every species on every transect.', 'Find an agency, aquarium or research institute report of the warm water or the species.'],
        links: { query: webUrl({ ...RG, ...f.band.box, taxon_id: t.id, d1: f.now.d1, d2: f.now.d2 }), all_years: webUrl({ ...RG, ...f.band.box, taxon_id: t.id }) },
      }));
    }
    return leads;
  }

  // ---------- assembly ----------

  const name = (t) => (t.common ? `${t.common} (${t.name})` : t.name);

  function makeLead(ctx, p, detector, taxon, sample, x) {
    const evidence = sample && sample.quality === 'research' ? 1 : 0.7;
    const hook = (taxon && taxon.common ? 1 : 0.8) * (taxon && CHARISMATIC.has(taxon.iconic) ? 1.15 : 1);
    return {
      key: x.key || `${detector}:${taxon ? taxon.id : 'none'}:${p.id}`,
      detector, profile: p.id, area: p.label,
      area_weight: p.weight, ...(p.hotspot && { hotspot_sample: p.hotspot }),
      score: round(x.strength * evidence * hook * p.weight, 3),
      title: x.title, taxon, metrics: x.metrics,
      // Keep dates and logins available for aggregate observer-day statistics only.
      sample: sample?.obscured ? { ...sample, user: null, observed_on: null, created_on: null } : sample,
      caveats: x.caveats || [], checks: x.checks || [], links: x.links || {},
    };
  }

  function compatibleCredit(license, attribution) {
    if (license === 'cc0') return true;
    const credit = typeof attribution === 'string' ? attribution.trim() : '';
    const template = /^(?:Attribution not supplied by iNaturalist|no rights reserved|(?:(?:\(c\)|©)\s*)?,?\s*(?:some rights reserved\s*)?(?:(?:photo|sound) licensed\s+)?\(?cc[- ]by(?: 4\.0)?\)?)$/i;
    return license === 'cc-by' && Boolean(credit) && !template.test(credit);
  }

  function usableSound(s) {
    if (!s || s.hidden || !Number.isSafeInteger(s.id) || s.id <= 0
        || !s.file_content_type?.startsWith('audio/') || !compatibleCredit(s.license_code, s.attribution)) return false;
    try {
      return new URL(s.file_url).protocol === 'https:';
    } catch {
      return false;
    }
  }

  async function enrichSounds(ctx, leads) {
    const animals = leads.filter((l) => l.taxon && l.taxon.iconic && !['Plantae', 'Fungi', 'Chromista', 'Protozoa'].includes(l.taxon.iconic));
    for (const l of animals.slice(0, ctx.cfg.enrichSounds)) {
      try {
        const res = await ctx.c.get('/observations', { taxon_id: l.taxon.id, sounds: 'true', sound_license: 'cc0,cc-by', ...RG, per_page: 3, order_by: 'votes', order: 'desc' });
        const examples = [];
        for (const o of res.results || []) {
          const s = (o.sounds || []).find(usableSound);
          if (s) examples.push({
            observation: `https://www.inaturalist.org/observations/${o.id}`, sound_id: s.id,
            file: s.file_url, license: s.license_code, attribution: s.attribution,
            place: hiddenLocation(o) ? null : o.place_guess,
          });
        }
        l.sound_seeds = { matching_observations: res.total_results || 0, reusable_recordings: examples.length, examples };
      } catch (e) {
        if (e.throttled) throw e;
        if (e.budget) break;
      }
    }
  }

  // Videos should show the real organism. Prefer the lead's own photo when its
  // license allows reuse; otherwise find CC0/CC BY photos of the same taxon.
  async function enrichPhotos(ctx, leads) {
    for (const l of leads.filter((x) => x.taxon).slice(0, ctx.cfg.enrichPhotos)) {
      const own = Boolean(l.sample?.photo && compatibleCredit(l.sample.photo_license, l.sample.photo_attribution));
      try {
        const res = await ctx.c.get('/observations', { taxon_id: l.taxon.id, photo_license: 'cc0,cc-by', ...RG, per_page: 3, order_by: 'votes', order: 'desc' });
        l.photo_seeds = {
          own_photo_reusable: own,
          reusable_photos: res.total_results || 0,
          examples: (res.results || []).flatMap((o) => (o.photos || []).filter((ph) => !ph.hidden && ph.url && compatibleCredit(ph.license_code, ph.attribution)).slice(0, 1)
            .map((ph) => ({ observation: `https://www.inaturalist.org/observations/${o.id}`, photo_id: ph.id, url: (ph.url || '').replace('/square.', '/large.'), license: ph.license_code, attribution: ph.attribution, place: hiddenLocation(o) ? null : o.place_guess }))),
        };
      } catch (e) {
        if (e.throttled) throw e;
        if (e.budget) break;
      }
    }
  }

  const DETECTORS = {
    surge, off_season: (ctx, p) => offSeason(ctx, p, false),
    off_season_flowering: (ctx, p) => offSeason(ctx, p, true),
    first_for_area: firstForArea, die_off: dieOff, oddity, rare_record: rareRecord,
    latitude_creep: latitudeCreep,
  };

  async function run(options = {}, onLog = () => {}) {
    const cfg = { ...DEFAULTS, ...options };
    const th = { ...DEFAULTS.thresholds, ...(options.thresholds || {}) };
    const profiles = { ...PROFILES, ...(options.profileOverrides || {}) };
    const until = cfg.until || iso(Date.now());
    const log = (m) => onLog(`${new Date().toISOString().slice(11, 19)} ${m}`);
    const c = client(cfg, log);
    const cutoff = new Date(until).getTime() - cfg.cooldownDays * DAY;
    const recent = new Set((cfg.seen || []).filter((s) => new Date(s.date).getTime() >= cutoff).map((s) => s.key));
    const excluded = new Set((cfg.exclude || []).map(Number));
    const ctx = { c, cfg, th, until, log, skip: (id) => excluded.has(Number(id)) };
    const leads = [];
    const errors = [];
    const ran = [];
    // Run the optional sample last so it cannot crowd out Oregon or the coastal watch.
    const planned = [...cfg.profiles];
    if (cfg.rotateHotspot && planned.includes('world') && profiles.world?.rotateHotspot
        && !planned.some((pid) => profiles[pid]?.hotspot)) {
      planned.push(`hotspot-${dailyHotspot(until).id}`);
    }
    outer: for (const pid of planned) {
      const p = { id: pid, ...profiles[pid] };
      if (!profiles[pid]) { errors.push(`unknown profile ${pid}`); continue; }
      if (!cfg.profiles.includes(pid)) {
        c.reserve(Math.min(leads.length, cfg.enrichSounds) + Math.min(leads.length, cfg.enrichPhotos));
      }
      const only = cfg.detectors ? p.detectors.filter((d) => cfg.detectors.includes(d)) : p.detectors;
      for (const d of only) {
        log(`${pid}: ${d}`);
        try {
          const found = await DETECTORS[d](ctx, p);
          ran.push({ profile: pid, detector: d, leads: found.length, requests_after: c.used(),
            ...(p.hotspot && { hotspot_sample: p.hotspot }) });
          leads.push(...found);
        } catch (e) {
          errors.push(`${pid}/${d}: ${e.message}`);
          if (e.budget || e.throttled) break outer;
        }
      }
    }
    c.reserve(0);
    const byKey = new Map();
    for (const l of leads) if (!byKey.has(l.key) || byKey.get(l.key).score < l.score) byKey.set(l.key, l);
    const fresh = [...byKey.values()].filter((l) => !recent.has(l.key));
    const skipped = byKey.size - fresh.length;
    fresh.sort((a, b) => b.score - a.score);
    const top = fresh.slice(0, cfg.maxLeads);
    try { await enrichSounds(ctx, top); } catch (e) { errors.push(`sounds: ${e.message}`); }
    try { await enrichPhotos(ctx, top); } catch (e) { errors.push(`photos: ${e.message}`); }
    return {
      version: VERSION, generated_at: new Date().toISOString(), until,
      config: { profiles: planned, days: cfg.days, dieOffDays: cfg.dieOffDays, oddityDays: cfg.oddityDays, priorYears: cfg.priorYears, creepDays: cfg.creepDays, creepYears: cfg.creepYears, thresholds: th, oddityTerms: cfg.oddityTerms },
      requests_used: c.used(), ran, skipped_in_cooldown: skipped, errors, leads: top,
    };
  }

  function toMarkdown(r) {
    const L = [];
    L.push(`# Field scout · ${r.until}`, '');
    L.push(`Scout v${r.version}. ${r.leads.length} leads from ${r.ran.length} detector runs, ${r.requests_used} iNaturalist requests. ${r.skipped_in_cooldown} repeat leads skipped.`);
    if (r.errors.length) L.push('', `Errors: ${r.errors.join('; ')}`);
    L.push('', 'These are unverified leads. Each one needs the checks listed before it becomes a claim on screen or in a song.', '');
    r.leads.forEach((l, i) => {
      L.push(`## ${i + 1}. ${l.title}`, '');
      L.push(`Detector: ${l.detector} · Area: ${l.area} · Score: ${l.score}`);
      const hs = l.hotspot_sample;
      if (hs) L.push(`Local sample for [${hs.name}, Fig. 4 no. ${hs.id}](${hs.study_url}). Reading weight ×${l.area_weight}. Counts cover this search window only.`);
      if (l.sample) {
        const s = l.sample;
        const fields = [`Example: [observation ${s.id}](${s.url})`];
        if (s.observed_on) fields.push(`observed ${s.observed_on}`);
        if (s.created_on && s.created_on !== s.observed_on) fields.push(`uploaded ${s.created_on}`);
        fields.push(s.place, s.quality, s.obscured && 'obscured location');
        L.push(fields.filter(Boolean).join(' · '));
      }
      const m = { ...l.metrics };
      delete m.month_of_year;
      const show = (v) => (v && typeof v === 'object' ? Object.entries(v).map(([a, b]) => `${a}:${b}`).join(' ') : v);
      L.push(`Metrics: ${Object.entries(m).map(([k, v]) => `${k}=${show(v)}`).join(', ')}`);
      if (l.sample && l.sample.description) L.push(`Observer note: "${l.sample.description}"`);
      if (l.caveats.length) L.push(`Caveats: ${l.caveats.join(' ')}`);
      if (l.checks.length) L.push(`Checks: ${l.checks.join(' ')}`);
      const links = Object.entries(l.links).map(([k, v]) => `[${k}](${v})`);
      if (l.taxon && l.taxon.wiki) links.push(`[wikipedia](${l.taxon.wiki})`);
      if (links.length) L.push(`Links: ${links.join(' · ')}`);
      if (l.photo_seeds) {
        const ex = l.photo_seeds.examples.find((ph) => compatibleCredit(ph.license, ph.attribution));
        const own = l.sample?.photo && compatibleCredit(l.sample.photo_license, l.sample.photo_attribution);
        L.push(`Photo: ${own ? 'example photo has compatible license and credit information' : 'example photo needs a rights check'} · ${l.photo_seeds.reusable_photos} observations matched the CC0/CC BY filter${ex ? ` · e.g. [photo ${ex.photo_id}](${ex.observation}) ${ex.attribution || ''}` : ''}`);
      }
      if (l.sound_seeds) {
        // Earlier reports counted observations as sounds and did not check visibility.
        const seeds = l.sound_seeds;
        const matches = seeds.matching_observations ?? seeds.reusable_recordings;
        const ex = seeds.matching_observations != null && seeds.examples.find((s) => compatibleCredit(s.license, s.attribution));
        L.push(`Song seed: ${matches} observations matched the CC0/CC BY filter${ex ? ` · e.g. [sound ${ex.sound_id}](${ex.observation}) ${ex.license} ${ex.attribution || ''}` : ' · no checked example'}`);
      }
      L.push('');
    });
    return L.join('\n');
  }

  // ---------- browser and node entry points ----------

  // In a page, start() runs the scout in a Web Worker when the loader left the
  // source in globalThis.__inatScoutSource, because hidden pages throttle
  // timers to about once a minute. Otherwise it runs on the page itself.
  const state = { state: 'idle', log: [], result: null, error: null };
  const InatScout = {
    VERSION, PROFILES, DEFAULTS, dailyHotspot, run, toMarkdown,
    start(options = {}) {
      Object.assign(state, { state: 'running', log: [], result: null, error: null, started: Date.now(), mode: 'page' });
      const src = globalThis.__inatScoutSource;
      if (typeof window !== 'undefined' && typeof Worker === 'function' && typeof src === 'string') {
        const boot = `${src}\nonmessage = (e) => InatScout.run(e.data, (m) => postMessage({ log: m }))`
          + `.then((r) => postMessage({ done: r }), (err) => postMessage({ error: String(err) }));`;
        const w = new Worker(URL.createObjectURL(new Blob([boot], { type: 'text/javascript' })));
        w.onmessage = (e) => {
          if (e.data.log) state.log.push(e.data.log);
          if (e.data.done) { state.result = e.data.done; state.state = 'done'; w.terminate(); }
          if (e.data.error) { state.error = e.data.error; state.state = 'failed'; w.terminate(); }
        };
        w.onerror = (e) => { state.error = e.message || 'worker error'; state.state = 'failed'; };
        w.postMessage(options);
        state.mode = 'worker';
        return 'started in worker';
      }
      run(options, (m) => state.log.push(m))
        .then((r) => { state.result = r; state.state = 'done'; })
        .catch((e) => { state.error = String(e); state.state = 'failed'; });
      return 'started';
    },
    status() {
      return { state: state.state, mode: state.mode, seconds: state.started ? Math.round((Date.now() - state.started) / 1000) : 0, last: state.log.slice(-3), error: state.error, leads: state.result ? state.result.leads.length : null };
    },
    result: () => state.result,
    markdown: () => (state.result ? toMarkdown(state.result) : null),
  };
  globalThis.InatScout = InatScout;

  async function main() {
    const fs = await import('node:fs/promises');
    const path = await import('node:path');
    const args = process.argv.slice(2);
    const opt = {};
    for (let i = 0; i < args.length; i += 1) {
      const k = args[i].replace(/^--/, '');
      const v = args[i + 1] && !args[i + 1].startsWith('--') ? args[++i] : 'true';
      opt[k] = v;
    }
    if (opt.help) {
      console.log('Usage: node inat-scout.mjs [--profiles pnw,oregon,world,calcurrent or hotspot-1 through hotspot-49] [--no-hotspot] [--detectors a,b] [--until YYYY-MM-DD] [--days 8] [--budget 450] [--config FILE] [--out DIR] [--ledger FILE] [--exclude id,id]');
      return;
    }
    let options = {};
    if (opt.config) options = JSON.parse(await fs.readFile(opt.config, 'utf8'));
    if (opt.profiles) options.profiles = opt.profiles.split(',');
    if (opt['no-hotspot']) options.rotateHotspot = false;
    if (opt.detectors) options.detectors = opt.detectors.split(',');
    if (opt.until) options.until = opt.until;
    for (const k of ['days', 'budget', 'dieOffDays', 'oddityDays', 'priorYears', 'creepDays', 'creepYears', 'maxLeads']) if (opt[k]) options[k] = Number(opt[k]);
    if (opt.exclude) options.exclude = opt.exclude.split(',').map(Number);
    if (opt.ledger) {
      try {
        options.seen = (await fs.readFile(opt.ledger, 'utf8')).split('\n').filter(Boolean).map((l) => JSON.parse(l));
      } catch { options.seen = []; }
    }
    const r = await run(options, (m) => process.stderr.write(`${m}\n`));
    if (opt.out) {
      await fs.mkdir(opt.out, { recursive: true });
      await fs.writeFile(path.join(opt.out, 'leads.json'), `${JSON.stringify(r, null, 2)}\n`);
      await fs.writeFile(path.join(opt.out, 'LEADS.md'), toMarkdown(r));
      if (opt.ledger) {
        const lines = r.leads.map((l) => JSON.stringify({ key: l.key, date: r.until, score: l.score, title: l.title, status: 'new' }));
        if (lines.length) await fs.appendFile(opt.ledger, `${lines.join('\n')}\n`);
      }
      process.stderr.write(`wrote ${opt.out}\n`);
    } else {
      process.stdout.write(`${JSON.stringify(r, null, 2)}\n`);
    }
  }

  if (!isBrowser && typeof process !== 'undefined' && process.argv && /inat-scout\.mjs$/.test(process.argv[1] || '')) {
    main().catch((e) => { process.stderr.write(`${e.stack || e}\n`); process.exit(1); });
  }
})();
