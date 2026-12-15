"""Producer recommendations stay replayable, local and distinct from production evidence."""

from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import Mock, patch

from eprs.cli import main, parser
from eprs.patterns import make_pattern
from eprs.producer import _package_concept, brief, run
from eprs.system import PROJECT_ROOT
from eprs.vgpu import MOTIF_IDS, WORLD_IDS
from eprs.visuals import PALETTES, compile_prompt, render_visual, validate_spec, write_prompt_score


class ExplorationTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        (self.root / "config").mkdir()
        source = PROJECT_ROOT / "config/producer.json"
        shutil.copy(source, self.root / "config")
        self.runs = self.root / ".eprs-local/producer/runs"
        self.runs.mkdir(parents=True)
        probe = patch("eprs.exploration.doctor")
        self.tools = probe.start()
        self.addCleanup(probe.stop)
        self.available("python", "ffmpeg", "supercollider", "node", "vgpu", "remotion",
                       "soulx_singer", "ace_step", "pedalboard", "bioacoustic_python", "sonic_pi")

    def available(self, *tools):
        self.tools.return_value = {"tools": [{"id": t, "available": True} for t in tools]}

    def record(self, index, engine, *, stage="complete"):
        concept = {"engine": engine, "groove": "Laid back boom bap at 108 BPM",
                   "visual": "Archival photographs", "vocals": {"review": "private-evidence"}}
        row = {"key": str(index), "created_at": f"{index:02}", "stage": stage, "owner": "producer",
               "token": "owner-only", "events": [{"note": "internal-note"}], "concept": concept}
        (self.runs / f"{index}.json").write_text(json.dumps(row))

    def test_fresh_and_replay_via_cli(self):
        options = ["produce", "brief", "--root", str(self.root), "--key", "a", "--format", "short"]
        command = parser()
        with patch("eprs.exploration.secrets.randbits", side_effect=[0, 9]):
            first = run(command.parse_args(options))
            second = run(command.parse_args(options))
        if not isinstance(first, dict) or not isinstance(second, dict):
            self.fail("a producer brief must return an object")
        self.assertEqual(first["exploration"]["seed"], 0)
        self.assertEqual(first, run(command.parse_args([*options, "--seed", "0"])))
        self.assertNotEqual(first["candidate_lanes"], second["candidate_lanes"])
        self.assertEqual(list(self.runs.iterdir()), [])
        self.assertTrue(all(c.kwargs == {"include_versions": False} for c in self.tools.call_args_list))

    def test_recent_prose_aliases_count_once_per_run_and_never_expose_tokens(self):
        self.record(0, "BeatScript")
        for i in range(1, 13):
            self.record(i, "SuperCollider NRT with scsynth and a SoulX-Singer score")
        self.record(13, "BeatScript", stage="hold")
        packet = brief(self.root, "a", seed=8)
        counts = packet["exploration"]["recent_mentions"]
        self.assertEqual(counts["engine"]["physical-and-spectral"], 12)
        self.assertEqual(counts["engine"]["score-and-voice"], 12)
        self.assertEqual(counts["engine"]["compact-rhythm"], 0)
        self.assertEqual(counts["visual"]["archive"], 12)
        self.assertEqual(counts["groove"]["boom-bap"], 12)
        self.assertEqual(packet["exploration"]["recent_bpm"], {108: 12})
        args = ["produce", "status", "--root", str(self.root)]
        command = parser()
        summary = run(command.parse_args([*args, "--summary"]))
        self.assertEqual(summary[-1]["stage"], "hold")
        for private in ("owner-only", "private-evidence", "internal-note"):
            self.assertNotIn(private, json.dumps([summary, packet]))
        self.assertEqual(run(command.parse_args(args))[-1]["token"], "owner-only")

    def test_music_is_distinct_replayable_and_independent_of_other_choices(self):
        def draw(seed):
            packet = brief(self.root, "a", seed=seed, target="album")
            return [lane["sketch"] for lane in packet["candidate_lanes"]]

        sketches = draw(77)
        self.assertEqual(sketches, draw(77))
        self.assertEqual(set(sketches[0]["music"]), {"melody", "phrasing", "harmony", "ensemble", "bass"})
        draws = [draw(seed)[0]["music"] for seed in range(24)]
        for axis in sketches[0]["music"]:
            self.assertEqual(len({s["music"][axis]["id"] for s in sketches}), 3)
            self.assertGreater(len({s[axis]["id"] for s in draws}), 3)
            for s in sketches:
                self.assertTrue(s["music"][axis]["idea"])
        policy = self.root / "config/producer.json"
        legacy = json.loads(policy.read_text())
        legacy.pop("music")
        policy.write_text(json.dumps(legacy))
        for sketch in sketches:
            sketch.pop("music")
        self.assertEqual(draw(77), sketches)

    def test_music_counts_adopted_choices_over_alternatives_and_excludes_holds(self):
        for i in range(3):
            self.record(i, "sampler", stage="hold" if i == 2 else "complete")
            path = self.runs / f"{i}.json"
            row = json.loads(path.read_text())
            row["concept"].update(groove="Stop-time with walking bass vs octave pops and walking bass",
                                  composition="A two-register question", sound_world="Clarinet and walking upright with bass slides")
            if i:
                row["concept"]["music_choices"] = {"bass": "push-rest", "melody": "high-start"}
            path.write_text(json.dumps(row))
        counts = brief(self.root, "a", seed=2)["exploration"]["recent_mentions"]
        self.assertEqual(counts["bass"]["walk-in"], 1)
        self.assertEqual(counts["bass"]["octave-reply"], 1)
        self.assertEqual(counts["bass"]["push-rest"], 1)
        self.assertEqual(counts["bass"]["slide-home"], 1)
        self.assertEqual(counts["phrasing"]["stop-time"], 2)
        self.assertEqual(counts["melody"]["two-registers"], 1)
        self.assertEqual(counts["melody"]["high-start"], 1)
        self.assertEqual(counts["ensemble"]["small-combo"], 2)

    def test_final_choices_are_used_without_overwriting_other_concept_fields(self):
        original = {"music_choices": {"bass": "walk-in"}, "animal_audio": {"required": True}}
        (self.root / "code").mkdir()
        final = self.root / "code/concept-final.json"
        final.write_text(json.dumps({"music_choices": {"bass": "push-rest"},
                                     "animal_audio": {"required": False}}))
        packaged = _package_concept(self.root, original)
        self.assertEqual(packaged["music_choices"], {"bass": "push-rest"})
        self.assertEqual(original["music_choices"], {"bass": "walk-in"})
        self.assertTrue(packaged["animal_audio"]["required"])

    def test_quiet_capabilities_and_decision_mode(self):
        self.available("python", "ffmpeg", "sonic_pi")
        packet = brief(self.root, "a", "mid-roll", seed=0)
        self.assertEqual(packet["candidate_lanes"][0]["engine"], "jev")
        self.assertIn("--offline", packet["decision_routes"]["mid-roll"]["command"])
        skipped = packet["exploration"]["skipped"]
        self.assertIn("live-code", skipped)
        self.assertIn("physical-and-spectral", skipped)
        self.assertIn("shader", skipped)
        self.assertEqual({lane["engine"] for lane in packet["candidate_lanes"]},
                         {"jev", "sample-instrument", "beatscript"})
        self.available("python")
        bare = brief(self.root, "a", seed=1)
        for lane in bare["candidate_lanes"]:
            self.assertNotIn("visual", lane["sketch"])

    def test_material_choices_are_distinct_and_supported(self):
        for i in range(12):
            self.record(i, "Local SoulX score-conditioned vocal")
        choices = []
        forms = json.loads((self.root / "config/producer.json").read_text())["forms"]
        for seed in range(96):
            target = ("album", "short", "long")[seed % 3]
            lanes = brief(self.root, "a", target=target, seed=seed)["candidate_lanes"]
            choices.append(lanes[0]["engine"])
            self.assertEqual(len({lane["engine"] for lane in lanes}), 3)
            sketches = [lane["sketch"] for lane in lanes]
            self.assertEqual(len({s["groove"]["pattern"] for s in sketches}), 3)
            self.assertEqual(len({s["visual"]["id"] for s in sketches}), 3)
            self.assertEqual({s["form"] for s in sketches}, set(forms[target]))
            for sketch in sketches:
                picture, groove = sketch["visual"], sketch["groove"]
                self.assertEqual(picture["orientation"], "portrait" if target == "short" else "landscape")
                if picture["id"] == "shader":
                    score = compile_prompt("contrast", "test", picture["seed"])
                    validate_spec({**score, "world": picture["world"], "motif": picture["motif"]})
                make_pattern(groove["pattern"], tempo=groove["tempo"])
        self.assertGreater(len(set(choices)), 5)
        self.assertLess(choices.count("score-conditioned-singing"), choices.count("supercollider-nrt"))

    def test_exploratory_picture_varies_without_overriding_explicit_cues(self):
        scores = [validate_spec(compile_prompt("bird call", "Field", n, explore=True)) for n in range(32)]
        self.assertEqual({s["world"] for s in scores}, set(WORLD_IDS))
        self.assertNotIn("rare-signal-atlas", {s.get("motif") for s in scores})
        self.assertTrue(all(s.get("motif") in {None, *MOTIF_IDS} for s in scores))
        prompt = "slow cold portal with a bird call, no text"
        for seed in range(10):
            score = compile_prompt(prompt, "Field", seed, explore=True)
            self.assertEqual(score["world"], "portal")
            self.assertEqual(score["palette"], PALETTES["cold"])
            self.assertFalse(score["typography"]["show"])
            self.assertEqual(score["motion"]["speed"], 0.34)
        target = self.root / "score.json"
        args = parser().parse_args(["visual-prompt", "bird call", "--title", "Field", "--explore",
                                    "--out", str(target)])
        with patch("eprs.visuals.secrets.randbits", return_value=0):
            write_prompt_score(args.prompt, args.title, args.seed, args.out, explore=args.explore)
        self.assertEqual(json.loads(target.read_text()), scores[0])

    def test_portrait_reaches_the_remotion_canvas_before_draft_scaling(self):
        binary = self.root / "node_modules/.bin/remotion"
        binary.parent.mkdir(parents=True)
        binary.touch()
        score = write_prompt_score("ribbons", "Test", 12, self.root / "score.json")
        sound, film = self.root / "audio.wav", self.root / "film.mp4"
        sound.write_bytes(b"fixture audio")
        film.write_bytes(b"fixture video")
        with (
            patch("eprs.visuals.VISUALS_ROOT", self.root),
            patch("eprs.visuals.REPO_ROOT", self.root),
            patch("eprs.visuals._duration", return_value=1),
            patch("eprs.visuals._run_renderer", return_value=Mock(returncode=0)) as renderer,
            redirect_stdout(StringIO()),
        ):
            result = main(["visual-render", str(score), "--audio", str(sound), "--out", str(film),
                           "--orientation", "portrait"])
            preview = self.root / "preview.mp4"
            preview.touch()
            cached = next((self.root / "public/media").glob("*.wav"))
            cached.write_bytes(b"incomplete cached file")
            _, receipt = render_visual(score, sound, preview, seconds=0.5)
            self.assertEqual(cached.read_bytes(), sound.read_bytes())
        self.assertEqual(result, 0)
        command = renderer.call_args_list[0].args[0]
        self.assertTrue({"--width=1080", "--height=1920", "--scale=0.5"}.issubset(command))
        full = json.loads(film.with_suffix(".mp4.json").read_text())
        self.assertEqual(full["orientation"], "portrait")
        props = self.root / "build/visuals"
        self.assertEqual(json.loads((props / full["renderer_props"]).read_text())["durationInFrames"], 30)
        draft = json.loads(receipt.read_text())
        self.assertEqual(json.loads((props / draft["renderer_props"]).read_text())["durationInFrames"], 15)
