# amp-sanity changelog

## 2026-12-24: Rindu 2.2.1's changes, the expansion check, AMP_REFS, failed SPICE runs are no result

- **expansion (new check):** a sine climbing evenly from -60 to -2 dBFS; the output's steepest rise may not exceed the reference's (or 1 dB per dB, if more) by over 0.15. Spec: `expansion {"reference": {knob: value} or "linear", "grid", "contexts", "freqs", "random", "random_min"}`. "linear" is for an amp with no stage to take out: against itself, an amp that gates everywhere would pass. "clipper" is the same, or the steepest rise of a hard clipper at the input through the amp's own small-signal response at the same knobs, if that is more: with the bass and middle controls at 0 the fundamental is gone and the harmonics set the level, for any clipping amp. Proof: Rindu 2.2.0 fails 9 of 13 against "clipper", 2.2.1 0 of 13. spice_null's self-test: a {name} the netlist declares itself (.subckt params:, .param) is ngspice syntax, not an unfilled slot. Full self-test on e92de57: 1 failed (that false alarm), 0 not covered; expansion and spice_null self-tests rerun after it: 0 failed. Not declared: WARN [not covered], FAIL under --strict.
- **From Rindu:** end_steps on the END render's frames; fuzz silence predicted from the turned-down level knobs only, and an amp silent even at base is a fault; rates_all counts a 10 ms late render in the natural spread; touch's optional soft_thd_reference; onset cap_only grid points.
- **AMP_REFS:** the studio's references are read from the folder this variable names (web-recordings/, jfet-pre/, handoffs/, repos/). Unset or missing: [not covered], never PASS. The summary line counts them.
- **spice_null:** a run that exits with an error, aborts, stops short of its end or gives values that aren't finite raises; before, what it wrote was held to the end and measured.
- Not in this version: the uninstalled st_next18 line (still-render click reference, band-by-band roughness). Its Hanwell run took over three days; it waits until after the current releases.

## 2026-12-13: per-half Clip audibility on envelope amps; the halves watch (sha256 a0bbcfd6c420b3ea..., archived as work/suite_versions/amp_sanity_a0bbcfd6.py; the pre-fix build 0478434c archived beside it)

### Per-half Clip audibility on an accepted_envelope amp (a review ruling, 2026-12-12)
- **What changes:** clip_character's halves and clip_wide's kind change are judged at the shipped cap against the standard threshold, 1 − w (1 − audible_r).
- **What's gone:** the "audible at margin × hold-legal ceiling" comparison. The envelope is the ceiling.
- **Exemptions:** contexts on the envelope's inaudible allow-list (by name, or by the same knobs over fixed and base) are exempt. Every other inaudible half FAILs.
- **Applies to:** UH-20 only. Amps without accepted_envelope are unchanged.
- **Evidence:** envelope_aud_selftest 8/8, and 2/8 without the feature.

### The halves watch (approved in review, from Rindu's Volume)
- **New data row:** "<knob> halves: measured worst", for every knob the half rule judges. It carries the largest half share over the gated contexts, to 4 places.
- **Optional spec key** halves_watch {knob: {recorded, date}}:
  - FAIL when the measured worst rises more than 0.005 over the recorded value;
  - WARN when it falls more than 0.005 under it (a stale record).
- The 60 % rule, or the knob's override, stays the gate.
- **Evidence:** halves_watch_selftest 4/4, and 1/4 without the feature.

### Self-test fix (the gate found it; no check changed)
- **The gate run:** 0478434c's full --selftest reported 7 failures (25523 s). All 7 were in self-tests:
  - **quarters_strict, quarter_half_override and mono_netlist (6 failures):** these compare whole row lists or pick rows by knob name. The watch's new data rows entered those lists. They now leave the "halves: measured worst" rows out; halves_watch_selftest judges those.
  - **envelope_selftest (j) (1 failure):** provenance_module loaded the archived suite without registering it in sys.modules, so inspect couldn't read HoldSet's source. It registers the module now.
- **Re-run passes** after the fix (from the gate's st dir):
  - quarters_strict, quarter_half_override and mono_netlist: 0 failures;
  - envelope 11/11;
  - the other self-tests that load an archived suite: clip_plain 9/9, envelope_aud 8/8, lf_convergence 10/10, jubilee 10/10, halves_watch 4/4.
- **envelope_aud (h)** passes with 0478434c archived. Its provenance check now reads that release's own diff.
- The rest of the full --selftest passed in the gate run.

### Gate
- **clip_smoke identity:** rows bit-identical to ad923ae6's, from the same exports (Rindu t4 10/10, UH-20 cli_lawt 16/16).
- **UH-20 98b0e9b envelope smoke (information):** PASS 3 / WARN 2 / FAIL 4.
- jubilee_ref.json is unchanged.

## 2026-12-12: clip_character.accepted_envelope (a declared, provenanced regression guard that replaces rule c for that amp: UH-20 (c0)); clip_character.halves_guard (a plain Clip's halves exemption under a declared uniform guard: Rindu 2.2); clip_character keys validated (re-vendor `amp_sanity.py` ad923ae6; jubilee_ref.json unchanged)

### accepted_envelope (decided 2026-12-11; new deep-tier test clip_envelope)
**Why:** the owner accepted the UH-20's (c0) Clip knowing its misses. Rule c's per-context windows would FAIL settings he accepted, so Clip's character is held to one uniform band over the whole knob space at (c0)'s measured envelope. It stops the amp drifting worse than what he approved. Rule c is retired per amp, by declaration only, never globally.

**The declaration** (clip_character.accepted_envelope):
- **Bands:** pdl_mean_db [lo, hi], each_lu_max, mean_lu_max, soft_lu_max.
- **Audibility:** audibility {r_max, inaudible_allowed}.
- **Contexts:** {name: knobs}, laid over fixed and base as Amp.args does.
- **Optional:** di_seconds (8) and soft_db (-12).
- **Required, or the declaration FAILs:**
  - provenance {date YYYY-MM-DD, decision (the owner decision)};
  - distribution {quantiles_pct with the 0 and 100 % rows, pdl_mean_db, each_lu, mean_lu, soft_lu, R}.
- **Growth check:** each limit must contain its own measured extreme and stay within the rounding rule (the extreme ±0.05, rounded outward to 0.1; R rounded up to 0.01). A wider limit FAILs as envelope growth.
- **Refused:** unknown fields, and an envelope declared with clip_mode plain.

**What it judges, per context:** Clip 10 against Clip 0, on clip_character.loudness_dis (each DI's first 8 s; the soft pick is the first DI 12 dB down), at REC (cab on) and AMP (cab off).
- **pdl:** the DIs' mean pdl change at REC, inside the band.
- **Loudness:**
  - every DI's |loudness change| at both positions;
  - the DIs' |mean| at each position;
  - the soft pick at both positions.
- **R:** difference_R(Clip 0, Clip 10) on the first DI at REC, at most r_max.
- **Inaudible contexts:** inaudible means R over 1 − w (1 − audible_r). w is the clean weight from Clip 0's playing distortion (clip_hd_weight), measured at every context. Only allow-listed contexts may be inaudible.
- **Stale allow-list entries:** an allow-listed context that measures audible gets a WARN, "inaudible_allowed entry (stale)" (decided in review).
- **Summary row:** the measured 0/100 % against the declared distribution, and the inaudible list.

**What it replaces, for that amp only:**
- clip_character's per-context loudness / pdl hold windows;
- the hold set's rule-c check. HoldSet judges the envelope's bands at every Clip step, on the envelope's stimuli: each DI within each_lu_max, the soft picks within soft_lu_max, the mean within mean_lu_max, and the mean pdl inside the band.

**What stays in force:**
- clip_ceiling's stage cap;
- the envelope's own audibility allow-list;
- clip_character's audibility rows.

Hanwell and Rickhouse keep rule c.

**Reproduction** (work/envelope/repro_*): the UH-20 at fix05 98b0e9b (release uh20_cli, the same engine digest as ef99958), deep tier.
- **Result:** 0 failed of 110 checks; all 105 contexts PASS.
- **Per context, against the developer's measured (c0) rows:**
  - mean pdl: within 2.3e-6 dB;
  - each loudness: 2.8e-7 LU;
  - mean loudness: 1.6e-7 LU;
  - soft pick: 1.4e-9 LU;
  - R: 1.9e-8.
- **Inaudible contexts: 5, against the developer's 6.** "fresh 25" measures audible once its clean weight is measured: the developer used w = 1 on the fresh contexts. Measuring w can only remove inaudible verdicts, never add one. The request to the developer is to drop it from the list.

**Self-test envelope_selftest 11/11; 0/11 without the feature:**
- (a) the (c0)-shaped block passes;
- (b) a new inaudible context FAILs;
- (c) growth FAILs, and so does a limit under its own extreme;
- (d) missing provenance or distribution FAILs;
- (e) an unread clip_character key FAILs;
- (f) the hold set under the envelope: 2.5 LU passes (rule c fails it), 3.2 fails; +4 dB pdl passes, +5 fails;
- (g) rule c is off only with a valid envelope;
- (h) plain mode refused;
- (i) the reader end to end;
- (i2) the stale-entry WARN;
- (j) provenance against 2444b3dd.

### halves_guard (decided 2026-12-11, from Rindu's ruling)
**Why:** a plain Clip keeps the suite's written halves exemption only under a declared regression guard. Otherwise the exemption would silently become "no check".

**The declaration** (clip_character.halves_guard): {limit, minimax_worst, date, ruling, law?}.
- **Accepted only if:**
  - clip_mode is plain;
  - limit = minimax_worst + 0.01 within 1e-6 (wider: guard growth; narrower: refused);
  - the ruling is labelled "delegated", and the date is present;
  - the Clip is in quarter_knobs and of class gain, tone or sag;
  - the Clip is not also in quarter_half_max;
  - there are no unknown fields.
- **A refused guard** FAILs its declaration row, and the Clip gets the generic 60 % half rule.

**The effect:** at every quarters context, Clip's half limit becomes the uniform limit. It uses the same measure as every knob (for class gain, the gain composite PDL + onset) and the same quarter_half_min_db gate.
- Each row names its context and both halves, tagged "[Clip halves guard DATE, delegated: minimax worst X + 1 point]".
- **A "Clip halves guard: measured worst" row** (decided in review) gives the suite's measured worst to 4 places, with its context and halves, against the declared minimax_worst.
  - It WARNs when they differ by more than half a point.
  - It reports [not covered] when no context passes the gate.
  - Declare minimax_worst from this row.
- **Without a guard,** a plain Clip gets the generic 60 % rule.

**Self-test halves_guard_selftest 7/7:**
- (a) no guard: 60 % FAIL;
- (b) the guard at the worst + 0.5 point: every context passes, tagged;
- (c) 2 points under: FAIL, naming the half;
- (d) nine declaration errors refused, a good one accepted;
- (d2) a refused guard: the declaration FAIL plus the generic rule;
- (e) the key validator reads it;
- (f) the measured-worst row: equal PASSes, 3 points off WARNs.

Without the feature: 1/7 (only (a), the no-guard baseline, passes; work/envelope/selftest_hg_without.log).

### clip_character keys
Any clip_character key the suite doesn't read now FAILs ("clip_character keys"), unless it starts with "_" or ends with "_note". It used to be ignored silently. Every current spec passes: Hanwell, Hanwell-LM, Rindu, Rickhouse, and the UH-20 at 98b0e9b.

**Gate:**
- **Full --selftest:** 0 failed (work/envelope/selftest_full_new.log, 8.6 h).
- **clip_smoke identity** (from the exports a087f40e's gate used: Rindu t4 on the c9c3b2b spec, UH-20 cli_lawt on the 1f4e7d0 spec): rows identical to 2444b3dd's, 10/10 and 16/16.
- **Information** (smoke_uh20_98b0e9b): the UH-20 at 98b0e9b with the envelope declared and the release cli gives PASS 3, WARN 2, FAIL 4. Under the envelope its hold-legal ceiling rises, and clip_character's audibility rows (still in force) FAIL at low gain, high gain and crunch: "Clip 0 -> 5 / 5 -> 10 not audible ... audible at margin x hold-legal ceiling but not at the shipped cap". clip_wide crunch, treble 0 FAILs the same way. These are verdicts under the ruling as written. Whether an envelope amp's per-half audibility should defer to the envelope's own allow-list is put to review.

**Users:**
- **UH-20:** your 98b0e9b block is read as committed; drop "fresh 25" from inaudible_allowed.
- **Rindu:** declare clip_character.halves_guard on the final build, from the measured-worst row.
- **Everyone:** rename any clip_character key the suite doesn't read, or make it a note.

## 2026-12-11: lf_convergence (data only: a regression guard, the shipping engine against its 32x build under 40 Hz and in the breathing); clip_mode "plain" (a plain clipper judged as an ordinary knob; the Jubilee declaration at the top level); provenance checks judge their own release (re-vendor `amp_sanity.py` 2444b3dd; jubilee_ref.json unchanged)

### lf_convergence (data only; quick, full and deep tiers; not in the ci tier)
**What it is:** a regression guard.
- It confirms that each shipping engine's sub-40 Hz content and breathing match its 32x build at hot settings, with about 5x margin under its 1 dB flag.
- It does not discriminate a known-bad case: even Rickhouse at 1x stays under 0.7 dB at the output (below). Read its rows as "still converged", not as a measure of how good an oversampling factor is.

**Why** (from Rickhouse 722ebb7): convergence compares shipping with 32x only from 50 Hz up, on whole-render averages at moderate drive. A sub-20 Hz bias shift, which changes how an amp breathes and blocks under hard playing, would not show there.

**The check:**
- **Renders:** each engine renders its own 32x build (spec cli_32x or --cli32). A host-rate 4x is no reference, because the engines hold their internal rate.
- **Settings:** every knob at 10 (also with Clip 0), the hot corners, the lead / hot contexts, the clip_character contexts at Clip 0 and 10, and the Sag "supply" contexts at Sag 10. The quick tier runs the first 2.
- **Output:** the Line output (post_note_infra.line). Without it, cab off with a [not covered] WARN.
- **Stimuli:**
  - a chug (a chord every 0.5 s, 8 times);
  - the same chug after 0.5 s of real silence;
  - the post_note_infra note and chord;
  - each loudness DI's loudest 8 s.
- **Metrics:** all over the frames within 20 dB of the loudest.
  - 0-20 Hz and 20-40 Hz rms re playing.
  - The breathing: the 60 Hz - 8 kHz envelope (50 ms), its largest |difference| after the median is taken out.
- **Floor guard** (the review ruling): a band more than 45 dB under the playing in both engines is reported ("below -45 dB re playing in both, not flagged") but never flagged.
- **Outcomes:**
  - Over 1 dB: a WARN, tagged data only.
  - No 32x build: [not covered] (WARN; FAIL under --strict).

**An artifact found and fixed before the cut** (the Hanwell developer; confirmed by UH-20's):
- **The cause:** scipy's sosfiltfilt pads with an odd extension and starts from steady-state initial conditions. A render that starts mid-attack (the chug at sample 0, a DI cut mid-playing) therefore got a large LF step at its edges, sized by its first few samples.
- **Why it looked like an engine defect:** those samples differ slightly between oversampling builds, because their resampler cascades differ. The step dominated 0-20 Hz and shrank with the oversampling factor, which looked like first-order non-convergence.
- **What it caused in the first calibration (now withdrawn):**
  - Hanwell's flags (up to 3.9 dB on a real DI, 13 dB on the chug);
  - UH-20's 20-40 Hz chug flags (up to 1.41 dB);
  - Rickhouse 1x's hot-corner flag (+1.25 dB).
- **The fix:** every render is zero-padded by 1 s on both sides before the zero-phase filters (LFC["pad_s"]), and trimmed after.
- **The silent-onset check:** the chug after real silence is kept as a stimulus, so true silent onsets are covered too. It agrees with the padded chug within 0.01 dB everywhere.

**Calibration** (work/lf_convergence/recal_pad/), largest band difference / largest breathing:
- **Rickhouse surrogate (f65c733) at CP_OS 1, against CP_OS 16:**
  - hot corner: 0.69 / 0.25 dB (J pair at 4x); 0.24 / 0.13 dB (J at 1x, the pre-722ebb7 path);
  - lead: 0.21 / 0.05 dB;
  - Sag: 0.45 / 0.09 dB.
- **Rickhouse shipping CP_OS 4:** <= 0.03 / 0.02 dB.
- **Shipping 8x against 32x, full tier:**
  - UH-20 6e40879: 0.10 / 0.31 dB;
  - Rindu c9c3b2b: 0.22 / 0.23 dB;
  - Hanwell ab503d0: 0.22 / 0.10 dB.
  - No flags. The largest difference below the guard is 0.64 dB.
- **Why it doesn't separate Rickhouse 1x from 4x:** 722ebb7's halving of the sub-20 Hz bias shift came mostly from its model fixes (Q2 as a circuit, the J pair's curve over +-15 V), not from the sampling rate. At HEAD, the g4a node at 1x matches 16x within 0.5 dB.
- **The breathing doesn't carry an oversampling effect through the output coupling:** Rickhouse 1x reaches only 0.25 dB, under the shipping engines' own 0.31 dB. It stays data only, and there is no bias probe (review).

**Self-test lfc_selftest 10/10:**
- (a) identical engines;
- (b) the bias halved: flagged;
- (c) blocking 4x faster: the breathing flagged;
- (d) 5 %: PASS;
- (e) no 32x build: [not covered];
- (f) no line output: WARN;
- (g) provenance: against a087f40e, only main and jubilee_selftest changed;
- (h) the guard: a 6 dB difference below -45 dB, not flagged;
- (i) the same at -30 dB: flagged;
- (j) the edge: two renders that start mid-attack and differ only in their first 32 samples don't flag.

Without the padding, (j) FAILs at 10.8 dB. Without the guard, (h) FAILs.

### clip_mode "plain" (decided 2026-12-11)
**Why:** Rindu 2.2 goes back to 2.1.1's plain Clip, a passive LED-string clipper on a reverse-log pot. The owner's no-controller ruling makes the character hold unbuildable there.

**The declaration:** spec `"clip_mode"` is "character" (the default, unchanged) or "plain". Any other value FAILs and is judged as character.

**What plain changes:**
- **The declaration check:** every Clip knob must be in an explicit quarter_knobs list (FAIL otherwise), so the knobs-clearly-audible checks judge it. clip_margin, a hold set and clip_ceiling are not required, so there is no [not covered] WARN. Declaring any of them (top level, under clip_character or under clip_ceiling) FAILs, because nothing would read them.
- **Skipped checks:** clip_character's loudness / apparent-distortion hold rows, clip_wide and clip_ceiling are skipped with one row each: "plain clipper, not a character knob".
- **Judged as an ordinary knob** (approved in review):
  - its declared knob_class is used, so one must be declared (quarters_spec_rows);
  - the quarters and switch_dead use the standard measure, not clip_character's R measure or its clean skip;
  - range_cc keeps its range_knobs entry;
  - touch is no longer gated at Clip 0, so touch rows and presets at Clip > 0 are judged as set ("a plain clipper has no excuse at its own settings").
- **clip_character can stay** for its knob, contexts and loudness DIs.

**The Jubilee declaration moves to the top level:** `"jubilee"`, with the same fields plus optional knob, contexts ([{name, knobs}]) and steps. A plain Clip without clip_character can therefore declare it.
- clip_character.jubilee is still read (its fields only). Declaring both places is refused.
- A spec with a Clip knob and neither declaration now gets the [not covered] WARN (FAIL under --strict). Before, a knob named clip without clip_character was skipped silently.
- The row is still the whole-amp vs Jubilee-stage context. The stage-vs-stage comparison stays in work/jubilee_ref/jubilee_ref.py.

**Self-test clip_plain_selftest 9/9:**
- (a) plain with Clip in quarter_knobs passes the declaration check with no [not covered] row, also under --strict, and renders nothing;
- (b) plain without Clip in quarter_knobs (listed without it, or no list) FAILs;
- (c) character without margin and hold set: WARN, FAIL under --strict;
- (d) plain with character declarations FAILs, each named;
- (e) an unknown clip_mode FAILs;
- (f) the ordinary-knob behaviour (knob_class, range, touch companions);
- (g) clip_wide: the note only;
- (h) the Jubilee declaration cases;
- (i) provenance against a017216e.

With a017216e's functions swapped in, it gets 1/9 (only (c) passes).

### provenance_module
The "against the previous suite: only these functions changed" checks used to break on every later cut. jubilee_selftest (h) FAILed in 2acaffe9 only because lf_convergence added a TEST.
- They now judge the archived release that introduced them: the earliest work/suite_versions archive containing their marker, or the running suite while none does.
  - jubilee (h): a087f40e against 68c2a21c.
  - lfc (g): a017216e against a087f40e.
  - plain (i): 2444b3dd against a017216e.
- a017216e (lf_convergence alone, with this fix) is archived as an intermediate and was never installed.

**Evidence:**
- Self-tests from both sides: work/cut_2444b3dd/selftest_three.log, work/lf_convergence/cut_a017216e/selftest_jub_lfc_{new,2acaffe9}.log (2acaffe9: jubilee (h) FAIL).
- Full --selftest: a087f40e 0 failed (selftest_full_a087f40e.log, 7.3 h); 2444b3dd 0 failed (work/cut_2444b3dd/selftest_full_new.log, 8.0 h, under load from the developers' runs).

**Gate:**
- clip_smoke on Rindu t4 (c9c3b2b): rows identical to a087f40e's gate (10 of 10: PASS 2, WARN 7, FAIL 1, as before; smoke_rindu_base.json; the binary kept at work/binaries/rindu_cli_t4).
- clip_smoke on UH-20 cli_lawt: rows identical to a087f40e's gate (16 of 16: PASS 2, WARN 4, FAIL 10, as before; smoke_uh20_base.json, the 1f4e7d0 spec from the 6e40879 export). Both identity smokes ran on the specs that gate used (work/cut_2444b3dd/*_export), since both trees moved under the gate; the smokes on the moved specs (Rindu 7c6880a, UH-20 98b0e9b) are information only (smoke_rindu.json, smoke_uh20.json).
- Rindu's plain spec (v2.2 at 7c6880a, committed, a clean tree; build/rindu_cli), --only fresh,clip_character,clip_wide,jubilee_ceiling and clip_smoke: 0 failed of 14 checks (smoke_rindu_plain.log; clip_smoke is not applicable to a plain spec: it has no character contexts to search).

**Users:**
- **lf_convergence:** declare cli_32x and post_note_infra.line.
- **A plain Clip:** clip_mode "plain", Clip in quarter_knobs with a knob_class, no clip_margin / hold set / clip_ceiling.
- **Jubilee:** declare it at the top level (clip_character.jubilee still works).

## 2026-12-10: jubilee_ceiling framing (every row: "whole amp vs Jubilee stage: context only, not like for like"); stale_binaries expands ~ (re-vendor `amp_sanity.py` a087f40e; jubilee_ref.json unchanged, a3690d6a; no verdict changes)
**Why** (decided 2026-12-10): jubilee_ceiling sets the whole amp's numbers (cab off, every stage after its clipper included) beside the Jubilee's clipper stage at V2A's grid, and two developers read that as like for like:
- Hanwell: the whole-amp view showed +30-50 dB HF over the Jubilee; stage against stage on real DIs (work/jubilee_ref/results/hanwell_stage.md) the HF is about equal. The difference came from the stages after the clipper.
- UH-20 used the whole-amp rows as a hard LP constraint, binding even at Clip 0.

**Changes:**
- **The label:** every jubilee_ceiling data row and the summary say "whole amp vs Jubilee stage: context only, not like for like" (JUB_FRAMING) in the text, and carry it as data["comparison"]; the text also says "not a target or a constraint". The block comment and the tool's README (work/jubilee_ref/README.md, `amp` mode) say the same, with the Hanwell example.
- **Where like for like lives:** stated, not added. The stage-against-stage comparison (the amp's clip node against the Jubilee's t, its stage output against g, at the spec's input_v_per_fs) is work/jubilee_ref/jubilee_ref.py stage with the amp's netlist hook; it is not in the suite, which renders an amp's CLI and has no clip node to probe. Every row names it, also as data["like_for_like"].
- **stale_binaries:** spice_null.engine.cli (and any extra CLI) has ~ expanded, as Amp already does for cli and cli32. A "~/..." engine.cli used to read as "missing", a false FAIL (no spec has one: UH-20's is build/uh20_cli_os1).
- **Also (not the suite):** work/jubilee_ref/common.py spec_dis() expands ~ in the DI paths it returns and accepts the suite's {"path"} loudness_dis entries (they crashed it); jubilee_ref.py's full-DI read expands ~. Applied after the Hanwell chain4 run finished; test fails before, passes after (work/jubilee_review/spec_dis_fix/).
- The suite's own DI and reference loading was checked for the same bug: every read (load_real_di for loudness_dis, switch_in, the hold set and onset_duck; noise_line, clip_real_di, alias_music, pristine refs_dir, measured JSONs, _file_sha256, cli and cli32) already expands ~.

**Evidence** (work/jubilee_review/cut_a087f40e/):
- Self-tests: jubilee 10/10 and stale 3/3 (selftest_new.log). With 68c2a21c's t_jubilee_ceiling and stale_binaries swapped in, (j) (rows unlabelled, data["comparison"] None), (h) and the ~ case FAIL (selftest_without.log, stale_without.log).
- (h) now checks against 68c2a21c: the same TESTS, and the only functions whose source changed are t_jubilee_ceiling, stale_binaries and the two self-tests.
- Gate: clip_smoke on Rindu t4 (v2.2 c9c3b2b) PASS, 10 rows identical to 68c2a21c's; on UH-20 cli_lawt PASS, 16 rows identical to 68c2a21c's (the spec now at 1f4e7d0, which only adds clip_character.jubilee).

**Users:** nothing to change in a spec. Developers: read jubilee_ceiling as context; take design decisions about the clipper from jubilee_ref.py stage through your netlist hook.

## 2026-12-10: clip_character.jubilee_ceiling (data only: each Clip step against the Silver Jubilee 2555's lead clipper, at equal distortion) (re-vendor `amp_sanity.py` 68c2a21c and the new `jubilee_ref.json` a3690d6a; no limits, nothing changes for a spec that doesn't declare it except one [not covered] WARN)
**Why** (decided 2026-12-10): the owner suspects Clip drives LED clipping "higher than it goes on the silver jubilee", into a specific clipped kind of distortion that gets uncomfortable at the top. No check compared an amp's Clip with the circuit it's named after, and pdl alone can't tell a kind of distortion from an amount.

**Review of the Jubilee reference tool** (work/jubilee_ref/, a separate Hanwell pass), done independently from drawing 2555 STD issue 3, 6-6-88 (work/jubilee_review/my_schematic_reading.txt, lead_clip.png):
- **Lead clipper:** V1B -> C20 22n -> R7 220k / R29 47k -> node T: LED3+D1+D2 up (about 2.9 V), D3+LED2 down (about 2.35 V), C21, VR8 220k Lead Master -> R11 47k -> V2A grid. My reading and the tool's agree in lead mode; the rhythm-mode readings differ (not used here).
- **C21** is illegible on the drawing; the tool assumes 1n and sweeps 0.47-10 nF. Fair.
- **Findings sent to the developer** (fixed there): its stage mode compared the amp's stage output with node T (should be clip <-> T, output <-> G); its stimuli took 1 FS as 1 V (Hanwell: 1.6 V); conduction share saturates at 96-98 % from Gain 3, so overdrive dB is the measure that discriminates; the LED model is soft (below).
- **LED model audit**, against the Vishay TLHR5400 red GaAsP-on-GaP datasheet (rev. 2.7, 25-Jan-2024, Fig. 5: 1.50 V at 1 mA, 1.76 at 10 mA, 1.90 at 20 mA; fit N 2, IS 2.5e-16, RS 12 ohm; https://www.vishay.com/docs/83012/tlhr540x_tlhy540x.pdf):
  - LEDRED (IS 93.1p, N 3.63, RS 42m) gives 1.09 / 1.52 / 1.80 V at 10 uA / 1 mA / 20 mA and 0.216 V per decade (the datasheet: about 0.12): a soft knee, a fidelity finding. It's in Hanwell 1.4 (diodes.lib, design.py; engine JUB_UP_NVT 0.18778), Rindu 2.2 (ledNvtU 0.1878), the Rickhouse netlist (models.lib) and the reference tool.
  - Rindu 2.1.1's lumped strings are within 0.21 V of TLHR-built strings: OK.
  - UH-20: N 2 at 1.8 V at 10 mA, no RS: 1.44 / 1.68 / 1.84 V, about 0.17 V high per LED.
  - At the Jubilee the choice barely matters: the reference carries both models; pdl within about 1, crest within 0.15 dB, matched Gain within 0.4.
- **The Jubilee itself** goes lopsided at Gain 9-10 with a hot input (asymmetry 2-3.3 dB, even share up to +4 dB, crest 2.1-2.3 dB), from V1B saturation and C20's bias shift, and its pdl is non-monotone at the extremes; the matcher takes the lowest Gain that reaches a pdl.

**jubilee_ref.json** (vendored next to amp_sanity.py; work/jubilee_review/make_ref.py on the tool's jubilee_front, tool shas in its provenance): lead mode, Rhythm Clip off, Lead Master 5, C21 1n, B+ 280 V; Gain 0-10 in steps of 1; six sines (110/220/440 Hz x 0.05/0.15 V peak); rows at V2A's grid (judged) and node T; LED variants led_n3.63 and led_tlhr5400.

**clip_character.jubilee_ceiling** (full and quick tiers; not in the ci tier):
- **Declaration:** clip_character.jubilee {"input_v_per_fs": volts (0.05-20) + "_input_v_per_fs_note", optional "strings_v": [pos, neg] + "_strings_v_note"}. Without it: [not covered] (WARN; FAIL under --strict). A refused declaration (no note, out of range, bad strings, unread field) or an unreadable reference FAILs.
- **Stimuli:** the six sines at the declared volts, through the whole amp, cab off, 1 s, measured 0.4-1.0 s, at each clip_character context and Clip step (quick 0/5/10; full the declared steps plus 0/5/10).
- **Metrics:** pdl (re the -40 dB copy x 100), crest, HF (3-20 kHz harmonics re H1), H2-H15, asymmetry |20 log10(max / -min)| and even-order share.
- **Matched** to the Jubilee's V2A-grid row at equal pdl (the lowest Gain), else "beyond the Jubilee". Every row is PASS, tagged "[data only, not a limit ...]", with all six sines in row["data"], plus a summary row.
- **Evidence** (work/jubilee_review/):
  - Self-test jubilee_selftest 9/9 (selftest_jub.log): (a) a symmetric soft Clip matched, asymmetry 0; (b) a lopsided Clip (0.48 / 2.74 V) shows asymmetry and even share over the reference's at equal pdl; (c) beyond the reference still PASS, data only; (d) polarity-free; (e) no declaration: [not covered]; (f) refusals; (g) an unreadable, provenance-less or short reference FAILs; (h) every other check's source identical to a12b4ce0's; (i) the vendored reference validates.
  - Hanwell clip-analog (build/hanwell_cli, input_v_per_fs 1.6, strings 2.74 / 0.48 V), full tier, 0 FAIL (hanwell_jub_demo.log): Clip never exceeds the Jubilee in pdl (Clip 2.5-10 = Jubilee Gain 1.0-2.4); at equal pdl it differs in kind: HF -47 to -15 dB vs -90 to -70, crest up to 7.9 vs 2.7 dB, asymmetry up to 7.4 vs 0.4 dB, even share +3 to +10 vs -16 to -9 dB, growing with Clip and Gain.
  - **Gate (cut_68c2a21c/):** jubilee self-test 9/9 from the installed copy (selftest_installed.log; (h) against a12b4ce0). clip_smoke on UH-20 cli_lawt (spec c5464bb) PASS, 16 rows identical to a12b4ce0's. clip_smoke on Rindu t4 PASS, 10 rows. They differ from a12b4ce0's gate run because the Rindu 2.2 working copy moved from the 2.3 Clip work tree back to v2.2 c9c3b2b at 23:37 on Dec 9 (no clip_margin or hold set now: two [not covered] WARNs, and three FAILs became [inert at the ceiling] WARNs). a12b4ce0 rerun on c9c3b2b gives the same 10 rows exactly (rerun_a12b4ce0_rindu_c9c3b2b/), so the suite changed nothing.
- **Users:** every developer declares clip_character.jubilee.input_v_per_fs (with a note naming the engine constant), optionally strings_v.

## 2026-12-10: knob_jumps.netlist_ref (a declared knob-jump burst judged against the amp's own netlist) (re-vendor `amp_sanity.py` a12b4ce0; nothing changes for a spec that doesn't declare it)
**Why** (the review rulings, 2026-12-09): Hanwell's Feedback 10 -> 0 jump at clean M9.5 burst where the circuit's own LM3886 grazes its rail clamp. A faithful engine can't pass the generic click rule there, and an exemption by setting is not allowed. A circuit that really clicks needs the click judged against the netlist instead.

**knob_jumps.netlist_ref** {"provenance": {"netlist_commit", "script"}, "tol_db" (default 2, cap 3), "tol_ms" (default 3, cap 5), "jumps": {"<knob> <from> -> <to> / <context> / <stimulus>": {"<input offset dB>": {"nmr_db": number or null, "t_s", "level_db"}}}}:
- **Offsets:** each offset is rendered at input x 10^(dB/20), every channel. The keys are dB, not factors.
  - Optional per offset: "input_factor", checked against the dB key within 5e-4 relative, so a factor key ("0.99", "1") is refused.
  - Diagnostics only: "over_steady_db", "verdict", "top".
  - Any other field, per offset or at netlist_ref's top, is refused.
- **Burst (kj_burst):** among walk_hf_clicks' frames over the steady bound by more than walk_hf_steady_margin_db, the one with the largest click_nmr > 0. nmr <= 0 is no burst, on both sides (the Hanwell developer's proposal, the review ruling), consistent with walk_click_problems.
- **Judgment:**
  - A declared jump is judged only on the netlist match at every offset: the engine burst within tol_db in nmr and tol_ms in time.
  - A null offset needs the engine's burst at most tol_db.
  - A jump null at every offset is taken out of the declared path. It is judged by the generic rules (stricter, since they allow no audible burst), with an informational netlist_ref row.
  - Matched rows are tagged "[netlist reference, ±tol_db dB / ±tol_ms ms; netlist <commit>, <script>]".
- **[not covered]:** a jump without "0" or an offset on either side is [not covered] (WARN; FAIL under --strict) and is judged generically.
- **Refusals:** missing provenance, a tolerance over its cap, an unknown context or stimulus, a bad key, from/to that aren't the knob's ends, identical values in two contexts (reuse), factor keys, unread fields. Any refusal FAILs the netlist_ref row, and every jump is judged generically.
- **Evidence** (work/2026-12-09_kj/):
  - Self-test kj_netlist_selftest 10/10, on a mock whose feedback 10 -> 0 at clean M9.5 bursts at +12 ms over a clamp edge:
    - (a) undeclared FAILs;
    - (b) the netlist's own values at -1 %, 0 and +1 % PASS, tagged;
    - (c) an edge 2 % lower bursts at -1 % where the netlist has none: FAIL;
    - (d) 6 ms late FAILs;
    - (e) 3 dB off FAILs;
    - (f) no offset below nominal: [not covered], generic;
    - (g) 10 refusals;
    - (h) rows bit-identical to d0a15b5a without the field;
    - (i) diagnostic fields accepted;
    - (j) nmr <= 0 reads as null, and an all-null jump is judged generically with a note.
  - Gate (cut_a12b4ce0/): knob_jumps, walk_steady, knob_lag and kj_netlist self-tests 0 failed.
  - clip_smoke on Rindu t4 PASS: 8 rows identical in status and detail to d0a15b5a's.
  - clip_smoke on UH-20 cli_lawt PASS, with the spec at c5464bb: the hold set renamed to the cab_switch positions, so the hold-set rows are back. They are identical to 1c8c8767's except for the position names ("cab" -> "REC (analog cab)").
- **Users:** Hanwell's Feedback jump passes generically after its engine fidelity fixes (b2680f9), so Hanwell doesn't declare it. The feature stays for a circuit that really clicks.

## 2026-12-09: post_note_infra (a new check: post-note infrasonics at the Line output); clip_calib.ear_delta (an ear-calibrated Clip pdl target) (re-vendor `amp_sanity.py` d0a15b5a)
**Why** (the review rulings, 2026-12-09):
- **post_note_infra:** Rickhouse's SPICE showed a 10-20 Hz swing at the speaker after every note, -10 to -13 dB re the playing and 0.4-2.9 V peak: a driver stage whose supply rode the sagging rails. On a mock of that mechanism, no check caught it.
  - speaker_dc and stability passed even a -8.6 dB swing. speaker_dc's 100 ms moving mean nulls 10-20 Hz, its excursion limit is the playing's own, and its sub-20 Hz rule fires only on growth or a long sustain; stability looks at 2.5-3 s with the cab on.
  - pump failed it only on the onset transient.
- **ear_delta:** the owner's blind A/B on Hanwell 1.4's B1 Clip found the pdl metric isn't the ear at some gains. Clip 10 must sit at an offset to sound as distorted as Clip 0.

**post_note_infra** (full tier; not in the ci tier):
- **Declaration:** the spec declares the Line output, post_note_infra.line: "cab_off" or {knob: value}.
  - Hanwell and Rindu: cab_off is cabmode 0 (Line). UH-20: cab_off is output 1.
  - Without it: [not covered] (WARN; FAIL under --strict).
- **Stimuli:** 1 s idle, then a low E pluck or the speaker_dc E5 chord for 1 s, then 3 s of silence.
  - The judged stop is a palm mute: the last 40 ms under exp(-t / 10 ms).
  - A 10 ms linear fade is a WARN-only diagnostic.
- **Settings:** the contexts, hot corners and presets, plus random settings (quick 6, full 24, deep 120), effects off, every channel.
- **Measure:** a zero-phase 4th-order 20 Hz low-pass, then rms in 100 ms windows hopped 50 ms, from the stop + 0.1 s.
- **Size rule:** the post-stop peak must stay under max(the note's playing rms + margin_db, max(idle sub-20 Hz, floor_dbfs) + 6 dB).
  - margin_db defaults to -30 dB re the playing rms; floor_dbfs (-90) is only the lower clamp, for near-silent playing.
  - Calibration (full tier), worst faithful values: UH-20 -37.7, Hanwell spk4 -37.9, Rindu t4 -48.8 dB re playing. That's 7.7 dB under the default; the -21 dB Rickhouse mock FAILs by 9 dB and the -13 dB mock by 17.
  - Overrides only with _margin_note / _floor_note, at most default + 6 (margin -24).
- **Decay rule:** no half-cycle (between zero crossings of the low-passed signal) from the stop + 0.1 s may be more than 1 dB over the largest before it, ignoring anything within 3 dB of the floor.
  - Why half-cycles: the ruled window form (no window more than 1 dB over the running minimum) FAILed 44 of 144 UH-20 renders. Each was a faithful coupling tail crossing zero once, whose second lobe, 46 dB under the first, rises 13 dB out of the crossing's dip.
  - Ruled in review 2026-12-09.
- **Optional netlist_ref:** {"provenance": {"netlist_commit", "script"}, "tol_db" (0, 0.5], "rows": {"<setting> / <note|chord>": [dBFS per channel]}}. A row matching the amp's own netlist within tol is excused. Identical rows are refused (no reuse).
- **Evidence** (work/2026-12-09_infra/):
  - Self-test post_infra_selftest 12/12. The -13 and -21 dB rail mocks FAIL. A clean amp, a hiss floor, a coupling step and a slow coupling pair that crosses zero PASS (the old window rule gave that pair a 7 dB "rise"). Also covered: a swell 1 s after the stop FAILs; no declaration; refusals; a noted override, tagged; the netlist excuse; the clamp.
  - Engines, full tier: Hanwell 22 / 0 / 0, Rindu 34 / 0 / 0, UH-20 26 / 0 / 0 (PASS / WARN / FAIL), the 10 ms diagnostic clean on all three (ver_*.log, cal_*.json).
  - Rickhouse through the developer's ngspice queue on exported commits (rh_stimuli.npz, rh_judge.py): the pre-fix netlist 128f64e FAILs all four renders (settings A defaults and B Sag/Master/Gain/Treble/Bass 10, Clip 0; note and chord): -16 to -21 dB re playing, the speaker swinging up to +16 dBV. The post-fix b846c2a PASSes at A (-62 dB chord, -75 dB note). b846c2a B's first renders stalled at 0.89 s (a 9-digit-time ngspice stall in the developer's tools, since fixed) and were not judged (rh_judge_all8.log). Rerendered 2026-12-10 on the same export (same circuit as A, LEDRED; abstol 1e-9 instead of A's 1e-10, equivalent within 0.0006 dB, residual -65 dB at the defaults and -62.9 dB at the hot corner): b846c2a B FAILs both, note -24.1 and chord -17.9 dB re playing (limit -30), a single slow lobe after the stop (sub-20 Hz 1.1 / 2.2 V rms at +0.1 s, about 30 dB down by +1 s), the speaker swinging +17 / +21 dBV. So the fix holds at the defaults but not at Gain/Master/Sag 10; the stage driving the speaker also peaks at +30.3 V at the attack, 3.5 V over its 26.85 V idle rail, still unexplained (rh_b846c2a_B2/rh_judge_B2.log, rh_B2_detail.log). The verdicts agree with the SPICE: the check catches the circuit's post-note swing wherever the netlist has it. Diagnosed by the developer: upstream asymmetric clipping leaves a slow offset that the saturated driver pair turns into a duty-cycle shift, stored in the driver coupling caps (a 1.5 Hz corner) and delivered by the LM3886 as a 1-3 Hz lobe; the +30.3 V "over-rail" peak was resample_poly ringing in the export's 192 -> 48 kHz decimation (raw po max 25.31 V, under vps 25.50 V), not the circuit. Fix confirmed (2026-12-10, Rickhouse e393ef3 on its local design branch: DRV Cc 100 n -> 10 n, Cout 4.7 u -> 0.47 u, corners 15.9 / 15.4 Hz; TLHR5400 netlist, house solver options): all 8 renders PASS (rh_e393ef3_drv16/rh_judge_drv16.log): hot corner note -57.0 and chord -43.9 dB re playing (were -24.1 / -17.9), Gain 10 + Bass 10 -73.3 / -68.2, Sag 10 alone -84.4 / -80.4, defaults -84.4 / -80.4. (Sag 10 alone differs from the defaults by -65 dB rms, the solver floor: noted to the developer as a knob-audibility question, not this check's.) Rickhouse's netlist sets no gmin (ngspice's 1e-12 default)

**clip_character.clip_calib.ear_delta** [{"gain", "delta_db", "provenance": {"date", "trials" (a positive integer), "di", "test_id"}}], with optional clip_calib.ear_delta_scale:
- **What changes:** at a context whose gain knob (clip_character.gain_knob) is within the declared range, Clip v is judged against Clip 0's pdl + delta(gain) × share(v), not Clip 0's pdl. This applies in:
  - clip_character's pdl window (synthetic and real DIs);
  - clip_wide's pdl hold (mean and per stimulus);
  - the declared hold set (each stimulus and the mean), so the ceiling search judges the same hold.
- **Interpolation:** delta by PCHIP over the declared gains, so no overshoot. Two points are linear; one point applies at that gain only. Outside the declared range, the generic rule applies unchanged.
- **Units:** delta_db is in pdl dB. The developer converts an ear hold offset (PSE) to pdl at that hold.
- **Share over the Clip travel:** v / 10 by default. ear_delta_scale {"from": a} gives max(0, v - a) / (10 - a); for B1, {"from": 5}. Or {"positions": {"0": 0, ..., "10": 1}}: non-decreasing, linear between the listed positions.
- **Sanity cap:** at most 6 dB between adjacent declared gains.
- **Refusals:** a declaration missing provenance, with trials < 1, a gain twice, a gain outside 0-10, or a bad scale is refused. The declaration row FAILs and the generic hold applies.
- **Tags:** rows show "[ear delta X dB at gain G: ...]" and the hold texts say "re the ear delta".
- **Without the field:** rows are bit-identical.
- **Evidence:** self-test ear_delta_selftest 7/7.
  - Declarations: accepted and refused.
  - Interpolation: linear, PCHIP monotone, none outside the range.
  - Shares: from 5 and positions.
  - Hold set: +4 dB FAILs undeclared, PASSes with +4, FAILs with +2.5; Clip 5 is judged against its share.
  - clip_wide on a Gain-6-only mock: FAILs undeclared, PASSes with its measured delta (tagged), FAILs 1.5 dB off; Gain 8 untagged.
  - clip_character's window on the same mock: FAILs undeclared, holds with the delta, FAILs 2.5 dB off.
  - Bit-identity of clip_wide's rows and 50 hold-set verdicts against 1c8c8767.
  - Hanwell B1's points (Gains 3 / 4.5 / 6 / 8; none at 10, where Clip 10 never sounds equal) will be checked on its engine when its spec declares them.

**Both:** the affected self-tests pass (cut_d0a15b5a/st.log, TOTAL failed 0). clip_smoke passes on Rindu t4 (7538 s; all 8 rows identical in status to 1c8c8767's) and the UH-20 cli_lawt (1317 s). On the UH-20 the hold-set rows are replaced by a refused clip_ceiling.hold_set row ([not covered]: positions 'cab' / 'cab off' unknown): the UH-20 spec gained a cab_switch (REC / AMP) in 180fc81 during the run, and 1c8c8767 refuses that spec the same way (checked with hold_set_cfg on both spec versions, cut_d0a15b5a/uh20_*.json); every other UH-20 row is identical in status and detail.

## 2026-12-09: a monotone netlist-reference mode for tone quarters (quarter_monotone_netlist) (re-vendor `amp_sanity.py` 1c8c8767; nothing changes for a spec that doesn't declare it)
**Why** (the review rulings, 2026-12-09): Hanwell's Presence reverses at 5-8 kHz over 0-2.5. That's the circuit's own response: the netlist gives the same quarter changes within 0.04 dB. The generic monotone rule FAILed it with no way to tell a faithful reversal from an engine bug.

**quarter_monotone_netlist** {"provenance": {"netlist_commit", "script"}, "tol_db" (0, 0.5], "quantity": "shape", "bands_hz": [the 22 shape bands, 62.5 Hz-8 kHz, within 1 %], "knobs": {knob: {"direction": "up" | "down" (optional), "contexts": {quarters context: {"0", "2.5", "5", "7.5", "10": [22 dB] or {"shape_db": [22]}}}}}}:
- **The quantity:** the plain level-normalised third-octave shape (shape_of without the masking), less its mean. The engine's is measured on the same render.
- **A reversal is excused** (tagged "excused (the circuit's own)") only when the engine's plain-shape change over that quarter matches the netlist's within tol_db. A reversal with no matching value FAILs, printing "no matching netlist value" and both values.
- **The main band:**
  - **Peak:** with a declared direction, the core band moving furthest that way over 0-10. Without one, the core's largest change either way.
  - **Neighbours:** the peak's contiguous neighbours whose |change| is at least max(peak − 3 dB, peak / 2).
  - **Rule:** every band of the main band must move the intended way over 0-10, so a band inside it going the other way FAILs. With a declared direction and no core band moving that way, the row FAILs.
  - The direction matters for level-matched tilts: Hanwell's Presence's largest 0-10 change is its bass falling (-4.5 dB at 79 Hz). Declared up, its main band is 1-8 kHz (630 Hz-8 kHz at M9.5).
- **Information only:** the largest engine-vs-netlist difference over the core across every quarter. It's not gated: the M9.5 contexts' upper quarters differ by up to 0.9 dB at 8 kHz because of power-stage distortion the AC netlist doesn't model (option (a), agreed with the Hanwell netlist work).
- **Refused declarations** FAIL the declaration row, and the knob falls back to the generic rule. Refusals:
  - no provenance;
  - tol_db over 0.5;
  - a quantity other than "shape";
  - bands that aren't the shape bands;
  - a non-tone or unknown knob;
  - an unknown context;
  - a missing quarter value;
  - a short array;
  - two contexts with identical arrays (no reuse).
- **Missing knob or context:** a knob or context without values is judged by the generic rule.
- **Without the field:** rows are bit-identical to d1826dee (self-test (a) compares them).

**Evidence** (work/2026-12-09_mono/):
- **Self-tests:** mono_netlist_selftest 8/8 (mono_selftest_final.log), cases (a)-(h):
  - (a) undeclared: FAILs, bit-identical to d1826dee;
  - (b) a matching netlist: PASSes, excused and tagged, with the treble as the main band;
  - (c) one value 0.4 dB off: FAILs;
  - (d) two reversals with one mismatched: only that one FAILs;
  - (e) a matching reversal inside the main band: excused;
  - (f) a declared direction no core band moves: FAILs;
  - (g) ten refusals;
  - (h) mono_main_band on Hanwell's measured Presence: declared up gives 1-8 kHz, undeclared gives the bass, and a -6 dB band between +5.4 and +6.0 inside the main band FAILs.
- **Other affected self-tests:** 0 failed (st_aff.log): quarters_strict, quarters_extra, clip_halves, clip_half_rule, clip_desc_cont, quarter_half_override.
- **Real amp:** Hanwell's Presence on spk4 (cf734bf spec, --only quarters, full tier): 6/6 PASS, 0 failed of 13 (hw_pres_q.log). Every 5-8 kHz reversal matched the netlist within 0.00-0.04 dB.
- **clip_smoke:** PASS on Rindu t4 (8315 s) and the UH-20 cli_lawt (2931 s) (smoke_*.json).
- **What was gated:** the chain ran on 8e383018. The cut is that file plus the corrected self-test (h) case only (tested_8e383018_to_cut_1c8c8767.diff). The (h) case moved from a -5 dB to a -6 dB band, because by |change| a -5 dB band is not a neighbour of that peak.
- **The tolerance:** review ruling: tol cap 0.5; Hanwell declares 0.25.

## 2026-12-09: a per-knob, reference-derived half limit (quarter_half_max); a netlist-reference mode for pump_fx's wet gain (pump_fx.netlist_ref) (re-vendor `amp_sanity.py` d1826dee; nothing changes for a spec that declares neither)
**Why** (the review rulings, 2026-12-09):
- Hanwell's Gain is pinned to the AC30 / Plexi / Recto gain-map waypoints. The reference itself puts 83.1-83.7 % of the gain composite in 0-5, so the global 0.60 half limit failed the reference's own law.
- Hanwell's pump_fx wet-gain FAILs (+1.44 / +1.51 dB on channel 2) are its circuit's behaviour. The netlist with the shipping DSP gives the same values within 0.06 dB, with the two channels moving in opposite directions: the plate's L/R differ and both power sections share the sagging supply.

**quarter_half_max** {knob: limit}:
- **Precedence:** a per-knob override of LIMITS["quarter_half_max"] (0.60), which stays the fallback.
- **Note required:** an override is accepted only with a non-empty `_quarter_half_max_note` holding the derivation.
- **What stops the run:** before any render, main exits non-zero on:
  - a missing note;
  - a limit outside [0.5, 0.95] (0.95 is the ruled cap) or a NaN limit;
  - an unknown knob;
  - a knob the half rule doesn't judge (only gain, tone and sag are judged).
  t_quarters raises on the same errors.
- **Visible in every report:** an overridden row prints "(limit 86.7% [ref-derived 0.867])" on its half line and "max 86.7% [ref-derived 0.867]" when bunched.
- **Unchanged:** every other quarters rule (the 1 dB quarter floor, distinct halves). A row with no override is bit-identical to 39e9725c.

**pump_fx.netlist_ref** {"provenance": {"netlist_commit", "script"}, "tol_db" (0, 0.5], "rows": {row name: [{"at": {grid knob: value}, "level": "hard" | "medium", "db": [one per channel, L then R]}]}}:
- **Row names:** the wet-gain row names without ": wet gain", e.g. "base + echo 5, reverb 5".
- **A row passes** when both hold:
  - every declared point and channel matches the engine within tol_db;
  - every other grid point, level and channel over the generic pump_db (1.0 dB) has its own declared value.
- **Missing values:** a wet-gain row without references is [not covered] (WARN; FAIL under --strict) and is judged on the generic limit.
- **Refused declarations:** the declaration row FAILs and every row falls back to the generic limit, for any of:
  - no provenance;
  - tol_db missing or over 0.5;
  - an unknown row;
  - a point off the grid, or the Sag 0 reference point itself;
  - a bad level;
  - a duplicate point;
  - one row's list identical to another's (no reuse: the base row's values may not stand in for gain 10 or clip 10).
- **Grid:** references at points not on a tier's grid are listed as skipped. A row with none left fails.
- **Output:** each reference row prints the engine value, the netlist value, the difference and the window.
- **Unchanged:** an amp without netlist_ref is bit-identical to 39e9725c.

**Evidence on d1826dee:**
- **New self-tests:**
  - quarter_half_override_selftest (5 cases): the override is honoured while another knob stays on 0.60; the note is required (main exits before any render); the cap, bounds and class are enforced; the fallback is bit-identical to 39e9725c.
  - pump_netlist_selftest (6 cases): a match within 0.25 dB PASSes; 0.4 dB off FAILs; a point over the limit with no value FAILs; a row with no references is WARN / --strict FAIL and generic; 9 refused declarations; the fallback is bit-identical.
  - Both pass with 0 failed.
- **Affected self-tests:** pump_fx, quarters_strict, quarters_extra, clip_halves, clip_half_rule, clip_desc_cont: 0 failed.
- **Real Hanwell quarters** (the spk build, the Hanwell-side spec_gainq.json, Gain 0.867): all six Gain rows PASS, 83 % in 0-5, tagged "(limit 86.7% [ref-derived 0.867])". This is the same verdict as the Hanwell-side patched run.
- **Real Hanwell pump_fx** (the spk build; only the base row declared, at Sag 10 / Master 10 hard, with the reviewed pf_real values [-1.07, +1.43]):
  - base PASSes: engine -1.15 / +1.44, window 0.56-1.56 s;
  - gain 10 and clip 10 are [not covered] WARN and generic: gain 10 FAILs at +1.51, clip 10 PASSes at +0.99.
- **clip_smoke:**
  - Rindu t4: PASS, 129 min (busy machine). Rows PASS 2 / WARN 2 / FAIL 4, as on 39e9725c; the ceiling search ran at 3 contexts.
  - UH-20 cli_lawt (pinned law): PASS, 42 min. Rows PASS 2 / WARN 4 / FAIL 10, as on 39e9725c.

## 2026-12-08: the declared hold set at the shipped cap is a gate; its pdl window from the context's own gain knob (re-vendor `amp_sanity.py`; clip_wide role contexts may declare gain_knob)
**Why** (the review ruling): 99209810 reported "the declared set fails at the shipped cap" as an ungated WARN, and only where an
audibility row triggered the ceiling search. Past the full limit, the shipped Clip breaks the design's own hold contract.
**The rule** (clip_character and clip_wide, at EVERY context, with a declared hold set): t = the largest |value| / its unscaled limit
over the set's judged rules at the shipped cap (NaN = over). t > 1: FAIL "<ctx>: hold set at the shipped cap" (a release
blocker), naming the worst row; t in (t_max, 1]: WARN "[within t_max margin]"; t <= t_max: no row. Under pdl_rule "mean" each
stimulus's own pdl is information and doesn't set t.
**The window** (the review ruling, from the UH-20 developer): HoldSet took the pdl window from hold_set.gain_knob at every context. The
design procedures (the UH-20's certc / calib3) take it from the context's own gain knob: on a Drive context the Volume window fell
to the 0.2 floor and t read 2.7x high (fitrand 05: 3.310 against certc's 1.210). Now the context's gain knob (clip_character's
context gain_knob; clip_wide's role context gain_knob, then wide_gain_knobs, then clip_character's), else hold_set.gain_knob.
Rindu: no context declares a gain knob other than volume (its set's, and poscap's), so nothing changes there.
**Self-test:** clip_pdlrule_selftest adds the bands on the judge (t 0.5 no row, 0.95 WARN, 1.2 FAIL, NaN FAIL at t_max 0.9; at
t_max 1, 0.95 no row and 1.2 FAIL; under "mean" the DI mean sets t, not a DI's own pdl); clip_holdset_selftest adds (S), clip_wide
mocks with the held note +0.5 / +0.95 / +1.2 LU at Clip 10 as shipped: no row / WARN at every context / FAIL at every context.
clip_hs_gainknob_selftest (new): a mock whose Drive sets the distortion: a Drive context gets a Drive window (1.65 dB, t 0.47);
undeclared it falls back to the set's Volume (the floor, t 3.90); clip_wide's lead context declares drive and gets it, crunch falls back.
**The crash (99209810, all three Rindu finalists, ~35 min in):** t_clip_character's margin step named its audibility-key set `ch`,
the held chord measure() renders: every clip_character context after the first margin step rendered a set (a 0-d array). Renamed
`chh`. clip_holdset_selftest's mocks now have two clip_character contexts, so the second runs after the first's margin step.
**New gate, `clip_smoke.py`** (the review ruling: every cut touching the Clip path must pass it): clip_character and clip_wide end to
end through the real renderer on 2-3 chosen contexts; PASS = no exception, a verdict row at every chosen context, the ceiling search
run in --need-ceiling contexts. The amp's own rows are reported, not gated.
**Evidence on 39e9725c:**
- clip_smoke Rindu (rindu_cli_t4; between, edge, crunch; clip_wide first 2; need-ceiling 2): PASS, 83 min; the ceiling search ran
  at all 3 clip_character contexts (between and edge, where 99209810 crashed); rows PASS 2 / WARN 2 / FAIL 4 (the amp's).
- clip_smoke UH-20 (the developer's cli_lawt pinned at the all-hot law point; low gain, high gain (Drive 8.876), crunch): PASS, 33 min;
  rows PASS 2 / WARN 4 / FAIL 10 (the pinned law isn't the shipped one at these contexts: the rows aren't a verdict on the amp).
- UH-20 agreement, the real fails() path against certc: fitrand 05 1.2097 vs 1.2097 (the Volume fallback 3.3100); all hot 0.6943
  vs 0.6942. Both within 0.001.
- Self-tests: clip_pdlrule, clip_decl, clip_hs_gainknob, clip_holdset, clip_ceiling, clip_wide_soft, clip_wide: 0 failed.

## 2026-12-07: the hold-legal ceiling under the amp's declared hold set, judged at clip_margin x the ceiling; a Clip knob must declare both (re-vendor `amp_sanity.py`; spec: `clip_margin` and `hold_set` / `clip_hold_set` under clip_ceiling or clip_character; new `--strict`)
**Why** (the review rulings, from Rindu's 14 FAILs on be21b4c5, r25/logs/clipaud_c4.json and r25/clipfit/rowlimit.py):
- **The bug:** the suite's hold-legal ceiling for "crunch (volume 6.41, master 9), master 3" was clip_lift t 0.742 (c 3.36), but Rindu's
  cap procedure (r25 poscap.py) stops at c 2.35 there: the held C#3 at Mic (classic). Measured on the current build (Clip 5 / 10,
  LU against Clip 0): c 2.35 +0.53 / +0.90, c 3.36 +0.72 / +0.97. The suite's own hold judged that note against the full 1 LU, the
  procedure against 0.9 of it (t <= 0.9); the procedure also judges Clip 5 (c/2), Line through its bright band, pdl at Cab and SM57,
  and the mean pdl. The ceiling now applies the procedure's own set, read from the spec.
- **The margin:** the shipped cap is designed to sit at clip_margin x the hold limit (Rindu 0.85: rowlimit's 0.85 x maxc), so it
  holds on unseen inputs. Demanding audibility at the full ceiling contradicted it.

**The rules** (clip_character and clip_wide, every amp):
- **Absolute caps:** the ceiling is bisected up the ray 'arg' at s x the clip_ceiling caps, from 0 (Clip does nothing) to 0.05 of a
  cap, as the procedure searches c from 0. margin x ceiling is then a cap whatever the shipped form (a taper is the renderer's
  own). New guard: 'arg' at the full ceiling must reproduce the shipped form's own argument there (the lift at t 1), 1e-6 of peak.
- **Legal at s** = the check's own hold passes AND the declared hold set passes (`HoldSet`, `hold_set_cfg`):
  - stimuli (`dis`, `held_notes`, `held_chord`, `soft_picks`), di_seconds 8, soft_picks_db -12;
  - clip_steps [5, 10] against Clip 0 at the same context and position;
  - every cab_switch position (or cab / cab off); loudness_band per position (Butterworth high/low-pass);
  - each stimulus's loudness within max_lu; pdl at pdl_positions within max(W, pdl_floor_db); the stimuli's mean pdl within
    max(mean W, pdl_mean_floor_db); W the one-gain-unit window at Clip 0 at that position; soft picks loudness only (pdl_skip);
  - every limit times limit_frac (Rindu 0.9); a NaN measure fails.
  - `pdl_rule` (the review ruling, for the UH-20's rule c): "both" (default: each stimulus's pdl and the mean; Rindu unchanged),
    "per_stimulus", or "mean" (only the mean over `pdl_mean_over`, default ["dis"]; each stimulus's pdl is information, shown at
    the shipped cap as "<row>: hold set at the shipped cap (information)"). A NaN DI fails through the mean.
- **Audibility** (a rule failing at the shipped cap, the hold passing there):
  - audible at margin x ceiling: FAIL "audible at margin x hold-legal ceiling but not at the shipped cap";
  - audible only between margin x ceiling and the ceiling: WARN "[within the design margin]";
  - inert at the ceiling: WARN "[inert at the ceiling]" (unchanged);
  - R printed at the shipped cap, at margin x ceiling and at the ceiling; the hold that binds above the ceiling is named.
- **Reported:** where the hold set fails at the shipped cap itself, a WARN "<row>: hold set at the shipped cap" (the developer's
  certification is the gate; review may rule it gating).
- **Undeclared** (the review ruling: an amp must not pass the margin rule by leaving the field out): any spec with a Clip knob
  (clip_character's knob, or a knob named clip) without clip_margin and a hold set (clip_ceiling or clip_character) gets a
  "clip_margin + hold set" [not covered] row naming what's missing: a WARN, and a FAIL under the new `--strict`. It fires with
  or without a clip_ceiling, and from t_clip_character for a knob named clip without clip_character. Where it applies, the
  ceiling still runs strict: margin 1 (the full ceiling) and the check's own hold. A malformed field is a [not covered] FAIL and
  nothing is waived.

- **Placement:** clip_ceiling.clip_margin / clip_ceiling.hold_set, or clip_character.clip_margin / clip_character.hold_set /
  clip_character.clip_hold_set (be21b4c5 read every clip_ceiling key as a cap; both keys are now excluded there). `t_max` is
  accepted for limit_frac. A field the suite doesn't read is a [not covered] FAIL (a prose rule must not be silently dropped).
- **Monotonicity:** the bisection assumes legality is monotone in the cap. The c/2 step makes it so where one stimulus's t rises
  and falls back (Rindu s4242 0: the held C#3's Line loudness t 0.90 at c 2.0, 0.89 at c 4.0: cap 4.0 fails at its c/2).

**Spec (Rindu, declared by its developer under clip_character, verbatim):**
`"clip_margin": 0.85, "clip_hold_set": {"stimuli": ["dis", "held_notes", "held_chord", "soft_picks"], "di_seconds": 8, "soft_picks_db": -12, "clip_steps": [5, 10], "positions": ["Line", "Cab", "Mic (classic)", "Mic (SM57)"], "max_lu": 1.0, "loudness_band": {"Line": {"highpass": [60, 2], "lowpass": [8000, 4]}}, "pdl_positions": ["Cab", "Mic (classic)", "Mic (SM57)"], "pdl_floor_db": 0.4, "pdl_mean_floor_db": 0.2, "pdl_skip": ["soft_picks"], "gain_knob": "volume", "t_max": 0.9}`

**Self-test** (`clip_holdset_selftest`, new; mocks whose Clip switches a strong allpass in once Clip x cap reaches 0.5; shipped cap 0):

| Case | Result | Without the change |
|---|---|---|
| (H) a held note's level rises 0.95 dB x min(1, m/0.3): under each check's own 1 LU, over the procedure's 0.9 from cap 0.284 | ceiling 0.2812 (the held note named as the bind), inert there and at 0.85 x: WARN [inert at the ceiling], 5/5 rows | the old set's ceiling 1.0: FAIL, 5/5 rows (not caught) |
| (M) +3 dB once m > 0.55: audible at the ceiling 0.5312, not at 0.85 x = 0.4516 | WARN [within the design margin], 5/5; R at the cap, at margin x ceiling and at the ceiling printed | (judged at the ceiling) FAIL |
| (M) the same with no margin (1, its own [not covered] WARN) / margin 0.95 (0.505) | FAIL "audible at margin x hold-legal ceiling", 5/5 each | |
| (V) Rindu's set normalises; the same under clip_character with t_max reads the same; unknown stimulus / position / field, a prose set, margin 1.2, limit_frac 0: errors | PASS | |

`clip_decl_selftest` (new): a knob named clip with nothing declared, and clip_character with nothing declared: WARN, FAIL under
--strict; a margin without a hold set: the row names the hold set; declared under either key, or no Clip knob: no row (on 11a73e9a
the first two gave no row: the gap).

`clip_pdlrule_selftest` (new): one DI +0.8 dB over a 0.5 limit, the DI mean +0.3: "mean" passes it (DI a as information),
"per_stimulus" and "both" fail it; a DI mean over its limit and a NaN DI fail "mean"; the default matches a frozen copy of the
pre-pdl_rule judging on 300 random sets (300/300 identical); a bad rule or stimulus name is an error.

`clip_ceiling_selftest` (updated texts; no margin declared = 1, so its cases are judged at the full ceiling as before): all 9 PASS.

Only t_clip_character and t_clip_wide change (and --strict): runs of every other check on be21b4c5 stand.

**Evidence:** the full `--selftest` on 1fdb4657: 277 PASS, 2 FAIL. Both FAILs were in clip_wide_soft_selftest: it counted the new
declaration row as one of its own (its mock declares no margin). The fix is a one-line filter in that self-test, and only that line
differs between 1fdb4657 and 99209810: clip_wide_soft_selftest re-run on 99209810, 0 failed.

## 2026-12-07: pump_fx with effects in = the dry contour against Sag 0, plus a wet-gain rule (re-vendor `amp_sanity.py`; no spec change)
**Why** (the review rulings, 2026-12-06, from Rindu's 22u reservoir): pump_fx (effects in) took each render's rise above its own
running minimum from 150 ms, less Sag 0's. Rindu's 22u engine failed it at 1.27 dB, but it doesn't pump.
- **The diagnosis**, on the frozen 22u build at the failing context (V6.41, Master 10, Sag 10, medium flat, channel 2):
  - the dry (time effects bypassed) falls from -19.07 to -20.24 to -20.51 dB by 0.6 s, then holds;
  - its contour against Sag 0 rises only 0.035 dB.
- **What the old rule read:** the echo (380 ms) and the reverb repeat the unsagged attack over a sustain that sagged 1.5 dB more.
  The hardware does exactly this. The full-mix contour rises 2.04 dB there (echo alone 1.12, reverb alone 1.39, chorus 0.04).
  So the full-mix contour review first proposed would have failed it too.

**The rules** (the effects-off rows are unchanged; pump_db 1.0 and the 100 ms windows are unchanged):
- **1. Dry gate:** the time effects (fx_knobs not in fx_pre) bypassed. delta = the Sag N momentary level less Sag 0's (the grid's
  first value). Its rise above its own running minimum, from the start (no 150 ms skip: a droop of any length is covered), must
  stay within pump_db.
- **2. Wet gain:** the full-mix / dry level ratio at Sag N less at Sag 0, its mean over a 1 s window (`PUMP_WET_WIN_S`), may not
  rise past pump_db. This catches effects whose gain or feedback rides the rail.
  - The window starts once the dry contour has settled (within 0.25 dB of its final value) AND the effects' own response to the
    pick attack has fallen 20 dB under its peak (`attack_wet_time`: (full - dry) with the attack less without it, on the Sag 0
    render).
  - The chord is held longer when the window needs it, up to 12 s (`PUMP_WET_MAX_S`).
  - Past 12 s the row is "<row>: wet gain [not covered]" (WARN), never a PASS.
- **Information rows:** "<row>: full mix (information)" carries the old rule, the full-mix contour, and the effects' own rise.

**Self-test** (`pump_fx_selftest`, new, 0 failed; a mock with post echo and post reverb, Sag 0/5/10):

| Case | New | Old rule |
|---|---|---|
| A dip that swells back on the dry | dry gate FAIL (2.60 dB) | FAIL |
| A monotone slow sag through a 380 ms echo (7 repeats) / a 4 s reverb | PASS, PASS | PASS |
| A monotone slow sag through a single 380 ms slapback (4 dB, 200 ms sag) | PASS | false FAIL (1.62 dB at 0.38 s) |
| A wet gain riding the rail (+6 dB as it sags) | wet gain FAIL (+1.94), dry PASS | FAIL |
| A 24 s reverb | held 10 s, window 8.63-9.63 s, PASS | no wet rule |
| A 90 s reverb | [not covered] WARN, no FAIL | nothing reported |

On the old code the self-test shows 3 failures (no wet-gain rule, no [not covered], the slapback's false FAIL).

## 2026-12-06: Clip audibility judged at the hold-legal ceiling (spec `clip_ceiling`); rates_all bands only over the threshold in quiet (re-vendor `amp_sanity.py`)
**1. clip_ceiling** (the review rulings, 2026-12-06: a measured criterion, not a named list).
- **The problem:** Rindu's developer found Clip audibility FAILs at contexts where Clip stays inert even with its travel pushed past
  the certified cap. Where no hold-legal cap could make it audible, audibility can't gate.
- **The spec field** (top level, else under clip_character), in two forms:
  - absolute caps: `{"arg": "clip_cap={pedal_out},{pedal_in}", "pedal_out": 2.0, "pedal_in": 1.0, "shipped": {"pedal_out": .., "pedal_in": ..}}`;
  - when the shipped caps are tapers of the knobs (Rindu): `"shipped": "taper"` with
    `"lift_arg": "clip_lift={pedal_out},{pedal_in},{t}"` (the renderer interpolates from its own taper) and an optional
    `taper_min` for the bisection step.
  - The renderer takes the argument as a test-only key=value. It is not a plug-in parameter.
- **The grade, per audibility rule** (clip_character: the halves' R and the descriptor rule; clip_wide: the halves' R):
  - PASS if audible at the shipped cap.
  - If not audible there and the hold passes there, the suite finds the context's **hold-legal ceiling**: the largest cap up
    to clip_ceiling at which that context's hold (the same loudness and pdl rules and limits) still passes. It bisects
    between the shipped cap and the ceiling to 0.05 of a cap.
  - Inert there: WARN "[inert at the ceiling]", printing R at the shipped cap, R at the hold-legal ceiling, and that cap
    (or the clip_lift t).
  - Audible there: FAIL "audible at the hold-legal ceiling but not at the shipped cap" (justify it with a hold failure, or fix
    it).
  - A hold failure at the shipped cap FAILs as before. The README's list of near-inert settings is generated from the WARN rows.
- **Guards** (any miss: "[not covered]" FAIL, nothing waived):
  - the shipped caps (or t = 0) must reproduce the plain shipped render (1e-6 of peak);
  - Clip 0 must not change at the ceiling (its renders are shared);
  - the ceiling must change Clip 10 at some context (else the renderer ignores the argument);
  - "shipped" (or the taper form's lift_arg) is required.
- **Cost:** only contexts not audible as shipped are re-rendered, at up to ~6 cap points, each over the hold's full set.
- **Without the field:** today's behaviour.

**2. rates_all** (the review ruling, every amp). A band's rate difference counts only where that band's level, in the louder of
the two renders, is over the threshold in quiet: Terhardt's approximation of ISO 226 (`perceptual.threshold_quiet_db`), at the
suite's design calibration (a full-scale sine = 96 dB SPL, `band_spl`). This applies at the low rates (against 48 kHz on the
same band-limited input, alongside masked_bands) and at 44.1-192 kHz. Each excluded band that would have failed is reported in an
information row, "<row>: bands under the threshold in quiet (information)", with its level vs the threshold. Rindu's random 2
(Master 0, 99 Hz at about -125 dBFS, 8 kHz) drops out under this rule. It isn't an exception.

**Self-tests** (0 failed):

| Test | Case | Result |
|---|---|---|
| `clip_ceiling_selftest` | (1) audible only past a hold break, the shelf mock (clip_wide's pdl hold breaks first) | WARN at the bisected cap 0.9375 |
| | (1') the same, an allpass whose level rises 30 dB per unit, both checks | WARN at 0.0312 |
| | (2) audible within the hold, the allpass | FAIL, both checks |
| | (3) inert everywhere | WARN at the full ceiling |
| | a hold failure at the shipped cap | FAIL |
| | argument ignored; no "shipped" | [not covered] FAIL, nothing waived |
| | no clip_ceiling | today's FAIL |
| | both spec forms | format; their names pass the knob-name check |
| `rates_quiet_selftest` | a 2 dB 99 Hz band at 8 kHz at a normal level | FAIL |
| | the same 80 dB down | PASS, with the information row |
| | band_spl | 96 dB SPL for a full-scale sine |
| | the same rates cases on the old code | both FAIL |

## 2026-12-06: touch is gated at Clip 0; the knob-name check accepts the suite's own arguments (re-vendor `amp_sanity.py`; no spec change)
**1. touch vs Clip** (the review ruling, every amp, 2026-12-05). Trigger: Rindu at Clip 10, V10 M10 measured soft-picking
distortion -9.9 dB against its -10.0 ceiling.
- **touch is gated at Clip 0.** A touch row (hot corners, presets in hot_corners, touch_contexts) whose character Clip
  (clip_character.knob, base laid under) is above 0 is now an information row, "<row> (information: Clip > 0)", status PASS.
  Its numbers stay in the detail.
- **Why:** soft picks under Clip are gated by clip_wide's soft-pick loudness rule (<= max_lu; the 2026-12-03 ruling: a
  fixed-drive hard clipper dirtying soft notes is the change of kind itself).
- **No lost coverage:** each such row gets a gated companion, "<row> at Clip 0" (the same knobs with Clip 0), unless a row
  already has exactly those settings. In that case the information row names that row. A companion keeps its row's
  touch_min_cleanup floor and the all-gain-10 rule.
- **presets:** a factory preset with Clip > 0 is judged on touch (clean-up and the ceiling) at its settings with Clip 0. Its own
  values go in the detail as information.
- **Unchanged:** amps without clip_character, and touch_region (soft at most 3 dB dirtier than hard over the hot region).
- **touch_region stays gated at every Clip setting** (decided 2026-12-06): nothing fails it, and a passing check is not loosened.
  If it ever fails only at Clip > 0, the rows go to review; the suite is not changed for it.

**2. Knob names** (review, from Rindu: its developer had to add `output` and `stereo_in` to render_args when the knob-name check
crashed presets and stereo_input).
- **stereo_input:** the spec's stereo_input argument (`{"arg": "stereo_in=1"}`) is now an accepted name. The suite supplies it
  itself.
- **presets:** the parameters the renderer's own `--presets` list carries (every plug-in parameter, e.g. Rindu's `output`)
  are accepted for that amp (`Amp.extra_names`). They come from the renderer, so they can't be spec typos.
- **Still raised:** a typo in a spec-sourced name, and undeclared names elsewhere.
- **render_args entries** added only for these two (Rindu: `output`, `stereo_in`) can be removed. They are harmless if left.

**Self-test** (`touch_clip_selftest`, new, 0 failed; all four cases FAIL on the previous code):

| Case | Result |
|---|---|
| A mock whose Clip > 0 hard-clips soft notes, rows at Clip 10 (gain 10 and gain 7) | both information PASS; gain 7 gets "mid clip at Clip 0" (gated, PASS); gain 10 names the existing "gain=10" row |
| The same with a ceiling the Clip 0 settings miss | the companion FAILs |
| A factory preset at Clip 10 (fake `--presets` CLI) | judged at Clip 0, PASS, its own touch in the detail |
| stereo_in and a preset's `output` | accepted; undeclared `output` and a typo still raise |

## 2026-12-04: cab_switch is the multi-position "Speaker out" switch (re-vendor `amp_sanity.py`; spec `cab_switch` takes `{param, positions}`; supersedes the bool-only entry below)
**Why** (the review correction, the owner's ruling in handoffs/MIC_MODEL.md and the Rindu / Hanwell "Output switch" blocks): the switch
is one 4-position parameter, `cabmode`, "Speaker out": Line / Cab / Mic (classic) (the default) / Mic (SM57). The UH-20 folds
REC/AMP into it. It is not a bool.
- **The spec:** `"cab_switch": {"param": "cabmode", "positions": {"Line": 0, "Cab": 1, "Mic (classic)": 2, "Mic (SM57)": 3}}`.
  `positions` may also be a list of values. A plain key string is still accepted as the 2-position case, with its values from
  cab_on and cab_off.
  - **Requirements:** the param must be a key of both cab_on and cab_off, and both of their values must be positions, with at
    least two distinct positions.
  - **Otherwise** (`cab_switch_spec` returns the error): switches and clicks each FAIL "[not covered]", and the param stays a
    protected cab key, so it raises as a knob.
- **switches:** at every spec context, a move between every ordered pair of positions (12 for 4 positions), judged by the
  existing click rule unchanged. Rows are named by position, e.g. "cabmode Line -> Cab (crunch)". Spec entries that duplicate a
  pair are dropped.
- **clicks:** one random position change (a seeded draw of two different positions) at every tenth random setting, in place of
  the bool version's two toggles. Quick tier: 40 + 4 = 44 moves.
- **Amp.args and the knob-name check:** unchanged from the bool entry, keyed on the declared param. Its value set as a knob wins
  over cab_on / cab_off, and it may move.
- **switch_in:** unchanged. Review confirmed switches and clicks cover the switch.

**Self-test** (`cab_switch_selftest`, rewritten, 0 failed; on the bool-only code it crashes on the `{param, positions}` form):

| Case | Result |
|---|---|
| `cabmode=3, cabmode@1.0=1` (and the 2-position key) | args carry the set value and the move, not cab_on's |
| No knob set | cab_on applies |
| Another cab key; the param undeclared | raise |
| switches, 4 positions, 2 contexts: stepped change (gain step + 1 ms transient) / 30 ms glide | 24/24 FAIL over 12 pairs / 24/24 PASS |
| clicks: the same two mocks | the 4 position changes FAIL / all 44 moves PASS |
| The 2-position key string | both directions at every context |
| A switches entry on an undeclared cab key; cab_switch's param not a cab key; cab_on's value not a position | [not covered] FAIL each |

## 2026-12-04 (SUPERSEDED by the entry above: the switch has 4 positions): a cab switch that is a plug-in parameter can be toggled by switches and clicks (re-vendor `amp_sanity.py`; new optional spec field `cab_switch`)
**Why** (Rindu 2.2.0, under the review ruling; the review request 2026-12-04: generic, for any amp whose spec declares a bool cab
parameter, since Hanwell 1.3.2 gets the same Speaker out switch): the Cab switch becomes a plug-in parameter (`cab`, default 1, with a glide), and
clicks and switches must pass for it. Before this change, `check_knob_names` raised on `cab@1.0=0`: "cab" is both a render keyword
and a cab_on / cab_off key. So no spec could toggle it while playing, and cab_on would have overwritten a `from` value anyway.
- **`cab_switch`** (a key of both cab_on and cab_off, e.g. `"cab"`): a render may set it as a knob, and that value wins over
  cab_on / cab_off. It may also move it (`cab@t=v`). Any other cab key used as a knob still raises, and so does the key without
  the declaration.
- **switches:** a declared cab switch is toggled both ways (cab_on value -> cab_off value and back) at every spec context
  automatically, judged by the existing click rule unchanged (silence pop, step ratio, HF burst). The spec may also list such
  entries itself; duplicates are dropped. `from` takes effect. An entry on a cab key without the declaration is a "[not covered]"
  FAIL row (it used to crash on the knob-name check).
- **switch_in is unchanged:** it judges a knob just past its switch point against 0 (the same amp, then a live stretch). A
  two-state Cab has no such point, so its toggles are judged by switches and clicks.
- **clicks:** with `cab_switch` declared, it is toggled both ways (cab_on value -> cab_off value and back) at every tenth random
  setting, beside the random moves. The summary row counts every move (e.g. "48 knob moves" in the quick tier).

**Self-test** (`cab_switch_selftest`, new, 0 failed; on the previous code three cases FAIL: the knob raises, clicks never toggles Cab, the undeclared entry goes unflagged. The mocks bypass Amp.args, so the switches case only proves the check catches a Cab click; in a real render the old code raised before toggling):

| Case | Result |
|---|---|
| `cab=0, cab@1.0=1` with `cab_switch` | args carry cab=0 and the move, not cab_on's cab=1 |
| No knob set | cab_on still applies |
| Another cab key as a knob; the key undeclared | both raise |
| switches: a Cab toggle with a gain step and a 1 ms transient / a 30 ms glide | FAIL / PASS, both directions |
| clicks: the same two mocks | the Cab moves FAIL / all 48 moves PASS |
| switches on an undeclared cab key | [not covered] FAIL, no crash |
| switches with no spec entries, two contexts | Cab toggled both ways at each: the step FAILs, the glide PASSes (4 rows) |

## 2026-12-03: clip_wide judges the soft pick on loudness only (re-vendor `amp_sanity.py`; no spec change)
**Rule change** (review, all amps).
- **The rule:** clip_wide's soft-pick stimulus (the first loudness DI, 12 dB down) is judged on loudness only: within `max_lu`
  at Clip 10, cab on AND cab off (a "cab off" output is added for it unless heard_outputs already has one), plus every heard
  output.
- **Its pdl change is now information.** It is printed with its window and kept out of the hold's mean and per-stimulus limits.
- **Every full-level stimulus keeps its pdl hold exactly as before:** the DIs, the held notes and the chord.
- **clip_character has no soft-pick stimulus,** so it is unchanged.

**Rationale** (review):
- Rindu's data shows a hard clipper at a fixed drive keeps dirtying soft notes where the JFET squash fades with level. That is
  the change of kind Clip exists to make, and the owner's hold-tolerance note already says per-stimulus differences are partly the
  character change.
- Soft-pick loudness is the "compression about constant" part of his spec, so it stays a gate.

**Self-test** (`clip_wide_soft_selftest`, new, 0 failed; `clip_wide_selftest` still 0 failed):

| Case | New | Before the change |
|---|---|---|
| Soft picks 2 LU quieter at Clip 10 | FAIL at every context, cab and cab off | FAIL, cab only (no cab-off row) |
| Soft-pick pdl +13 to +22 dB, loudness held (an RMS-matched fixed-drive hard clip blended in) | PASS, pdl in the information | FAIL: the mean pdl +3.8 dB over the 2.07 limit |

## 2026-12-03: the clean weight is graded on playing distortion; pdl is out of the clean decision (re-vendor `amp_sanity.py`; spec `clip_character` gains four required fields `clean_hd_max_db`, `clean_hd_full_db`, `clean_hd_max_db_ci`, `clean_hd_full_db_ci`; `clean_thd_max` stays retired)
**Ruling** (option (2)). The preamp pdl's margins between clean and judged contexts were thin (real DIs read 1.3 dB
cleaner than the synthetic on average), so pdl no longer decides anything about cleanness.
- **The weight** (`clip_hd_weight`, `clip_clean_weight`): from Clip 0's playing distortion (`playing_hd_db`, per 10 ms frame with
  compression removed, the mean over the owner's loudness DIs, cab on). 0 at or under `clean_hd_max_db` (exempt), 1 at or over
  `clean_hd_full_db`, a smoothstep between: C1, with no step and a zero slope at both ends.
- **Where it is read:** clip_character, the quarters, switch_dead and clip_wide's halves (all four former `clip_weight` uses).
- **CI** has no real DIs: it uses the synthetic DI with the `_ci` pair. clip_character adds a row "CI clean verdicts": where
  the real DIs are present it compares the real and CI exempt / judged verdicts at every context (clip_character's, and the
  spec's with the Clip knob's `quarter_overlay`) and FAILs on any disagreement. The row prints the real/CI hd and weight per
  context.
- **A spec missing any of the four fields** gets a "[not covered]" FAIL row and falls back to the retired pdl weight.
- `clip_clean_hd` is removed (folded into `clip_clean_weight`); the "p" preamp-pdl renders are gone from clip_character.

**Values** (from each amp's data; Hanwell on the 1.3.1 build):

| Amp | `clean_hd_max_db` | `clean_hd_full_db` | `_max_db_ci` | `_full_db_ci` | Why |
|---|---|---|---|---|---|
| UH-20 | -21.0 | -16.5 | -12.2 | -9.2 | full at or under the least-distorted crunch (-16.2 real, -9.16 synthetic); CI h0 in the synthetic gap -12.95 / -11.40 |
| Rindu | -22.0 | -10.0 | -13.5 | -7.1 | full at or under crunch (-9.79) and Torn chime (-9.87); CI h0 in the gap -14.51 / -12.55 |
| Hanwell | -21.5 | -15.5 | -13.0 | -9.5 | the review ruling (B): clean means the same on every amp. Its clean contexts read -14.8 to -15.2 real (-8.8 to -9.2 synthetic), so all 13 contexts are fully judged; real and CI agree 13/13. Goes out in the 1.3.2 re-vendor |

The `_ci` pair was fitted to the real weights (max weight error 0.21 on the UH-20, at "clean, master 9.5"; 0.03 on Rindu).

**Agreement** (`clean_data.py` through `clip_clean_weight`, UH-20 fix05 build and Rindu rd_now): 14/14 and 13/13 contexts agree.

| Context | real hd | CI hd | real w | CI w |
|---|---|---|---|---|
| UH-20 clean (defaults) | -22.9 | -13.0 | 0 | 0 |
| UH-20 ctx clean, master 3 | -24.3 | -15.2 | 0 | 0 |
| UH-20 low Master | -19.1 | -11.4 | 0.38 | 0.17 |
| UH-20 ctx clean, master 9.5 | -18.4 | -10.0 | 0.62 | 0.83 |
| UH-20 low gain | -17.1 | -9.6 | 0.95 | 0.96 |
| UH-20 crunch, high Master, mid/high gain, leads, hot (8) | -16.2 to -7.0 | -9.2 to -5.0 | 1 | 1 |
| Rindu base, master 10, clip 10, sag 10, volume 1.24 (5) | -24.8 to -31.1 | -14.5 to -19.2 | 0 | 0 |
| Rindu between | -19.8 | -12.6 | 0.09 | 0.06 |
| Rindu edge | -15.1 | -9.7 | 0.61 | 0.65 |
| Rindu crunch, Torn chime, low master, full, leads (6) | -9.9 to -6.7 | -7.1 to -4.8 | 1 | 1 |

**Status changes** against the vendored rule (synthetic pdl weight):
- UH-20: "clean, master 9.5" goes from exempt to judged (w 0.62; it distorts audibly on real playing). low gain 0.32 -> 0.95,
  crunch 0.52 -> 1, high Master 0.16 -> 1, mid gain 0.93 -> 1, low Master 0.93 -> 0.38.
- Rindu: "sag 10" (0.07) and "master 10" (0.20) go from judged to exempt. between 0.56 -> 0.09, edge 1 -> 0.61.

**Self-test** (`clip_clean_thd_selftest`, rewritten, 0 failed; `ci_mode_selftest` and `clip_pdl_real_selftest` carry the four fields):

| Case | Result |
|---|---|
| C1: w(h0) 0, slope at h0 and h1 7e-6, mid 0.5, monotone, max step 0.0033 on a 0.01 dB grid | PASS |
| A hard clip at 0.15 (clean on a sine, distorting on the playing) | judged, FAIL |
| A linear amp | exempt, PASS |
| No fields | [not covered] FAIL |
| `clean_thd_max` | the retirement FAIL |
| Puzzle DI present, a `_ci` pair that exempts what the real DIs judge | "CI clean verdicts" FAIL |
| An agreeing pair | PASS |

**The re-vendor notice:** add the four fields with the values above.

## 2026-12-03: "muted" is measured, never inferred from knob values alone (re-vendor `amp_sanity.py`; spec `mute_knobs` now required, `[]` for none; new limit `mute_level_db`)
**Ruling** (review). With no `mute_knobs`, the suite fell back to `gain_knobs` and treated any of them under 1 as muted. On
Hanwell every Clip 0 row, base included, was skipped in rates_all, alias_masked and speaker_dc, though Clip 0 isn't silence.
- **No fallback.** A spec without `mute_knobs` FAILs "[not covered]" and nothing is skipped. `"mute_knobs": []` declares that
  the amp has none.
- **Measured (`muted_probe`).**
  - **The rule:** a setting is skipped only when `mute_knobs` make it a candidate AND it measures at least 60 dB under the base
    (`mute_level_db`), on a 2 s guitar phrase with effects off and the cab off.
  - **A declared mute knob that still plays is judged.**
  - **Where it applies:** fuzz (silent, blocking, collapse, aliasing), rates_all, and the random settings of alias_masked and
    speaker_dc. These are every place `muted()` was used.
  - **rates_all:** its other silent skip, a 48 kHz reference under -70 dBFS, is gone too.
- **Every skip is reported.** A row "mute: rows skipped as muted" gives the count and each skipped setting with its measured
  level. The log goes into shard files and the merge.

**Self-test** (`mute_selftest`, 0 failed):

| Case | Result |
|---|---|
| A gain knob declared a mute knob, at 0.5 where it plays at -6 dB | judged |
| The same knob at 0, silent | skipped and logged (-220 dB re base) |
| No `mute_knobs` | [not covered] FAIL, nothing skipped |
| The skip row | reports the count |

The self-tests that go through these paths still pass: detector rulings (fuzz_one), collapse_tap, guard_lowrate (rates_all),
speaker_dc_zero, and the ci tier.

**The re-vendor notice:** declare `mute_knobs` (the knobs that really silence the amp, or `[]`).

## 2026-12-03: walk HF clicks judged against the steady HF of the settings a move passes through, ruling 6B (re-vendor `amp_sanity.py`; new limits `walk_hf_steady_margin_db` 4.0, `walk_steady_window_s`, `walk_steady_hf_step_db`, `walk_steady_min_step`)
**Ruling 6B** (review, after ngspice showed the UH-20 netlist makes the same Drive burst as the engine, within about 1 dB).
A continuous criterion, not an exception.
- **The rule:** an HF-click frame in a knob walk (the default-block metric, or the merged-window fallback) passes if its HF is at
  most `walk_hf_steady_margin_db` over the loudest steady HF of the settings its move passed through. A fast move's own circuit
  response is not a click.
- **The bound (`walk_steady_bound`):**
  - **The knobs:** those that moved in the 30 ms before the frame, through 10 ms after the frame's start. A frame can start up
    to 0.3 ms before the move inside it.
  - **The renders:** each knob rendered still on the walk's input, the other knobs at their values at the frame. A switch is
    rendered at the values it visited. A continuous knob starts at five even points, and any interval whose ends differ by more
    than 1 dB of HF is halved, down to 0.1 knob units.
  - **The bound:** the loudest HF (the same 2 ms frames above 4 kHz) within 10 ms of the frame across those renders.
- **The margin, derived as ruled** (the largest excess of a legitimate frame over its bound, rounded up to 0.5 dB):
  - **The data:** every flagged frame on the full-tier walks of Hanwell e8e51d5, Rindu (working tree) and the UH-20 fix tree,
    plus the six deep14 UH-20 walks. 57 frames in all.

    | Excess over the bound (dB) | -12..-6 | -6..-4 | -4..-3 | -3..-2 | -2..-1 | -1..0 | 0..1 | 1..2 | 2..3 | 3..4 |
    |---|---|---|---|---|---|---|---|---|---|---|
    | Frames | 3 | 10 | 9 | 15 | 15 | 0 | 1 | 2 | 1 | 1 |

  - **The positive tail is all UH-20 Drive bursts:** 96 kHz walk 16 at +3.78 and +2.65 (ngspice within 0.8 dB), 44.1 kHz walk
    20 at +1.83, walk 24 at +1.02, 192 kHz walk 21 at +0.35.
  - **The result:** the largest is +3.78, rounded up to 4.0 dB. Over the 3 dB line, so it went to review, which ruled (a), 4.0 dB.
  - **Hanwell:** 44 frames, all at 16 kHz and all 1-11 dB under their bound. That's the distortion's top band rising and falling
    with the chord's beating. Without 6B they would FAIL the master's 16 kHz walks.
  - **Rindu:** no flagged frame.
- **The gap to real clicks:**
  - TIEF on UH-20 0.4.1: +73.6 dB (0 -> 1) and +70.8 dB (1 -> 0) over its bound, from the developer's single-move repro with
    `cli_v041`.
  - The self-test clicks: +82 dB (an instant level step at 96 kHz), +82 dB (the same at -40 dBFS), +87 dB (a merged 8 kHz step).

**Self-test** (`walk_steady_selftest`, 0 failed):

| Case | Result |
|---|---|
| A burst 1 dB inside the margin | PASS |
| A burst 1 dB past the margin | FAIL |
| The self-test clicks against their real still settings | stay 82-87 dB over |
| A move inside the click's frame | counted (the bound equals the new switch position's) |
| A peak the five even points see only the flank of | found by halving (+21 dB over the five points alone) |

A peak narrower than the five-point spacing, with equal ends, can still be missed. That lowers the bound, so it can only fail
stricter, never pass a click.

## 2026-12-03: end_steps, continuity at the first step off each end (re-vendor `amp_sanity.py`; new limit `end_step_floor_db`)
**Ruling** (from the UH-20). Drive's first step off 0 at LAUT 7 and up jumped the crunch bass trim's digital pot (V7
297k -> 138k, V8 963k -> 84k: a dB-fade solve landing on a second root, since the trim's 100 Hz loss isn't monotonic in r).
On the Red Rocks riff at LAUT 8 / SUMME 7.5, Drive 0.001 against 0 moved the bands 40-250 Hz by +1.9 .. -0.7 dB. The cliffs,
switch_in and knob_jumps rows all saw a legitimate big change in the same move, so the tiny-step continuity was never judged.
- **The check (`t_end_steps`, every tier):**
  - **The steps:** every knob, switches and effects aside, steps off each end of its range by 0.001 and 0.01 of the range, in
    every context (quick and ci: the first and the last), on the DI's first 6 s, cab off.
  - **What's compared:** the level-matched third-octave shape (shape_of, masked) and the level.
  - **The rule:** at 0.001 they may move at most 0.05 dB (`end_step_floor_db`), unless they move less than half as much as at
    0.01. A continuous response moves about a tenth as much; a step moves the same. A proportional crossfade passes.
  - **Silent ends** (a Volume or Master at 0, `mute_level_db` under the base) have no level to be continuous from. They're
    skipped and logged.
- **On the UH-20's builds:**
  - Pre-fix (f564afe): FAILs, 0.74 dB at 0.001 against 0.75 at 0.01 in the spec's crunch context, and 0.51 / 0.50 on the Red
    Rocks riff at LAUT 8 / SUMME 7.5.
  - Fixed (9b7cdfa): passes, largest first step 0.01 dB.
- **The three amps** (quick tier, current builds):
  - Hanwell 1.3.1: 0 of 9 FAIL (largest first step 0.04 dB).
  - Rindu (FIR tree): 0 of 9 (0.08 dB).
  - UH-20 9b7cdfa: 0 of 8 (0.02 dB; Volume 0 and Master 0 skipped as silent, -68 to -96 dB re base).
- **Self-test** (`end_steps_selftest`, 0 failed): a 1.5 dB bass step the moment the knob leaves 0 FAILs. A linear knob and a
  proportional crossfade pass.

## 2026-12-03: clip_wide's asymmetry judged against a symmetric-clipper counterfactual; clip_character's halves at the clip_wide contexts (re-vendor `amp_sanity.py`; new spec field `clip_character.symmetric_arg`, required; limit `clip_wide_asym_margin_db` pending)
**Ruling** (review). The "H2 share rises >= 0.5 dB" rule is replaced, for all three amps.
- **Why:** Rindu FAILed the rise check structurally (crunch C#3 -1.6 to -3.0 dB) while doing what the owner's spec asks. Its Clip 0
  squash is the single-ended Top Boost's square law, already H2-heavy, so moving into hard LED clipping spreads distortion into the
  odd orders, though its strings are strongly one-sided (knees 5.5:1). The rise check was meant to catch strings wired to cancel
  (the UH-20's old orientation bug), and it assumed the squash is the more symmetric of the two.
- **The new check:** at Clip 10, per clip_wide context and held note, the even-order share of the added distortion (the
  polarity split, seed fixed, DC removed) must exceed the same amp rendered with its clipper made point-symmetric by at least M
  dB (`clip_wide_asym_margin_db`).
  - **"Point-symmetric"** (ruling (b)): symmetric strings AND every asymmetry-producing bias at the clipper zeroed. Each developer
    maps `clip_character.symmetric_arg` ({key: value}, test-only renderer arguments) to its own circuit.
  - **No `symmetric_arg`:** "[not covered]" FAIL.
  - **M** is set from the must-catch cases: the UH-20's old cancelling orientation (904c979, d3a7923^) and each amp made
    symmetric must FAIL. Until it's set, the margins are reported as WARN rows, not judged.
  - **Low SUMME is in the contexts:** the UH-20's bias fades out over SUMME 3..5. The contexts include low Master (SUMME 3), so M
    is measured in both regimes.
- **The kind change** (spread and flat-topping) stays judged by clip_character's halves rule, now also at the clip_wide contexts.
  On the first DI, each half's (0-5, 5-10) difference R must be under 1 - w (1 - audible_r), with w the clean weight from Clip 0's
  pdl at the preamp (`clip_weight`).
- **The UH-20's override** (a982a0b): `led_sym=2` (a pair each way). `led_sym=1` renders identically to the build, since the
  bias brings the single LED in first. A bias-zero override is still to come for (b).
- **Self-test** (`clip_wide_selftest`): a good Clip's even-order share sits far over its symmetric copy. Strings that cancel sit
  at 0. A Clip with no change of kind FAILs the halves.
- **Soft picking and the hot context** (via the Rindu developer).
  - **Why:** in Rindu 2.2's first fit, a makeup ahead of the power section lifted Clip's compressed soft notes into a breaking-up
    power stage: 3.4 dB dirtier at Clip 5 at Volume 10 / Master 10.
  - **The stimulus:** clip_wide now also judges the first loudness DI 12 dB down (loudness and pdl).
  - **The context:** the hot context (contexts[].role "hot"), with its gain knob from `wide_gain_knobs["hot"]`, else the lead's.
    With `clip_character.wide_hot_master` set, its level knob goes to that value. Rindu: 10, since its hot context is Volume 10
    at the base Master 7, and the trap shows only with the power section driven. The hot context itself, which quarters and
    others use, stays as it is.
- **The overrides:**
  - UH-20 `clip_sym=1` (fix05 0f3ef49): one LED each way, bias DAC 0 V.
  - Rindu `design=symmetric_leds` (2.2 working tree): both strings the two-red-LED string. The clipper is otherwise odd: its
    input is AC-coupled and node K's strings go to ground. On a 139 Hz sine at crunch Clip 10 the built asymmetry is worth
    6.7 dB of H2 share at equal THD.
  - Hanwell: not yet.
  - M is to be measured on the final engines.

## 2026-12-03: unknown or colliding knob names raise (re-vendor `amp_sanity.py`; new optional spec field `render_args`)
**Ruling** (review). Rindu's developer chased a false 7 dB attack mismatch because `cab=0`, passed as a knob, was silently
overridden by `cab_on`, so the cab stayed on. A typo'd knob likewise rendered the default silently.
- **The check (`Amp.args`, `check_knob_names`):** every render's knob names, automation moves included, must be names the spec
  declares (`spec_arg_names`).
  - **From the spec:** knobs, fx_knobs, stability_knobs, switch_knobs, base, fixed, knob_ranges, the contexts' and corners'
    knobs, clip_character's contexts, preamp_knobs and heard_outputs, and quarter_overlay.
  - **The suite's own arguments:** pedal_tap_arg, knob_snap.arg, seed_arg, and block with block_arg.
  - **`render_args`:** a list, for anything else the renderer takes.
- **What raises ValueError:**
  - an unknown name;
  - a render keyword (cab, sr, tail, keep_channels, guard_allow);
  - a name in `cab_on` / `cab_off`. Pass `cab=True/False` to render instead.
- **On the real specs:** the contexts, hot corners and 50 random settings of Hanwell, the UH-20 (fix05) and Rindu all pass,
  and a typo raises on each.
- **Self-test** (`knob_names_selftest`, 0 failed): an unknown knob raises, cab=0 as a knob raises, and declared knobs, moves
  and render_args pass.
- **The re-vendor notice:** each CLI exits non-zero on an unknown name=value argument. Today a typo renders the default silently.
  A spec lists any extra renderer arguments in `render_args`.

## 2026-12-03: the collapse and blocking masks on the tap's audible activity (re-vendor `amp_sanity.py`; amps with `pedal_tap_arg`)
**Ruling** (option (b), from Rindu random 295).
- **The case:** fuzz random 295 FAILed "one channel collapses" on 1.0 % of the playing. That's an old engine behaviour, the same
  on g2. In the 20-40 ms gaps between fuzz_signal's notes, one echo side rang at -43 dBFS over a dry output at -92.
- **Why it was counted:** the mask, the 20 Hz high-passed tap within 30 dB of its peak, read -59 to -66 dB in those gaps. That's
  the pedal's coupling settling at 20-60 Hz: -61 dB above 20 Hz, -71 above 60 Hz, -88 above 100 Hz.
- **The rule (`tap_active`):** a tap frame is active when both hold:
  - its K-weighted level (BS.1770's filter) is within 30 dB of the tap's loudest frame;
  - it is audible: some third-octave band of the frame (a 21 ms Hann window centred on it) is over the ISO 389-7 threshold of
    hearing at the 96 dB SPL calibration (a full-scale sine).
- **Where it applies:** both the collapse mask and the blocking mask, where the spec has a pedal tap. Without a tap, the guitar
  mask is unchanged.

**Self-test** (`tap_mask_selftest`, 0 failed):

| Case | Result |
|---|---|
| Gaps where only 25 Hz settling remains (25 dB under the peak; the old 20 Hz-tap mask counted all 6) while one echo side rings | no FAIL |
| One channel 40 dB down while a note sounds | FAILs (9.5 %) |
| The output collapsing for 80 ms right after a loud pick while the note sounds at -25 dB re the peak (quiet but audible) | FAILs blocking |

`detector_rulings_selftest` (every existing blocking case) and `collapse_tap_selftest` pass, 0 failed.

**Blocking judges sustained input only** (the follow-up ruling).
- **What the audible-tap mask did on Rindu's fuzz:** 300 settings against the old masks. Random 11, 135, 141 and 239 newly FAILed
  blocking (20-30 ms), and 295 kept its collapse FAIL (0.8 %).
- **The diagnosis on 11 and 135:** every flagged frame sits at one of fuzz_signal's note stops (0.56, 1.16, 1.76 s). There the
  tap falls 7-14 dB per 10 ms while still audible, and over 50 ms the amp's output falls 31-42 dB to the tap's 11-24 dB. That's
  2:1 downward expansion as the note releases, with the drive pedal at 10 into a low Volume (2.9, 1.1).
- **The ruling:** blocking is collapse under sustained input. Its frames are the audible ones where the tap falls no faster than
  its natural decay, the median per-frame fall while it plays (-0.17 dB per 10 ms on both settings). Releases belong elsewhere.
  Limited that way, 11 and 135 read 10 ms and pass.
- **Collapse gets the same restriction** (ruled the same day). Rindu 295's last 3 collapse frames, at 1.16-1.18 s, are a note
  stop: the dry R channel falls -64 -> -88 -> -92 while the L echo rings at -43. The pedal-into-amp netlist in ngspice matched
  the engine's 40 dB dry release within 0.8 dB:

  | Time | Netlist (dB) | Engine (dB) |
  |---|---|---|
  | steady | -45.5 | -45.8 |
  | 1.17 s | -67.1 | -66.9 |
  | 1.18 s | -79.3 | -79.9 |
  | 1.19 s | -84.4 | -85.2 |

  The gap's bands agree within 1 dB too. So collapse now also judges only frames where the tap falls no faster than its natural
  decay. Once the dry has released, the echoes' sides differ by design.
  - **Self-test** (`tap_mask_selftest`): one echo side ringing through notes released over 60 ms, with the dry releasing 3:1,
    passes. (Audible frames alone read 4.1 %, a FAIL.) A one-sided 40 dB drop while a note sustains still FAILs (10.7 %).
- **The netlist confirmed the release expansion on 11 and 135 within about 1 dB,** the Rindu developer reports, so it's physical. If the engine expands and the
  netlist doesn't, it's a modelling bug, whatever this check says.
- **Self-test** (`tap_mask_selftest`): 3:1 expansion at notes released over 60 ms passes. (All audible frames read 30 ms, a FAIL.)
  The output collapsing 80 ms after a loud pick while the note still sounds at -25 dB FAILs. `detector_rulings_selftest` and
  `collapse_tap_selftest` pass.

**Caveat:** the mock's notes end with a 20 ms damped stop. An instantly cut note leaves one frame per stop counted active (the
21 ms analysis window still holds the note's end), which real playing doesn't do.

**On the amps:** only Rindu's spec names a pedal tap, so Hanwell and the UH-20 are unchanged. Rindu's comparison (all 300 fuzz
settings, old mask against new) is in the report.

## 2026-12-03: only audible bands and audible clicks are judged (re-vendor `amp_sanity.py`; from Rindu's re-vendor g8)
**A. The low-rate band rule judges only bands audible in the row's own 48 kHz render** (the review ruling).
- **Why:** Rindu's random 2 and random 5 FAILed at 3.0-3.2 dB in bands 60-67 dB under the row's loudest. random 5 is the Swell
  attenuator's few-sample close transitions at 8 kHz: LF splatter at -110 to -150 dB re full scale.
- **The rule:** a band is judged when it is over its masked threshold in the row's 48 kHz render, or the low-rate render puts it
  over that threshold. `masked_bands` uses the masked shape's model: the total at SHAPE_SPL, -27 / -24 dB per Bark, 10 dB down,
  ISO 389-7. It is not a fixed "40 dB under the loudest" number.
- **The level rule:** unchanged. It judges every row.
- **Self-test** (`guard_lowrate_selftest`): a 63 Hz band raised to -87 dB re the total at the low rates passes (under the
  threshold in quiet). The +4 dB error under 20 kHz still FAILs.
- **On the real must-catch rows** (v1.3.0, the shimmer build): measured, see below.

**B. Click audibility** (review asked whether `click_nmr` includes the absolute threshold).
- **It always did:** `M = max(masked threshold, ISO 389-7 at the 96 dB SPL calibration)`.
- **The real cause of Rindu's -85 to -102 dB "audible" clicks was leakage.** The click was the 2 ms frame's band power less
  its neighbours', in bands from 3 kHz. A 2 ms Hann window lets a strong low note leak into those bands, differently frame
  to frame, and that read as a click.
- **The fix:** the click is now taken from the signal high-passed at 4 kHz (min 0.35 x the rate), where the HF metric found it,
  and judged in bands from 4 kHz up. The masker stays full-band.
- **Self-test** (`walk_steady_selftest`, 0 failed):

  | Case | Result |
  |---|---|
  | A -100 dB re-note click in the clean chord's quiet HF | passes (21.3 dB under its threshold) |
  | A clean low E2 note | flags nothing |
  | A -50 dB click in quiet HF | still FAILs (+28.7) |
  | The same click in a bright chord | masked |
  | The review's -34 / -46.6 / -50.6 dB jump clicks (`knob_jumps_selftest`) | all FAIL |

- **alias_masked** isn't affected: it uses `perceptual`'s tonal masking with ISO 389-7 (tq_iso389_7).
- **Rindu's walks:** re-run on the current tree (see the report).

## 2026-12-03: NaN-safe rates comparisons; the guard's allow flag per render (re-vendor `amp_sanity.py`; from the Hanwell 1.3.1 developer's independent review)
- **NaN levels:** in rates_all, `abs(dl) > lim` and `bd > lim` were False for NaN (two silent renders give -inf - -inf), so
  such a row would pass silently. All three comparisons (high rates, low-rate level, low-rate bands) are now written as
  `not (x <= limit)`, so NaN FAILs.
  - **Self-test** (`guard_lowrate_selftest`): with every level NaN, every rates_all row FAILs.
- **The guard's allow flag:** it was a process-wide flag read when each render finished. Concurrent checks, or renders deferred
  past nan_recovery's `finally`, could put a trip in the wrong bucket. Now `Amp.render(..., guard_allow=True)` is passed per
  render, only by nan_recovery's renders.
  - **Self-test:** `guard_lowrate_selftest` guard cases unchanged, 0 failed.

## 2026-12-03: knob_jumps; walk HF clicks under the fixed floor judged by masked audibility; clip_wide (re-vendor `amp_sanity.py`; `knob_jumps` in the ci tier; new limit `clip_wide_h2_rise_db`, provisional; new spec field `clip_character.heard_outputs`)
**1. Under the floor: masked audibility** (the review ruling).
- **Why:** clicks 25-53 dB over the steady bound hid under the fixed -45 dB re-note floor (UH-20 walks 8, 3, 1 and 24).
- **The rule:** a frame under the floor FAILs when (a) it is audible over the note's masked threshold and (b) it is more than
  the 6B margin over the steady bound.
- **Audibility (`click_nmr`):** the music gate's own model, at 96 dB SPL:
  - critical bands at MUSIC_ZC, the eq.-22 spreading with a 10 dB downshift, and the ISO 389-7 threshold in quiet;
  - the playing's mean power set to a full-scale sine's, raised at most 30 dB;
  - the click = the 2 ms frame less the mean of the frames 10-30 ms either side, its energy taken over the model's own analysis
    frame (2048 samples, -13 dB for 2 ms; accepted in review);
  - the masker = the playing 2-22 ms before and 4-24 ms after;
  - judged in bands from 3 kHz up.
- **Above the floor:** unchanged.
- **Self-test** (`walk_steady_selftest`): a -50 dB re-note click in quiet HF (a clean chord) FAILs, audible by +29 dB. The same
  click in a bright, sawtooth-like chord is masked by more than 50 dB and passes.
- **Status:** the survey of what newly FAILs on the three amps is running. It goes to review before the notice.

**2. `knob_jumps`** (the UH-20 independent review: tone-knob jumps at clean clicked at -34, -46.6 and -50.6 dB re the note,
and the random clicks and walks never hit them).
- **What it does:** every knob and switch jumps end to end, both ways, while a chord rings (48 kHz, at 1.5 s), in every
  context (quick and ci: the first and the last).
- **How it's judged:** as a walk's clicks: the HF metric, the 6B steady bound, and the masked rule under the floor.
- **Self-test** (`knob_jumps_selftest`): mock clicks at the review's three levels at clean all FAIL, and the clean jump passes.
- **On the UH-20:**
  - The reviewed CLI at clean: 6 of 11 FAIL (Presence 10 -> 0 at -41 dB re the note, +60.6 over the bound; Treble, Middle,
    Clip, Bright and Master under the floor, audible by 16-35 dB).
  - bf7bcba (with the developer's fix, 744a8a9): 0 of 11 in all 7 contexts.
  - Bass passes on the reviewed CLI with this chord. The review's Bass case used a different chord; the repro is requested.

**3. `clip_wide`** (the UH-20 independent review: clip_character passed while Clip broke the owner's spec off its own contexts).
The owner's Clip rules everywhere they apply. See the block comment at `t_clip_wide`.
- **Contexts:** crunch and lead with each tone knob at 0 and at 10; low Master (3); mid gain (5).
- **Stimuli:** the four loudness DIs, two held guitar notes, and the held chord.
  - **The notes** (the review ruling, the same day: the pure 110 / 196 Hz sines over-weight the LEDs' hard knee on a
    constant-amplitude tone, which has no musical counterpart; on the UH-20 the music got cleaner at Clip 10 while the sines
    got dirtier, +5.9 dB at crunch, so no single hold fit them both): real held guitar notes from the owner's published puzzle lead DI.
    - E2 (82.6 Hz) at 37.40 s, 1.3 s.
    - C#3 (139 Hz) at 77.46 s, 1.5 s.
    - Single picks, steady pitch, natural decay. Cut by the UH-20 developer (YIN within 60 cents, no new attack after 80 ms),
      with a 5 ms fade in and a 50 ms fade out.
    - `HELD_NOTES_DEFAULT`, overridable by `clip_character.held_notes`.
  - **The held notes carry every rule:** loudness, apparent distortion, and the H2 rise (`note_h2_share`: harmonic bins
    within 2 % of h x f0).
  - **The sines stay as information rows** (pdl, H2, THD reported).
  - **The asymmetry step is judged by the even-order share of the distortion the amp adds, separated by polarity**
    (`even_share_db`).
    - **How:** render the note and its polarity-flipped input. Even = (y(x) + y(-x)) / 2; odd distortion = (y(x) - y(-x)) / 2 less
      the linear-level copy. The share is even over even + odd, and it must rise by `clip_wide_h2_rise_db`.
    - **Why not H2:** on a real note, odd-order intermodulation between the note's own harmonics lands on 2 f0 too. On a
      harmonic-rich mock note, a Clip that grows a clean even-order term moved the H2 bin of the added distortion by +0.0 dB.
      Polarity separates the orders exactly, for any input.
    - **Approved in review,** replacing the ruled "H2-share trend". The Volterra even/odd separation holds for systems with
      memory too, so it is exact for the amps.
    - **Guards** (review):
      - DC and sub-audio (a 4th-order 20 Hz high-pass) come out of both parts before the shares, so a bias offset is not
        even-order.
      - Both polarities render in identical state: spec `seed_arg` ({key: value}) goes to every clip_wide render, for an amp that
        models noise or anything random.
      - A determinism check renders the first held note twice. If the two differ, the even-order rule FAILs "[not covered]"
        (renders repeat) and isn't judged, since noise would leak into both orders.
    - **Reported:** the H2 share and the THD of the output, as information.
    - **Self-test** (`clip_wide_selftest`, 0 failed): a good mock Clip passes everywhere. Harder drive at Middle 0 FAILs there
      only. Clip 10 3 dB louder FAILs. No even-order step FAILs the rise on the held notes. Plus the pdl rule's unit cases.
      A noisy mock (unseeded noise unless the render carries a seed): unseeded it FAILs "renders repeat"; with `seed_arg` the
      renders repeat and the good Clip passes.
- **Apparent distortion held** (the review ruling, from the owner's ear data; replaces the bare one-gain-unit window). The owner's spec
  holds the AMOUNT of distortion while the KIND changes, and some stimulus-to-stimulus difference between LED and JFET clipping
  is the character change itself.
  - **(1) The mean** pdl change over the judged stimuli: within max(their mean one-gain-unit window, 0.2 dB).
  - **(2) Each stimulus:** within max(its window, 0.4 dB).
  - **Why:** at saturation one gain unit moves pdl by only 0.08-0.45 dB (the UH-20 lead: the chord 0.08), so the bare window
    failed every hold although every stimulus sat within about +-0.3 dB. At crunch the windows are larger, so nothing changes
    there.
  - **The evidence** (pdl of the exact files the owner judged: Hanwell B1 study, cli_v3, Master 4, Clip 10 at each tested hold offset
    on the calibration's puzzle phrase; the change against Clip 0):

    | Hold offset (dB) | -6 | -4 | -2 | 0 | +2 | +4 |
    |---|---|---|---|---|---|---|
    | Gain 6 | -0.38 | -0.34 | -0.28 | -0.22 | -0.09 | +0.09 |
    | Gain 9 | -0.01 | -0.03 | -0.05 | -0.05 | -0.02 | +0.03 |

    - **Gain 6, his forced choice** (CLIP2_STUDY.md, 2026-11-30): PSE at hold +4.0 dB (CI +2.3 to +6.1), which is pdl +0.09.
      He separated hold +2 (0.18 dB of pdl from the PSE) 2 of 2, hold 0 (0.31) 2 of 2, and hold -6 (0.47) 2 of 2, "by far /
      significantly".
    - **The floors:** the JND floor 0.2 dB (`clip_wide_pdl_jnd_db`: 0.18, rounded up). The clear-difference floor 0.4 dB
      (`clip_wide_pdl_clear_db`: just under 0.47).
    - **Gain 9:** the holds he couldn't separate span only 0.03-0.08 dB of pdl, which shows the metric is flat there and bounds
      nothing.
    - **Side finding:** at Gain 6 the ear's PSE (pdl +0.09) sits 0.26 dB above the metric's -0.17 calibration (clip_calib).
      The 1.4 plan already offsets the hold by about +3.5 dB there.
  - **Self-test** (`clip_wide_selftest`, the rule's unit cases): +-0.3 per stimulus with mean 0 passes. A mean of 0.3 FAILs. One
    stimulus at 0.6 FAILs. A 1.5 dB crunch miss (window 1.0) FAILs.
  - **Without the DI (CI):** a WARN, and the H2 rule isn't judged.
- **Outputs:** loudness on the cab output and every `heard_outputs` overlay (e.g. the speaker jack).
  - **Fix** (2026-12-03, found by the UH-20 developer): `Amp.args` lays `cab_on` over the knobs, so an overlay that sets the cab
    switch itself was overwritten. The UH-20's `{"output": 1}` against `cab_on {"output": 0}` meant the "speaker" row had
    re-measured the cab output.
  - **Now (`heard_output`):** an entry renders with `cab=False` when it says `{"cab": false}` (its other keys are knobs) or
    equals the spec's `cab_off`. `knob_names_selftest` covers both forms.
- **The rules, Clip 0 -> 10:**
  - loudness within `max_lu`;
  - apparent distortion (pdl) moves no more than one unit of the gain knob moves it there, on every stimulus;
  - each note's H2 share rises by at least `clip_wide_h2_rise_db` (0.5 dB, provisional).
- **THD is reported, not gated:** the asymmetry step itself adds H2, so THD rises with a correct Clip.
- **Self-test** (`clip_wide_selftest`): a correct mock Clip passes. Harder drive at Middle 0 FAILs there; Clip 10 3 dB louder
  FAILs loudness; no asymmetry FAILs the H2 rise. Re-run after the pdl change.
- **Status:** results on the three amps are pending.

## 2026-12-03: the low-rate limits: each row's natural rate-to-rate spread plus an allowance (re-vendor `amp_sanity.py`; new spec field `rate_low_band_allowance_db`, required, no default)
**The data** (every rates_all row, input band-limited to each low rate; the worst third-octave from 60 Hz to 0.4 x the rate):

| Build | Low rate vs 48 kHz (band) | Natural spread (44.1/48 and 88.2/96) |
|---|---|---|
| Hanwell hotfix, dry | 2.6-2.8 dB at 8 kHz (250 Hz); <= 2.0 at 11.025 and 16 kHz | 0.0 |
| Hanwell hotfix, effects and random | 1.1-2.8 dB | 0.2-0.9 |
| UH-20 fix tree, dry | 2.1-2.6 dB at 8 kHz; 4.3 at random 1 (157 Hz) | 0.0 |
| Rindu, dry | <= 1.2 dB; volume=10 at 11.025 kHz 3.0 | 0.0 |
| Rindu random 1 | 3.2 / 5.2 / 1.3 | 0.4-0.5 |
| Rindu random 0 (a modulated effect) | 11.5 / 11.0 / 8.0 | 3.9-11.1 |

**The must-catch cases:**
- Hanwell 1.3.0 at 11.025 kHz: 33-36.9 dB (79 Hz), level +16.2 to +17.3.
- Hanwell 1.3.0 at 16 kHz: 28-32.3 dB (62 Hz), level -34.2 to -35.2.
- Rindu's shimmer ("effects 5"): 14.8 / 7.1 / 6.8 dB at 62-125 Hz, spread 0.2-0.4.

**Music NMR was not usable:** 44.1 against 48 kHz alone reads up to +19 dB on effects rows, and healthy low rates read +13 to +37.

**Rulings** (review):
- **Level:** 0.75 dB plus the row's own 44.1-vs-48 level spread on the same band-limited input.
- **Bands:** the row's natural spread (the larger of 44.1-vs-48 and 88.2-vs-96) plus `rate_low_band_allowance_db`.
- **The allowance is a required spec field with no default.** A spec without it FAILs "[not covered]" at every row. It is not 6 dB fitted to today's data.
  - **The dry-row gaps are a fixable converter defect:** the IIR half-band's in-band group delay near its edge reshapes the
    harmonics the amp clips. Rindu's fix is a linear-phase FIR outermost stage below 32 kHz, bit-identical above. It brought
    Rindu's dry rows to <= 0.6 dB, including the 11.025 kHz 3.0 dB case.
  - **When each amp gets the fix:** Hanwell in the 1.3.1 hotfix, the UH-20 in 0.5.0, Rindu already.
  - **Then:** the allowance will be set from each amp's post-fix healthy excess plus a stated margin, with at least 8 dB to
    every must-catch case.
- **Unchanged:** NaN and guard trips stay FAILs on their own.
- **Cost:** 4 more renders per row and low rate (the band-limited input at 48, 44.1, 88.2 and 96 kHz).

**The allowance values** (the follow-up rulings): per amp, the amp's own post-fix healthy excess over the natural
spread, rounded up to 0.5 dB, plus 0.5 dB.
- **Rindu: 1.5 dB.** The FIR build: dry, effects and random 1 rows <= 0.8 excess. The shimmer case reads 1.2 dB at 62 Hz now,
  so it's fixed. Its old 14.8 dB is 12.9 dB over the 0.4 + 1.5 limit.
  - Random 0 (fuzz 9.9, pedal level 0) is digital silence: pedal level 0 feeds the amp exactly 0, and every build renders
    about -230 dBFS. Its +2.8 / +5.2 / +8.7 dB at the low rates were ratios of rounding residue in my measurement script,
    which judged every row and never called the mute rule. Every playing Rindu row reads <= 0.7 dB.
  - **But rates_all had the same gap:** it called `muted_probe`, which only measures `mute_knobs` candidates, and pedal level
    isn't one. So now a rates_all row is silent when its own 48 kHz render measures `mute_level_db` under the base on the same
    input, whatever the knobs. Only "finite at every rate" is judged there, and the skip is logged.
    `mute_selftest` (0 failed) adds the case: a -230 dBFS row with no mute knob is skipped as silent and logged, and a playing
    row is judged.
- **Hanwell: 2.5 dB** (approved in review). Derived from the 1.3.1 developer's post-fix rows: 497f9ad, with the FIR outer
  stage and the echo and plate at >= 32 kHz below 22.05 kHz; the full tier on arm64; in
  handoffs/hanwell-131/rates_all_postfix_arm64.txt.
  - **The excess over each row's spread:** dry <= 1.0. effects 5 1.6 / 0.0 / 1.1; random 0 1.8 / 0.1 / 1.1; random 2 1.2 /
    0.7 / 0.4; random 4 0.3 / 0.0 / 0.4.
  - **The levels:** within 0.42 dB. **The guard:** 0 trips in 210 renders.
  - **The allowance:** the largest excess, 1.8, rounded up to 2.0, plus 0.5. (On 4f57b12, before the plate change, the
    effects rows had reached 2.45, which would have given 3.0.)
  - **The margins:** v1.3.0 at 36.9 and 29.1 dB is +34.4 and +26.6 over. Its pre-fix 8 kHz dry gap (3.1) FAILs by 0.6.
- **UH-20: 2.0 dB** (the rule; accepted in review). The developer's post-fix rows: fix05 b999304+ with Rindu's FirHalfband as the
  outer stage under 32 kHz; the full tier on arm64; in the UH-20 work folder (s10/rates1.txt); spec 4b4e427.
  - **The excess:** worst band over the natural spread (every spread 0.0) <= 0.7 dB except volume=10 at 8 kHz, 1.4 dB. Levels
    within 0.30 dB. random 2, 4 and 5 were skipped as silent (-75 / -105 / -71 dB re base).
  - **The allowance:** 1.4, rounded up to 1.5, plus 0.5 = 2.0 dB.
  - **The margins:** the v1.3.0-class defect (36.9 / 29.1 dB) is +34.9 / +27.1 over. The Rindu shimmer (14.8 against 0.4 + 2.0)
    is +12.4. The UH-20's own pre-fix gap (random 1, 4.3 dB at 157 Hz) would FAIL too, by 2.3.
- **Hanwell random 1** (gain 0, master 0, reverb 9.9) read +1.05 dB of level at 16 kHz in my measurement script, which
  judges every row. It plays at -96.5 dBFS, 63.2 dB under the base (-33.3 dBFS), so the suite's measured-mute rule skips it
  (>= 60 dB under). It isn't level-judged there.
- **`muted_probe` now renders the setting as the check renders it**, effects included. A return after the mute knob that still
  plays is judged, and a silent one is skipped. alias_masked and speaker_dc probe with their effects off, since they render
  that way.

**Self-test** (`guard_lowrate_selftest`, 0 failed, with an allowance of 2 dB):

| Case | Result |
|---|---|
| A linear mock right at every rate | PASS |
| +4 dB around 0.3 x the rate under 20 kHz | FAIL (3.2 dB against a limit of 0.0 + 2) |
| No `rate_low_band_allowance_db` | FAIL [not covered] |

**The re-vendor notice:**
- the UH-20 takes the converter fix (a linear-phase FIR outermost stage below 32 kHz, as Rindu's) in 0.5.0;
- every amp declares `rate_low_band_allowance_db` once its post-fix data is in.

## 2026-12-03: engine guard trips FAIL; low host rates judged against 48 kHz; every workflow in bash with pipefail; an x86_64 rates job (re-vendor `amp_sanity.py`; re-copy the `ci/` templates; new spec field `guard_report`, required; new limits `rate_low_level_db`, `rate_low_band_db`)
**Ruling** (review). Two suite gaps let a crash ship in Hanwell 1.3.0. Below about 20 kHz host rate an output pole designed
above Nyquist went unstable, and NaN reached `(int)` table indices: an out-of-bounds read on x86. The rates checks ran on arm64,
where the cast saturates and the engine's guard hid the NaN, so they passed.
1. **Guard trips are FAILs.**
   - **How they're reported:** every render now captures the renderer's stderr. Spec `guard_report: {"stderr_regex": ...}`
     names a regex whose group 1 is the render's trip count, e.g. `^guard_trips=(\d+)$`.
   - **What FAILs:**
     - Row "guard: trips outside nan_recovery": any trip, listed with rate and setting.
     - Row "guard: every render reports its count": a render that prints no count.
     - A spec without `guard_report`: "[not covered]".
   - **nan_recovery** is the exception, since tripping is the point there. It is counted and reported.
   - **Sharding:** the log goes into shard files and the merge judges every shard's log.
   - **What the developers do:** the CLI prints its trip count (sanitize and DivergenceGuard resets) on stderr at the end of
     every render.
2. **Low host rates are judged, not just checked as finite** (limits ruled later the same day, below). At 8, 11.025 and 16 kHz, `rates_all` compares the output with
   a 48 kHz render of the same band-limited input (the low-rate input brought back to 48 kHz), so only the engine's behaviour
   at that rate differs.
   - **Level:** within 0.75 dB (`rate_low_level_db`).
   - **Bands:** third-octaves from 60 Hz to 0.4 x the low rate within 2 dB (`rate_low_band_db`), the same as the other rates.
   - **Status:** the limits are provisional until measured on the three amps.
3. **CI.**
   - **Masked exit codes:** the master templates (`release-gate.yml`, `release-gate-retry.yml`, `sharding-proof.yml`) now
     declare `defaults: run: shell: bash` (`-eo pipefail`) for every step. The summary greps survive a no-match. No `|| true`
     remains on a gate; the one left is the macOS `killall` cleanup.
   - **x86_64:** `release-gate.yml` has a new job `x86_rates` on ubuntu-latest. It asserts `uname -m` = x86_64 and runs
     `--only rates_all,automation` at the full tier, with the guard rows. The verdict requires it.
   - **The amp repos' own workflows**, audited (not edited; this goes in the re-vendor notice):
     - **Hanwell** (`hotfix-1.3.1`) `build.yml:199,201` and **UH-20** (`ranges` `build.yml:199,201`; `fix05` `:207,209`):
       the reference_check tight and quick shards end `|| true` on a gate. Replace it with the master's pattern: the exit
       code reported, and a traceback or a missing JSON fails.
     - **Every workflow in all three repos:** add `defaults: run: shell: bash`. Most steps run under plain `bash -e`, so a
       pipe hides a failure.
     - **Hanwell and Rindu `pkg-audit.yml:30/31`:** `pkgutil --files ... | grep ... || true` is an audit listing, so judge
       whether it's a gate.
     - **PlistBuddy deletes and `killall` cleanups with `|| true`:** idempotent cleanup, not gates, so they're fine.
     - **Under pipefail,** a `n=$(... | grep -c ...)` that can match nothing (Hanwell `build.yml:126`, Rindu `:140`) stops
       the step. Make it `grep -c ... || true` inside the substitution only if zero is a valid count.

**Self-test** (`guard_lowrate_selftest`, 0 failed; a real subprocess renderer that prints `guard_trips=N`):

| Case | Result |
|---|---|
| No trips | PASS |
| 2 trips in a normal check | FAIL |
| Trips inside nan_recovery | PASS (counted) |
| A render that prints no count | FAIL |
| No `guard_report` | FAIL [not covered] |
| A shard's logged trip, in the merge | FAIL |
| Low rates: a linear mock right at every rate | PASS (0.00 dB) |
| Low rates: +4 dB around 0.3 x the rate under 20 kHz, finite and bounded (the old rule passed it) | FAIL (3.2 dB band at 8 kHz) |

## 2026-12-03: CI steps fail on a crash or a missing report (re-copy `ci/sharding-proof.yml`, `ci/release-gate.yml`)
**Found by** the Hanwell developer's sharding-proof run (Hanwell's Actions run 47071300295). It
went green without comparing anything.
- **What happened:** the unsharded part crashed (a Hanwell engine bug at the new low host rates, the developer's to fix). The
  template's `... --json unsharded.json | tail -3 || true` hid it, and the upload only warned "No files were found". The merge
  step then raised `FileNotFoundError: in/unsharded.json` inside a heredoc piped to `tee` without pipefail, so the job passed.
- **`sharding-proof.yml`:**
  - **Each part:** its exit code is reported, not fatal, because FAIL rows are data in a proof. A traceback in its log, or a
    missing or empty report, fails the step.
  - **The upload:** `if-no-files-found: error`, and the part's log is uploaded too.
  - **The merge step:** `set -o pipefail`. It checks that every part's report is present before merging. A traceback in the
    merge, or a missing `merged.json`, fails the step.
- **`release-gate.yml`, the reference_check shards:** the same rule in place of `|| true`. Failed rows stay the merge's verdict,
  but a crash or a missing JSON fails the shard's step. Before, only the merge noticed, as an incomplete set.
- **Checked:** both templates parse, and every step has a timeout. The only `|| true` left is the macOS `killall` cleanup.
- **Seen in the same run, still to explain:** each quick-tier shard took 87-103 min, against 70 min for the unsharded run, and
  the merge took 42 min. Either a lot of the work runs outside `pool.map` and so in every shard, or the merge recomputes a lot.
  The "N from the shards, M computed" line is missing because the merge crashed first. To be measured on the re-run after
  Hanwell's fix.

## 2026-12-03: PEAQ's spreading without spurious FP flags; reference_check FAILs when the difference audibility isn't measured (re-vendor `peaq.py`; merge into each `reference_check.py`)
- **`peaq.py`** (the UH-20 developer's finding, review item 2): every run printed numpy RuntimeWarnings (divide by zero,
  overflow, invalid in matmul).
  - **The cause:** they came at import, from `_SPREAD_NORM = _spread_raw(np.ones)`. Accelerate's BLAS matmul raises spurious FP
    flags on finite inputs (Ene 0.83-0.91, `_LOWM` <= 1), with a finite result. A real FP fault would have been invisible among them.
  - **The fix:** the lower slope is now `np.einsum("fi,ji->fj", Ene, _LOWM)`. It doesn't go through BLAS, so a real fault still
    warns. It matches the matmul within 9.1e-16 relative.
  - **Self-test** (`peaq.selftest`, 0 failed): new row "spreading without FP flags": finite under `np.errstate(all="raise")`, and
    within 9.1e-16 of the old matmul. The old matmul raises "divide by zero encountered in matmul" under the same errstate, so
    the row fails without the fix. Importing peaq with `-W error::RuntimeWarning` now succeeds. The calibration rows are
    unchanged: ODG +0.219 identical.
- **`reference_check.py`** (review item 4: a gate that doesn't measure is not a pass): "difference audibility: not
  measured" used to print and still pass.
  - **Unsharded, without `--ref-cli`:** a FAIL row, and the run exits 1.
  - **Row shards with `--ref-cli`:** a shard that holds no DI row says so and defers to the merge.
  - **The merge:** FAILs if no shard has a PEAQ row.
  - **The sanity shard:** says the audibility rows are in the row shards.
  - **Checked:**
    - Hanwell e8e51d5, one row shard without `--ref-cli`: "FAIL difference audibility: not measured", exit 1.
    - Merging two shards with no PEAQ rows: 1. With a PEAQ row: 0.
  - **`--tight` runs** (the UH-20 developer, at the review request, landed upstream). A tight run is the 32x build against its own
    stored set, with no second engine, so it has no `--ref-cli` by design.
    - It prints "difference audibility: not applicable (--tight ...; the gate is the --ref-cli run)" and doesn't FAIL.
    - Its `--json` carries `"tight": true`.
    - The merge: tight files only need no PEAQ row. Tight and non-tight files merged together FAIL, since they are two
      different gates. Otherwise some shard must hold a PEAQ row.
    - The rules are now functions (`audibility_unmeasured`, `merge_audibility`). `--cli` is optional with `--selftest` and
      `--merge`.
    - The release run (non-tight, with `--ref-cli`) still has to show real PEAQ and NMR rows.
  - **Self-test** (`reference_check.py --selftest`, new; 0 failed):

    | Case | Result |
    |---|---|
    | A tight shard without `--ref-cli` | no FAIL |
    | A non-tight unsharded run without `--ref-cli` | FAIL |
    | A non-tight row shard without `--ref-cli` | FAIL |
    | A row shard with `--ref-cli` and no DI row | defers to the merge |
    | A merge of tight files only | 0 |
    | A non-tight merge with no PEAQ row | 1 |
    | Tight and non-tight files merged | 1 |
    | A non-tight merge with a PEAQ row | 0 |

## 2026-12-03: `--stamp` refuses an unrebuilt binary (re-vendor `amp_sanity.py`)
**Ruling** (from Rindu's `handoffs/rindu-work/stamp_built.py`; a developer once restamped CLIs without rebuilding them).
- **The rule:** `amp_sanity.py --stamp` exits 1 with "rebuild, then stamp" when a CLI's mtime is older than the newest
  `engine_sources` file. A source edited after the build can then never be stamped as built. The run-time guard still compares
  content.
- **What developers do:** stamp only in the build step, chained `compile && stamp`. Never stamp on its own.

**Self-test** (`stale_selftest`, 0 failed): a source edited after the build (newer than the CLI), then `--stamp` on the
unrebuilt CLI: refused ("... edited after it was built: rebuild, then stamp"). The content-guard cases still pass.

## 2026-12-03: channel collapse judged on the amp's own input (re-vendor `amp_sanity.py`)
**Ruling** (from Rindu random 129; the same rule as blocking ruling (a)). On Rindu's f3 full run, random 129 FAILed
"one channel collapses" on 0.53% of the playing, just over the 0.5% `dropout_frac`.
- **The setting:** volume 10, glass 10, a ping-pong echo at 181 ms (repeats 0, the right side half again as long), drive 7.3,
  fuzz 10, level 1.9.
- **What happened:** at 3.88-3.89 s the guitar is loud (-34 dB), but the starved fuzz has gated (its output at -61 dB). So the dry
  is gone, L's shorter echo has ended (-45 dB), and R's longer echo still rings (-25 dB). That is the pedal's netlist-verified
  gating plus the echo's designed stereo, not the amp losing a channel.
- **The change:** where the spec has `pedal_tap_arg`, `fuzz_one` judges the collapse on frames where the amp's own input plays.
  That's the pedal-output tap blocking already renders (high-passed at 20 Hz), with the same threshold: within 30 dB of its
  loudest. There is no other exemption.
- **Unchanged:** specs without a tap keep the guitar-input mask.
- **The developer's data** (Rindu random 129, on the same render): 0.00% of 340 loud frames with the tap mask, against 0.53% of 376
  with the guitar mask.

**Self-test** (`collapse_tap_selftest`, 0 failed; a stereo mock with a pedal tap):

| Case | Result |
|---|---|
| The pedal gates for 300 ms while the guitar plays; echo tails 25 dB apart (L -50, R -25 dB) | PASS on the tap mask |
| The same with no tap (the guitar mask) | FAIL (8.0%): the old rule is kept for amps without a tap |
| One channel drops 40 dB for 300 ms while the pedal plays | FAIL (7.9%) |

`detector_rulings_selftest` (blocking against the tap) still passes, 0 failed.

**The re-vendor notice** (Hanwell, the UH-20): this change comes with the next re-vendor. It applies only to amps whose spec
names a pedal tap.

## 2026-12-02: the silence_moves gate (re-vendor `amp_sanity.py`; in the ci tier too; new limits `silence_move_dbfs`, `silence_move_after_s`, `silence_settle_db`)
**Ruling** (from Rindu's review). Rindu had a real thump at -21 to -24 dBFS, 600-650 ms after Glass moved 10 -> 0 in
silence: a smoother's final snap switched the engine's subtracted rest voltage. The switch and silence-pop checks judge only the
first 50 ms after a move, so it never showed.
- **The gate (`t_silence_moves`):**
  - **The moves:** every knob and switch, including effects, moves in silence both ways across its range.
  - **The ramps:** a jump, plus automation ramps over 50 and 500 ms (one value per 64-sample block; a switch steps through its
    listed values). The ramped path is what exposed Rindu's bug.
  - **Contexts:** every context in full and deep; the first and the last in quick and ci.
  - **The pop limit:** the peak from the move until 3 s after the ramp ends may not pass -60 dBFS. Where louder, the limit is
    6 dB over the two settings' own still renders, so an amp's modelled hiss is not a pop.
  - **Settled:** the last second (2-3 s after the ramp) must match the target setting's still render within 1 dB (or both
    under -100 dBFS). Otherwise it FAILs "not settled", because a smoother still moving can't be judged in the window. This
    covers "until the smoother provably settles": a smoother slower than 2 s fails instead of being missed.
  - **No knob moves in the renderer:** FAIL "[not covered]".
- **CI:** added to `CI_TESTS`. On the scratch builds at the ci tier (2 jobs): UH-20 75 s, Rindu 178 s, Hanwell 200 s. The ci-tier
  self-test still runs in 6 s on its mock.

**On the scratch builds** (ci tier):
- **Rindu, the working tree from before the fix:** Glass FAILs -24.3 dBFS, 418-686 ms after the move (10 -> 0, the jump and
  both ramps, base), with its first 50 ms at -85 to -162 dBFS. This is the reported thump, which the old 50 ms window missed.
  The other 17 knobs pass.
- **UH-20 1f857c1:** a new finding. Drive FAILs -55.6 dBFS 46 ms into the 50 ms ramp, 0 -> 10, in the hot context. The other 10
  pass. This scratch build is older than the developer's current tree.
- **Hanwell e8e51d5:** all 12 pass; the loudest is -111 dBFS (Echo).

**Self-test** (`silence_moves_selftest`, 0 failed; a mock knob with an 80 ms smoother):

| Case | Result |
|---|---|
| A thump at the smoother's final snap (558-584 ms) | FAIL; its first 50 ms are silent (-300 dBFS) |
| A thump only on a ramped path | the jump alone PASSes, the ramps FAIL it: the ramps are needed |
| A thump 20 ms after the move | FAIL |
| A clean knob and switch | PASS |
| Modelled hiss at -55 dBFS, the same at every setting | PASS |
| Output still drifting 3 s after the move | FAIL "not settled" |
| No automation | FAIL |

**The re-vendor notice** (Hanwell, the UH-20): run the gate.

**Ruling** (decided 2026-12-02): the gate is accepted. The UH-20 Drive pop is assigned now rather than with the notice: it is
item 5 in handoffs/UH20_HANDOFF.md and blocks 0.5.0. The successor developer checks it on the current tree and fixes the cause
before release.

## 2026-12-02: audit for pool results read more than once (re-vendor `amp_sanity.py`; self-tests only)
**Request** (review, after the knob_lag crash). The knob_lag crash came from a pool result read more than once: a real pool's
`map` returns a one-shot iterator. This audit looks for the same bug class everywhere else.
- **Scope:** all 76 `pool.map` calls in `amp_sanity.py`, `reference_check.py` and `perceptual.py`.
  - Most are wrapped in `dict()` or `list()`.
  - 22 are read directly: 2 in reference_check and 20 in amp_sanity. Each is either one `for` loop over the result or one tuple
    unpacking, so each is read once. Three of the 20 are in the shard self-test's mock check, which reads `r4`, `res` and `r3`
    once each.
  - `ShardPool.map` returns a list, so sharded CI runs couldn't have hit this. Only unsharded local runs on the plain
    ThreadPoolExecutor could.
  - perceptual.py makes no pool calls.
- **Found:** nothing besides knob_lag, which is already fixed.
- **Self-tests:** all 16 mock pools in `amp_sanity.py` now return a one-shot iterator, as `ThreadPoolExecutor.map` does.
  - The 15 self-tests that use them all ran with 0 failed: switches, speaker_dc_zero, cliffs_thd, std_music, quarters_strict,
    low_rate_block, pluck_rise, detector_rulings, switch_in_real, alias_music_mute, cliffs_hs_live, quarters_extra,
    level_switches, pristine_limits and onset_reference. knob_lag also passed.
  - The other self-tests already used a real ThreadPoolExecutor.
  - A result read twice in any of these checks now fails its self-test, as knob_lag's did.

## 2026-12-02: the knob_lag gate (re-vendor `amp_sanity.py`; new spec field `knob_snap`, required; each CLI needs an argument that bypasses its parameter smoothing; new limits `knob_lag_db`, `knob_lag_ms`, `knob_lag_pole_ms`, `knob_lag_floor_db`, `knob_lag_static_db`)
**Ruling** (from Rindu's review). Rindu's Glass got an 80 ms one-pole ramp to kill a silence pop. The step and HF-burst
checks passed, but while playing the knob trailed by up to 4.3 dB (level and 2-8 kHz) and stayed more than 0.5 dB off for 200-250
ms. The suite had no check for a knob that follows late.
- **The gate (`t_knob_lag`, full tier and quick, not the per-push ci tier):** every knob and switch jumps mid-chord (the held
  chord, 0.5 s in), up and down across its range, in every context (quick: the first and the last).
  - **What is compared:** the render's level and octave-band energies (125 Hz to 8 kHz, plus 2-8 kHz), in 20 ms frames every 5 ms.
  - **The reference:** the ideal moves, rendered with the engine's parameter smoothing bypassed (spec `knob_snap`): the instant
    jump, and the knob on a 20 ms one-pole delivered per 64-sample block. Switches use the instant jump only (no in-between values).
  - **The limit:** from 150 ms after the jump, no frame may lie more than 0.5 dB outside the span between those two references.
  - **What is not judged:** frames and bands more than 40 dB below the playing before the jump.
  - **Reported per knob:** the worst trail after 150 ms (direction, context, band, time), the largest trail at all, and how long
    it stayed past 0.5 dB.
- **Why a span, and why the references must move:** the circuit's own memory keeps any difference in the knob's path for its
  time constant. On a mock with a 300 ms compressor:
  - a 20 ms smoother read 0.54 dB against the instant jump alone;
  - an unsmoothed knob read 0.54 dB against the 20 ms move alone;
  - an unsmoothed knob read 4.20 dB against the target setting rendered still.

  Rendering the references through the same engine, with only the smoothing bypassed, keeps the memory in both renders, so
  anything from instant to the ideal 20 ms passes and a slower smoother does not.
- **`knob_snap` (spec, required):**
  - `{"arg": {<key>: <value>}}`: the renderer argument that bypasses the engine's parameter smoothers, and nothing else.
  - `{"none": "<why>"}`: the engine has no parameter smoothing. Nothing can then be measured, so each knob gets a WARN row.
  - **Guards:**
    - A missing or malformed `knob_snap` FAILs.
    - A snap that changes the sound before the jump by more than 0.1 dB FAILs, since it must bypass smoothing only.
    - A snap that changes no render FAILs: the renderer ignores it, or `none` should be declared.
- **Cost on the real builds:** 406 (Hanwell), 432 (Rindu) and 434 (UH-20) renders of 3 s at 0.6-1.7 s each, so 1-3 min at 4 jobs.
  The jump lands at the intended sample in all three CLIs, and 300 moves per render parse fine. None of the CLIs has a snap
  argument yet, so the gate FAILs "[not covered]" on all three until each adds one.
- **The re-vendor notice** (Hanwell, the UH-20): add a snap argument to the CLI that bypasses every parameter smoother (knob
  glides, switch crossfades), declare it in `knob_snap`, and run the gate.

**Self-test** (`knob_lag_selftest`, 0 failed; a mock whose Glass-like knob moves the level 3 dB and 2-8 kHz 6 dB, into a 300 ms
compressor):

| Case | Result |
|---|---|
| An 80 ms one-pole | FAIL (0.96 dB at 150 ms; largest 4.04 dB) |
| A pair of 30 ms poles | PASS (0.23 dB) |
| No smoothing (knob, drive, switch) | PASS (0.00 dB) |
| A 20 ms smoother on a 10 dB drive into the compressor | PASS (0.00 dB) |
| The references alone (jump only / 20 ms move only / still target) | 0.54 / 0.54 / 4.20 dB: each would misjudge |
| A switch with an 80 ms crossfade | FAIL (0.71 dB) |
| No `knob_snap` | FAIL |
| `knob_snap.none` | WARN |
| A snap that changes the static sound by 0.5 dB | FAIL |
| A snap the renderer ignores | FAIL |

The pass for the pair of 30 ms poles depends on the knob's size. Its residue at 150 ms is 4% of the move, so it passes a knob
whose full-travel effect is under about 12 dB. A master volume smoothed that way to near silence would trail more, if that
stretch stays within 40 dB of the playing.

**First real amp** (Rindu, the developer's run, 2026-12-02; the CLI's `smooth=0` calls `Engine::setSnapSmoothing`):
- **The snap row:** it bypasses smoothing on Bass, Body, Clip, Cut, Glass, Master, Treble and Volume. Sag has no smoother.
- **The gate, with Glass on two 30 ms poles:** 10 PASS, 1 FAIL.
  - Within 0.00 dB from 150 ms on: Volume, Treble, Bass, Body, Cut, Master, Sag. Clip read 0.11 dB, though it trailed 5.43 dB
    at 35 ms, until 100 ms.
  - **Glass FAILed:** 0.78 dB at 150 ms, going 10 -> 0 at Master 10, in the 8 kHz octave. It trailed 9.0 dB at 15 ms and stayed
    past 0.5 dB until 175 ms. Its 8 kHz effect is larger than the mock's, so two 30 ms poles are too slow for it.
- **The fix:** two 25 ms poles on Glass. It now passes at 0.29 dB from 150 ms on, and still holds the silence-pop limit (-61.2
  dBFS worst, against -60). This is the trade-off the review ruling expects the developer to show.

**Fix** (2026-12-02, found by the Rindu developer): on a real pool the gate crashed ("max() arg is an empty sequence"). A
ThreadPoolExecutor's `map` is a one-shot iterator, and the first knob's pass consumed it. The results are now a list. The
self-test's mock pool now returns an iterator as a real one does: without the fix it raises the same error, and with it, 0
failed.

**Confirmed** (decided 2026-12-02):
- **The reference is the span:** the output is judged against the range between the instant jump and the ideal 20 ms move. The
  circuit's own memory doesn't count as lag.
- **"[not covered]" stays a FAIL:** no `knob_snap`, or no knob moves in the renderer.
- **Large-travel knobs, no exception:** the rule stays as it is. If a wide-range knob (Master, Volume) trips it, that amp needs a
  faster smoother on that knob, and it must still pass clicks. That trade-off is the developer's to show, with both gates passing.

## 2026-12-02: the held chord's attack window starts at the note, not at the render's first sample (re-vendor `amp_sanity.py`; per-amp floors derived from netlist renders are re-derived on the aligned window)
**Ruling** (from the Rindu developer). `attack_db` took "the first 30 ms" from the render's first sample, so the window
included the renderer's latency.
- **Rollout** (decided 2026-12-02):
  - **Rindu:** re-vendors now, with the stamp guard below. It adds `engine_sources` and `--stamp` to its local scripts and CI, and
    proves the guard trips on an unrebuilt source edit.
  - **Hanwell and the UH-20:** stay on their current vendored suites until Hanwell 1.3.0 ships, then get the normal re-vendor notice.
    That notice must tell them to re-derive any netlist-based attack floors on the aligned window.
  - **Verify binaries too** (decided 2026-12-02, for the same notice): Rindu caught a stale verify helper, `plugin_nodes`, built
    on an old taper, that read 0.88 dB off in ac_check. Rindu now stamps every binary built from engine sources, verify tools
    included, and each verify script runs a fresh check before it renders (`hardware/verify/fresh.py`, wrapping
    `stale_binaries`). Hanwell and the UH-20 must do the same for their SPICE and verify binaries, and prove that a stale one
    FAILs.
- **The evidence:** Rindu's engine output is about 1 ms late (its converters plus the 0.25 ms swell lookahead). A netlist render
  (ngspice, no converters) is aligned exactly. On the held chord at Volume 10, Drive 0, the engine's speaker node read 2.94 dB, the
  netlist 2.98 and the engine's rendered output 2.75: the 0.2 dB gap was the window, not the circuit.
- **The change:** `attack_db(y, x=None)` moves y earlier by the renderer's latency before windowing. Both windows (attack, and
  decay) shift.
  - **With the input:** `render_lag` finds the cross-correlation peak within +-10 ms (the same search as onset_duck_measure).
    It's a separate function, so the onset measure's version hash, and with it every measured onset JSON, stays valid.
  - **Without it:** `onset_lag` uses the first sample within 40 dB of the render's peak.
- **Callers:** the cliffs' attack ends, switch_dead and the quarters now pass the held chord as x. Rindu's
  `hardware/verify/drive_floor.py` passes its input chord too (the Rindu developer's side).
- **What moves:** quarter and switch_dead attack readings move by the engine's latency effect. Comparisons between two settings of
  one engine barely change, since the latency is the same at both. Floors derived from netlist renders (spec `quarter_floors`
  `attack_db`) are re-derived on the aligned window by each repo's developer.

**Self-test** (`attack_align_selftest`, 0 failed): a held chord through a soft clip and a low-pass, at 0, 1, 1.37 and 5 ms of
latency (fractional delays). The attack reads within 0.012 dB of the reference both with and without the input (limit 0.02).
The unaligned window moves 0.603 dB at 1 ms, so the test fails without the fix.

**On the real builds** (scratch, every quarter knob at 0 and 10 in every context, the held chord, cab off):

| Build | Renders | Latency found (samples at 48 kHz: min / median / max) | Aligned minus old attack, dB (min / median / max) |
|---|---|---|---|
| Hanwell e8e51d5 | 126 | 3 / 5 / 12 | +0.015 / +0.034 / +0.049 |
| Rindu working tree | 144 | 13 / 16 / 21 | +0.046 / +0.116 / +0.204 |
| UH-20 1f857c1 | 112 | 3 / 5 / 7 | +0.020 / +0.040 / +0.076 |

- The cross-correlation and onset-threshold latencies agreed within 0.5 ms on every render.
- No render locked onto a neighbouring period: the held chord's strings only line up every 24 ms, outside the +-10 ms search.
- The spread within each amp is the settings' own filter delay.

## 2026-12-02: every CLI must carry a build stamp matching the checked-out engine sources, mandatory (re-vendor `amp_sanity.py`; merge into each `reference_check.py`; new spec field `engine_sources`, required; new mode `amp_sanity.py --stamp`; the CI templates stamp at build time) — goes out with the next re-vendor, after Hanwell 1.3.0 ships
**Rulings** (all three amps, from the UH-20's stale-binary guard). A cmake call with a bad target name built nothing, and a
later run measured the previous engine without any error. The first version compared mtimes, and the CI templates touched their
downloaded CLIs to make that work. Review rejected it: `touch build/*` turns the guard off in CI, since any binary would pass. So
the guard now compares content.
- **At build time:** `amp_sanity.py --stamp CLI [CLI ...] --spec SPEC` writes `<cli>.stamp` beside each CLI. The stamp holds a
  SHA-256 of the spec's `engine_sources` files, plus the commit SHA, the file count and the globs.
  - **The hash:** every file the globs match from the repo root, sorted by path, each hashed as its path and its bytes.
  - **`engine_sources`:** a list of globs, e.g. `["source/dsp/*.h", "source/dsp/*.inc", "tools/<amp>_cli.cpp",
    "extern/rootstock/include/rootstock/**/*.h"]`.
- **`amp_sanity.py`:** before the first render, `stale_binaries` recomputes the hash from the checkout. It checks every CLI the
  run uses: `--cli`, `--cli32`, and the spice_null OS-1 `engine.cli`.
  - **What stops the run:** a missing CLI, a missing or unreadable stamp, a stamp whose hash differs from the checkout's ("built
    from other sources ... rebuild it"), or a spec with no `engine_sources` or none matching (no guarded import, no default).
  - **How it stops:** a FAIL row "binaries", then exit 1 before any render, in every mode. A shard stops too, so its merge FAILs
    on the missing shard.
  - **What it catches that mtimes missed:** a source edited after the build whose mtime is older than the CLI (a checkout, an
    rsync, an extracted archive).
- **`reference_check.py`** (the master, Hanwell's copy, and each amp's copy by hand): the same check before any render, on `--cli`
  and `--ref-cli`. The OS-1 CLI is left out, since reference_check never uses it. It prints the FAIL, writes a failed
  "binaries" row to `--json`, and returns 1. `--merge` renders nothing and is not checked.
- **CI templates:** no `touch`. The build job sets up Python and runs `--stamp` on the CLIs it built (the OS-1 build too, where
  `OS1_BUILD` is set), so the stamps upload in the `clis` artifact. Every shard, reference_check and merge job recomputes the
  hash from its own checkout of the same commit. The sharding-proof merge job copies the `.stamp` files with the CLIs. The same
  check runs locally and in CI.
- **What the developers do:** add `engine_sources` to the spec, and run `--stamp` after every CLI build (the UH-20's
  `tools/build.sh` and `check_fresh.py` can call it in place of their mtime checks).

**Self-test** (`stale_selftest`, 0 failed):

| Case | Result |
|---|---|
| A matching stamp | PASS |
| A source edited after the build, its mtime set older than the CLI's | FAIL ("built from other sources ...") |
| No stamp | FAIL ("no build stamp (run amp_sanity.py --stamp after building it)") |
| A missing CLI | FAIL ("missing") |
| No `engine_sources` | FAIL |

**On the real builds** (scratch, 2026-12-02): Hanwell e8e51d5 (15 files), Rindu working tree (13), and UH-20 1f857c1 (14, with
its OS-1 build) stamped and read back fresh. A copy of the Hanwell CLI without a stamp stopped `amp_sanity.py` with the FAIL row
and exit 1 before any render. Both CI YAMLs parse, and every step has a timeout.

## 2026-12-02: the `volume` knob class; the gain class's main measure is PDL + onset (re-vendor `amp_sanity.py`; new spec field `knob_class_reason`)
**Rulings** (from the UH-20 law search: no Volume law and no Drive law can meet the onset half rule, for physical
reasons, so the measure definitions were fixed rather than the amps bent to them).
1. **The new class `volume`:** a pot that sets the level into a later gain stage after an earlier stage has already set the
   breakup (a post-V1 preamp volume). Its bottom range is a level control by physics; its top range is gain.
   - **The rules:**
     - no half rule;
     - the quarter floor counts loudness >= 1 LU as well as the gain measures;
     - its breakup onset must be monotone (0.5 dB tolerance);
     - the cliff rule applies.
   - **The spec must justify it:** a one-line circuit reason in `knob_class_reason`, or the classes row FAILs.
   - **Its 5 -> 10 half must move a gain measure** (onset or PDL) by >= 1 dB in some quarter, or the row FAILs "a level control,
     class it level". A pure level knob cannot hide in this class.
2. **The gain class's main measure is the composite PDL + onset:** the per-quarter |change| of each, summed, everywhere. PDL is on
   the real DI with its -30 dB floor, or the synthetic DI's where there is none.
   - **Why:** more gain is heard both as dirtier at a given pick (PDL, which saturates in high-gain amps) and as breaking up at a
     softer pick (onset, which barely moves in a blend drive). Each measure alone has a blind spot the other covers.

**Self-test** (`quarters_strict_selftest`):
- **A post-stage volume mock** (0-5 the level into a fixed stage, 5-10 +3 dB of drive a unit) PASSes without the half rule.
- **A level control classed volume** FAILs ("moves no gain measure"), and one without a reason FAILs the classes row.
- **On numbers:**

  | Case | 0-5 share | Result |
  |---|---|---|
  | Hanwell e8e51d5's Gain (onset -8.1 / -21.5 / -33.2 / -37.0 / -41.2 dBFS; PDL by quarter 19.4 / 3.2 / 0.4 / 0.3) | 85 % | FAIL |
  | An even onset with a flat PDL | 50 % | PASS |
  | A blend drive (PDL 4 a quarter, onset 0 / 0 / 1 / 8) | 32 % (68 % in 5-10) | FAIL on the sum |

  For the blend drive, onset alone read 100 % in 5-10 and PDL alone 50 %.
- **The existing even and bunched mocks** read 56 % and 93 % on the composite.

## 2026-12-02: monotone on the knob's core band; the supply's composite main measure (re-vendor `amp_sanity.py`; new limit `quarter_sag_db`)
**Rulings** (from the UH-20's deep quarters run).
1. **Monotonicity is judged on the knob's CORE band:** the third octaves within 3 dB of its peak |0 -> 10 level-matched
   difference|, with the same 0.5 dB tolerance.
   - **Why:** a level-matched treble move tilts the whole spectrum. The derived band (within 6 dB of the peak and at least half of
     it) took in all 22 third octaves, and UH-20 Treble failed on 62 Hz.
   - **Unchanged:** the half rule keeps the derived band.
2. **The supply's main measure is a composite** (`sag_components`): the per-quarter |change| of soft-pick THD, comp6, squash (the
   held chord's first 30 ms over 100-400 ms) and sustain, summed, the same in every context.
   - **Why:** where the supply barely moves at soft levels, soft THD sits still until the top (UH-20 at Master 10 / Volume 7: 87 %
     in 5-10) while squash, compression and sustain move evenly.
   - **The quarter floor:** at least 1 dB on one component (`quarter_sag_db`).
   - **Always measured:** comp6 and sustain for every sag-class knob, listed in `quarters.extra_measures` or not. A component
     that cannot be measured is NaN, and the row FAILs.

**Self-test** (`quarters_strict_selftest`):
- **A shelf with a cut inside its core** (80 Hz, -9 dB over 7.5-10) FAILs as not monotone.
- **A 2 kHz treble shelf with a +2 dB 62 Hz wobble at 5** PASSes. 62 Hz is in the derived band but not the core; on the derived
  band it read 1 reversal.
- **The composite:** with soft THD 98 % in 5-10 but comp6, squash and sustain moving evenly, it reads 57 % (PASS). With all four
  bunched it reads 95 % (FAIL).

**On the amps:** Hanwell e8e51d5, Rindu (working tree) and the UH-20 1f857c1 re-run on these rules after the sharding proof frees
the machine; the results follow in a later entry.

**`ci/release-gate-retry.yml` retries infrastructure failures only** (the review limit, 2026-12-02).
- **How:** it fetches the failed run's jobs and asks `ci/retry_decide.py`, copied next to it. A failed job with no failing step
  is an infrastructure failure: no runner, a lost runner, or a cancellation by the runner. A job with a failing step is a real
  result.
- **When it retries:** only if some job failed on infrastructure and every job with a failing step is a downstream aggregator
  (merge*, reference_merge*, verdict*). It retries once, on attempt 1.
- **Self-test** (`retry_decide.py --selftest`, 5 cases, 0 failed):

  | Case | Decision |
  |---|---|
  | A shard never got a runner, and its merge failed downstream | retry |
  | A lost runner | retry |
  | A shard's step ran and failed | no |
  | A real failure beside an infrastructure one | no |
  | Only the merge failed, with nothing missing | no |

## 2026-12-02: merged-move windows judged by HF share, a PDL residue floor, the sharded reference_check as the master copy, the release gate's step timeouts (re-vendor `amp_sanity.py`; `reference_check.py`: Hanwell's f2b6f35 copy is now the master; new limit `quarter_pdl_floor_db`; new spec field `pedal_tap_arg`; new limit `fuzz_block_floor_db`)
- **Blocking against the amp's own input** (the review refinement, after Rindu's random 174: a starved fuzz's netlist-verified
  gating, passed straight through by a linear amp).
  - **The tap:** the spec's `pedal_tap_arg` names the renderer's argument that writes the pedal-output tap to a file, for Rindu
    `pedal_tap=TAP.wav`: what the amp's input sees, after the pedal and its relay, at the output's length and latency.
  - **The change:** an output dip counts only beyond the tap's own dip over the same window. Time-based effects stay bypassed,
    and the pedal stays in the chain. It applies to every amp with a pedal in front.
  - **The tap is high-passed at 20 Hz first.** A starved fuzz leaves DC on its output (0.0126 FS on Rindu) that the amp's input
    coupling blocks; raw, it holds the tap's envelope up through decays.
  - **Both drops are clamped at `fuzz_block_floor_db` (40 dB).** Past that a frame is silent, and comparing two silences' depths
    (exact zeros against a tap's residue) read a gated pedal as blocking.
  - **Without a tap:** the dip is judged against the guitar input, as before.
  - **Self-test:** a gating pedal (with the fuzz's DC on the tap) into a linear amp PASSes; the amp's own bias shift FAILs, both
    injected and pedal-driven (50 ms beyond its input).
- **Merged-move windows** (the review ruling on the UH-20's 8 kHz / blocks-of-257 case). Where an odd block size holds two or more
  of a walk's moves in one block (`merged_windows`: the 20 ms windows within one block of it), the two renders got different
  automation.
  - **The change:** there the block-size differential gives way to the HF-share metric on the odd-block render itself, at every
    rate. A merged fade-in raises every band together; a discontinuity still reads.
  - **Reported:** the automation summary row gives the number of such windows.
  - **Self-test:** at 8 kHz, blocks of 257, Master 2 -> 8 -> 2 with both moves in one block. Glided, it PASSes. Applied at once,
    it FAILs: +88 dB HF share inside the merged window, which was 7 windows. The unmerged block-edge click still FAILs on the
    differential (39.3x).
- **PDL residue floor** (approved in review). A quarter's PDL change counts only where the larger end is at least -30 dB, the THD
  floor's counterpart: on the puzzle lead, PDL reads about medium THD + 35 dB at low distortion. A THD -85 -> -115 dB mock had read
  7.5 dB of PDL a quarter.
- **The older quarters mocks:**
  - The THD-floor and release-knob mocks declare `knob_class` "level".
  - The release-only knob's "without the extra measure it FAILs" assertion is retired: the ruled PDL measure now sees its release
    change (1.6 dB in 0-2.5). What is still asserted: its sustain moves in every quarter, a dead knob still FAILs, and no THD
    residue carries it.
- **`reference_check.py`:** Hanwell's f2b6f35 copy, with `--shard K/N | sanity` and `--merge`, is now the master verbatim. The
  master was also behind on Hanwell's DEFAULTS and presets. The UH-20 and Rindu merge the shard and merge code into their own
  copies by hand.
- **`ci/release-gate.yml`:**
  - **reference_check sharded:** NR (4) row shards plus "sanity" on ubuntu, then `reference_merge`, which asserts the sanity
    file exists and runs `--merge`; the verdict requires it.
  - **Every one of its 93 steps has its own `timeout-minutes`,** after Hanwell's CI hung 4.5 h in a WASM parity step.
  - **Concurrency:** NF 5, ND 9, NR 4 + sanity and check_samples make 20 Linux jobs; the install check runs on macOS.

## 2026-12-02: low host rates, 1- and 2-sample block ramps, tone knobs monotone in their band, the pluck's late rise gated, walk HF clicks by HF share (re-vendor `amp_sanity.py`; new spec fields `ramp_knob`; new limits `walk_track_db`, `tone_reverse_db`)
**From Rindu's review and a further review, all amps.**
- **Low host rates.** Rindu's effects set filters above Nyquist at 8, 11.025 and 16 kHz and blew up, reaching 1e25 or inf.
  - **rates_all:** now renders 8, 11.025 and 16 kHz, judged finite and bounded (peak under `walk_peak_dbfs`). Their level
    against 48 kHz is a diagnostic: the input itself loses everything over a quarter of 16 kHz there.
  - **The walks:** run at 8 and 16 kHz too, judged finite, bounded, settled, with a tail that dies.
  - **Deep convergence:** adds 11.025 kHz.
  - **The HF click metric:** does not apply under 16 kHz, since there is no band above 4 kHz. `hf_frames` keeps its high-pass
    under Nyquist.
  - **Side effect:** the walk list changed, so the random walks at the other rates differ from earlier runs.
- **Tiny host blocks.** Rindu 2.2's glides froze in 1- and 2-sample blocks: the knob held through a ramp, then jumped at its end.
  `ramp_tracking` ramps the ramp knob from 30 % to 70 % over 1 s, as 501 per-block updates 2 ms apart, at the default block size
  and in blocks of 1 and 2. The 10 ms level must stay within `walk_track_db` (1 dB) of the default.
  - **The ramp knob:** spec `ramp_knob`, else the first level knob, else the first gain knob.
- **Tone knobs monotone in their band** (via the UH-20 developer). The UH-20's Bass shelf lifted 63-80 Hz but lowered
  200-400 Hz in its top quarter, and every quarter's largest change still passed.
  - **The rule:** every third octave of a tone knob's derived band must move with its own 0 -> 10 direction in every quarter. A
    quarter that moves a band against it by more than `tone_reverse_db` (0.5 dB, level-matched) FAILs as "not monotone".
- **The pluck's late rise, gated in pump** (review, via the UH-20 developer; the "dip that swells back" case). For every
  `pump_grid` case (or the hot corners), a 0.3 FS 196 Hz pluck, cab off: the 5 ms envelope's largest 30-300 ms after the onset,
  less its largest in the first 10 ms, must be at most `pump_db` (1.0 dB). The UH-20 puts Bass 7.5 and 10 in its `pump_grid`.
- **Walk HF clicks, refined** (approved in review, 2026-12-02): a frame's HF *share* (its HF less its own broadband level)
  must not rise 6 dB over the sides. A
  level step raises the HF and the rest together. The absolute-HF version flagged the UH-20 walk's Master 0 -> 6.6. The finding
  remains on the share measure, and is real: from Master 0 the UH-20's level rises within about 1 ms (largest step at +0.75 ms),
  where from Master 0.3 it glides over about 11 ms.

**Self-test** (`low_rate_block_selftest`, `pluck_rise_selftest`, and `quarters_strict_selftest`'s case (e)):
- **The low rates are listed** and the HF metric runs at 8 kHz.
- **A frozen glide in tiny blocks** reads 7.9 dB and FAILs; a tracking one reads 0.00.
- **An instant level step** FAILs the HF-share metric (+73 dB), and so does the same step in a quiet passage, the chord at
  -40 dBFS rms (added in review).
- **A plain pluck** reads -0.44 dB; a duck-and-swell (gain 1 -> 0.7 -> 1.8) reads +2.67 and FAILs.
- **An even shelf plus a 125 Hz cut growing over 7.5-10** FAILs as not monotone.
- **The two older quarters mocks** now declare `knob_class`.

**Runs on the amps** (scratch builds, the newest suite):
- **Hanwell e8e51d5, quick, `--only fuzz,automation,speaker_dc,presets`:** 0 FAIL of 24.
- **Rindu (working tree), full, the same checks:** 2 FAIL of 28. Random 174 blocks for 20 ms with the time-based effects
  bypassed: volume 5.4, bass 10, cut 10, master 1.6, glass 9.6, sag 10. The other random settings pass: the starved-fuzz +
  echo case (129) and the old speaker_dc random 26 now pass.
- **UH-20 40c41f5, quick:** automation 3 of 12 walks flagged by the HF metric.
  - **44.1 kHz walk 2:** the Master 0 -> 6.6 onset above.
  - **16 kHz walk 1:** +12 dB, 3 ms after Presence jumps 8.9 -> 3.1.
  - **16 kHz walk 2:** +17 dB, 6 ms after Master 4.2 -> 8.3.

  The ramp in blocks of 1 and 2 passes (0.01 dB).

## 2026-12-02: three detector rulings (Rindu's review): blocking's scope, walk clicks by block-size differential plus an HF metric, speaker modes must be periodic (re-vendor `amp_sanity.py`; new spec field `fx_pre`; new limits `walk_block_margin`, `spk_mode_period_tol`)
**Rulings** (all amps, from three Rindu full-tier FAILs that were detector edge cases).
1. **Blocking is a bias shift in the amp.** Time-based effects after the amp cannot cause it, only mimic it, as an echo tail ending
   does.
   - **The change:** `fuzz_one` and the presets measure blocking at the amp's output, with the time-based effects bypassed:
     `fx_knobs`, less any listed in the new `fx_pre` (an effect ahead of the gain stages stays in). Pedals and the amp stay in.
   - **What else moved:** the old skip for `fx_dynamic` (swell) is gone for blocking, since the swell is now bypassed.
   - **What still covers the effects:** ghost and the effects' tails keep their own checks.
2. **Walk clicks.**
   - **At an odd block size:** a 20 ms window counts only where its step ratio is over `walk_click_ratio` (3.0) AND over
     `walk_block_margin` (1.25) x the same window's ratio in the same walk at the default block size. The ratio is the
     window's largest sample step over its neighbours'.
   - **The default-block walk must also pass the HF click metric** (`walk_hf_clicks`). A 2 ms frame of energy above 4 kHz is a
     click where it is over 6 dB above the loudest frame 10-30 ms before AND 10-30 ms after, and over -45 dB re the note.
     This replaces the step ratio for walks at the default block size, and catches a click that does not depend on the block
     size, such as a knob applied instantly.
   - **No knob glide changes** to satisfy the detector.
3. **Speaker modes must be periodic.** A pair of post-playing half-cycles counts as an underdamped mode only where the half-cycles
   it closes have lengths within `spk_mode_period_tol` (30 %) of their median (`lf_mode_pairs`). The held-DC magnitude and
   duration limits are unchanged, so a step is still judged by them.

**Self-test** (`detector_rulings_selftest`):
- **Blocking:** a mock whose echo ends in a 60 ms dip PASSes. The same mock at drive 9, a bias-shift dip with the echo off,
  FAILs ("drops out for 50 ms").
- **A 27 ms drive excursion** (1.7 -> 7.4 -> 1.7, glided, the same at every block size) PASSes. That is Rindu's 96 kHz walk 2 case.
- **A level jump at block 61's next edge** while the default glides it FAILs: 39.3x against 0.7x.
- **The same jump applied at once at every block size** FAILs on the HF metric: +82 dB over the sides, -22 dB re the note.
- **Speaker:** a step plus a blip (81 / 56 / 39 mV, half-cycles of 40 / 10 / 100 ms) is not a mode; without the period rule it
  was. A periodic 70 % mode (50 ms each) is.

## 2026-12-02: the quarters rule made stricter: in-band shape, PDL, THD soft/medium/hard, the breakup onset, and no half over 60 % (re-vendor `amp_sanity.py`, `knob_table.py`; the specs must add `contexts[].role` and `knob_class`)
**Rulings** (from the per-knob table review of the UH-20 2f58649: Drive and Bass bunched, yet passing).
- **A quarter passes on any of:**
  - level-matched shape >= 1 dB in the knob's band, the largest band change within it;
  - PDL >= 1 dB (`perceptual.pdl_of` against the -40 dB copy, on the puzzle lead's real DI and on the synthetic DI);
  - THD >= 2 dB at soft, medium or hard picking (0.03 / 0.1 / 0.3 of a 196 Hz sine);
  - attack, decay, sustain or comp6 (unchanged);
  - loudness >= 1 LU, for pure level knobs only;
  - the breakup onset >= 1 dB, for gain knobs.
- **The knob's band, per context:** the third octaves where its 0 -> 10 level-matched difference is within 6 dB of its peak and at
  least half the peak. The second clause keeps a small peak from taking in every band. An RMS over the band was tried first: on
  Hanwell it read Middle and Presence dead everywhere, because broad bands dilute it. Review approved the largest in-band change,
  as the per-knob tables use.
- **The half rule:** no half of 0-10 may carry more than 60 % of the knob's main measure, wherever its total move is >= 2 dB. The
  share is the sum of |quarter changes| in the half over the total.
  - **Gain knobs:** the breakup onset (`breakup_onset`): the input level where a 196 Hz sine's THD first crosses -30 dB, from one
    render of a sine stepped up in 3 dB steps. The -20 dB crossing is reported too.
  - **Why not PDL:** it saturates once the amp distorts. On Hanwell's Gain, 0-5 carried 96 %, so it cannot see a gain knob's
    top half (ruled).
  - **Tone knobs:** in-band shape.
  - **Sag:** soft-pick THD, and sustain when the spec lists it.
  - **Exempt:** pure level knobs (the taper-cliff rule covers them) and Clip (halves by R, its clean exemption, unchanged).
- **The spec must declare clean, crunch, lead and hot contexts** (`contexts[].role`), anchored to the amp's gain_map/brief points,
  and classify every quarter knob (`knob_class`: gain, tone, level, sag, clip). The suite does not guess from knob names; a spec
  missing either FAILs.
- **The held chord's attack time** (`att_ms`: from onset to within 0.5 dB of the envelope maximum, so a limiter plateau is not a
  swell) is reported in each row and in the table.

**`knob_table.py`** writes the per-knob effect table (Markdown and CSV) from a report. It covers every quarter, the halves' shares,
att and the switch_dead rows. The release gate uploads it.

**Self-test** (`quarters_strict_selftest`, `_QMock`: a tanh drive and a 150 Hz shelf):
- **"Even"** (the drive 3 dB per unit, the shelf 1.2 dB per unit): every quarter and half PASSes; the onset moves 7.5 dB per
  quarter.
- **"Bunched"** (the drive 0 / 24 / 30 / 31.5 / 33 dB, the shelf -8 / 4 / 7 / 9.5 / 12 dB): no quarter is dead, but 0-5 carries
  91 % of the onset and 74 % of the in-band shape. Both FAIL; the old rule passed them.
- **A spec with no roles or classes:** FAILs those rows.
- **A limiter plateau:** att reads 10 ms, not 250.

## 2026-12-02: sharding (`--shard i/N`, `--merge`, rounds) and the CI release gate (re-vendor `amp_sanity.py`, `knob_table.py`; new `ci/release-gate.yml` for each repo)
**Why.** The owner asked why the 5-hour deep runs are local, then ruled that everything that gates a release runs in CI, with no gate
after it.

**Sharding.** A work item is one call of a check's job function inside `pool.map`: every render and measurement the checks
parallelise.
- **`--shard i/N [--shard-out f]`:** item k of each `pool.map` call goes to shard (k + h(call site)) mod N. A shard computes its
  items and gives placeholders for the rest. A check stops at its first use of a placeholder; its rows are not the verdict.
- **The shard file:** JSON (`.json.gz`) of its results. Float64 arrays that are exactly float32, as the CLIs' renders are, are
  stored as float32, which halves the size and gives the same numbers back.
- **`--shard-in` (round 2 and later):** a shard replays the earlier rounds' results and computes its share of what they did not
  reach (a stage that depends on an earlier one).
- **`--merge f...`:** runs every check again on a replay pool, taking each item's result from the files and computing what no
  shard reached. The report is the unsharded run's, row for row.
- **What the merge FAILs on:** a missing or duplicate shard in any round, or shards from another spec, suite file, CLI or tier.
- **The item key:** the call site, the job function's closure (an Amp by its spec and CLIs; modules, types and builtins by name;
  the report and pool by type) and the pickled item.
- **Two key bugs, found by the Hanwell proof:**
  - Closed-over knobs were left out, so the sweep's per-knob renders replayed one knob's results.
  - An Amp's temp folder and render counter were in the key, so the merge replayed nothing.

  Both are self-tested.

**Self-test** (`shard_selftest`, a mock check with a closure over a knob loop, a closure over a real Amp, an independent stage
and a dependent one):
- Every item is in exactly one of 3 shards.
- The merge through files on disk equals the unsharded run, computing only the dependent stage.
- A second round computes the dependent stage's share with nothing twice, and the merge computes less.
- A missing or foreign shard stops the merge.

**The Hanwell proof** (a5323bf, quick tier, local, at 2 jobs on the shared machine):

| Run | Time |
|---|---|
| Unsharded | 13,026 s |
| Each of 4 shards | 1,572-1,785 s (506-512 items each) |

- **The merged report:** 589 rows, identical to the unsharded run except the 6 cpu rows. Those are wall-clock timing measurements
  and differ between any two runs.
- **That merge replayed nothing** (the Amp key bug) and computed every item itself (9,658 s). The re-run with the fixed key is
  pending.

**`ci/release-gate.yml`** (copy to `.github/workflows/`; per-amp env block):
- **Triggers:** a push to `release`, a PR into main, or by hand.
- **The jobs:** build (the CLIs, the 32x and OS-1 builds, the amp's test binaries); full x 6 and deep x 11 shards in two rounds;
  each tier's merge (deep also writes the per-knob table); reference_check; check_samples; the macOS install check (the Hanwell
  developer's step: payload, real install, auval, pluginval); and `verdict`, which must be the one required check on main.
- **Limits:** 17 shard jobs plus 3 others stay within the free tier's 20 concurrent jobs. Every job sits under the 6 h limit, and a
  shard that times out is "missing" at its merge, which FAILs.
- **Wall-clock target 30 minutes:** not yet measured on GitHub runners, since I did not push to the amp repos. The first run on a
  repo measures it.

## 2026-12-01: spice_null compares circuit to circuit, with no converters on either side (re-vendor `amp_sanity.py`, `spice_null.py`; new spec fields `spice_null.engine` {cli, rate, shipping_os1} and `spice_null.signals[].hi_hz`; the UH-20 needs an OS-1 build)
**Ruling** (all amps). spice_null compared ngspice (band-limited input, no converters) against the 32x engine at 48 kHz,
so the engine's oversampling converters were inside the comparison. The netlists have no converters. The converters are judged
elsewhere, by convergence against 32x and by the tone rule.

Hanwell's evidence: the engine at its 8x host rate with OS 1 leaves the speaker at -40 dB at 16 kHz. Through its IIR half-band
upsampler, the edge-of-band phase reproduces the -17 dB failure band for band.

**Change:**
- **The engine side:** the engine runs at `spice_null.UP` x the host rate (384 kHz) with its oversampling factor at 1, fed
  `spice_null.engine_input()`: the same band-limited samples ngspice integrates, fades included. Its output is decimated by
  `engine_output()`, the same ideal decimation ngspice's output gets.
- **How each amp gets OS 1** (`spice_null.OS1`):
  - **Hanwell:** the shipping build, since `prepare()` gives OS 1 at 384 kHz.
  - **Rindu:** the shipping build, since its smallest factor keeping the inner rate at 352.8 kHz or above is 1 at 384 kHz.
  - **The UH-20:** has none, since `osFor()` keeps 2x at 176.4 kHz and above. Its spec must name a build with the factor fixed at
    1, `spice_null.engine.cli` (`-DUH20_OS=1`). Without one the row FAILs: it never silently compares through converters.
- **The old comparison stays as each row's diagnostic:** "the 32x engine through its converters: worst ...".
- **`spice_bands`:** the per-band analysis, factored out, unchanged.
- **The multitone signal** takes an optional `hi_hz`.

**Self-test** (`spice_os1_selftest`; `amp_sanity --selftest` 138 rows, 0 failed, with this entry's 3 and the switch_in entry's 4). A mock circuit (a soft clipper and a 1 kHz shelf, run at 384 kHz)
stands for ngspice. The mock engine runs the same circuit, at 384 kHz with OS 1, or at 48 kHz through Butterworth converters at
17 kHz.
- **(a) Against the OS-1 engine:** -299 dB, PASS at -30.
- **(b) The converter path, now the diagnostic:** -19.4 dB. The old comparison would FAIL it.
- **(c) The UH-20 with no `engine.cli`:** FAILs ("no engine build with its oversampling fixed at 1").
- **On the previous code:** (a) reads the converter path (FAIL), and (b) and (c) produce no row.

**Hanwell, the developer's fixed engine** (working tree after 5169351), deep, the spec's three settings: 0 FAIL of 7, 44 min. Worst
judged band:

| Setting | DI phrase: now | DI phrase: old (32x through converters) | Multitone: now | Multitone: old |
|---|---|---|---|---|
| base | -39.5 dB at 16 kHz | -17.4 dB | -30.9 dB at 16 kHz | -23.9 dB |
| crunch | -38.6 | -16.2 | -30.2 | -23.6 |
| lead | -36.4 | -11.8 | -28.8 | -22.7 |

- **The broadband residual:** -51 to -53 dB on the DI, -31 dB on the multitone.
- **The multitone's top bands** rise smoothly from about -50 dB at 1 kHz to -29 at 16 kHz. That is the solver's discretization at
  384 kHz against ngspice's 1.3 us step, a circuit-level difference.

**Ratified in review, 2026-12-01:** Hanwell's `max_band_db` is -26 dB, the worst reading plus the spec's 3 dB margin, one
limit for all rows. The Hanwell developer sets it in `tests/sanity/hanwell.json`; the master mirror follows when asked.

**Proposal (superseded by the ruling above).** Hanwell's `max_band_db` could tighten from -20 to -26: the worst, -28.8 at the lead
multitone's 16 kHz band, plus a 3 dB margin, as the spec's own note derived -20.
- **-30 is not yet met:** the lead multitone's 16 kHz band is 1.2 dB over it.
- **Alternatively, two limits:** -33 on the DI phrase (-36.4 + 3) and -26 on the multitone.

## 2026-12-01: switch_in judged on the owner's real DIs for every switched knob, and no dead stretch after a switch (re-vendor `amp_sanity.py`; new spec fields `switch_in_dis`, `switch_in_seconds`, and per-knob `each_margin_db`, `dead_to`; new limits `switch_in_shape_db`, `switch_in_each_margin_db`)
**Ruling** (all amps, from Rindu's independent review). Rindu's Drive 0 -> 0.1 jumps +1.5 to +2.2 LU on the owner's real DIs in
every context, yet switch_in passed it. The old measure, `loud_level`, averages the synthetic DI's envelope over its top 15 dB,
which read the jump within +/-0.5.

**Changes** (`t_switch_in`; the block comment above it has the details):
- **Which knobs:** every spec `switch_in` entry, plus every switched knob the spec names elsewhere:
  - a `switches` entry from 0 to at most 0.1, a threshold crossing (Hanwell's loop relay: Echo and Reverb at 0.06);
  - every `fx_knobs` knob (its 0 is a bypass), at 0.1.

  Binary `switch_knobs` (Bright, Shift) stay with level_switches, since they are meant to change the sound. The automatic rows say
  "[auto]".
- **Level:** BS.1770 integrated loudness on the real DIs, through `perceptual.loudness` / `loud_delta`.
  - **Which DIs:** `switch_in_dis`, else `clip_character.loudness_dis`'s, else the owner's four. Each DI's loudest
    `switch_in_seconds`: 20 s, or 10 s in quick.
  - **The limits:** the mean change within [`min_level_db` (-0.5), `max_level_db` (+0.5)], and each DI within that widened by
    `each_margin_db` (0.5).
  - **The default upper limit is new:** before, a missing `max_level_db` meant 99, a silent pass.
- **Shape:** masked `shape_of` on the same renders. The mean must be within `max_shape_db`, default `switch_in_shape_db` 1.0 dB;
  each DI within that plus the margin. The default was ratified in review on 2026-12-01: the same 1 dB family as the quarters
  rule.
- **THD:** `min_thd_db` as before.
- **The synthetic DI:** its loudness, top-15-dB envelope and shape are reported as a diagnostic.
  - In CI mode without the DIs, the real-DI rule is a [not covered] WARN.
  - Locally without them, the synthetic judges, with a WARN that the DIs are missing.
- **`switch_dead`, no dead stretch after a switch:** from the switch point to `dead_to` the knob must move a quarter's worth by the
  quarters rule.
  - **`dead_to`:** `at` + 2.5, a quarter of the travel. A character Clip judged by halves (audibility_steps 2) gets `at` + 5.
  - **The measures:** shape, THD, attack or decay, a level knob's loudness, and the spec's extra measures. A character Clip is
    judged by its difference R, skipped where the quarters skip it as clean.
  - **Other knobs:** a knob the quarters do not judge (not in `quarter_knobs` / `knobs`, such as the effects, or the UH-20's Clip)
    gets one [not covered] WARN.

**Self-test** (`switch_in_real_selftest`, mocks with a Drive switch at 0.1; the full self-test 138 rows, 0 failed).
- **(a) A jump on music only:** +2.8 dB of gain where the input's 100 ms level is under -24 dBFS, fading to none at -20.
  - **The real DIs:** +1.67 LU on average (Red Rocks +1.40, rhythm +2.68, chorus lead +2.06), so it FAILs.
  - **The synthetic DI:** its top-15-dB envelope moves +0.12 dB, which the old rule passed.
- **(b) No jump, a moving stretch:** PASSes (shape 1.1 dB over 0.1 -> 2.6).
- **(c) Dead until Drive 4:** `switch_dead` FAILs.
- **(d) A `switches` entry fx 0 -> 0.06** joins switch_in.
- **On the previous `amp_sanity.py`** all four FAIL: (a) read PASS at +0.1 LU, and (b), (c) and (d) produced no row.

**On the amps** (quick tier, `--only switch_in`):
- **Rindu 3c6f93b:** 27 of 72 FAIL.
  - **Drive 0 -> 0.1:** +1.40 to +1.53 LU on average in all six contexts, except Volume 10 at +0.58. Each DI reaches +2.18, and
    the shape moves 1.6-6.0 dB. This is the review's finding.
  - **Chorus 0 -> 0.1:** shape 2.6 dB and THD +2-3.6 dB in every context, so switching the chorus in changes the sound before its
    mix rises.
  - **Swell 0 -> 0.1:** 2.37 dB shape on the puzzle DI at Volume 1.5.
  - **Drive 0.1 -> 2.6 dead at Volume 10, Master 10 and Clip 10:** shape 0.3-0.9 dB, THD 0-0.4, attack 0.4-0.9.
  - **Echo and Reverb:** shown dead in that run. That was before the quarter-knob rule; they are now [not covered] WARNs.
  - **Clip** passes everywhere.
- **Hanwell, the developer's fixed engine** (working tree after 5169351): 0 FAIL of 33.
  - **Clip and Sag** within about +/-0.1 LU.
  - **Echo and Reverb (the relay at 0.06):** pass.
  - **Clip by halves:** passes.
  - On a50f002, before the halves rule was applied here, Clip 0.1 -> 2.6 read dead at crunch and lead M9.5 (R 0.9944 and 0.9852
    over a quarter).
- **UH-20 40c41f5:** 0 FAIL of 29.

## 2026-12-01: the music gate's level raise capped at +30 dB; alias_music judges near-mute settings and names random settings by what it renders (re-vendor `perceptual.py`, `amp_sanity.py`; Hanwell: one new `alias_corners` entry in its spec)
**Ruling** (all amps). The music-NMR gate plays the 32x render's loudest tenth of frames as a full-scale sine at 96 dB
SPL. It now raises a render by at most +30 dB over its own level at the design level (full scale = 96 dB SPL).
- **Why:** no realistic listener raises a guitar track by more than about 30 dB to hear it. The cap is continuous in the
  render's level, with no knob edge.
- **One rule for both checks:** reference_check and alias_music share it. alias_music's skip of "muted" random settings (any
  `mute_knobs`, by default every gain knob, under 1) is dropped.
- **Code:** `perceptual.MUSIC_LIFT_MAX_DB` = 30. A full-scale sine's frame power here is 0.5 (`MUSIC_FS_SINE_POWER`). The result
  reports `lift_db` and `lift_capped`, and alias_music's rows print the raise.

**Two alias_music fixes found on the way** (no silent pass):
- **A silent 32x render was dropped.** Such a setting returned "silent" and left the row without a word. It is now judged: the
  engine's output against the threshold in quiet, at the capped level.
- **Random settings were named by the knobs drawn, not the knobs rendered.** The effects are zeroed for rendering, but the names
  showed the drawn values.
  - **The consequence:** the Hanwell developer's deep-run FAIL, +5.8 dB on d115197, read "echo=10.0 reverb=10.0", but rendered with
    both at 0.
  - **The evidence** (a50f002 here, 30 s per DI): that setting with the effects off reproduces +5.8 dB exactly, the
    2026-11-30 measure. With echo and reverb actually at 10 it reads -0.8.
- **Random settings change:** they are now the first N of the seeded stream; before, they were the first N not muted. So the
  random draw itself differs from earlier runs.

**Hanwell: a deterministic corner for that row.** The hot regions had no feedback, so the row came only from the random draw.
The Hanwell developer adds this to `tests/sanity/hanwell.json`'s `alias_corners`, as found, with the effects off:
`{"name": "gain 10, clip 10, feedback 10, tone 0, master 6.9, sag 3.9", "knobs": {"gain": 10, "clip": 10, "feedback": 10,
"bass": 0, "middle": 0, "treble": 0, "presence": 0, "master": 6.9, "sag": 3.9}}`.
- **Its region:** gain, clip and feedback at 8 / 9 / 10 in the full and deep tiers.
- **On a50f002:** +4.9 dB (FAIL) with today's measure. The same corner at the base Master and Sag reads -0.0.
- **The engine cause:** the Hanwell developer traced the row, and the preset Hanwell tail rows and Gain 0, to one bug, fixed by an
  exact solve: the phase inverter's gate-1 solve shortcuts switched at microvolt level, differently at 8x and 32x. Their numbers
  on the fix:

  | Row | Before | After |
  |---|---|---|
  | Hot row | -0.7 | -27.4 |
  | preset Hanwell / Red Rocks | +2.8 | -25.1 |
  | Gain 0 / Red Rocks | +11.6 | -35.3 |

  So the gate was right to fail those rows. My earlier note in the entry below ("a real difference, not a numerical floor; audible
  only by the level rule") had the first half right: it was an engine solve difference, not a noise floor. Its cause was this bug.

**Self-test** (`amp_sanity --selftest`: 131 rows, 0 failed).
- **`perceptual.music_lift_selftest`:**
  - **A full-scale sine:** raised 0.000 dB.
  - **Aliasing** (a naive hard clipper against the same at 32x, gain 256, peak 0.5), by level:

    | Level | Raise | Reading |
    |---|---|---|
    | 0 dB | +2.9 dB | +4.19 dB |
    | -10 dB | +12.9 dB | +4.19 dB |
    | -20 dB | +22.9 dB | +4.19 dB |
    | -40 dB | +30, capped | +2.35 dB |
    | -60 dB | +30, capped | +0.83 dB |
    | -80 dB | +30, capped | -5.08 dB |

    It never rises as the level falls. Uncapped, -80 dB reads +4.19 (FAIL).
  - **A silent 32x render:** engine noise at -60 dBFS reads +60.1 (FAIL) and at -160 dBFS -39.8 (PASS), both finite.
- **`alias_music_mute_selftest`:** a mock whose engine adds -50 dBFS noise only below gain 1, where its 32x renders exact silence.
  - **Now:** 8 renders under gain 1, and the random group FAILs (worst +70.1 dB at g=0.0). Every "fx=" in the names reads 0.
  - **On the previous `amp_sanity.py`:** both checks FAIL. There were 0 renders under gain 1, the group PASSed at -263 dB, and the
    names showed fx=10.0 and fx=9.2.

**Hanwell a50f002, reference_check music NMR** (full DIs, worst channel, the LTI map removed), uncapped -> capped. This is the
engine before the gate-1 fix, so the remaining overs are that bug.

| Setting | Puzzle | Rhythm | Chorus lead | Red Rocks |
|---|---|---|---|---|
| Gain 0 (raised +59.5 to +67.4) | -1.4 -> -7.6 | +1.4 -> -12.0 | +4.6 -> -11.0 | +11.6 -> +1.3 |
| Gain 0.25 (+34.9 to +41.2) | +2.3 -> +0.9 | +0.5 -> -4.6 | +2.7 -> +2.7 | +4.7 -> +4.5 |
| Gain 0.5 (+30.8 to +35.9) | +5.7 -> +5.7 | -3.2 -> -7.6 | -2.2 -> -2.2 | +1.6 -> +1.7 |
| Gain 1 | +4.2 -> +4.2 | -5.1 -> -8.1 | -4.7 -> -4.7 | -0.8 -> -0.7 |

- **Unchanged under the cap:** preset Hanwell (raised +26), +2.8 / +2.8 / -3.9 / -1.1.
- **Lowered:** Master 0 (+74 raised) from -24.8 to -29.9 to -31.1 to -35.0; feedback 10 / presence 0 (+37) from -11.0 to -13.1 to
  -18.2 to -20.2.
- **A row can rise by 0.1 dB** (Red Rocks at Gain 0.5). At a lower level the spreading function's level-dependent upper slope is
  steeper, so a masker reaches less far up.

## 2026-12-01: the music-NMR gate judges aliasing only, with the best-fit linear map removed (re-vendor `perceptual.py`, `amp_sanity.py`; `reference_check.py`: a comment only, no merge needed)
**Ruling** (all amps). `alias_music` and reference_check's music NMR must judge aliasing, not coherent linear or phase
differences between the engine and its 32x build. Those differences are the tone rule's and PEAQ's.

**Fix** (`perceptual.lti_fit`, used by `music_alias_nmr`; `lti=False` gives the old measure).
- **Order:** first `align_error`'s gain and fractional delay, as before. Then the best-fit linear time-invariant map H from the
  aligned reference to the engine is removed, and the masked NMR is judged on what is left.
- **How H is estimated:** Welch cross- and auto-spectra over the whole excerpt (16384-sample Hann segments, 2.9 Hz bins, half
  overlap). Each is smoothed across frequency with a Hann kernel a third of an octave wide (at least +/-3 bins). H = S_yr / S_rr,
  with a ridge towards 1 at 1e-12 of the largest smoothed S_rr, so H falls back to 1 where the reference has no energy.
- **How H is applied:** per judged frame (the metric's own 2048-sample STFT): E = Y - H R. An earlier version applied H as a
  time-domain filter. It rang acausally into the quiet frames before onsets, so it read 4 dB higher than the old measure on an EQ.
- **|H| is clamped to +/-3 dB; the phase is free.** Without the clamp, a steady tone's alias is divided by the 32x build's own,
  far weaker alias at the same frequency: 32x's folding lattice is a subset of 8x's. At the 1760 Hz tone's 502 Hz alias |H| was
  761, and the tone read +30.7 dB instead of +39.4.
  - **What the clamp bounds:** the fit can remove at most a component 3 dB over the reference's own content in that bin, and only
    one phase-locked to it across the whole excerpt. Aliasing on music is not phase-locked.
  - **Why 3 dB is enough:** a linear difference over 3 dB is a tone difference, which the tone rule gates at 0.5 dB.
  - **The phase must stay free:** the single-delay alignment leaves a phase slope at HF (36 deg at 12 kHz on the allpass test),
    and a complex |H - 1| <= 0.1 clamp left it in.

**Self-test** (`perceptual.music_lti_selftest`, inside `amp_sanity --selftest`: 126 rows, 0 failed). The stimulus is the
self-test phrase plus a 2 s plate-like tail and 2.5 s after the playing stops.
- **Build-sized linear differences, each with a 0.68-sample lag:**
  - a first-order allpass at 3.0 against 3.3 kHz: +4.2 dB before (FAIL), -30.6 after;
  - a 2nd-order high-pass at 25 against 20 Hz: +1.6 before (FAIL), -14.8 after.
- **Aliasing** (a naive hard clipper against the same at 32x, gain 256): +4.2 dB before and after.
- **Aliasing under the allpass difference:** +5.2 before, +4.2 after. It still FAILs: the linear part is gone and the alias
  stays.
- **The five steady-tone line-model cases:** within 0.1 dB of before.
- **Failing without the fix:** with `lti=False`, the three linear-difference rows FAIL. Without the clamp, the steady-tone row
  FAILs (1760 Hz: +39.4 -> +30.7).
- **Unchanged:** the line-model calibration (within 0.4 dB) and the alignment and white-noise tests pass.

**Calibration: the owner's blind-tested UH-20 corners no longer read about -26 dB.** These are b7ed1cc PR1 and PR2 against 32x, on
the puzzle lead at 55-77.5 s:

| Corner | Before | After |
|---|---|---|
| Volume 10 + Master 10 | -26.2 / -26.3 dB | -41.4 / -41.4 dB |
| Drive 10 | -26.7 / -26.8 dB | -41.1 / -41.1 dB |
| Volume 10 | -26.9 / -27.0 dB | -43.3 / -43.2 dB |

- **Why they moved:** the -26 dB readings were the decimators' linear top-octave difference (worst bands 13-14 kHz), which the
  2026-11-29 entry already noted and kept on the strict side. That is exactly what the ruling removes.
- **Still consistent with the verdict:** the owner's verdict is one-sided (inaudible), and they remain inaudible.
- **The 0 dB limit is unchanged.**

**Hanwell a50f002, before -> after: no row moves by more than 0.1 dB.**
- **Why:** the engine-vs-32x error on Hanwell is not linear. The map removes 0.3-1.6 dB of a -48 to -63 dB residual.
- **Consistent with that:** at Gain 0 on Red Rocks the error's coherence with the reference is 0.001-0.38 across the band.
- **What the remaining error is:** a non-LTI difference such as the nonlinear stages' discretisation, the supply or aliasing. The
  gate is meant to judge that.
- **reference_check rows** (full DIs, worst channel):
  - **preset Hanwell:**
    - Red Rocks +2.8 -> +2.8, chorus lead +2.8 -> +2.8;
    - puzzle -3.9 -> -3.9, rhythm -1.1 -> -1.1.
  - **default:** -14.4 to -19.4, unchanged.
  - **cover: gain 0:**
    - Red Rocks +11.6 -> +11.6, chorus lead +4.6 -> +4.6;
    - rhythm +1.4 -> +1.4, puzzle -1.3 -> -1.4.
  - **The feedback 10 covers** (gain=10, clip=10 or alone, presence 0): -10.7 to -17.5, unchanged.
- **alias_music deep stimulus** (30 s per DI, 48 kHz, cab on), at the hot-region corners: base -4.7, clip=10 -5.9,
  gain 10 + master 10 + treble + presence + bright -11.3, the rest -17.5 to -20.6. All unchanged.
- **Quick tier** (`--only alias_music`): PASS. Worst -13.5 dB; the aligned error is -54.8 dB, and -55.1 dB after the map.

**Findings handed back (no suite change):**
- **preset Hanwell's +2.8 rows are in the plate tail after the DI stops.**
  - **Where:** 20.4-20.6 s in 20 s DIs. The playing alone (to 19.9 s) reads -13.6.
  - **The decay:** at 4-5.2 kHz the error is -45 dB re the reference while playing. After the stop the engine's tail decays more
    slowly than the 32x's: error minus reference reaches +4.6 dB at 20.8 s. Then the error stops abruptly at 20.9-21.0 s, falling
    43 dB in 0.1 s while the reference decays smoothly.
  - **Not the DIs' abrupt end:** the DIs end mid-note (the last sample is at -24 dBFS), but a 10 ms fade-out still reads +4.1 /
    +2.8.
  - **What it looks like:** an engine behaviour with a lifetime of about 0.9 s, not aliasing of the playing. The developer is
    investigating, and the rows are untouched.
- **cover: gain 0 is a real difference, not a numerical or noise floor.**
  - **Neither render has a noise floor:** the tails sit at -320 and -500 dBFS.
  - **The error scales with the signal:** about 1:1 with the input level (x0.5: -7.3 dB, x2: +6.6 dB), at -50 dB re the signal.
    At Gain 0.25-2 it is -61 dB.
  - **What fails:** the dark Gain-0 output has less 5-7 kHz content than the engine's error there.
  - **What makes it audible:** only the metric's level rule. The loud tenth of frames is played as a full-scale sine at 96 dB
    SPL, a lift of +59.5 dB at Gain 0 (Red Rocks).
    - At the absolute design level (full scale = 96 dB SPL) the error is 47-52 dB under the threshold in quiet.
    - Across Hanwell's reference settings the lift has a median of +25 dB and a range of +3.7 to +72 (Master 0).
    - The neighbours also read near the limit: Gain 0.25 +4.2, Gain 0.5 +0.2, Gain 1 -0.1, Gain 2 -0.7 (Red Rocks).
  - **What would change it:** the level convention, which is a ruling, sent to review. A floor at the 32x's own noise floor
    does not apply, since the 32x has none.

## 2026-11-30: calibration values ratified in review, 2026-11-30 (no code change, nothing to re-vendor)
**Ratified in review, 2026-11-30.** These calibration values were chosen by the previous suite maintainer and listed as open in the
handoff. They are now rulings, and the code already holds them (checked in `amp_sanity.py`):
- **Cliffs, THD on the offset-log scale:** limit 4.5 per unit (`cliff_max_thd_scale`) and relative floor 2.0
  (`cliff_floor_thd_scale`), with c = 1 % (`cliff_thd_offset_pct`). See "cliffs' THD on one continuous offset-log scale".
- **Cliffs, local relative test:** neighbour factor 1.8 (`cliff_neighbour_ratio`). See "masking-aware shape" and "cliffs, the
  relative test made local".
- **`shape_of` masking floor:** fixed spreading slopes of -27 dB/Bark below a masker and -24 dB/Bark above (the standard slopes), the
  masker 10 dB down, with the ISO 389-7 threshold in quiet and the render at `SHAPE_SPL` (96 dB SPL). See "masking-aware shape".

**Self-test:** unchanged; `amp_sanity.py --selftest` 0 failed (121 rows) on the current files.

## 2026-11-30: loudness under the -70 LUFS absolute gate (re-vendor `amp_sanity.py`, `perceptual.py`; Hanwell: re-vendor `reference_check.py`, keeping its DEFAULTS and presets)
**Why.** At Hanwell's Master 0 (the wiper at ground) three DIs render under BS.1770's -70 LUFS absolute gate. pyloudnorm returned
-inf for both the engine and the 32x reference, and -inf - -inf = NaN, so the row FAILed although the bands matched to 0.000 dB.

**Fix.** Where either render is under the absolute gate, the ungated K-weighted levels are compared instead, with the same tolerance.
That still catches a level mismatch in near-silent output. Any other NaN still FAILs.
- **`reference_check.py`:** the ungated level comes from the stored absolute third-octave bands, each weighted by the BS.1770 K
  filter at its centre and power-summed. The committed reference sets need no re-render. The row says which comparison it used.
- **`perceptual.py`:** new `kweighted_level`, `loudness` (gated, ungated) and `loud_delta`. `clip_metrics` also returns `level`.
- **`amp_sanity.py`:** the same rule for every loudness difference it takes, which are the level_switches_reference steps and
  clip_character's loudness (synthetic DI, puzzle phrase, loudness_dis). These had read -200 for anything under the gate: two such
  renders differenced to 0 (a silent pass), and one against a render above the gate to about 130 LU.

**Self-test** (`amp_sanity --selftest`):
- **Two near-silent renders** (about -80 dB K-weighted) that match read +0.000 (PASS); 3 dB apart they read +3.000 (FAIL at the 0.2
  tolerance).
- **Above the gate,** the gated difference is used (+1.000 LU for +1 dB).
- **`reference_check`'s band-derived level** reads +0.000 matched and +3.000 at 3 dB apart.

## 2026-11-30: cliffs' half-step shape rule on the live steps only (re-vendor `amp_sanity.py`)
**Ruling** (all amps, a consistency fix). The half-step shape rule (`tone_half_step_db`) was computed over every adjacent pair. The
loudness, THD and per-unit shape rules use the `live` mask: both ends within 20 dB of the knob's loudest. The half-step rule now uses
it too.

**Evidence** (Hanwell). Gain 0 -> 0.5 read 17 dB of shape (4.8 dB masked). Gain 0 is the wiper at ground, near mute at -63 LU against
-39 at Gain 0.5: silence to sound, not a tone jump. Every half step from 0.5 up reads at most 0.7.

**Self-test** (`amp_sanity --selftest`), full tier, on a mock knob:
- **Its 0 near mute** (-24 dB) and darker, even above: no half-step FAIL now. The previous code failed it: "shape moves 36.2 dB in one
  half step".
- **The same spectrum jump between two loud half steps** (3 -> 3.5) still FAILs.

## 2026-11-30: `--tier ci`, the CI smoke tier; quick, full and deep are local release gates (re-vendor `amp_sanity.py`)
**Why.** The owner noticed Hanwell's CI takes over 4 hours, nearly all of it the sanity suite on a 3-core macOS runner (run 46376023863:
suite 244 min, build 5, tests 2, pluginval 1).

**`--tier ci`** catches breakage, not tuning. Target: 10-15 minutes on a 3-core runner. It runs only `CI_TESTS`:
- **stability:** blocking / runaway / NaN at the hot corners.
- **nan_recovery.**
- **fuzz:** 16 random settings (blocking, NaN, DC, runaway, silence, one channel).
- **rates_all:** every sample rate, 44.1-192 kHz.
- **automation:** one knob walk per rate, plus the odd-block-size equality (every block size, where `block_arg` is set).
- **clicks:** knob moves.
- **switches:** toggles.
- **presets:** load and render.
- **mono.**
- **speaker_dc:** the hot corners plus 4 random settings.

Every tier-indexed table gets a "ci" entry (the quick one, or `CI_SIZES`' smaller figure). `--only` still overrides the list. Web
parity is each repo's own test, not the suite's.

**For CI workflows:** `amp_sanity.py tests/sanity/<amp>.json --cli build/<amp>_cli --tier ci --ci --jobs 3`. `--ci` treats any
absent DI as not covered.

**The quick, full and deep tiers remain the LOCAL release gates.** Run them, with every DI present, before every release. Each repo's
README "Testing" section should say so.

**Self-test** (`amp_sanity --selftest`): the CI tier on a mock amp (stereo tanh, presets, switches, automation) runs every CI test
without an exception: 54 rows from 10 tests, in 9 s with 3 workers.

**Timing on a real amp:** Hanwell d115197 with `--tier ci --ci --jobs 3`, here, under load (load average about 56): 0 failed of 112
checks in 525 s (8.8 min).

## 2026-11-30: masking-aware shape (shape_of), and the neighbour factor back to 1.8 (re-vendor `amp_sanity.py`; new constant `SHAPE_SPL`)
**Why** (ruled, all amps). `shape_of` took the maximum band change after normalisation, so a third-octave band 30-45 dB under the
fundamentals counted as much as the fundamentals. The UH-20's Volume 1 -> 2 "cliff" at clean M9.5 is entirely a 62 Hz band moving
-65 -> -61 dB, 29 dB under the 79 Hz band: the power section's difference tones rising out of the DI's floor, inaudible.

**Fix.** `shape_of`, used by cliffs, quarters, the tone check and supply, now floors each band at its masked threshold in the render
itself, max(level, threshold), before normalising.
- **The threshold:** the other bands' spreading, at -27 dB/Bark below a masker and -24 above, 10 dB down, with the ISO 389-7
  threshold in quiet, and the render's total at `SHAPE_SPL` (96 dB SPL).
- **Continuous, no edges:** a buried band counts only by how far it rises above its floor.
- **Fixed slopes, not the level-dependent upper slope:** a level-dependent slope moves a masker's skirt more than the masker itself,
  and counts one audible change twice.
- **`masked=False`** gives the old shape.

**Self-test** (`amp_sanity --selftest`, 0 failed), on tone mixes:
- **A 63 Hz component 35 dB under an 80 Hz one moving 4 dB** reads 0.00 dB (unmasked 3.80).
- **A 2 kHz component 15 dB down moving 2 dB** reads 1.62 dB (unmasked 1.64), so it still counts.
- **The existing shape-based self-tests** (quarters, cliffs, clip, tone) pass.

**The UH-20 case** (HEAD 22f07a3, Volume 0-4 at clean M9.5, the synthetic DI):
- **Plain shape steps:** 1.39 / 3.68 / 2.30 / 1.64, worst band 62 Hz.
- **Masked:** 0.74 / 1.04 / 1.30 / 1.10.
- **No cliff by either relative test.**

**The neighbour factor is now 1.8, as first ruled, not the 1.5 in the entry below.** 1.5 was chosen only so the UH-20's Volume
1 -> 2 (1.6x its larger neighbour) kept failing. That step is the buried 62 Hz band, inaudible, so it should not fail. 1.8 still
fails the isolated spike (6x) and the staircase, and passes the ramp into a plateau and the change of regime.

## 2026-11-30: cliffs, the relative test made local (re-vendor `amp_sanity.py`; new limit `cliff_neighbour_ratio`)
**Ruling** (all amps). A cliff is a local discontinuity, not a change of regime. The relative test (loudness, THD, shape, and gain
knobs' small-signal gain) now fails a step only if it exceeds all three of:
- 2.5x the knob's global median (`cliff_ratio`);
- `cliff_neighbour_ratio` x the larger of its two neighbouring unit steps (one neighbour at the ends);
- the floor.

The absolute limits are unchanged.

**Why.** The UH-20's Drive at clean M3 has shape steps of 1.40 / 1.63 / 1.73 / 1.41 / 1.01 over 0-5, then 0.26-0.48 above. 2 -> 3 was
flagged at 2.7x the global median, though every step is even with its neighbours.

**The neighbour factor is 1.5, not the 1.8 the ruling proposed.** The UH-20's Volume 1 -> 2 (small-signal gain 3.68 dB between 1.39
and 2.30) is 1.6x its larger neighbour and 2.6x the one before. That is a kink in the taper's per-unit rate, and it should keep
failing: at 1.8 it would pass.
- **Smooth tapers stay well clear of 1.5:** the Drive ramp's neighbour ratios are at most 1.16.
- **A real jump is far over it:** the isolated spike here is 6x, the THD cliff cases 25-52x.

**Self-test** (`amp_sanity --selftest`), `cliff_local` on per-unit step sequences:

| Sequence | Result |
|---|---|
| An even ramp into a plateau (the Drive steps) | PASS |
| A change of regime (even steps of 1, then of 3) | PASS |
| An isolated spike | FAIL |
| A staircase (two isolated jumps) | FAIL at both |
| The UH-20 Volume 1 -> 2 | FAIL |

The THD-cliff tests still pass: Bass and the null PASS, the near-clean jump and the 2 -> 6 % cliff FAIL.

## 2026-11-30: the whole-travel descriptor's JND fraction, continuous in R 0-10 (re-vendor `amp_sanity.py`)
**Ruling** (all amps). With `clip_character.audibility_steps: 2` and `half_rule` "R", the whole-travel descriptor requirement becomes
continuous in the difference R over 0-10. The required fraction of a JND = clamp((R 0-10 - 0.90) / (0.985 - 0.90), 0, 1).
- **A descriptor passes** if it reaches that fraction of its JND (times the context's texture weight, as before).
- **At R 0.985** a full JND is needed; at R 0.90 and under, none is.
- **Applies to** clip_character and the quarters check's Clip rows. The rows print R 0-10 and the fraction.

**Evidence** (Hanwell).
- **The readings:** at Gain 9 (M3.45, M7), R 0-10 is 0.853-0.855, the largest change in its set. Yet spread moves -0.1 to -0.3 dB,
  crest +0.2 dB and roughness +3 %, all far under their JNDs.
- **Why it matters:** the descriptors are blind where R says the change is large, the same blindness behind the halves ruling. Under
  the old rule the touch fix, which raises the knee at high gain, could not coexist with the descriptor gate.

**Self-test** (`amp_sanity --selftest`):
- **`clip_desc_fraction`:** 1.00 at R 0.985, 0.50 at 0.9425, 0 at 0.90 and under.
- **A mock Clip with every descriptor's JND out of reach:**
  - R 0-10 0.763 (fraction 0): PASSes.
  - R 0-10 0.974 (fraction 0.87): FAILs.
- **A mid case,** R 0-10 0.9275 (fraction 0.32), crest moving 2.0 dB: a crest JND of 5.59 dB PASSes and one of 6.83 dB FAILs. The
  boundary is crest / fraction.
- **The half-rule tests still pass.**

## 2026-11-30: what to re-vendor wholesale, and what not (no code change)
**Why.** The UH-20 developer's catch. The master `reference_check.py` is Hanwell's copy, with Hanwell's SETTINGS / DEFAULTS (gain,
feedback, echo, reverb), Hanwell's plucks and `tests/sanity/hanwell.json`. Re-vendoring it over the UH-20's own copy (in 6bac2b7)
broke the UH-20's CI reference step ("settings differ"). The UH-20 has restored its own copy from eb7a660.

**Generic, re-vendor wholesale:** `amp_sanity.py`, `perceptual.py`, `peaq.py`, `pristine.py`, `spice_null.py` (one adapter per amp,
for its own netlist builder) and `check_samples.py`.

**Per amp, never re-vendor wholesale:**
- **`reference_check.py`** (the master copy is Hanwell's, now marked so in its header). Each amp keeps its own and merges the suite's
  changes by hand. The changes to merge so far: the 32x reference (2026-11-28); the masked-aliasing and PEAQ gates (round 3); the
  DI music-NMR gate with the tone rows as WARN (2026-11-29).
- **The `*.json` specs.** The master copies are mirrors of each repo's spec; the repo's is the source.

## 2026-11-30: cliffs' THD on one continuous offset-log scale (re-vendor `amp_sanity.py`; new limits `cliff_thd_offset_pct`, `cliff_max_thd_scale`, `cliff_floor_thd_scale`; `cliff_low_thd_db`, `cliff_max_thd_pp`, `cliff_floor_thd_pp` deprecated)
**Why** (ruled). The -40 dB switch between the percentage-point and dB rules was itself a discontinuity. Hanwell's Bass at clean M9.5
declines smoothly (1.06 % -> 0.81 % from 6 to 7), but Bass 6 sat 0.5 dB over -40 dB, so the step fell to the dB rule and failed (2.3
dB against 2.6x its median).

**Rule.** For every non-gain knob, a THD step is now measured as step = |20 log10((THD_b + c) / (THD_a + c))|, with THD in % and c =
`cliff_thd_offset_pct` (1 %).
- **The scale:** about percentage points under 1 %, about dB well above it, with no switch between them.
- **A cliff FAILs** over `cliff_max_thd_scale` (4.5) per unit, or over `cliff_ratio` (2.5) x the knob's median step and over
  `cliff_floor_thd_scale` (2.0).
- **How 4.5 was set:** between the null (1.58) and the near-clean jump (4.75), so known real cliffs still fail. Well above 1 % it
  sits under the old dB rule's 6, so it is slightly stricter there: a 20 -> 30 % step (3.4) still passes.
- **Gain and level knobs** (`cliff_lu_exempt`) keep their THD-along-small-signal-gain rule in dB.
- **The 2026-11-30 -40 dB switch is removed.** `cliff_low_thd_db`, `cliff_max_thd_pp` and `cliff_floor_thd_pp` stay defined but are
  no longer read.

**Self-test** (`amp_sanity --selftest`), on the same THD-curve mock:
- **Hanwell's Bass sequence** (1.06 -> 0.81 %, 1.12 on the scale, then the null, 1.63) PASSes.
- **The H2 null** (0.8 -> 0.5 %, 1.58) PASSes.
- **A near-clean jump** (0.1 -> 0.9 %, 4.75) FAILs.
- **A distorted cliff** (2 -> 6 %, 7.36) FAILs.

## 2026-11-30: audibility_steps 2, each half on R alone, the descriptors over 0-10 (re-vendor `amp_sanity.py`; new option `clip_character.half_rule`)
**Ruling** (all amps). With `clip_character.audibility_steps: 2`, each half (0-5, 5-10) passes on the difference R (under 0.985 at
weight 1) alone. The texture descriptors (spread, crest, roughness, attack, sharpness) are judged over the whole 0-10 travel: at
least `min_descriptors` past its JND.

**Evidence** (Hanwell). Across 17 contexts the descriptors read under 1 JND per half where R reads 0.85-0.91 per half. They are blind
to the change R measures, so gating each half on them failed contexts where Clip is clearly audible.

**Where it applies.**
- **The quarters check's Clip rows** and **clip_character** both use it.
- **`half_rule`:** the default is `"R"`. `"R+desc"` restores the per-half descriptor gate of the 2026-11-30 batch.
- **Without `audibility_steps`,** nothing changes.

**Self-test** (`amp_sanity --selftest`), on a mock Clip whose crest moves 1.0 dB per half and 2.0 dB over 0-10, with its JND set at
1.5 dB between them and the other descriptors' JNDs out of reach:
- **half_rule R:** PASS (R 0.974 / 0.984 by half; crest past its JND over 0-10).
- **R+desc:** FAIL (no descriptor in either half).
- **No descriptor reaching its JND over the whole travel:** FAIL under the default too.
- **The earlier halves tests are unchanged:** by quarters FAIL, by halves PASS; a Clip that moves only in 0-5 still fails 5-10 on R.

## 2026-11-30: note, the UH-20's 32x reference ran ADAA from 6bac2b7 to 166e09e (no suite change)
**From the UH-20 developer.** The UH-20's `cli_32x` (UH20_OS=32) ran the Clip LEDs' first-order ADAA, not the exact solve, from
6bac2b7 until 166e09e (UH20_LED_EXACT at 32x). Any alias_music, standard or convergence comparison against a UH-20 32x build in
that range compared against an ADAA reference.

**The suite's own UH-20 32x results are unaffected:**
- **The owner's alias_music calibration:** b7ed1cc, before the range.
- **The quick alias_music run:** 63686f1, before the range.
- **The later UH-20 runs** (e68a5e7, 749d636, the working tree): onset_duck, quarters and pristine use no 32x build.

Judge UH-20 32x comparisons from 166e09e on.

## 2026-11-30: speaker_dc zero-division, Clip by halves, the real-DI pdl window, perceptual THD cliffs, cap lists in --measure-onset-refs (re-vendor `amp_sanity.py`; new spec fields `clip_character.audibility_steps`, `clip_character.pdl_window`; new limits `cliff_low_thd_db`, `cliff_max_thd_pp`, `cliff_floor_thd_pp`)
**Correction to the CI-mode entry below.** There was no privacy breach. The owner approved publishing all four web-recordings DIs on
2026-11-27: the puzzle lead, the Red Rocks riff, and the Shape of the Almost rhythm and chorus lead. They are in the repos on
purpose, and nothing needs removing. The "private DI" wording below came from a mistaken instruction. CI mode stays (it is harmless
and handles any DI that is absent), but it does not mean those files are private.

**1. speaker_dc no longer crashes on a half-cycle of exactly 0.** Hanwell's CI threw ZeroDivisionError at the damping ratios after
clip=10 with the cab off: the output fell to digital silence between two post-playing half-cycles.
- **The fix:** a half-cycle after one of exactly 0 has no prior excursion. It is not given a ratio; it is judged on its absolute
  value against the held-DC limit (50 mV), and FAILs over it. The ratio display prints "n/a" there.
- **Self-test:** a mock that goes silent after the playing PASSes. One that steps to 100 mV, falls to silence, then steps to -75 mV
  FAILs ("a 75.0 mV half-cycle ... with no prior excursion"). The previous code crashed on it with the same ZeroDivisionError.

**2. Character knobs judged by halves** (the owner's ruling). With distortion held fixed, real LED/diode clipping makes about two clearly
audible character steps from 0 to 10. `clip_character.audibility_steps: 2`:
- **The quarters check's Clip rows** judge the halves 0-5 and 5-10. Each must pass the difference-R and descriptor criteria.
- **clip_character's** texture rule requires a descriptor past its JND in each half, not only over 0-10. Its R rule was already by
  halves.
- **Unchanged:** the pdl window, loudness and switch_in. Without the field, nothing changes.
- **Self-test:**
  - A mock Clip that moves the texture only in 0-2.5 and 5-7.5 FAILs by quarters (2.5-5 and 7.5-10) and PASSes by halves.
  - In clip_character, a Clip that moves only in 0-5 FAILs "Clip 5 -> 10: no texture descriptor".

**3. The pdl window on the real DIs** for a calibrated Clip. `clip_character.pdl_window: "real"`: the pdl window (Clip 0 -> 10
within one gain unit) is judged on the real DIs, using the `loudness_dis` set's first 12 s of each, else the puzzle phrase.
- **Why:** Clip's hold is calibrated on the puzzle phrase, and the synthetic DI reads 1.5-2 dB less pdl at Clip 10.
- **The synthetic DI's pdl** becomes a WARN diagnostic.
- **With no real DI present:** WARN. In CI mode the window is then not judged; otherwise the synthetic window judges, as before.
- **Self-test:** a mock Clip that distorts only inputs over 0.51 moves pdl +2.3 dB on the synthetic DI (FAIL by default) and +0.0 dB
  on the puzzle phrase (PASS with `pdl_window` real, the synthetic a WARN).

**4. THD cliffs, perceptual and continuous** (ruled). Hanwell's Bass at clean M9.5 jumped 4.3 dB of THD from 7 to 8, a harmonic null
(preamp and power H2 cancelling near Bass 9, 0.8 % -> 0.5 %), both near-inaudible on a clean sound.
- **The new rule:** where both ends of a unit are under `cliff_low_thd_db` (-40 dB, 1 %), the step is judged in percentage points.
  It FAILs over `cliff_max_thd_pp` (0.5 pp per unit), or over `cliff_ratio` (2.5) x the knob's median pp step and over
  `cliff_floor_thd_pp`.
- **`cliff_floor_thd_pp` is 0.4 pp, my choice.** With the 0.2 pp I first tried, the null's 0.3 pp step read 7.5x a gentle median
  and failed. Under 0.4 pp a near-clean step is not a heard cliff, whatever its ratio.
- **The dB rules** judge the other steps, with their median taken over those steps only.
- **Self-test:**
  - The null (0.8 -> 0.5 %, 4.1 dB, 0.3 pp) PASSes.
  - A near-clean 0.2 -> 0.9 % jump (0.7 pp) FAILs.
  - A distorted 2 -> 6 % cliff (9.5 dB) still FAILs.

**6. The standard check's tone rows defer to alias_music** (ruled, consistent with the aliasing decision: the owner trusted the
masked-music gate over synthetic tones).
- **The rule:** a row whose engine-vs-32x tone figures exceed the 32x's (CCIF d2/d3, SMPTE, the musical pair, THD+N, the sweep) is a
  WARN diagnostic where alias_music, the masked engine-vs-32x check on the owner's real DIs, PASSES.
- **Where alias_music is measured:** at that row's own setting, or at a covering setting named in the new spec field
  `std_alias_cover` (`{std context name: knobs}`), with the cab on, at the row's rate, on the quick-tier DI windows.
- **Where alias_music fails or cannot run** (no DI, no 32x build), the row stays a FAIL, with the reason in the row.
- **Rindu's case:** Volume 10's CCIF d2 is -37.1 dB at 8x against -40.1 at 32x.
- **Self-test:** a mock engine differing from its 32x only by an x^2 term reads CCIF d2 -79.1 dB against -91.7. That is a WARN, with
  alias_music at -19.4 dB re its threshold. With the term large, alias_music reads +20.6 dB and the row stays a FAIL.

**5. `--measure-onset-refs` measures a cap list** (Rindu). Every item of `cap: [...]` is measured, keyed `cap/<tag>`, or
`cap<i>/<tag>` when tags collide between items.
- **Self-test:** a two-item list gives `cap/amp` and `cap/drive`; colliding tags give `cap0/x` and `cap1/x`.

## 2026-11-29: CI mode for the owner's private DIs, `--ci` / `AMP_SANITY_CI=1` (re-vendor `amp_sanity.py`)
**Why.** Only the puzzle-lead DI may be published. Red Rocks and the Shape of the Almost DIs must never be in the public amp repos,
and Shape is the owner's private song. In CI, clip_character's `loudness_dis` found no DI and fell back to the synthetic-DI rule as the
gate, so Rindu's CI FAILed on loudness at Volume 3 and 4.

**CI mode** (`amp_sanity.py ... --ci`, or the environment variable `AMP_SANITY_CI=1`). Without it, behaviour is unchanged: local
release runs, with every DI present, are the gate.
- **A missing private DI** (any DI that is not the puzzle lead or Hanwell's puzzle cut) is WARN [not covered: private DI].
- **Rows are judged on the real DIs present.**
- **A demoted gate is never restored.** clip_character under `loudness_dis` with no real DI present does not judge loudness; the
  synthetic-DI and puzzle-phrase figures stay WARN diagnostics. Outside CI, that case still falls back to the synthetic rule, as
  before.
- **onset_duck and alias_music:** missing DIs get a WARN row naming them, and the rows are judged on the onsets / DIs present.
- **Measured onset JSONs** now record `segments_sha256`: the synthetic picks and each real DI's part of the stimulus, separately.
  In CI, a JSON whose full stimulus hash differs only because DIs are absent is used if every present segment matches. Outside CI
  the full hash must match, as before.
- **An onset reference that needs the absent DIs** (live renders of the full stimulus): in CI its ducks over 2 dB are reported, not
  gated, with a WARN to commit a measured JSON.

**Self-test** (`amp_sanity --selftest`, 0 failed):
- **loudness_dis with the puzzle present and a private DI missing:** WARN [not covered: private DI], judged on the 1 present.
- **No real DI at all:** CI PASSes with the synthetic rule as a diagnostic; outside CI it FAILs on the synthetic rule.
- **A measured JSON when a private DI is made absent:** usable in CI, stale outside it.

## 2026-11-29: clip_character `clean_thd_max`, clean by THD as well as by pdl (re-vendor `amp_sanity.py`; new spec field `clip_character.clean_thd_max`)
**Why** (ruled, all amps). Clip holds apparent distortion fixed, so where the amp is clean it is correctly near-inert. pdl rated
Hanwell's Gain 1 at -4.0 dB, though its THD is AC30-clean.

**Field.** `clip_character.clean_thd_max` (percent). A context is exempt from the texture and audibility rule, as with the existing
pdl exemption (`exempt_pdl_db` -10.5 / `clip_weight` 0), ALSO when Clip 0's hard-pick THD there is at or below it.
- **The hard-pick THD** is measured as the brief measures its references: `stepped_thd` at the -18 dBFS step, 220 Hz, with the
  spec's `gain_map_measure` harmonics and cab. So a brief waypoint's figure compares directly. Hanwell will set it from its AC30
  clean waypoint (1.4 % plus the map tolerance).
- **The row** prints Clip 0's THD and the limit.
- **The quarters check's Clip skip** uses the same exemption.
- **The loudness and pdl-window rules** still apply where a context is exempt.
- **Without the field,** nothing changes.

**Self-test** (`amp_sanity --selftest`, 0 failed), on mocks whose Clip does nothing:
- **A hard clip at 0.15:** a -18 dBFS sine passes clean, the playing's peaks clip, and pdl reads -4.3 dB, like Hanwell's Gain 1.
  With `clean_thd_max` 1 % it is exempt (PASS); without the field it FAILs.
- **A clip at 0.08:** the -18 dBFS sine clips, 16.6 % THD, so it is not exempt (FAIL).

## 2026-11-29: quarters' THD criterion floored at -60 dB (re-vendor `amp_sanity.py`; new limit `quarter_thd_floor_db`)
**Why** (ruled, a silent-pass hole). The THD criterion had no absolute floor. A near-zero THD moving through numerical residue (a mock
read -85 -> -115 dB, a "30 dB change", from nothing audible) counted a quarter alive.

**Rule.** The THD change counts only if the larger of the quarter's two endpoint THDs is at least `quarter_thd_floor_db` (-60 dB,
0.1 %); below that it reads 0. This applies to every amp.
- **The other criteria** (shape, attack/decay, LU, and the extra measures) are unchanged.
- **A row whose quarter is dead only because of the floor** says so ("dead only by the THD floor: <quarter> (THD a -> b dB)").

**Self-test** (`amp_sanity --selftest`, 0 failed):
- **The release-only mock** now passes on sustain alone: without the extra measure it is dead (its THD, -85 to -115 dB, is under
  the floor).
- **A knob whose only change is THD -85 -> -115 dB** (7.5 dB a quarter) FAILs.
- **A real distortion change, -40 -> -20 dB** (5 dB a quarter), PASSES, with THD counted (5.0 dB a quarter).

**At the requested commits** (quarters, quick tier, each repo's own spec at that commit, 2 workers): no verdict changes on any amp.
Not one quarter went dead because of the floor, which would have been marked.
- **UH-20 749d636:** 3 failed of 46, all unrelated to the floor. Drive's 5-7.5 and 7.5-10 quarters are dead at "clean, master
  9.5", "crunch" and "lead, master 9.5". The repo's spec does not enable `quarters.extra_measures` for Drive yet.
- **Rindu 142299f:** 0 failed of 42.
- **Hanwell 3ddce7c** (HEAD, after fd3c636): 7 failed of 49, all unrelated to the floor.
  - Clip at "clean M3 / M6.5 / M9.5", "crunch", "lead" and "lead M9.5", by clip_character's measures. The difference R stays over
    0.985 in most quarters at weight 1.00, the preamp Clip 0 pdl being -0.8 to -4.0 dB.
  - Presence at "lead M9.5", 7.5-10 dead (shape 0.6, THD 0.6, attack 0.1).

## 2026-11-29: quarters' extra measures, sustain and comp6 (re-vendor `amp_sanity.py`; new spec field `quarters.extra_measures`)
**Why** (ruled). Gain and drive knobs act through sustain and compression, which the quarters rule could not see.

**Field.** `quarters.extra_measures: {knob: ["sustain", "comp6"]}` (or top-level `quarter_extra_measures`). Per knob, in addition
to the existing OR-criteria (shape, THD, attack/decay, LU), a quarter is also alive if, between its ends:
- **sustain:** the decay rate of pristine.py's P4 pluck (196 Hz from -12 dBFS, decaying 10 dB/s; the output's slope over
  0.3-2.0 s, AMP output) moves at least 0.5 dB/s, i.e. 1 dB over its 2 s (`QUARTER_SUSTAIN_DBS`);
- **comp6:** compression at -6 dBFS (lead_targets.json's "comp" on the 220 Hz steps, AMP output) moves at least 1 dB
  (`QUARTER_COMP6_DB`).

Each quarter's figures are listed in the row.

**Self-test** (`amp_sanity --selftest`, 0 failed), on a mock compressor (-40 dBFS, ratio 10, instant attack, a 50 ms rms
detector):
- **A knob that changes only its release** (0.3-4.8 s) passes. Its sustain moves 1.27 / 2.03 / 1.98 / 1.42 dB/s by quarter.
- **A knob that does nothing** still fails, with sustain and comp6 on (0.00 dB/s, 0.0 dB).

**A gap found on the way, not changed here:** the THD criterion (`quarter_thd_db`, 2 dB) has no absolute floor. The mock's THD
moved from -85 to -115 dB with its release, numerical residue, and that alone counted the quarters alive (5-8 dB "changes"). So the
release knob passes even without the extra measures. A near-zero THD can make a dead knob read as alive. A floor (judge THD only
over about -60 dB) would close it; that is a call for review.

## 2026-11-29: onset_duck caps blended by weight, and `cap_fade` (re-vendor `amp_sanity.py`; new forms `cap: [...]`, `reference.cap_fade`)
**Why.** Rindu's request (approved): the amp cap and the Drive pedal's cap (TS808 / BD-2) blended along Drive. This matches the
developer's scratchpad `evalts.py`: cap = max(2, (1 - w) amp + w drive), w = clamp(drive / 3), and no cap at Fuzz >= 3.

**Forms.**
- **A list:** `cap: [{"renders", "renders_low", "margin_db", "fade": {"knob", "from", "to", "dir": "in" | "out"}}, ...]`.
  - **Each item's value at an onset:** the worst duck over its renders + its `margin_db` (default 1.5 dB).
  - **Its weight at a point** (the point's full knob value): `dir: "in"` clamp((knob - from) / (to - from)), `"out"` one less that,
    no fade 1.
  - **The effective cap:** the weight-normalised blend. If every weight is 0, there is no cap.
- **`reference.cap_fade`** `{"knob", "from", "to"}`: the existing fade semantics. The blended cap is relaxed toward ref + margin on
  top: in full at <= from, gone at >= to, linear between.
- **The limit** stays max(`onset_duck_db`, min(ref + margin, cap)).
- **A single cap object** keeps working as before, with its own `fade` as the relaxation.
- **Cap renders** may be measured JSON entries (`measured:<json>#cap/<tag>`).

**Self-test** (`amp_sanity --selftest`, 0 failed), an amp cap (3 dB render, from a measured entry) "out" and a Drive cap (4 dB
render) "in" over k 0-4:
- **k 0:** the amp cap (3.27 dB).
- **k 4:** the Drive cap (4.24).
- **k 2:** their mean (3.75).
- **Every weight 0:** no cap.
- **cap_fade on j 0-8 at j 4:** the check's limit, 5.0 dB, is the blend relaxed halfway to ref + margin (6.16), within 0.06 dB.

**Also fixed:** in the quick tier, a grid knob with a single value no longer yields duplicate points. That had shown "drive 10,
master 3" four times.

## 2026-11-29: onset_duck's static curve from each onset's own partials (re-vendor `amp_sanity.py`; no spec fields)
**Why.** The UH-20 developer found it. The static expectation used single sines at the onset's dominant frequency. A real note with two
strong partials (e.g. 350 + 700 Hz, about 2 dB apart) compresses about 3 dB more through a static saturator than one sine at the
same rms, so a purely static nonlinearity read as a "duck" below the static expectation. The developer showed the residue is static:
a steady 350 + 700 Hz burst at the onset's level gives a flat gain within 0.1 dB from 5 to 400 ms.

**Fix.** Each onset's static curve now comes from a steady multi-tone of that onset's own partials.
- **The partials:** the strongest peaks of its input's 150-300 ms window, up to 5, within 15 dB of the strongest, at their
  relative levels and phases. One sine when one partial dominates.
- **The sweep:** in 5 dB steps of 0.5 s (each judged on its last 0.2 s), over the levels the onset's envelope spans in its first
  300 ms, 5 dB past each end, within -60..0 dBFS rms.
- **Per setting:** all onsets' sweeps go in one render (and its 40 dB-down twin), and the curves are kept per onset.
- **The single-sine curve** (`onset_static_curve`) remains as the fallback for an onset with no curve.
- **The depth rule is unchanged:** the smaller of the line dip and the 20 ms-averaged dip below the static expectation.

**Self-test** (`amp_sanity --selftest`, 0 failed):
- **Two-partial notes through a presence lift and a static tanh:** 350 Hz alone for 10 ms, then 350 + 700 Hz 2 dB apart at the
  same rms, the L-shaped envelope the developer saw. They read -0.24 dB with the onsets' own curves (PASS). Single-sine curves read
  4.24 dB (a false duck), and the line alone 4.2 dB.
- **The dynamics mocks are unchanged in verdict:** the peak detector (70 ms hold) FAILs at 4.2 dB, the sag-like lag (80 ms release)
  FAILs at 2.6 dB, the fast-attack averaging limiter PASSES at 0.9 dB, and the static tanh PASSES at 0.0 dB.

**At HEAD** (quick tier, 2 workers), single-sine curves against the multi-tone curves, on the same builds:
- **UH-20 working tree** (2bc0891 + candidate A, Drive 10 / Master 3 plus the hot corners): unchanged.
  - Red Rocks 18.85 s dips 2.15 dB at 54 ms with either curve (the developer's 2.19), and 2.4 dB at the drive=10 corner.
  - **Why nothing moved:** there the depth is the line dip. The static dip is larger with both curves: the note's gain is -15 dB at
    15-56 ms, against -11.3 on its own 150-300 ms multi-tone at that level.
  - **Part of that is the attack's spectrum.** The 15-60 ms window is much brighter (energy above 1.5 kHz -6 dB, against -20.6 at
    150-300 ms), and a multi-tone of its partials compresses 1.3 dB more (-13.1 at -17 dBFS).
  - **About 2 dB is still unexplained.**
  - **Not the playing before it:** cut from silence, it reads the same, 2.03 dB.
  - **Not quite the developer's flat burst:** a steady 349 + 699 Hz burst at -17 dBFS reads -10 to -13 dB from 5 to 550 ms here,
    flat to about 2 dB, not 0.1.
- **Hanwell fd3c636:** unchanged, 4 ducks, the same numbers. Red Rocks 18.85 s 2.1 dB at the base and at Master 2, 2.0 dB at
  Gain 10.
- **Rindu 2d79f41:** 20 ducks (single-sine) -> 21 (multi-tone); the worst is 5.4 dB both ways (Sag 10 / Fuzz 10 / Drive 10, E4
  medium, 116 ms).

## 2026-11-29: measured onset references, `measured:<json>#<key>` (re-vendor `amp_sanity.py`; new CLI `--measure-onset-refs`)
**Why.** Rindu's request (approved). Big SPICE render sets should not have to be committed. Real captures stay as committed FLAC;
this is for the SPICE sets.

**Writing.** `amp_sanity.py --measure-onset-refs SPEC.json -o refs.json [--source TEXT]` measures every render in the spec's
`onset_duck.reference` with the suite's own onset_duck measure (the line measure). That covers `renders`, `cap.renders`,
`spice.renders` and `spice.grid.points`, each with its `renders_low` / `render_low` twin. The JSON records:
- **`stimulus_sha256`:** the suite's full onset stimulus as float32.
- **`measure_version`:** "onset-line-" + a hash of the source of `onset_duck_measure` and its envelope. Any change to the measure,
  comments included, invalidates every JSON written before it.
- **Per entry:** the render and twin paths with their SHA-256, the `source` (from `--source`, or the block's `"sources": {key:
  text}`), `ducks` (with the twin as reference) and `ducks_in` (with the input as reference, for along's diagnostic).

Entry keys are `<tag>`, `cap/<tag>`, `spice/<tag>` and `grid/<point>`. References use the line measure, so no static-curve data is
stored.

**Using.** Anywhere a render path is accepted (renders, along tags, cap, spice region, spice grid points, which may now be a bare
string), `"measured:<json>#<key>"` stands for that render and its twin.
- **At run time** the JSON's stimulus hash and measure version are checked against the suite's own.
- **A mismatch is a FAIL** ("stale measured reference: ... re-measure it"), never a silent pass. The 2 dB rule judges the onsets
  meanwhile.
- **A missing JSON or entry** is WARN [not covered], as a missing render is.

**Self-test** (`amp_sanity --selftest`, 0 failed):
- **A JSON matches the live measure** on the same renders (renders, cap, grid points): worst difference 0.0000 dB over 6 entries.
  It records source and SHA-256.
- **A JSON in use** gives the same verdict as the renders (PASS).
- **A stimulus-hash mismatch** and **a measure-version mismatch** each give a reference FAIL with the reason.
- **The CLI,** tried on Hanwell's ac30 capture and its twin: one entry, 24 onsets, worst duck 0.28 dB.

## 2026-11-29: onset_duck.reference.cap's default margin 1.0 -> 1.5 dB (re-vendor `amp_sanity.py`; no new fields)
**Ruling** (suite-wide, all amps). The default `margin_db` of `onset_duck.reference.cap` is now 1.5 dB.
- **Rationale:** the just-noticeable difference for a transient's level is about 1-2 dB, and 1.5 dB is the middle of that range.
- **On the record:** this was ruled after Rindu's Sag 5.6 V measured 0.3 dB over the 1.0 dB cap on one pick. The change follows that
  result; it was not decided beforehand.
- **Unchanged:** a cap that sets its own `margin_db` keeps it. The reference's own `margin_db` (captures, `along`, `spice`) stays at
  its default of 1.0 dB unless a developer sets it.
- **Self-test** (`amp_sanity --selftest`, 0 failed): a cap without `margin_db` reads 1.5 dB, one set to 1.0 reads 1.0, and the
  reference's margin stays 1.0. The existing cap tests set 1.0 explicitly and are unchanged.

## 2026-11-29: onset_duck judged against each amp's own static curve too (re-vendor `amp_sanity.py`; no spec fields)
**Why** (ruling, after the UH-20 developer showed the line misreads a compressor's attack). A fast-attack limiter passes
the pick's first few ms at full gain, then settles to its steady-state reduction. That L-shaped envelope read as a 10 dB "dip"
below the peak-to-sustain line, although the gain never went below what the amp does at that level.

**Rule** (all amps).
- **The static curve:** each setting's output against input level on steady tones (82, 165, 330, 659 and 1319 Hz; quick: 82, 330,
  1319), -50 to 0 dBFS rms in 5 dB steps of 0.5 s, judged on each step's last 0.2 s. It is taken in the same frame as the
  trajectory: out less the 40 dB-down render's out.
- **The static expectation:** the curve at the onset's dominant frequency (interpolated in log f), at the input's 5 ms level at
  each instant.
- **The depth** at each instant is the smaller of:
  - the dip below the existing line; and
  - the dip below the static expectation, averaged over 20 ms (a chord's beating moves a 5 ms envelope faster than any detector
    follows; a duck lasts tens of ms).
- **FAIL** where the depth exceeds the limit (2 dB, or the reference / cap / spice limit as before). References keep the line
  measure (stricter for them).
- **The rows** keep reporting per onset.

**Self-test** (`amp_sanity --selftest`, 0 failed), on dynamics mocks (a limiter at -30 dBFS rms, ratio 8, detectors varied):

| Mock | Result | Depth | Line dip |
|---|---|---|---|
| Peak detector, 70 ms hold | FAIL | 4.7 dB | |
| Fast-attack averaging detector (2 ms attack, 20 ms release) | PASS | 1.2 dB | 12.1 dB |
| Static tanh clipper | PASS | 0.1 dB | |
| Sag-like lag (instant attack, 80 ms release) | FAIL | 2.9 dB | |

Without the 20 ms averaging, the averaging limiter failed at 2.6 dB on the hard chord's beating.

**At HEAD** (quick tier, 2 workers), old rule (line only) against the new one, on the same builds:
- **UH-20 e68a5e7:** 27 ducks -> 22.
  - All at Drive 10 / Master 3.
  - The worst is still D3 hard, 10.8 dB at 15 ms (11.1 before), and A2, E4 and the chord hard picks sit 6.0-6.8 dB under at 18-20
    ms.
  - So the gain falls below the amp's own static curve right after the pick, as a held detector's would. The new rule does not
    excuse it as an attack.
- **Hanwell 8a26f0c:** unchanged, 6 ducks; the same values to 0.1 dB. They are real dips below the static curve too: Gain 10 Red
  Rocks 7.2 dB at 68 ms.
- **Rindu 74c5161:** 48 ducks -> 33; the worst 8.6 -> 5.4 dB.
  - The Fuzz 10 sputter is mostly gone: the gating is the circuit's static expansion.
  - What remains: pedal Drive 10 at Fuzz 0 (Red Rocks 2.8-4.2 dB at 20-31 ms), and Sag 10 (the hard chord 3.8 dB at 20 ms; the worst,
    5.4 dB at 36 ms, at Sag 10 / Drive 10).

## 2026-11-29: onset_duck `cap.fade` (re-vendor `amp_sanity.py`; new field `onset_duck.reference.cap.fade`)
**Why.** Rindu's request (approved). A starved fuzz's circuit-confirmed gating should be judged by SPICE, not by cranked-amp
captures. Rindu will use `{"knob": "fuzz", "from": 0, "to": 3}`.

**Field.** `cap.fade: {"knob", "from", "to"}`, read at the point's full knob value (fixed, base and the point's knobs).
- **At the knob <= `from`:** the cap applies in full.
- **At >= `to`:** no cap; ref + margin governs.
- **Between:** the effective cap moves linearly from the cap to ref + margin (where ref + margin is over the cap).
- **The limit:** max(`onset_duck_db`, min(ref + margin, effective cap)), as before.

**Self-test** (`amp_sanity --selftest`, 0 failed), through the check itself on the mock: reference ducks from the spice grid, a
cap from a 3 dB render + 1, fading over k 4 to 8.
- **A2 hard's limit at k 4:** 3.3 dB (the cap, 3.27).
- **At k 6:** 5.7 dB, halfway to ref + margin (8.09).
- **At k 8:** a 6 dB duck PASSES (ref + margin governs).

## 2026-11-29: onset_duck.reference N-dimensional spice grids and the `cap` (re-vendor `amp_sanity.py`; new fields `spice.grid`, `cap`)
**Why.** Rindu's requests (approved). Its circuit-confirmed dips span Fuzz x Drive x Sag, and real cranked amps should bound what
the circuit may excuse.

**1. `spice.grid`:** `{"knobs": [k1, k2, ...], "points": {"<v1>,<v2>,...": {"render", "render_low"}}}`. Netlist renders of the
onset stimulus on a grid of knob combinations.
- **The limit:** each onset's reference duck is interpolated multilinearly at the point's full knob values, over the grid cell that
  holds it, clamped at the grid's edges.
- **A grid point with no render:** WARN (one row listing them), and the 2 dB rule in every cell that touches it.
- **Combining:** the result combines with matched captures as their max, as the region form does.
- **The single-region form** (`spice.region` with `match`) still works.

**2. `cap`:** `{"renders": {tag: path}, "renders_low": {...}, "margin_db": 1}`.
- **The cap at an onset:** the worst duck over the cap renders, plus `margin_db`.
- **Where a reference applies,** the limit is max(`onset_duck_db`, min(cap, ref + margin)). That equals the requested
  min(cap, max(2, ref + margin)) whenever the cap is at least 2 dB. It never tightens the plain 2 dB rule where the cap is under 2
  dB or no reference applies.
- **Hanwell's capture renders** (work/onset/ in the Hanwell repo, six captures with their 40 dB-down twins) load as a cap. Their stimulus is
  the suite's own (difference 1.5e-8). Their worst duck per onset is 3.11 dB (Red Rocks 18.85 s), median 1.2 dB.

**Self-test** (`amp_sanity --selftest`, 0 failed), on a 2-D mock (depth k + j dB; grid {0, 4} x {0, 4}):
- **Multilinear:** (2, 2) reads the four corners' mean, and (3, 0) reads 0.25 x (0, 0) + 0.75 x (4, 0).
- **Clamped:** (6, 6) reads corner (4, 4).
- **A missing corner** (4, 0): the cell falls back to 2 dB, with the WARN.
- **The cap:** at (4, 4) the reference alone passes. With a 3 dB cap render + 1, the limit drops to 3.7 dB and the 8 dB ducks FAIL.

## 2026-11-29: onset_duck.reference `along`, captures anchored along a knob (re-vendor `amp_sanity.py`; new field `onset_duck.reference.along`)
**Why.** The Hanwell developer's request (approved): its captures sit at points along Gain, several at one point.

**Field.** `"along": {"knob", "anchors": [[value, [tags]], ...], "diagnostic": [tags]}`, inside `onset_duck.reference`.
`renders` and `renders_low` stay keyed by tag.
- **The anchors:** per onset, each anchor's duck is the MAX over its tags, each measured with its `renders_low` 40 dB-down twin as
  reference. Between anchors it is interpolated linearly along the knob, and flat past the ends.
- **The limit:** max(`onset_duck_db`, ref + `margin_db`). Every setting gets it from its own full knob value (fixed, base and the
  point's knobs), with no point matching.
- **`diagnostic` tags** are measured and reported (each one's worst duck), never used for the limit.
- **A diagnostic row** (WARN only, never failing): the same rule with the input as the reference on both sides.
- **A tag with no `renders_low` twin** gets a WARN. The input stands in, which is the lenient side.
- **A missing render** is WARN [not covered], and the 2 dB rule judges every onset.

**Self-test** (`amp_sanity --selftest`, 0 failed), on the mock limiter:
- **Two tags at one anchor:** anchor 4 is the larger tag's duck (5.16 dB), over a smaller one by more than 1 dB.
- **Between anchors:** Gain 6 is the mean of anchors 4 and 8.
- **Flat past the ends:** Gain 2 equals anchor 4, and Gain 10 equals anchor 8.
- **A duck under the line** passes, with the diagnostic tag reported.
- **A missing render:** WARN, then the 2 dB rule FAILs.

## 2026-11-29: onset_duck `reference`, limits from reference renders and netlists (re-vendor `amp_sanity.py`; new spec field `onset_duck.reference`; new CLI `--write-onset-stimulus PATH`)
**Why** (approved, following the noise_line pattern). A real circuit or capture may dip after a pick on its own. Its dip, measured
the same way, sets the limit there.

**Field.** `onset_duck.reference`: `{"di": path, "renders": {tag: path}, "renders_low": {tag: path}, "match": {tag: {knob: value}}
(or {knob: {tag: value}}), "margin_db": 1, "spice": {"renders", "renders_low", "match", "region": {"knob", "from", "to"}}}`.
- **The renders** are of the suite's full onset stimulus. `amp_sanity.py --write-onset-stimulus PATH` writes it, with
  `<PATH>_onsets.json` listing the onset names and samples.
- **`di`** names the stimulus file the renders were made from; it is checked against the suite's own.
- **`renders_low`** (optional) are each render's 40 dB-down twins, scaled back up, used as their linear reference as the amp's
  are. Without them the input stands in. That can read a reference's linear EQ movement as part of its duck, which is the lenient
  side.

**The limit.** At an onset, at a setting that matches a capture's `match` knobs (fixed, base and the point's knobs together):
max(`onset_duck_db` (2), that render's own duck at the same onset (by name) + `margin_db`).
- **Several matching captures:** the largest duck counts.
- **`spice`:** netlist renders of the same stimulus, for circuit-confirmed dips over a continuous region. At a setting inside
  `region` (its other match knobs equal), each onset's reference duck is interpolated linearly along the region's knob between the
  spice tags, flat past the outermost.
- **Elsewhere,** and without the field, the 2 dB rule is unchanged.

**Malformed or missing.** A missing render, or a stimulus file that is not the suite's, is WARN [not covered], and the 2 dB rule
judges every onset.

**Self-test** (`amp_sanity --selftest`, 0 failed), on a mock limiter whose duck depth is its knob k in dB (ducking the playing,
not the 40 dB-down render):
- **A matched capture** (k 5) lifts the limit to 5.2 dB: PASS.
- **An unmatched setting** (k 6) keeps 2 dB: FAIL.
- **Spice renders at k 4 and 8** give k 6 a limit of about 6.9 dB: PASS at the matching duck, FAIL with 3 dB more.
- **A stimulus file that is not the suite's:** WARN, then the 2 dB rule (FAIL).

**UH-20:** still at 19d63a6 (the peak detector). It runs when the developer commits the averaging detector.

## 2026-11-29: `onset_duck`, no dip-and-swell after a pick (re-vendor `amp_sanity.py`; new spec field `onset_duck.grid`)
**Why.** The UH-20's limiter ducked every hard pick by about 10 dB for 70 ms, then swelled back. The owner explicitly rejects that sound.
The pump check (a held note's rise) passed it at 0.08 dB; only the sweep's dropout rule caught it, and that by chance.

**Stimuli**
- **Synthetic:** single picked notes (A2, D3, E4) and E power chords at soft / medium / hard picking (0.05 / 0.15 / 0.5 peak, the
  guitar DI's range), each after 0.6 s of silence.
- **Real:** isolated onsets from the owner's four real DIs. An onset counts when there is no other pick in the 200 ms before or the
  320 ms after, and no softer re-pick (the input's envelope never rises 3 dB over its running minimum 15-300 ms after). Each is cut
  with the 1 s of playing before it, so the amp is in its real state. The strongest six per DI are used (three in quick).
- The Shape of the Almost rhythm and chorus lead have no isolated pick, so the real onsets come from the puzzle lead and Red Rocks.

**Measure.**
- **The gain trajectory:** g(t) = the output's envelope less the input's (5 ms RMS, 1 ms hop, dB), with the output first aligned by
  its own latency. The input's own decay is taken out, whatever its shape, so a smooth decay never counts as a duck.
- **The line:** g at the input's attack peak, and g's mean over 150-300 ms after the pick, define a straight line.
- **FAIL** if g falls more than `onset_duck_db` (2 dB) below that line anywhere 15-150 ms after the pick: a dip, then a swell back
  to the sustain.

**Grid.** `onset_duck.grid {knob: [values]}`: every combination on the base (quick: each knob's ends), plus the hot corners. Master
specs:
- **UH-20:** Drive 0/5/10 x Master 3/6.5/10.
- **Hanwell:** Sag 0/5/10 x Master 2/6/10.
- **Rindu:** Sag 0/5/10 x Fuzz 0/5/10 x pedal Drive 0/5/10.

**Self-test** (`amp_sanity --selftest`).
- **A mock that ducks 10 dB for 70 ms** after every pick fails: 9.0 dB, the smallest dip over the synthetic picks.
- **Plain decaying notes through a static soft clipper** (tanh) pass: worst 0.22 dB over 18 onsets, synthetic and real.
- **The real-onset re-pick filter came from this:** without it, one Red Rocks onset with a softer second pick read 3.4 dB through
  the static clipper.

**The linear reference.** The trajectory is env(output) less env(the same setting's render of the input 40 dB down, scaled back
up). The amp's linear EQ moves a real note's envelope as its spectrum changes: the attack's highs die first. With env(input) as the
reference, that read up to 3.6 dB of false ducks at UH-20 Drive 0 and at Rindu's base, on the same Red Rocks onsets. The
self-test's no-duck case is the static clipper followed by a 1.5 kHz low-pass (worst 0.58 dB).

**At HEAD** (quick tier, 2 workers):
- **UH-20 19d63a6** (the peak-detector limiter): FAIL, as expected. 41 ducks, all at Drive 10. Every hard and medium pick dips 12-22
  dB at 17-36 ms (worst: D3 medium at Drive 10 / Master 3, 22.2 dB). Drive 0 and 5 pass.
- **Rindu 69c0edd:** FAIL, 48 ducks, all with the pedal's Drive or Fuzz at 10.
  - At Fuzz 0 / Drive 10: Red Rocks onsets dip 2.8-4.2 dB at 20-31 ms.
  - At Fuzz 10: up to 4.9 dB.
  - At Sag 10 / Fuzz 10 / Drive 10: the worst, 8.6 dB at 126 ms (E5 chord medium).
  - The starved fuzz's sputter is by design. Whether it counts here is a call for the developer and review; the early dips at
    Drive 10 with Fuzz 0 look like a bias shift.
- **Hanwell 8a26f0c:** FAIL, 6 ducks.
  - At Gain 10: Red Rocks 18.85 s dips 7.2 dB at 68 ms, 10.43 s dips 4.2 dB, and the hard chord 2.7 dB.
  - At the base, and at Master 2 with Sag 0 or 10: one Red Rocks onset dips 2.2 dB (at the limit).
  - **A real dynamic dip, not a static curve:** at Gain 10 the gain falls from -8 to -11 dB 20-60 ms after the pick while the input
    is falling, then recovers by 200 ms. A static compressor's gain would rise as the input falls. It holds against a 60 dB-down
    reference too (6.2 dB).

## 2026-11-29: Hanwell spec mirrored from 8a26f0c (spec only)
- **Bright's `points_min` floor:** the stock 2203 network at small signal (-70 dBFS, cab off), 8.6/9.6, 6.6/7.4 and 4.2/4.8 dB at
  3/8 kHz at Gain 4 / 5 / 8, `tol_min` 1.5.
- **`clip_character.loudness_dis`:** the four real DIs from tests/reference/signals, 20 s, mean 0.3 LU, each 1 LU. The block's
  older `loudness` form is still there; `loudness_dis` wins.
- **No run** until the developer asks.

## 2026-11-29: pristine `limits_hi` and the `vs` limit form (re-vendor `amp_sanity.py`; new pristine fields `limits_hi`, `vs` limits)
**Why.** The UH-20 developer's requests (approved). Its limits should tighten or loosen with Master, and its tail limit should depend on
the note's sustain.

**`limits_hi`** (a block field): `{"knob", "from", "to", "limits": {key: limit}}`. A limit is any form the block accepts.
- **The interpolation:** each key's limit goes linearly from the block's own at `from` to limits_hi's at `to`, along the point's full
  knob value (fixed, base and the point's knobs together). It is flat past both ends.
- **"between" keys** interpolate both bounds.
- **A limits_hi key with no limit in the block** is a FAIL row, never a silent pass. So is a malformed limits_hi (missing knob,
  from, to or limits, or from >= to).

**The `vs` form** (a limit that depends on another measure at the same point):
`{"vs": key, "log_x": bool, "points": [[x, limit], ...] | {"refs": [tags], "offset_db": d}, "clamp_max" | "clamp_min", "clamp_below_x"}`.
- **`vs`:** a measure (`P<n>_` optional; e.g. `"P4_sustain"`); x is that measure at the point.
- **`points` from `refs`:** each reference's own measured x and the limit's measure (e.g. sustain and tail), from `p_<tag>.wav`,
  plus `offset_db` (negative is stricter).
- **The line:** linear in x, or in log x with `log_x`, flat past the ends.
- **The clamp:** at x <= `clamp_below_x`, a max is no looser than `clamp_max` (a min no looser than `clamp_min`).
- **It works inside `limits_hi`** too (both ends evaluated at the point, then interpolated), so the UH-20 tail key can live there.
- **Rows** state each point's limit and where it came from.

**Self-test** (`amp_sanity --selftest`, 0 failed), on a linear mock (sustain x1.0 at every point):
- **limits_hi along Master 5-9** (from 6 to 8, 0.5 -> 2.5): fails at 5 and 6 only, reads 1.5 at the midpoint 7, and is flat past 8.
- **The knob's value from the base** (Master 7): 1.5.
- **A limits_hi key the block lacks:** FAIL.
- **The vs line in log x** through (0.5, 0) and (2, 3): 1.5 at x = 1. Clamped (clamp_max 0.5 below x 1.4): FAIL.
- **Points from the references** (john, slo_punch54): built from their measured sustain.

**Also re-run: Hanwell clip_character on the four real DIs** (HEAD 75ef5fd, the mirrored block, 2 workers, quick): 2 failed of 10.
- **Gain 9, Master 4:** the mean real-DI loudness rises +0.46 LU at Clip 7.5.
- **Gain 9, Master 8:** +0.40 LU at Clip 7.5.
- At Clip 10 they read -0.10 and -0.19. The developer fitted only Clip 10 against Clip 0, so a mid-travel bulge remains.
- **Each DI is within 1 LU everywhere.** The other 5 contexts pass.
- **The synthetic-DI loudness** (+1.1 to +1.7 LU at Gain 6-9) shows as WARN diagnostics, as intended.
- **The earlier "Clip 5 -> 10 not audible" FAILs** are gone at 75ef5fd.

## 2026-11-29: switches' HF burst judged against the steady HF after the toggle too (re-vendor `amp_sanity.py`; no spec fields)
**Why.** Rindu's developer (approved). Switching a heavy pedal in raises the steady HF for good: Rindu reads -41 dB in the first 20 ms
after the toggle, against -29 dB steady after it. The old rule compared the post-toggle window only with the steady HF before the
toggle, so a lasting rise read as a burst.

**Rule.** The toggle's HF (the loudest 2 ms frame above 4 kHz in the 20 ms after it) must rise `hf_click_db` (6 dB) over BOTH:
- the steady HF before the toggle (the loudest frame in the 0.4 s before); and
- the steady HF after it (the loudest frame in 0.1-0.5 s after).

It must also sit over `hf_click_floor_db` (-45 dB) re the note. The silence-pop and sample-step rules are unchanged.

**Self-test** (`amp_sanity --selftest`), on mock amps:
- **A switch whose playing-made HF rises 20 dB for good**, with no transient, passes. The old rule failed it ("an HF burst -38 dB re
  the note"), the false positive Rindu hit.
- **The same switch with a 5 ms HF click at the toggle** fails: pop, sample step and HF burst.

**Rindu HEAD 0777f3b** (the repo's 18 switches at its contexts, quick tier): 0 failed of 90. The old rule on the same build: 1 FAIL,
glass 10 -> 0 at Volume 10, "an HF burst -42 dB re the note". That is a lasting HF change, not a burst.

## 2026-11-29: clip_character accepts the developer's `loudness` form; Hanwell's clip_character mirrored (re-vendor `amp_sanity.py`)
- **The developer's form.** The Hanwell developer wrote the real-DI loudness rule as `clip_character.loudness`: `{"real_dis", "seconds",
  "mean_max_lu", "each_max_lu", "synthetic": "warn" | "fail", "reason"}`. It is read exactly as `loudness_dis` (`dis`,
  `mean_tol_lu`, `each_tol_lu`); `loudness_dis` wins if both are present.
- **`"synthetic": "fail"`** keeps the old synthetic-DI and puzzle-phrase loudness rule as a gate as well. The default `"warn"` makes
  it a diagnostic for Clip's loudness rule only.
- **The rule is judged at every Clip step**, not only Clip 10 against Clip 0: the mean change within the mean tolerance and each
  DI within its own, the knob's whole travel, no point exceptions.
- **Hanwell's clip_character** (7 contexts, including Master 9.5 at Gain 4 and 8, the four real DIs, `clip_calib`) is mirrored into
  the master `hanwell.json` from the repo at 75ef5fd.

## 2026-11-29: level_switches_reference floor (`points_min`); clip_character `loudness_dis`; Hanwell's level_switches_reference mirrored (re-vendor `amp_sanity.py`)
**1. `points_min` floor (in level_switches_reference).** Without a floor, a weak switch could regress unnoticed.
- **Fields:** `"points_min": [[value, [dB at each of freqs_min] or {"<Hz>": dB}], ...]`, `"freqs_min"` ([3000, 8000]),
  `"tol_min"` (1.5), `"level_dbfs_min"` (-70).
- **The rule:** the switch's lift (on minus off) at those frequencies must be at least the reference's, less `tol_min`. It is
  measured with sines at that level, cab off, at the knob in half steps (whole in quick).
- **Range:** judged only between the first and last points, linear between them, with no extrapolation. A bright cap's lift has
  its own fall to 0 at full gain, so flat extrapolation past Gain 8 would fail Hanwell at Gain 9-10 for nothing.
- **Why -70 dBFS:** on Hanwell at Gain 4, -50 dBFS is not small-signal. Its 3 kHz lift reads 6.8 dB there against 7.7 at -60 to -90
  dBFS, and at -30 dBFS it reads 0.05. The lift is identical from -70 to -90.
- **Self-test:** a floor at the mock's own lift fails exactly where the lift falls under it.
- **The developer adds Hanwell's values** (stock 2203 at Gain 4 / 5 / 8: 8.6/9.6, 6.6/7.4, 4.2/4.8 dB at 3/8 kHz, `tol_min` 1.5). I
  mirror them once committed.
- **Test against those values, from a scratch spec on HEAD 238d343:** the small-signal lifts are 7.7/9.2, 5.9/7.0 and 3.6/4.5 dB,
  all within 0.9 dB of stock (the developer's 0.85).

**2. Hanwell's `level_switches_reference` mirrored** into the master `hanwell.json` from 238d343 (Bright (a), committed at
aac6aed), along with its note and the repo's `noise_line` (DI now the committed flac first).
- **On HEAD 238d343, full tier:** bright (reference) PASS. The steps, Gain 0 to 10 in half steps, are +7.8 +7.1 +5.9 +4.9 +4.0
  +3.1 +2.2 +1.5 +1.1 +0.8 +0.7 +0.6 +0.6 +0.5 +0.5 +0.4 +0.3 +0.2 +0.1 +0.0 +0.0 LU, against limits of 11.7 down to 1.0.
- **The closest margin** is 0.9 LU, at Gain 5.
- **Earlier "discrepancy":** HEAD 8f3863d still had the old 330 pF network (+0.3 LU at Gain 0).

**3. clip_character `loudness_dis` (generic; Hanwell's developer will use it).**
- **Fields:** `{"dis": [path | {"path", "start_s", "seconds"}] (default the owner's four web-recordings DIs), "seconds" (20: each DI's
  loudest window of that length unless start_s is given), "mean_tol_lu" (0.3), "each_tol_lu" (1.0)}`.
- **The rule:** at each context, Clip's loudness rule is judged on those DIs. At every Clip step, the mean of the per-DI changes
  must be within `mean_tol_lu`, and each DI's change within `each_tol_lu`. Changes are BS.1770, relative to the first step.
- **The old loudness rule** (synthetic DI, and the puzzle phrase's `real_di`) becomes a WARN diagnostic for that rule. The other
  rules are unchanged.
- **Missing DIs:** WARN [not covered]; judged on the rest. With none found, the old rule stays the gate.

## 2026-11-29: `level_switches_reference`, a switch's loudness step judged against a reference circuit's (re-vendor `amp_sanity.py`; new spec field `level_switches_reference`)
**Why.** Ruling, at Hanwell's request: a reference beats a generic threshold. A real 2203's bright cap is a big lift at
low Gain that fades as Gain rises. The generic `level_switches` max (one figure at every gain) would forbid that.

**Field** (it follows the noise_line pattern):
`level_switches_reference: {switch: {"knob" (default the first gain knob), "points": [[value, LU], ...], "tol_lu" (1), "di",
"start_s", "seconds", "context": {knobs}, "reference": text}}`. A top-level key that names a knob (e.g. `"master": 4`) joins the
context.
- **The curve:** the reference circuit's own on - off loudness step along the knob. Linear between points, flat past the ends.
- **The check:** the switch's on - off step must be at most the curve + `tol_lu`, at the knob in half steps (whole steps in quick).
  The step is BS.1770 integrated loudness of the real DI, on the base with the context.
- **The row** lists every step, every limit and the closest margin.
- **DI:** the first `di` that exists, relative to the working directory, with ~ expanded. The default is the puzzle lead.

**Precedence.** Where a switch has both a generic `level_switches` max and a `level_switches_reference`, the reference wins. The
generic max is not run for that switch.

**Fallback.** If the reference cannot run (no DI file), it is WARN [not covered], and the generic max judges that switch instead (if
there is one).

**Self-test** (`amp_sanity --selftest`, 0 failed), on a mock amp whose switch adds a known step:
- **At the curve + tol, less 0.05 LU:** PASS, with the stricter generic max not run.
- **0.2 LU over at one gain:** FAIL at that gain only.
- **No DI:** WARN, then the generic max. A 1e-6 LU allowance absorbs rounding.

**Hanwell.** The field is in the repo's working tree, uncommitted: `bright`, the stock 2203 network's curve (+10.7 LU at Gain 0
to 0.0 at Gain 10), Master 4, `tol_lu` 1, DI `tests/reference/signals/puzzle_lead_cut.flac`. It will be mirrored into the master
`hanwell.json` once committed.
- **Run from a scratch spec on HEAD 8f3863d** (full tier): bright (reference) PASS. The step is +0.3 LU at Gain 0-1.5, falling to
  +0.0 from Gain 5, against limits of 11.7 down to 1.0. The closest margin is 1.0 LU, at Gain 10.
- **With the DI missing:** WARN, then the generic max 3.0 PASS.
- **UH-20 and Rindu** (no field): unchanged (UH-20 bright PASS; Rindu has no level_switches).
- **Open question for the developer:** the field's note says Hanwell's own Bright steps +8.2 / 5.8 / 3.8 LU at Gain 0 / 1 / 2. On HEAD
  8f3863d the suite measures +0.3 LU at Gain 0. The spec base and the CLI defaults read the same, so the difference is not the
  context. The developer's figures may be from another build.

## 2026-11-29: `pristine`, the "pristine singing" check (re-vendor `amp_sanity.py` and the new `pristine.py`; new spec block `pristine`)
**Why.** The owner's brief for the UH-20: the distorted voices keep the clean's pristine quality. The UH-20 developer wrote the measures
($AMP_REFS/handoffs/uh20-helpers/pristine/pristine.py) and a spec block (repo 5ad81f9). They are now a generic suite check, so
any amp can use the block.

**pristine.py** (vendored next to amp_sanity) is the stimulus and the measures, copied from the handoff and kept in step with it:
- **The stimulus** (37 s): 220 Hz steps at -36 to -6 dBFS; a G major triad at -30 and -18 dBFS per tone; 82 and 330 Hz;
  82 + 659 Hz; a 196 Hz pluck decaying 10 dB/s; jfet-pre's log sweep. The sweep's linear response corrects every component, so a
  capture through a cab and an AMP output compare.
- **P1:** THD, fizz (H8-H15 re H2-H5), H2-H3 and roll-off, at -24 and -12 dBFS.
- **P2:** IMD, HD, even, odd and spread (IMD above 1 kHz re below) on the triad, by a least-squares fit of every component.
- **P3:** lows (THD at 82 Hz less THD at 330 Hz), and 659 Hz's sidebands at +/-82 and +/-165 Hz.
- **P4:** sustain factor, start THD and tail on the pluck.
- **New, for the D10 ceiling: `compression_<L>`.** jfet-pre/lead_targets.py's "comp", computed the same way: the 220 Hz
  fundamental at each step (0.4-1.4 s in, Hann, the largest bin within +/-3 of 220 Hz), out minus in, relative to the -36 dBFS step.

**Spec block `pristine`.**
- **Settings:** `"cab"` (default false: the AMP output), `"refs_dir"` (default jfet-pre/targets, the captures' renders of the
  stimulus `p_<tag>.wav`) and `"sweep"`.
- **Blocks.** A block holds either:
  - `"knobs"`: one setting aimed at a reference; or
  - `"grid": {"knob", "from", "to", "step", "contexts"}`: a continuous grid, every limit at every point, no point exceptions.

  It also holds `"limits"`, and sub-blocks with a `"point"` (e.g. "saturation", "ceiling").
- **Keys:** `[P<n>_]<measure>_<max|min|between>`.
- **Limits.** A limit is one of:
  - a number;
  - a reference tag (that capture's own figure);
  - `{"ref": tag, "margin_db": m}`;
  - for "between", a pair of those, each widened outward by its margin.

  The suite measures the reference figures itself, from `p_<tag>.wav` with the same code.
- **Malformed keys and limits.** A key not of this form is a FAIL, never a silent pass. So is a missing reference render.
  `compression_<L>_min_db` and `_max_db` are refused as ambiguous: compression is signed, 0 for linear, negative for compressed.

**UH-20** (master `uh20.json`, mirrored from 5ad81f9; HEAD d4ea680 is identical there).
- **Limits are tied to the reference captures.** Each is the capture's own figure plus the developer's margin, so it reproduces the
  developer's numbers within 0.4 dB.
- **crunch** (Volume 7.5, Master 7.5) against full20s.
- **lead:** Drive 5.5-10 in half steps at Master 7.5 and 9.5. Clarity limits come from fresh_crunch, lows from full20s.
- **saturation** (Drive 8): THD at -24 dBFS and sustain between fresh_crunch and slo_punch54.
- **ceiling** (Drive 10, Master 9.5), finalised here:
  - `sustain_max`: slo_punch54 (x29.0).
  - `compression_-6_between`: slo_punch54 to fresh_crunch, i.e. -29.5 to -15.1 dB.
  - No more compressed than slo_punch54, the "too far" bound. At least as compressed as fresh_crunch: the developer's -15.1 dB
    "floor of the output's fall".

**Self-test** (`amp_sanity --selftest`, 0 failed).
- **Stimulus:** the developer's pristine_stim.wav is reproduced exactly.
- **A linear system:** sustain x1.000, compression 0.000 dB, THD -171 dB.
- **Level:** +6 dB on the output moves no ratio measure, by 0.000 dB.
- **Hard vs tanh clipping at equal THD** (-23.5 dB): fizz -18.3 against -64.3 dB, roll-off -0.9 against -22.3 dB/oct. Higher-order
  products, as Geddes & Lee.
- **x + k x^2:** H2-H3 +152 dB, even IMD 50 dB over odd.
- **Compression** on t_full20s, t_fresh_crunch, t_slo_punch54 and t_john matches lead_targets.json's comp exactly (worst step off
  0.000 dB).
- **Cross-check on UH-20 HEAD:** the suite matches the developer's own script digit for digit (crunch and D10).
- **Malformed spec:** an unknown key, the legacy compression key and a missing reference each FAIL with the reason, without a crash.
- **Hanwell and Rindu** (no block): nothing runs, no crash.

**UH-20 HEAD d4ea680, quick tier:** 9 failed of 16.

| Block | Measure | Result | Limit |
|---|---|---|---|
| crunch | lows | -1.0 | -6.0 |
| crunch | sb165 | -26.5 | -30.0 |
| crunch | fizz, roll-off, spread, tail | pass | |
| lead (20 of 20 points) | fizz at -12 | -13.6 to -6.5 | -22.0 |
| lead (19 of 20) | odd IMD | -8.2 to -6.1 | -8.0 |
| lead (20 of 20) | spread | -14.0 to -9.5 | -17.0 |
| lead (20 of 20) | tail | -11.3 to +0.2 | -15.0 |
| lead (10 of 20, all at Master 9.5) | lows | up to -1.0 | -6.0 |
| saturation | THD at -24 dBFS | -8.7, just past slo_punch54's -9.2 | |
| saturation | sustain | x24.5, passes | |
| ceiling | sustain | x27.2, passes | |
| ceiling | compression at -6 dBFS | -30.0, 0.5 dB past slo_punch54 | |

## 2026-11-29: sweep `noise_line`, the noise limit from the reference captures (re-vendor `amp_sanity.py`; new spec field `noise_line`)
**Why.** Hanwell's request. The fixed between-note limit (`noise_db`, -30 dB re playing) ignores that real high-gain amps are that
noisy. Measured on Hanwell's TONEX captures, the high-gain ones sit well above -30 dB.

**Field.** `noise_line`: `{"knob": "gain" (default the first gain knob), "points": [[value, dB], ...], "di": path | [paths],
"start_s" (0), "seconds" (42), "reference": text}`, or a plain list of points.
- **The line:** linear between the points and flat past the ends.
- **The measure:** the sweep's own between-note level re playing (the mean envelope over the input's quietest 8% of frames, less
  the mean over the output frames within 15 dB of its maximum), on that real DI rather than the synthetic one.
- **The limit at each sweep row** is the line at the setting's value of `knob`, from base, context and step together.
- **Contexts:** the line applies in every context, with no WARN band.
- **DI path:** the first `di` that exists, relative to the working directory, with ~ expanded. The default is the puzzle lead from
  web-recordings or tests/reference/signals.
- **No DI file found:** WARN [not covered], and the fixed `noise_db` runs instead.
- **Without the field:** the fixed `noise_db` rule is unchanged.
- **Each row lists** noise/limit at every step, and the reference text.

**Hanwell** (master `hanwell.json`).
- **Points:** [[7, -30], [8, -23.7], [9.5, -20.5]].
- **DI:** `work/src/puzzle_lead_cut.wav`, first 42 s.
- **Where the points come from** (the developer's data, measured on that DI with this measure):

  | Capture | Gain match | dB |
  |---|---|---|
  | plexi | 5 | -31.3 |
  | astra5 | 6 | -34.9 |
  | be100hg | 8 | -20.7 |
  | recto | 9.5 | -17.5 |

  Lower-gain captures sit at -36 to -48 dB, and the DI alone at -51.8. The line is 3 dB under the captures: -30 up to Gain 7, -23.7
  at Gain 8 (be100hg - 3), -20.5 at Gain 9.5 (recto - 3), flat above.
- **Caveat:** `work/` is git-ignored. Where the file is absent (CI), the row is WARN [not covered] and the fixed rule runs. Commit
  the cut to tests/reference/signals, or point `di` at a tracked copy.

**Tested.**
- **Hanwell HEAD 43d219a, full tier:** sweep 0 failed of 5. It was 1 FAIL under the fixed rule (gain=10, -29 dB on the synthetic DI).
  - Gain row on the real DI against the line, Gain 5 / 7 / 8 / 9 / 10: -37.1 / -36.2 / -34.7 / -32.1 / -29.7 dB, against
    -30 / -30 / -23.7 / -21.6 / -20.5.
  - The closest is Gain 7, 6.2 dB under.
  - At the Gain 10 context, Clip and Master stay at -25.8 dB or lower, against -20.5.
- **Missing DI:** with a path that doesn't exist, the run gives the WARN and falls back to the fixed rule.
- **UH-20 and Rindu** (no field): sweep rows unchanged.

## 2026-11-29: `alias_music`, the aliasing gate on real playing; alias_masked becomes a diagnostic (re-vendor `amp_sanity.py`, `perceptual.py`, `reference_check.py`; spec fields: optional `alias_music.dis`, and `cli_32x` is required for the gate)
**Why.** The owner listened blind on headphones (2026-11-29). He compared the UH-20's normal 8x engine (b7ed1cc, "PR1"), PR2 and its 32x
build at Volume 10 + Master 10, Drive 10 and Volume 10, on the puzzle lead's highest passage (55-77.5 s). His verdict: "there's
nothing clear enough that I can hear that's detectable as a problem". The pure-tone masked model (a sustained 2637 Hz at 0.5 FS)
had put those corners 12-38 dB over the threshold. A steady -6 dBFS top note is far harsher than playing: the passage's loud
100 ms frames sit near -16 dBFS rms, and its notes decay.

**The gate: `alias_music`**
- **Error measured.** The engine's error is its output minus its 32x build's output (same input, same setting), after the gain and
  fractional delay that best explain it are removed. That is all `align_error` removes: a general FIR fit is ill-conditioned where
  the reference has no energy, and a 63-tap fit made a steady tone's aliases 10 dB louder. Any other linear difference counts as
  error, which is the strict side.
- **Masker.** The 32x output itself. Its critical-band power, every 0.25 Bark, spread with Valimaki, Pekonen & Nam (2012) eq. 22,
  less the 10 dB tonal downshift, floored at ISO 389-7 for young listeners.
- **Level.** The reference's loudest tenth of frames plays as a full-scale sine at 96 dB SPL (the owner's design level).
- **Judgement.** Per frame (2048-sample Hann, hop 1024) and band, the error-to-mask ratio, integrated over 200 ms. The worst value
  in any band must be at most `alias_music_db` (0 dB, the masked threshold). NaN or Inf is a FAIL.
- **Code:** `perceptual.music_alias_nmr`.

**Stimuli and tiers**
- **DIs:** $AMP_REFS/web-recordings (the puzzle lead, the Red Rocks riff, the Shape of the Almost rhythm and chorus lead;
  `alias_music.dis` overrides). From each, the window with the most energy above 2 kHz, joined with 0.3 s gaps. The level is set on
  the whole stimulus.
- **quick:** the hot corners (hot_corners plus `alias_corners`) and 4 random settings, 6 s per DI, 48 kHz.
- **full:** the corners and 24 random settings, 15 s per DI. The corners are also run at 44.1 kHz, and with the cab off (reported as
  WARN: a raw amp output is only heard through a cab or IR).
- **deep:** every hot-region point and 100 random settings, 30 s per DI, at both rates.
- **Random settings** have the effects off and skip muted settings.
- **Without a 32x build** the gate reports WARN [not covered].

**Calibration** (`perceptual --selftest` covers (1) and (2))
1. **Steady tones**, where the published line model holds (it is within 0.5% of Valimaki et al.'s Table VIII). A naive hard clipper
   against the same clipper at 32x, at 880-2637 Hz, reads within 0.4 dB of the line model at +17 to +39 dB. On the UH-20 b7ed1cc at
   its corners, 2637 Hz at 0.5 / 0.1 / 0.03, it reads within 1.6 dB wherever the aliasing is over -15 dB.
2. **Alignment:** a 3.37-sample delay and 0.93 gain read -83 dB, so they are not counted. White noise at -20 dB reads -2.9 dB.
3. **The owner's verdict, the calibration point.** The renders he heard read:

   | Corner | PR1 | PR2 |
   |---|---|---|
   | Volume 10 + Master 10 | -26.2 dB | -26.3 dB |
   | Drive 10 | -26.7 dB | -26.8 dB |
   | Volume 10 | -26.9 dB | -27.0 dB |

   Their worst bands are at 13-14 kHz, where PR1 and PR2 agree: the decimators' linear top-octave difference, kept on the strict
   side. Through the suite's own pipeline (spec base knobs, its own excerpts), b7ed1cc's corners read -23.5 to -28.2 dB, and -11.4 dB
   at the bright, treble-10 alias corner.

**Why the limit stays at 0 dB.** An inaudible case only tells us the limit may not sit below it. 0 dB, the masked threshold, already
passes everything the owner judged, by 26 dB. Pulling the limit down to "a small margin" over his cases (about -24 dB) would fail settings
the model puts 20+ dB under the threshold, with no listening to say they are heard. It would be a regression guard, not a threshold.
Confirmed in review (2026-11-29): the limit stays at 0 dB, with no regression guard.

**Diagnostics now**
- **alias_masked** (pure tones, line model) is WARN-only. Its rows say "[diagnostic: alias_music is the gate]".
- **reference_check's tone aliasing rows** are WARN too.
- **reference_check's gate:** each DI's render against the reference engine's (`--ref-cli`) must have music NMR at most
  `music_nmr_db` (0).

**At HEAD, quick tier** (Hanwell 8b52da3, UH-20 63686f1, Rindu be1b019):
- **Hanwell:** 0 FAIL. Corners worst -5.7 dB (gain 10, master 10, 127 Hz, Red Rocks); random worst -2.2 dB.
- **UH-20:** 1 FAIL (corners). All gain 10 reads +2.9 dB at 101 Hz, and the bright treble-10 alias corner +0.5 dB, both on the Red
  Rocks riff. b7ed1cc read -23.5 and -11.4 dB there, so this is a regression since round 7/8. The error is a steady -72 dBFS floor
  at 80-200 Hz, heard where the riff leaves that band empty. Random settings pass (-5.2).
- **Rindu:** 1 FAIL (random settings). +0.9 dB at 152 Hz at volume 10, bass 10, master 10, clip 5.4, with the pedal on (drive 5.2,
  fuzz 4.2, level 10), Red Rocks. Corners pass (worst -4.9 dB, all gain 10).

## 2026-11-29: spice_null calls each repo's own netlist builder; leftover placeholders are errors (re-vendor `spice_null.py`; no spec fields)
**Why.** The Rindu adapter's copy of `verify_rindu`'s substitutions drifted twice:
- first the Glass law;
- then `__RS1__` (the Glass-ganged V1 degeneration, RS1 = max(GLRS1 gl, 1e-3)) and the Glass makeup folded into
  KMIX 10^(law11(GLMAKE, gl)/20).

The second drift left `__RS1__` in the netlist.

**Change.** The Rindu adapter now calls the repo's `hardware/verify/verify_rindu.py` `build_net(**knobs, tend)`:
- **No copies:** no laws or substitutions are kept in the suite.
- **Knobs:** only the knobs `build_net` accepts are passed (read from its signature); the rest are its defaults.
- **What the adapter still does:** it supplies the DI file, makes relative includes absolute, sets the fixed step, stops two
  samples short and writes only v(spx).
- **A repo with no `build_net()`** is an error, not a fallback.
- **Hanwell and UH-20 already call their repos' own generators** (`hardware/netlist.py` `cir()`, `hardware/spice/rhythm.py`
  `netlist()`). They are unchanged.

**Placeholders.**
- **In a real run:** any `__NAME__` left in a generated netlist raises an error before ngspice runs. ngspice could read it as a node
  name and simulate a different circuit.
- **In the self-test:** the adapter self-test fails on any surviving `__PLACEHOLDER__`. The pattern now matches lowercase and
  underscores too.

**Tested.**
- **Self-test:** the Hanwell and UH-20 adapters PASS. Rindu builds a 168-line netlist with no placeholders.
- **A real 50 ms Rindu ngspice run** (defaults, and Glass 7 at Volume 6) gives finite output.

**Still failing.** The Rindu self-test's Volume-law check fails on the repo's current law. Since 9e98f16's VOLMAP remap, the slope
at 0.3 is 2.32 below and 2.48 above (log10 per unit): a 7% kink. That is a finding for the developer, not an adapter fault.

## 2026-11-29: touch `touch_contexts`; UH-20's touch floors moved to its reference points (re-vendor `amp_sanity.py`; new spec field `touch_contexts`)
**Why.** Ruling: reference-derived floors belong at the reference points, not at the 10 corners beyond them. This
supersedes the UH-20 floors in the entry below.

**touch_contexts.** `[{"name", "knobs"}]`: extra touch rows, judged exactly as the corners are. `touch_min_cleanup` can name
them. A `{"floor_db", "reason"}` floor prints its reason in the row.

**UH-20** (master `uh20.json`):
- **drive=8:** Dusty Bite (`jtm45_dusty`), clean-up at least 1.9 - 0.5 = 1.4 dB.
- **volume=7.5, master=7.5:** JTM45 crunch (`jtm45_wrinkled`), clean-up at least 7.9 - 0.5 = 7.4 dB.
- **drive=10 and volume=10:** clean-up only needs to be at least 0 (soft never dirtier than hard).
- **Everywhere:** the soft-picking ceiling stays.

**At HEAD 63686f1:** UH-20 touch has 1 FAIL. At volume=7.5, master=7.5 it cleans up 2.9 dB against the floor of 7.4. The developer is
raising the hard-picking ceiling. drive=8 passes (1.5 against 1.4). drive=10 (1.0) and volume=10 (2.7) pass at 0.

**Hanwell and Rindu** are unchanged (they have neither field): Hanwell 1 FAIL (master=10, as before), Rindu 0.

## 2026-11-29: touch `touch_min_cleanup`; brief judges `thd_min_db` and fails unknown point forms; UH-20 gain_map re-mirrored (re-vendor `amp_sanity.py`; new spec field `touch_min_cleanup`)
**touch_min_cleanup (approved, UH-20's request).** `{context: dB | {"floor_db": dB} | {"reference", "reference_cleanup_db", "margin_db" (0.5)}}`.
- **What it does:** at a touch context aimed at a named reference capture, the clean-up floor is that capture's own clean-up in the
  touch measure, less the margin. This replaces the general `touch_db` (3 dB).
- **Unchanged:** the soft-picking ceiling (`soft_thd_max_db`) still applies.
- **Names:** contexts are named as the touch rows print them: "base", "<knob>=10", or a preset name.
- **"all gain 10"** keeps its own `touch_maxed_db` rule.
- **A name that matches no row** is a FAIL, so a typo cannot silently drop a floor.
- **The row** prints the floor, the reference and how it was derived.

**UH-20 floors** (master `uh20.json`):
- **Where they come from:** `jfet-pre/lead_targets.json`. H2-H5 power sum, EQ-corrected, 220 Hz stepped sines; hard -14 dBFS
  (interpolated between the -18 and -12 steps) against soft -30 dBFS.
- **drive=10:** JTM45 "Dusty Bite" (`jtm45_dusty`) cleans up 1.9 dB, so the floor is 1.4.
- **volume=10:** JTM45 crunch "Vintage Lead Rev" (`jtm45_wrinkled`, the gain_map's crunch reference) cleans up 7.9 dB, so the floor
  is 7.4. This is tighter than the generic 3.
- **Caveat:** the touch rows use 110 and 196 Hz and all harmonics. The captures have only the 220 Hz steps.

**brief fixes.**
- **`thd_min_db`** (`{"-36": dB, "-18": dB}`, at least this) is now judged. The UH-20's "singing lead (ANTRIEB 10, Master 9.5)"
  point used it and passed unjudged until now.
- **Unknown target forms:** a point with no target form the check knows is now a FAIL naming its keys, never a silent pass.
- **UH-20's gain_map** is re-mirrored from the repo at 63686f1.

**At HEAD** (Hanwell 8b52da3, UH-20 63686f1, Rindu be1b019):
- **UH-20 touch:** 2 FAILs.
  - volume=10 cleans up 2.7 dB against the floor of 7.4. It failed the generic 3 too.
  - drive=10 cleans up 1.0 dB against the floor of 1.4.
- **Hanwell touch:** 1 FAIL, unchanged (master=10 cleans up -2.2 dB).
- **Rindu touch:** 0 FAILs.
- **brief:** 0 FAILs on all three.

## 2026-11-29: range `compression_ref` (re-vendor `amp_sanity.py`; new range field `compression_ref`)
**Why.** Rindu's Drive at Fuzz 10 is a starved, gated fuzz, and it expands by design: the brief's "sags and sputters". Soft notes
gate down while hard ones saturate, so its compression is negative and deepens with Drive. The netlist does the same. The generic
rules (compression must rise at least `min_compression_db`, and never fall by more than 1 dB per step) would forbid the circuit.
Approved in review at the Rindu developer's request.

**Field.** A saturation entry, usually inside a context's `_limits`, may carry
`"compression_ref": {"steps": [...], "db": [...], "tol_db": 1.5, "source": "..."}`. Where it is present:
- **Compression** must match the reference figures within `tol_db` (default 1.5) at each of the reference's own steps. This
  replaces compression's min-rise and no-fall rules.
- **Distortion** keeps its min rise (`min_distortion_db`), its no-fall rule and `max_step_share`.
- **The row says so:** it lists the measured figures against "the reference-derived limit", with the `source` text.
- **Measure:** the range check's own. 196 Hz, cab off; compression is 20 dB minus the fundamental's rise from `soft` (0.01) to
  10 x `soft` (0.1). The reference figures must come from the netlist measured the same way (Rindu:
  `hardware/verify/fuzz_expansion.py`).
- **Malformed input:** steps and db of different lengths, or a non-numeric figure, is a FAIL row naming the problem, never a crash.

**Tested** on all three HEADs (Hanwell 8b52da3, UH-20 63686f1, Rindu be1b019):
- Without the field, the range rows are unchanged.
- On Rindu's Fuzz 10 context, a reference equal to the engine's figures passes the compression part. A wrong reference fails each
  step. A malformed one fails with the reason.

## 2026-11-29: `at_least_tol_db` for gain_map's at-least points; Hanwell's gain_map re-mirrored (re-vendor `amp_sanity.py`; new gain_map field `at_least_tol_db`)
**Why.** Hanwell's new power section stays nearly linear through Master 8, and its H2 partly cancels the preamp's, so THD dips about
2 dB as Master rises. That is circuit behaviour, not lost distortion. The fixed 0.5 dB slack under the reference point would fail it.

**Field.** `at_least_tol_db`, on the gain_map (applies to every at-least point) or on one point (overrides the map's). It is how many
dB under the reference point's figure an `"mode": "at_least"` point may sit. The default is 0 dB; the old fixed 0.5 dB slack is
gone. A failing row now states the gap in dB and the tolerance.

**Hanwell** uses 3. Its gain_map points and `gain_map_measure` are re-mirrored from the repo at 8b52da3: the waypoint targets through
Hanwell's own cab, and the saturated -18 dBFS points at least the waypoint.

**UH-20 and Rindu** default to 0 (tighter than the old 0.5). Both still pass.

**brief at HEAD:** Hanwell 0 failed of 18, UH-20 0 of 5, Rindu 0 of 21.

## 2026-11-29: Rindu's gain_map mirrored (spec only)
Mirrored from the Rindu repo's spec at 9e98f16, the developer's voicing commit. It passes 20 / 20 rows on the voiced build.
- **Measure:** stepped_thd, 220 Hz, H2-H5, cab on, `tol_db` 1.0.
- **Point targets** at Master 7.
- **Master 8:** `at_least` the Master 7 figures.
- **Master 6** tops out at edge, by design.
- **JC-120 point:** bounded by the AC30 waypoint until a real JC-120 stepped-sine render exists.

## 2026-11-29: brief measured per amp; Hanwell's Master 8 as "at least"; UH-20 gain_map mirrored (re-vendor `amp_sanity.py`)
- **New spec field `gain_map_measure`:** `{"harmonics": [lo, hi], "cab": true | false}`. Each map is now judged the way its references were measured:
  - Hanwell: H2-H5 with the cab on, as its waypoint renders.
  - UH-20: H2-H15 with the cab off (AMP output), as its JOHN and JTM45 references.
- **More point forms accepted.** `gain_map` may now also be a plain list of points (the UH-20's form). A point may carry any of:
  - `thd36` / `thd18`: a range in %;
  - `thd_db`: `{"-36": dB, "-18": dB}`, with the point's own `tol_db`;
  - `thd_max_db`: an upper limit in dB;
  - `mode: "at_least"` with `"of"`: another point's name. At each level the point must measure at least that point's figure, less 0.5 dB.
    This applies only where that figure is over `at_least_floor_pct` (1%). Under 1%, a clean point's THD is bias and noise, and what
    Master does to it means nothing for the brief.
- **Hanwell (approved).** Point targets are judged at Master 4, where the preamp is the sound. At Master 8 each point only has to be at
  least its Master 4 figure, and the monotone rule still applies. Master drives the power section, so the same targets there would forbid
  what Master does.
- **UH-20.** Its `gain_map` is mirrored from the repo at 9de3dc5:
  - JOHN (`steps_john.wav`) for clean;
  - the JTM45 TONEX targets (`jfet-pre/lead_targets.json`) for crunch and lead.
  The owner's ruling: the UH-20 must reach the JTM45 references.

## 2026-11-29: `brief` and `capture_fit`, so each amp does what its brief says (re-vendor `amp_sanity.py`; spec `gain_map`, `capture_fits`)
**Why.** The owner heard Hanwell's Gain top out "pretty modest" at 9, where its brief says Rectifier / Soundgarden territory. Every check passed,
because nothing in the suite encoded the brief.

**`brief` (spec `gain_map`).** Each point checks THD at -36 and -18 dBFS on stepped sines.
- The measure is `stepped_thd`: a 220 Hz sine, 1 s, fresh render, harmonics 2-5 over the last 0.5 s, cab on. It is the measure the amps'
  `--probe` and capture-fit scripts apply to the TONEX waypoint renders.
- The point's knobs (Clip 0) must land in its target range, widened by `tol_db` (3 dB) each way. Each target names its reference: a TONEX
  waypoint render or a stated brief point. Outside the range: FAIL.
- `monotone`: along Gain at every Master tested, THD at -36 dBFS may not fall by more than 0.5 dB from one value to the next: FAIL.
  Dips count only where either value is over `min_thd_pct` (0.5%); below that, a clean setting's few hundredths of a percent are bias
  asymmetry, and their ratios mean nothing.

**Hanwell's map** (master `hanwell.json`, at Master 4 and 8), from its brief and the waypoint renders in the Hanwell repo's `work/refs`:

| Gain | Character | THD at -36 / -18 dBFS | Reference |
|---|---|---|---|
| 0-1 | clean | at most 0.3 / 1.4% | AC30, UK30 |
| 3 | edge | 0.3-1.6 / 1.4-21% | between the AC30 and Plexi waypoints |
| 5-6 | Plexi / Astoria | 1.6-2.3 / 21-41% | DR PLEXI, Astra Hi B3TS, Astra Hi 5 |
| 8 | BE-100 HG | 5.6 / 14% | HG FRIED |
| 9-10 | Recto HG DUAL | 12 / 20% | HG DUAL |

**`capture_fit` (spec `capture_fits`).** This check records the knob settings each capture fit landed on (fit-result JSONs with a "tag").
- FAIL if a fit falls outside the brief's range for that reference, so a fit can't hide a shifted gain map.
- A tag with no range is a WARN; with no fit files the check is WARN [not covered]. Fit results usually live in the gitignored `work/`.
- Hanwell's ranges: ac30 gain 0-1.5, plexi / astra3ts / astra5 4.5-6.5, be100hg 7-9, recto 8.5-10. The jcm800 and superbass fits have
  no range yet.

**The other amps.** The UH-20 and Rindu developers are sending their own brief targets.

## 2026-11-29: cliffs drops the relative loudness rule for gain and level knobs (re-vendor `amp_sanity.py`)
- **The change.** For knobs in `cliff_lu_exempt`, cliffs no longer judges each unit's loudness change against the knob's median, in any
  context.
- **Why** (Hanwell's developer): in a saturated context such as lead at Master 9.5, the power stage flattens loudness by physics. The median
  per-unit LU change is then near zero, so an ordinary 1 -> 2 step reads 18-20x it and fails.
- **The rules these knobs keep:**
  - THD per dB of small-signal gain at most `knee_db`;
  - small-signal gain per unit within `cliff_ratio` (2.5x) of its median;
  - the shape rules (relative shape, and the shape half-step cap).
- **A real taper kink still fails.** A synthetic small-signal-gain series with one unit at 3x the median trips the small-signal rule,
  and on Hanwell the lead M9.5 rows pass on it.

## 2026-11-29: `dynamics_min`, a per-context picking-dynamics floor (re-vendor `amp_sanity.py`)
- **The field.** Spec `dynamics_min` is `{context or preset name: dB}`. Each entry is a picking-dynamics floor derived from the reference,
  measured on the amp's netlist in ngspice at that context. It replaces the general 6 dB rule (`dynamics_min_db`) for that context only,
  and the row says when it applies. Say in the spec how each floor was measured.
- **Unchanged.** `dynamics_exempt` stays for lead presets, judged by the clean-up rule instead.
- **First use, Rindu "Sag 10, pushed" (Volume 7, Master 9).** There the supply's brown-out compresses by design. The engine gives 5.3 dB
  and matches its netlist's sag rail. Rindu's developer sets the floor from the netlist's figure.

## 2026-11-29: `spice_null` on each repo's HEAD; UH-20 `max_band_db` -24.5 (spec only)
The deep-tier `spice_null` was re-run on exact git HEAD exports, each submodule at its pinned commit and with no uncommitted edits. The
limit used for each amp is the tighter of the repo's spec and the master's.
- **UH-20 (b440181).** 7/7 pass at the repo's -24.5. The worst judged band is -27.7 dB (Drive 5, multitone, 16 kHz); the DI phrase reads
  -52.7 to -53.0. The master is now -24.5 (it was -12).
- **Rindu (8f5e7b4).** 7/7 pass at -22, the master's, which is tighter than the repo's -9. The worst band is -25.7 dB (Volume 7 / Master 9,
  multitone, 16 kHz).
- **Hanwell (662f679).** The DI phrase reads -37.9 / -37.9 / -38.1 and the multitone -30.9 / -30.9, the same as the developer's 9e3c4c5 run.
  The master is at -20, mirrored from that run.

## 2026-11-29: continuity steps gain knobs in half steps in every tier; Hanwell `max_band_db` -20 (re-vendor `amp_sanity.py`)
- **Continuity.** Gain knobs (`gain_knobs`) are now stepped in half steps in every tier, the quick tier included. Other knobs keep
  whole steps in quick.
  - **Why** (Hanwell's developer): `jump_gain_db` (6 dB) is a half-step limit. Whole steps read a steep taper's 1 -> 2 as one 8.0 dB jump
    (Gain and Master on Hanwell), which blocked CI. In half steps the same stretch is 4.6 and 3.6 dB, both within the limit.
- **Hanwell `spice_null.max_band_db` is now -20.** This mirrors the Hanwell repo's spec at 9e3c4c5, as the tighter of the repo's and the
  master's limits.
  - That spec passes 7 of 7 with 0 target misses.
  - Worst bands: DI -37.9 / -37.9 / -38.1; multitone -30.9 / -30.9 / -23.4.

## 2026-11-29: `spice_null` limits re-derived with the pre-roll (spec only: copy `spice_null.max_band_db`)
The deep tier was re-run on all three amps with the 0.2 s pre-roll, against fresh 32x builds of the current trees. Every row passes.
The pre-roll took out most of the old 2-5 kHz DI misses. Each limit is the worst judged band plus 3 dB, and is never loosened:

| Amp | Worst judged band | DI phrase | Limit |
|---|---|---|---|
| Hanwell (beaf366) | -12.1 dB (base / crunch, multitone, 10 kHz; lead -17.3) | -37.5 to -38 | -10 dB, as before. +3 dB would be -9.1, a loosening; the limit is now confirmed on both signals, no longer provisional. |
| UH-20 (b7ed1cc) | -15.1 dB (Volume 8, multitone, 16 kHz) | -47.6 to -52 | -12 dB (was -11) |
| Rindu (c55e465) | -25.7 dB (Volume 7 / Master 9, multitone, 16 kHz) | -27.6 to -29 | -22 dB (was -9) |

The remaining target misses (the to-do rows in the deep tier) are at 10-16 kHz on the multitone.

## 2026-11-29: Rindu's new Volume law in `spice_null.py` (re-vendor `spice_null.py`)
- **No new copy of the law.** The Rindu adapter already takes Volume's law from the repo's own `hardware/verify/verify_rindu.py`
  (`lawVolume`), which mirrors `Rindu.h`. Rindu's new law therefore reaches the deep tier as soon as verify_rindu.py has it, and it
  does at the current tree. Below 0.3 the law is `0.06 * 10 ** ((4.6392 u + 0.173 u^2) / 20)`, with u = 10 x - 3; above 0.3 it is
  unchanged.
- **Glass.** Glass's 5.35 law is kept.
- **Self-test.** `spice_null.py --selftest` now also checks that the Volume law is continuous in value and slope at 0.3. It passes.

## 2026-11-29: fuzz "silent while playing" allows level knobs near zero (re-vendor `amp_sanity.py`)
- **The change.** A random setting under -75 dBFS while playing is no longer a FAIL when its level knobs predict that level. The level
  knobs are `level_knobs`, or `cliff_lu_exempt` if that is absent.
- **The prediction.** Render the same setting with the level knobs at base, then add each knob's small-signal law from base to its value.
  - The laws (`level_laws`) are measured once per run: the fuzz signal's level with each knob at 0-10, against base.
  - The setting passes if the prediction is under the floor + `fuzz_silent_margin_db` (6 dB).
- **Still a FAIL:** a silent amp whose level knobs predict an audible output. That is the real bug's signature.
- **Example.** Rindu random 297 (Volume 1.3, Master 1) reads -76 dBFS, which is correct for two pots near zero.

## 2026-11-29: UH-20 `speaker_model.zout_ohm` is 0.1 (spec only)
The UH-20 developer reports that its output impedance is set by the 0.1 ohm current-sense resistor in series with the speaker, which Sag
reads. That resistor dwarfs the LM3886's milliohm closed-loop output impedance. The master `uh20.json` previously had 0.05.

## 2026-11-29: `speaker_dc` adaptive cone limit and a realistic stop (re-vendor `amp_sanity.py`)
- **Adaptive cone limit** (approved in review). After playing, the cone may now move up to max(0.4 mm, the peak excursion during
  the burst).
  - At extreme settings the music itself drives the cone past Xmax/2: the UH-20 at all gain 10 reaches about 1.0 mm while playing, so the
    speaker already takes that.
  - The limit is continuous, and it still catches thumps bigger than the music at normal settings.
- **A realistic stop.** The judged stimulus now ends the way a palm mute does: the chord's last 40 ms decay under exp(-t / 10 ms), with
  the last 2 ms faded. Measurement starts 50 ms after the decay ends.
  - The old 10 ms linear fade still runs, as a WARN-only diagnostic row, "speaker_dc (10 ms stop, diagnostic)".
  - Why: no real note stops in 10 ms, and an edge that fast pushes energy through any subsonic filter.

## 2026-11-29: `speaker_dc` damping judged on consecutive ratios (re-vendor `amp_sanity.py`)
- **The change.** The damping rule now runs only once at least three post-playing half-cycles are over the 10 mV floor. It then FAILs if
  half-cycle 3 is over 50% of half-cycle 2, or any later half-cycle is over 50% of the one before it.
- **Why.** A real underdamped mode keeps a constant ratio, and a Q of about 2.3 still fails. A single doublet passes.
- **Evidence** (Rindu's developer):
  - Rindu's 3 failures were doublets, not modes: their third half-cycles were 2-6 mV, 4%, 5% and 16% of the second.
  - They came from a hard-driven pedal's bias recovering through the amp's high-passes.
  - Its Glass loop's margins there are 99 degrees at low frequencies and 55-130 degrees at high frequencies (ngspice, Middlebrook).

## 2026-11-29: `speaker_dc` ringing becomes a damping test (re-vendor `amp_sanity.py`)
**Why.** The 20%-overshoot rule flagged the ordinary step response of cascaded AC couplings: any second-order high-pass overshoots through
zero once. Rindu's 11 random-setting failures (0.1-0.36 V, decaying) were of that kind. Review ruled that instability and low
damping are what this rule is for; the cone limit already covers size.

**The rule now.** The half-cycles of the post-playing 100 ms mean are measured: the largest |value| between successive zero crossings,
starting from the largest.
- FAIL if any half-cycle is more than `spk_dc_overshoot` (now 50%) of the one before it, and over the 10 mV floor.
- FAIL if the sub-20 Hz cone motion grows or sustains (unchanged).

**What 50% means.**
- A free decay whose half-cycles are 50% of each other is a mode of Q about 2.3. (The "Q above about 0.7" describes the
  onset of any overshoot; the ratio rule fires only on clearly underdamped modes.)
- Two cascaded first-order high-passes give a single lobe of 14% and no second crossing.

## 2026-11-29: `speaker_dc` rules made physical (re-vendor `amp_sanity.py`; spec `speaker_model`)
This replaces the first two transient rules (100 mV at any point, then -20 dB re the playing peak). The UH-20 showed that a post-playing
low-frequency step is a faithful property of asymmetric clipping into coupling caps: its engine matches its netlist. So a
generic level rule judged physics, not design. The rules are now:
1. **Held DC (safety, unchanged).** The 100 ms moving mean must be under 50 mV at idle and when settled.
2. **Cone excursion (safety).**
   - **Model.** The cab-off speaker voltage drives a reference 12" guitar driver (`cone_excursion`, a Thiele/Small second-order model
     with Le) through the amp's output impedance (spec `speaker_model.zout_ohm`), in the amp's intended cab (spec `speaker_model.box`;
     default open back, i.e. free air).
   - **Limit.** The peak excursion from 50 ms after the burst must stay under `spk_xmax_share` (50%) of the driver's published Xmax.
     The 50 ms lets the notes' own motion ring out.
   - **Why not "after <= during".** That form, tried and checked by the UH-20 developer, is wrong physically. Below Fs, excursion per
     volt is flat; above Fs it falls as (Fs/f)^2. So a 2-10 Hz release step of a few volts always out-moves 20 V notes, in any
     asymmetric-clipping amp, real ones included (121-422% on the UH-20).
3. **Ringing (design, unchanged).**
   - The post-playing 100 ms mean may not overshoot through zero by more than 20% of its first excursion (and by over 10 mV).
   - The excursion's sub-20 Hz content may not grow from one 0.5 s window to the next.
   - It may not sustain: a failure is the last window over a tenth of the first while above 1% of the playing's peak excursion.

**The reference driver.** Celestion publishes only Fs and Re for its G12 guitar speakers (G12M Greenback: 75 Hz, 6.7 ohm). The set is
therefore from Eminence's published spec sheet for the Legend V128, 8 ohm, a 12" "classic British rock guitar tone" driver:

| Parameter | Value |
|---|---|
| Fs | 89 Hz |
| Re | 6.37 ohm |
| Le | 0.64 mH |
| Qms | 11.98 |
| Qes | 0.83 |
| Qts | 0.77 |
| Vas | 39.4 l |
| Cms | 0.10 mm/N |
| BL | 11.5 T m |
| Mms | 30 g (incl. air load) |
| Sd | 519.5 cm^2 |
| Vd | 42 cc |
| Xmax | 0.8 mm (maximum linear excursion) |

The set is self-consistent within 3%: 1/(2 pi sqrt(Mms Cms)) = 91.9 Hz, Qes from BL = 0.81, Sd Xmax = 41.6 cc. The self-test confirms a
1 V DC step settles at the static BL Cms / Re (0.181 mm).

**Output impedance (`speaker_model.zout_ohm`):**
- Hanwell 70 ohm and Rindu 70 ohm (current drive);
- UH-20 0.05 ohm (its netlist's voltage-driven LM3886). The UH-20 developer should confirm this.

**Metric for the UH-20 developer's probe (`uh/cone.cpp`).** Compute x(t) in metres from the speaker volts v(t):
- (zout + Re + j w Le) I + j w BL X = V;
- (1/Cms + Kbox - w^2 Mms + j w Rms) X = BL I, with Rms = 2 pi Fs Mms / Qms and Kbox = 0 for an open back.

Then judge it:
- FAIL if max |x| from 50 ms after the playing stops exceeds 0.4 mm.
- Separately, the 100 ms mean of v after the playing may not overshoot through zero by more than 20% of its first excursion.

The probe's normalised 85 Hz / Q 0.54 resonator compares after with during. It should be replaced by this absolute, Xmax-referenced
excursion.

## 2026-11-29: clip_character's loudness on a real DI as well; speaker_dc overshoot floor (re-vendor `amp_sanity.py`)
- **clip_character's loudness window** (`max_lu`) is now judged on the worse of two signals:
  - the synthetic 9 s DI;
  - a real DI, the puzzle phrase, 9 s.
- **Why.** The synthetic signal's dynamics can compress a Clip loudness change away. On Hanwell, Clip 10 at Gain 9 / Master 4 reads
  -1.0 LU on the synthetic DI (a pass) but -2.3 LU on the puzzle DI.
- **Where the real DI comes from.** Spec `clip_character.real_di` (`{path, start_s}`). By default the suite looks for the studio's
  `web-recordings/the-puzzle-remains-lead.wav` from 18 s, then a repo's `tests/reference/signals/the-puzzle-remains-lead.flac` from 0 s.
  If neither exists, the row says the real-DI loudness was not measured. The row reports both LUFS series.
- **speaker_dc overshoot floor.** An overshoot must also be over `spk_dc_overshoot_floor_v` (10 mV) to count. Rindu's base read
  -0.5 mV, then +0.1 mV, which is no loop mode.

## 2026-11-29: `speaker_dc`, a new check for all amps (re-vendor `amp_sanity.py`; spec `speaker_v_per_fs`)
- **Why.** The UH-20 measured +0.70 V of DC at the speaker 0.7 s after hard playing. Its AC-coupled LM3886 input sits inside a
  DC-coupled global loop, which makes a slow mode. Real LM3886 designs hold speaker DC under about 50 mV, and DC across a voice coil is
  a hardware-safety matter.
- **What it measures.** The cab-off (speaker) signal of each channel, in volts: output x `speaker_v_per_fs`. The DC is the output's
  100 ms moving mean, hop 10 ms, which covers 8 cycles of the chord's E2. A low-pass filter was tried and dropped: its own step
  response read the playing's asymmetry as DC for 0.3 s.
- **Signal.** 1 s of idle, then a hard 1 s burst (an E5 power chord at 0.5, with a 10 ms fade at its end), then 3 s of recovery.
- **FAIL if (rule revised the same day in review, to separate safety from design flaws):**
  - **held DC (safety):** over 50 mV at idle (0.5-0.95 s) or settled (the last 0.5 s). This is the voice-coil-safety limit real LM3886
    designs meet.
  - **post-playing transient:** from 50 ms after the burst, the largest 100 ms-mean excursion is over -20 dB re the burst's playing
    peak, or the transient overshoots through zero by more than 20% of that first excursion.
- **Why the transient rule is relative.** The first rule (100 mV at any point after the burst) flagged short, decaying sub-audio
  thumps that any amp makes as its notes stop. Example: Hanwell all gain 10 reads +0.70 V at 50 ms, 24 mV by 0.2 s and 0 by 0.4 s,
  against a 36 V playing peak (-34 dB, monotonic).
- **Why the overshoot rule.** An overshooting slow mode is a loop-design flaw. The UH-20 all gain 10 reads -4.8 V at 50 ms, then
  +1.10 V at 0.4 s, +0.70 at 0.7 s and +0.31 at 1.0 s. That reproduces its developer's +0.70 V, and it fails until the loop is fixed.
- **Where it runs.** The hot corners, presets and alias corners, plus the fuzz's random settings with effects off (quick 12, full 60,
  deep 300).
- **Scale.** Spec `speaker_v_per_fs` gives speaker volts per 1.0 of cab-off output. Without it the same rules run against -60 dBFS
  and report WARN [not covered].
  - Hanwell 72.6 = 1 / kOut. It agrees with the netlist fit (x 72.5-72.7) and puts all gain 10 at 36.6 V peak, the rails.
  - UH-20 48.0 = VFS / KREC (2.4 V at the AMP jack is 0 dBFS, through the 1/20 divider). It agrees with the netlist fit (x 47.8) and
    puts all gain 10 at 25.2 V, under its rails.
  - Rindu 87.8 = 3.125 V per model unit / gAmp. This one is provisional: all gain 10 then peaks at only 8.7 V, so the Rindu developer
    should confirm the scale.
- **Netlist side.** Not added yet: only Hanwell's probe is raw speaker volts (UH-20's `v(out)` and Rindu's `v(spx)` are scaled).

## 2026-11-29: Clip's clean rule is continuous, on the distortion Clip has to convert (re-vendor `amp_sanity.py`; spec `clip_character.preamp_knobs`)
Approved in review, for the Hanwell developer (clean M9.5). The rule applies both to clip_character's own clean exemption and to the `quarters` skip.
- **Where the distortion is read.** Clip 0's pdl is now read at the preamp: with `clip_character.preamp_knobs` laid over the context,
  keeping the power section linear. The master specs set `{"master": 1}` for all three amps; developers should confirm it keeps their
  power section linear, or name a better setting. Without `preamp_knobs` the whole amp's pdl is used, as before.
- **Why.** A clean preamp into a cranked Master (Hanwell Gain 2 / Master 9.5) gives Clip little to convert, so it now counts as clean
  for Clip.
- **Continuous, not a threshold.** `clip_weight` w rises linearly in dB:
  - w = 0 at `exempt_pdl_db - exempt_width_db / 2` and below;
  - w = 1 at `exempt_pdl_db + exempt_width_db / 2` and above;
  - with the defaults (-10.5 and 6 dB), that is -13.5 to -7.5 dB.
- **How the weight scales the rules.**
  - The difference R must be under `1 - w (1 - audible_r)`.
  - Each texture descriptor's JND is multiplied by w.
  - At w = 0 the rules ask nothing: `quarters` reports a skip, and clip_character reports "exempt".
  - At w = 1 the full rule holds.
  - Each row reports the preamp pdl and the weight.

## 2026-11-29: fix for the 00:49 `spice_null.py`, and an adapter self-test (re-vendor `spice_null.py`, `amp_sanity.py`)
- **The bug** (found by the Hanwell developer). The Glass-law edit pulled the Rindu adapter's `rglass = ...` assignment into the
  trailing comment on the `tau` line, so every Rindu row raised NameError. It is back on its own line.
- **The new self-test.** `spice_null.py --selftest`, also run by `amp_sanity.py --selftest`, builds each adapter's netlist for one
  setting without ngspice: `netlist()` is a dry run of `render()`.
  - The netlist must contain the analysis, the input source and the probe.
  - It must keep no unfilled `__X__` template slot and no unformatted `{name}`.
  - A kind whose repo is not on the machine is skipped and reported as SKIP (CI holds one repo).
  - It caught the reintroduced bug ("NameError: name 'rglass' is not defined").
  - It now passes on all three adapters.

## 2026-11-29: `spice_null` pre-roll, Rindu's Glass law, Clip quarters by character measures, native `quarter_overlay`, Hanwell spec mirror (re-vendor `amp_sanity.py`, `spice_null.py`)
- **`spice_null` pre-roll** (Rindu's developer found the problem).
  - Each simulator starts from its own DC operating point. A signal entering at t = 0 put both start-up transients into the analysed
    window.
  - Now `SPICE_PREROLL_S` (0.2 s) of silence comes before every signal, on both the netlist and the engine side, and the analysis
    starts after it.
  - Rindu's node_bands.py measured the effect at Glass 10: -1 to -24 dB per band without the pre-roll, -36 to -81 with it. This is
    the likely cause of most of the 2-5 kHz DI misses on all three amps.
  - The limits set from the old runs are re-derived from the new ones.
- **The "volume 8 DI rows equal base" report (UH-20's developer) is not a knob bug.** I checked it on a 0.3 s DI render:
  - The setting does reach both sides. From Volume 5 to 8, the 32x engine's output rose 10.7 dB (-33.7 to -23.0 dBFS) and the
    netlist's 10.7 dB (-0.3 to +10.4 dBV).
  - The puzzle phrase is quiet (-42 dBFS rms), so the UH-20 is linear on it at both settings. Their ratio, delay and per-band
    relative residual are then the same by construction.
  - The multitone (-26 dBFS) is loud enough to change the nonlinearity, which is why its rows differ.
  - Settings meant to differ on the DI phrase should push it: a gain knob into the nonlinearity, or `spice_null.signals` with a
    louder DI.
- **Rindu's new Glass law** is mirrored in the Rindu adapter: `tau = ((1 + 5.35) ** gl - 1) / 5.35`, as in `Rindu.h` glassR and
  `verify_rindu.py`. Glass 10 is unchanged.
- **`quarters` for the clip_character knob** (approved in review).
  - In non-clean contexts, each quarter of Clip's travel is now judged by clip_character's own measures:
    - the difference R between the quarter's two ends must be audible, under `audible_r` (0.985);
    - at least `min_descriptors` cab-surviving texture descriptors must move past their JNDs: spread 1 dB, crest 0.5 dB,
      roughness 17%, attack 1 dB, sharpness 10%.
  - Level-matched shape and THD are no longer used for it. A character knob holds apparent distortion constant by design, so they
    are the wrong yardstick.
  - The clean skip stays.
- **`quarter_overlay` is supported natively**, adopted from Hanwell's vendored copy, so the developer no longer re-applies it by hand
  after each re-vendor.
  - Spec `quarter_overlay` is `{knob: {knob: value}}`: that knob's quarters, and its clean test, are judged with these settings laid
    over every context.
  - Hanwell uses `{"presence": {"feedback": 7.5}}`: a presence control can only act on the feedback that is there.
- **Master `hanwell.json` mirrored from the Hanwell repo at beaf366.** The master's `cli_32x`, `loop_knobs`, `spice_null.max_band_db`
  and notes are kept. It brings:
  - base, default, knee, range and overlay numbers re-translated for the new knob laws (7a44cfe);
  - Sag in `level_knobs`;
  - the stock-2203-derived `quarter_floors` for Bass, Middle and Treble at lead and lead M9.5 (d58e99d);
  - Presence `quarter_floors` at every context (beaf366);
  - `quarter_overlay`;
  - `block_arg`.

## 2026-11-28: `spice_null` targets and a to-do list (re-vendor `amp_sanity.py`)
- **Target beside the gate.** `SPICE_TARGET_DB` sets -30 dB per judged band at clean and moderate settings, and -20 dB at hot ones.
  A setting is hot (`sp_hot`) when a gain knob or `hot_context` knob is at 8 or more.
- **To-do row.** Each deep run reports a WARN row, "target misses (to-do)", listing every setting, signal and band over its target.
- **Why.** A limit set at "worst + 3 dB" only guards against regressions. A -12 dB band residual is a large mismatch for an amp whose
  product is the circuit.
- **Known causes of the gaps:**
  - netlist LM3886s that hard-clamp where the engines limit smoothly. The UH-20 developer measured this at -10 to -16 dB at the hot
    corners. The developers are adding proper op-amp and LM3886 macros.
  - the kMeasured J201.
- **Tightening.** Each amp's `max_band_db` will be tightened toward the target as the gaps close. It is re-derived after those
  changes land, never loosened.
- **Current misses.** From the measurements behind the limits (DI = the puzzle phrase, multitone = 80 Hz-8 kHz; band centre Hz and
  residual dB):

```
== Hanwell
  base / DI (clean/moderate, target -30): 9 of 14 bands miss: 99 -26, 250 -26, 630 -24, 1000 -26, 2000 -20, 5040 -13, 6350 -20, 10079 -18, 16000 -18
  crunch / DI (clean/moderate, target -30): 9 of 14 bands miss: 99 -26, 250 -26, 630 -24, 1000 -26, 2000 -20, 5040 -13, 6350 -20, 10079 -18, 16000 -18
  lead / DI (hot, target -20): 4 of 14 bands miss: 5040 -13, 6350 -19, 10079 -18, 16000 -18
== UH-20
  base / DI (clean/moderate, target -30): 4 of 8 bands miss: 250 -29, 630 -26, 1000 -27, 2000 -17
  volume 8 / DI (hot, target -20): 1 of 8 bands miss: 2000 -17
  drive 5 / DI (clean/moderate, target -30): 1 of 8 bands miss: 2000 -22
  base / multitone (clean/moderate, target -30): 2 of 23 bands miss: 10079 -21, 12699 -16
  volume 8 / multitone (hot, target -20): 0 of 24 bands miss: 
  drive 5 / multitone (clean/moderate, target -30): 5 of 24 bands miss: 6350 -28, 8000 -25, 10079 -20, 12699 -19, 16000 -14
== Rindu
  base / DI (clean/moderate, target -30): 14 of 18 bands miss: 62 -29, 79 -28, 99 -27, 125 -22, 250 -24, 397 -29, 630 -21, 1000 -19, 2000 -15, 5040 -14, 6350 -23, 10079 -21, 12699 -19, 16000 -27
  volume 7, master 9 / DI (hot, target -20): 5 of 18 bands miss: 1000 -19, 2000 -15, 5040 -12, 10079 -17, 12699 -16
  glass 10 / DI (clean/moderate, target -30): 10 of 15 bands miss: 99 -24, 250 -25, 630 -22, 1000 -20, 2000 -16, 5040 -13, 6350 -21, 10079 -25, 12699 -23, 16000 -29
  base / multitone (clean/moderate, target -30): 2 of 23 bands miss: 10079 -20, 12699 -22
  volume 7, master 9 / multitone (hot, target -20): 0 of 25 bands miss: 
  glass 10 / multitone (clean/moderate, target -30): 3 of 24 bands miss: 10079 -22, 12699 -25, 16000 -28
```

## 2026-11-28: `spice_null` (deep tier) becomes a gate; any `.include` resolved (re-vendor `amp_sanity.py`, `spice_null.py`)
**Spectral coverage.** A second test signal runs alongside the DI phrase: `spice_multitone`. It holds integer-Hz tones, 3 per third
octave from 80 Hz to 8 kHz, at equal amplitude with random phases, scaled to a DI's rms (-26 dBFS, peaking at -14 dBFS). It is flat
within 1.8 dB per third octave.
- A guitar DI cannot do this: even Red Rocks with a Shape rhythm excerpt concatenated is 48 dB down by 8 kHz.
- Spec `spice_null.signals` overrides the pair: `[{di, start_s, seconds} | {multitone: true, seconds, rms_dbfs}]`.

**Which bands are judged.** A band counts only if it is:
- within `SPICE_LIVE_DB` (30 dB) of the netlist output's loudest band;
- centred at 16 kHz or below (`SPICE_TOP_HZ`). The 20 kHz band is dominated by the engines' own anti-aliasing filters, which a
  netlist does not have. Convergence and the third-octave rules judge 20 kHz.

**Gate.** The worst judged band, after that band's own gain, phase and delay, must be under the spec's `max_band_db`, or the check
FAILs. A spec without `max_band_db` gets a WARN. Each amp's limit is set from what its current netlist and 32x engine achieve, plus
3 dB. The circuit is the product, so plug-in-versus-netlist agreement is enforced, not only reported.

**Includes.** Every relative `.include` or `.lib` in a generated netlist is made absolute against its generator's folder (for example
`j201.lib`, or Rootstock v0.2.0's `j201_ps.lib`). This was the Rindu developer's report.

**Newer-Python generators.** A netlist generator the studio venv's Python 3.10 cannot parse is run under a newer `python3`, with
numpy stubbed if that Python lacks it. This affects Hanwell's `hardware/netlist.py` at f2335a8, which uses Python 3.12 nested f-string
quotes.

**Limits set** (in the master specs; copy `spice_null.max_band_db`), each the worst judged band at a
  base, crunch and lead or Glass setting on both signals, plus 3 dB:
  - Hanwell: -10 dB, provisional (see below).
  - UH-20: -11 dB (fcc0b28, `rhythm.py` with `j201.lib`). The worst was -14 at 16 kHz, Drive 5, on the multitone; the DI phrase read
    -17 to -22.
  - Rindu: -9 dB (8158c01, `rindu.cir.tmpl` with `j201_ps.lib`). The worst was -12 at 5 kHz, Volume 7 / Master 9, on the DI; the
    multitone read -20 to -25.

  Re-derive a limit when the netlist or the engine's circuit changes, for example the UH-20 and Hanwell moving to `j201_ps.lib`.
  Never loosen a limit to make a check pass.

**Hanwell: provisional limit of -10 dB.** The developer fixed `netlist.py` in 9d849bc (Python 3.10-safe f-strings, Clip hold nodes
renamed). On 9770760 the DI phrase reads -13 dB worst (5 kHz, at base, crunch and lead alike), and the limit is that plus 3 dB.
- The multitone runs could not be measured: ngspice could not find the J201X subcircuit's models in the developer's uncommitted
  netlist edit.
- Re-derive the limit from both signals once that edit is committed.

## 2026-11-28: `quarters` skips a character Clip at clean contexts (re-vendor `amp_sanity.py`)
- **What changed.** The `quarters` check now skips the `clip_character` knob in any context that clip_character classes as clean:
  Clip 0's perceived distortion (pdl) under that check's `exempt_pdl_db`, default -10.5 dB. The skip is reported as a PASS
  row giving the measured pdl.
- **Why.** `range_cc` already applies the same rule to the range check. The owner's character-Clip spec accepts that Clip is subtle at
  clean settings, where there is little distortion to convert; clip_character judges it there.
- **Who approved it.** Decided in review, at the Hanwell developer's request.
- **What it costs.** The check renders each context at the linear level once more.
- **Spec fields.** No new fields: it reads `clip_character`'s `knob`, `linear_db` and `exempt_pdl_db`.

## 2026-11-28: round 3, the audit's gaps. RE-VENDOR ALL FILES

The suite now has one maintainer; the amp repos vendor it, the maintainer edits. This round answers an audit of the suite
itself. Every criterion is continuous, evaluated over a region of settings, and perceptual where a calibrated model exists.

**Re-vendor:** `amp_sanity.py`, `perceptual.py` and two new files, `peaq.py` and `spice_null.py`, all next to `tools/amp_sanity.py`.
Apply the `reference_check.py` changes to your adapted copy (see the last section below). Then make these spec changes:
- delete `known_exceptions`;
- add `cli_32x` and, once your CLI takes `block=N`, `block_arg`;
- add `spice_null` (deep tier only).

### Tiers
- `--tier quick` (CI; `--quick` is the same), `--tier full` (the default, before any demo or release), `--tier deep` (full plus
  `spice_null` and the largest grids).
- `--selftest` runs every calibration: the perceptual models and round 3's detectors.
- `--skip TEST,...` is new.
- Measured here on a machine at load average 50+, nice 19: quick took UH-20 about 15 min, Hanwell about 25 and Rindu about 45. Full is several times that.

### Point exceptions removed
- `known_exceptions` are no longer applied. Each entry left in a spec is a FAIL ("rejected: no point exceptions"). The owner: "if you
  turn down any knob by an infinitesimal amount, you're no longer in that exception territory".
- Hanwell's two entries are replaced by checks that run over regions: `alias_masked` and `touch_region`. Delete them from
  `tests/sanity/hanwell.json`.
- `touch_maxed_db` is now -3 (was 0, plus the exception). It is `touch_region`'s rule, applied at the all-gain-10 corner.

### `alias_masked` (new gate): aliasing judged by whether it is heard
The raw-share checks `aliasing` and `aliasing_loud` are now WARN-only diagnostics. So is the presets check's aliasing figure, and reference_check's
-50 dB limit is gone.

**The model.** It is that of Valimaki, Pekonen & Nam (2012, JASA 131(1)), also used by Lehtonen, Pekonen & Valimaki (2012):
- each harmonic is a tonal masker, with an eq.-22 spreading function shifted down 10 dB;
- the threshold in quiet also masks;
- an aliased line is audible if it is above both.

**Calibration** (`perceptual.py --selftest`). With the paper's Terhardt threshold and its 96 dB SPL full-scale sine, the model reproduces its
Table VIII:
- 4-point B-spline PolyBLEP sawtooth at 44.1 kHz: first audible at f0 = 7854 Hz (paper: aliasing-free to 7845 Hz).
- 2-point PolyBLEP: audible by over 3 dB from 2137 Hz (paper: 2135 Hz).

**How the gate departs from the paper.** Each departure is stricter, except the last, which is realistic:
- the threshold in quiet is ISO 389-7:2005's, for young listeners (16 kHz 40.2 dB, 18 kHz 73.2 dB; Terhardt is 25-32 dB higher there);
- playback: the tone's harmonics at a full-scale sine's 96 dB SPL. **Decision (the owner, 2026-11-28): the design playback level is 96 dB SPL for full scale, the audio-coding convention (and the paper's).** Because the verdict moves about 1 dB per dB of level, each row also reports, as a diagnostic, the level up to which it would be inaudible;
- the aliasing within ±0.5 Bark of the worst line is also reported;
- the pickup's own hiss also masks. HISS_DBFS is -78 dBFS rms white, the suite's DI floor; the owner's real DIs measure -73 to -77 in their
  quietest frames. The hiss's critical-band power at the amp's output, less 5.5 dB (Johnston 1988), is a third masker. The margin
  without it is reported too.

**How far the calibration goes** (probe: `alias_audibility` at base and all gain 10, 880 and 2637 Hz at 0.3, cab on and off, 44.1 and 48 kHz, all three amps):
- **What the calibration proves.** Table VIII reproduces *the published model's* own predictions, so it checks the implementation, not
  listening. The model's listening validation is Lehtonen, Pekonen & Valimaki (2012), on sawtooth aliasing. Their full text, and Pekonen's thesis with the
  same test, were not reachable here, so no listening threshold of theirs is reproduced.
- **No listening data for clipped signals.** Esqueda, Bilbao & Valimaki (2016), "Aliasing reduction in clipped signals", has no listening test. Its
  audibility statements cite Lehtonen 2012 (checked in the paper's text).
- **Playback level decides the verdict.** The worst lines are below the fundamental, where only the steep 27 dB/Bark lower slope
  masks, so the threshold in quiet sets their audibility. Their margin falls about 1 dB per dB of playback level:

  | Setting | 96 dB | 86 dB | 76 dB | 66 dB SPL |
  |---|---|---|---|---|
  | Hanwell base, 2637 Hz | +11 | +1 | -9 | -16 |
  | UH-20 all gain 10, 2637 Hz, 48 kHz | +36 | +30 | +20 | +10 |

  Each group's FAIL row therefore also says the playback level up to which it would be inaudible (96 dB less the worst margin).
- **Dense spectra and noise do not change it.** The question was whether a fuzz's dense harmonics and its noise mask more than a tonal model predicts. A liberal bound
  (maskers' power summed instead of the largest, a noise-like 5.5 dB offset instead of 10, Terhardt's threshold) moves the margins by
  -4 to +4 dB, and the hiss masker is already in the gate. Again, the audible lines are below f0, where no masker reaches.
- **Compared with the Rootstock prototype "AMR".** It uses Schroeder spreading, the Johnston offset, per-Bark energy and 90 dB SPL. It reads +10 to +33 dB on the UH-20 hot
  region, the same order as this check's results there (+20 to +36).

So the figures are robust to the masking model; the playback level decides them. **Decided by the owner (2026-11-28): 96 dB SPL for full scale**, the
audio-coding convention, is the gate's level. The "inaudible up to X dB SPL" figure stays in every row as a diagnostic.

**How it measures.** Integer-Hz tones (880, 1318, 1760 and 2637 Hz, at 0.1, 0.3 and 0.5) are played one after another. Each gets 1 s
to settle, then 1 s is analysed with a rectangular window, so every line lands on an exact bin.

**Where it measures:**
- each hot corner and alias corner, with every knob it sets to 10 at 8, 9 and 10 (every combination);
- the presets;
- the fuzz check's random settings, with the effects off;
- cab on AND off, at 44.1 AND 48 kHz.

**What it reports.** Bands: below f0, f0 to 5 kHz, 5 to 20 kHz, and above 20 kHz (counted for nothing). It also reports each
band's alias-to-mask ratio (ANMR) and the raw exact share as diagnostics.

**FAIL:** any line over its masked threshold (`alias_audible_db`, 0 dB) below 20 kHz, anywhere in the region.

**Tier sizes:**

| Tier | Points | Tones | Random settings |
|---|---|---|---|
| quick | corner, all at 9, all at 8 | 880 / 1760 / 2637 Hz at 0.1 and 0.5 | 12 |
| full | the whole grid | every note and level | 100, alternating 44.1 / 48 kHz |
| deep | the whole grid | every note and level | 300, at both rates |

**Spec fields:** `alias_corners` (as before), `switch_knobs` (held at the corner's value).

**What it found** (probe: base and all gain 10, worst line margin):
- **Below the fundamental.** The aliases there are the audible ones: only the steep lower slope masks there.
- **At 48 kHz they are internal-rate aliasing.** It falls with the factor:

  | Hanwell all gain 10, 48 kHz cab on | 8x | 16x | 32x |
  |---|---|---|---|
  | worst line margin | +29 dB | +20 dB | +5 dB |

- **At 44.1 kHz the decimator dominates, even at 32x.** Example: Hanwell base, 2637 Hz at 0.5. The 17th harmonic (44.8 kHz) folds to
  729 Hz at -83 dB re the fundamental, through the Butter8's 60 dB at 44.8 kHz, and is +10 dB over its threshold. Rindu base at 44.1
  kHz is +17 dB at 32x for the same reason.
- **The fix is the oversampling filters.** A steeper decimator (elliptic or a long FIR half-band), plus ADAA/polyBLAMP where the
  internal rate aliases. Fewer dB of raw share is not the target.

### `touch_region` (new)
- Soft picking (0.03) may not be more than `touch_region_db` (3 dB) more distorted than hard picking (0.2) at any point of the hot region:
  the same corner grids, the all-gain-10 corner included.
- Distortion is measured as in `touch`: 110 and 196 Hz, cab on.
- quick: the corner, all at 9 and all at 8.

### `automation` and `nan_recovery` (new)
**Knob walks.** Random walks of 1-3 knobs (`walk_knobs`, default every knob and switch, effects left out), using the CLIs' `key@t=v`.
- Moves come every 5-40 ms: glides of 0.05-0.6 of a unit, with 12% jumps.
- Rates: 44.1, 48, 96 and 192 kHz.
- quick runs 2 walks per rate, full 8, deep 25.

The walk checks:
- finite, with a peak of at most 6 dBFS;
- no click: no 20 ms window whose largest sample step is over 3x the largest in the 300 ms on each side;
- settled: 0.6-1.4 s after the last move, the output nulls to -30 dB against the final setting rendered still;
- the tail dies.

**Block sizes.** Odd sizes (1 to 1021) need a renderer change: **`block=N`**. The renderer processes in N-sample blocks and calls
`setParams` before every block, as `processBlock` does, with moves at the first block at or after their time. Set `block_arg: true`
once your CLI has it; until then, block sizes are WARN [not covered].
- The maintainer's scratch builds have it, as a patch to copies of your CLIs, not your repos.
- Also checked: blocks of 1, 61 and 509 must equal the default renderer within -100 dBFS.

**`nan_recovery`.** One NaN or +Inf input sample at 1.0 s, at base, all gain 10 and two random settings, at 44.1 and 48 kHz. From
100 ms after it, every 10 ms frame must be finite and within 1 dB of the clean render.

**Calibration** (`--selftest`):
- the click detector passes a steady chord and a 20 dB glide over 5 ms;
- it catches a one-sample spike 4x the step and a 20 dB jump in one sample;
- the settle residual reads exactly -40 dB for 1% gain error.

### `convergence` (new): the shipping engine against 32x
- **Needs** a 32x build: spec `cli_32x` or `--cli32`, made with `-DHW_OS=32`, `-DUH20_OS=32` or `-DRND_OS=32`. Hanwell's `HW_REFERENCE`
  pins 8x, so build the 32x target without it.
- **Suggested CMake target:** `<amp>_cli_ref32`.
- **What is compared:** small-signal (white noise at -60 dBFS) and the guitar DI, cab on and off, every third octave 50 Hz-20 kHz.
- **Limit:** within `converge_db` (0.5 dB).
- **Where:** base and every knob at 10; full adds every knob at 0, the contexts and the presets.
- **Rates:** quick 48 kHz; full 44.1, 48 and 96; deep also 192.
- **Without a 32x build:** WARN [not covered].

### `standard` (new)
**What it measures**, at `std_contexts` (default: the contexts), cab off:
- SMPTE IMD (60 + 7000 Hz, 4:1);
- CCIF d2 and d3 (19 + 20 kHz);
- musical-pair IMD (1000 + 1200 Hz);
- THD+N and THD at 997 Hz (0.03 and 0.1);
- a Farina exponential sweep: H2 and H3 re H1, at 100 Hz, 1 kHz and 3 kHz in, and its off-diagonal (alias) energy share from the
  spectrogram.

All are on exact bins (integer-Hz tones, 1 s rectangular window).

**Limits, from the 32x engine:**
- each figure at most `std_rise_db` (1 dB) above 32x, unless both are under -90 dB;
- the off-diagonal share at most 3 dB above 32x;
- per-amp overrides go in `std_limits`;
- without a 32x build, the figures are reported (WARN).

**Calibration** (`--selftest`):
- SMPTE and THD of y = x + 0.01 x² + 0.5 x³ match the closed forms within 0.01 dB;
- the sweep's H3 of the cubic, with 8x oversampling, matches its closed form within 0.01 dB;
- the off-diagonal share ranks a hard clipper sampled at 48 kHz (-20 dB) far above the 8x-oversampled one (-50 dB).

### `spice_null` (new, deep tier only)
- **What it does:** runs the repo's own netlist generator in ngspice on 1 s of the puzzle lead DI (from 18 s), at a 1.3 µs step, and
  compares it with the 32x engine, cab off. It aligns them with a least-squares gain and the best delay (to 0.05 sample), then reports
  the residual per third octave.
- **The adapters are in `spice_null.py`:**
  - Hanwell `hardware/netlist.py`;
  - UH-20 `hardware/spice/rhythm.py`;
  - Rindu `hardware/spice/rindu.cir.tmpl`, with `verify_rindu.run`'s substitutions mirrored.
- **Spec:** `spice_null: {kind, repo, settings, di, start_s, seconds, dt_us, max_band_db}`.
- **Gating:** it is WARN until `max_band_db` is set from the netlist agreement each developer can defend.

### `reference_check.py` (apply to your adapted copy)
- **The reference engine is now the 32x build.** `--write --cli build/<amp>_cli_ref32` re-renders the set. `reference.json` gets
  `"reference_engine": "32x"`, and a set without it FAILs. An 8x reference could never see the 8x engine's own error: Rindu Glass 10
  is +2.9 dB at 18 kHz.
- **Aliasing.** The -50 dB limit and the 3 dB rise over the reference are gone, and so is the all-gain-10 exemption. The gate is the
  masked margin (≤ 0 dB) at every corner, on 880 / 1318 / 1760 / 2637 Hz at 0.3. The exact and old measures are reported.
- **PEAQ (`peaq.py`, ITU-R BS.1387 basic, numpy).** Each DI's render is compared with the reference engine's render (needs `--ref-cli`).
  - **Gate (revised 2026-11-28, after the first Hanwell run):** Total NMR at most -10 dB (the transparency margin audio coding uses, and
    Valimaki et al. 2012's -10 dB), and at most 1% of frames with a band 1.5 dB over its mask (RelDistFrames).
  - **The ODG is reported, not gated.** The first gate was an ODG drop of at most 0.05, and it proved unstable for near-identical signals.
    The modulation-difference MOVs are relative to the reference's own modulation: a -90 dB difference on a held note moves AvgModDiff2
    from 0 to 5.6. Hanwell's 8x engine against its 32x build read ODG drops of 0.1-2.3 at a Total NMR of -48 to -56 dB.
  - **Three departures** from the standard, each documented in `peaq.py`:
    - the least-squares gain is matched first;
    - EHS removes the mean before its window (Kabal's order);
    - the bandwidth MOVs are set neutral when the reference is never wider than 8.1 kHz (a cab's output).
  - **Calibration** (`peaq.py --selftest`):
    - identical signals: ODG +0.219;
    - white noise at 60, 40, 30 and 20 dB SNR: ODG -1.20, -2.32, -2.99 and -3.45, Total NMR -8.6, +13.1, +23.2 and +33.3 dB (the 60 dB
      case is just over the -10 dB gate);
    - a 0.1 dB gain: nothing;
    - The owner's heard case, 1 dB at 16-20 kHz: Total NMR only -36 dB, since PEAQ's ear model barely weights the top octave. The
      third-octave ±0.5 dB rule to 20 kHz stays the gate for that.

### Reference-set coverage from the knob list (spec `loop_knobs`; added after landing, 2026-11-28)
- **Why.** Hanwell's reference set had no Feedback 10, which is exactly where convergence finds +0.71 dB.
- **`amp_sanity.coverage_settings(amp)`** derives coverage from the spec itself:
  - every knob in `knobs` and `switch_knobs` at both ends of its range;
  - every combination of the extremes of `loop_knobs`, the feedback-type knobs, on their own and at each hot and alias corner;
  - the hot and alias corners themselves.
- **`loop_knobs` per amp:** Hanwell `["feedback", "presence"]`, UH-20 `["presence"]`, Rindu `["glass"]`. They are in the master specs; copy them.
- **The convergence check** (full tier) now uses these settings.
- **reference_check.py** renders `HAND_SETTINGS` (the old hand-picked `SETTINGS`, renamed) plus `cover: <name>` for each coverage setting.
  - That gives Hanwell 15 + 51 settings.
  - Re-render the set (`--write --cli build/<amp>_cli_ref32`): a set without the coverage settings FAILs ("the settings differ").
  - `SPEC_PATH` names your sanity spec. Point it at `tests/sanity/<amp>.json` in your adapted copy.

### FAIL counts at landing
These were measured 2026-11-28 at the quick tier, on scratch builds of each repo's working tree. They cover the new checks only.

| Check | Hanwell | UH-20 | Rindu |
|---|---|---|---|
| known_exceptions | 2 (both entries) | 0 | 0 |
| alias_masked (corner groups failing) | 8 of 8 | 8 of 9 | 10 of 10 |
| touch_region | 0 | 0 | 0 |
| automation | 0 | 0 | 0 |
| nan_recovery | 16 of 16 | 0 | 16 of 16 |
| convergence | 1 (Feedback 10: +0.71 dB at 20 kHz, the audit's +0.65) | 0 | 2 (Glass 10: +2.84 dB at 20 kHz, the audit's +2.9; Treble 10: -0.97 dB at 50 Hz, DI, cab on) |
| standard | 1 (clean M6.5: CCIF d3 1.0 dB over 32x) | 0 | 1 (Volume 10: CCIF d2 +5.8 dB over 32x, aliasing) |

Notes on the table:
- **alias_masked.** Every amp fails at base as well as hot. The worst lines are:
  - Hanwell: +18 dB at base, +35 at the bright corner;
  - UH-20: up to +48 at all gain 10 with the cab off;
  - Rindu: +15 at base (44.1 kHz), +33 hot.

  The only passing group is the UH-20's Clip 10 region.
- **nan_recovery.** One NaN or Inf input sample leaves Hanwell's output NaN for good (verified directly: NaN from 1.0005 s to the end).
  Rindu likewise, with a few cases recovering after about 2 s. The UH-20 recovers at once.
- **spice_null** (deep tier, reported). The per-band residual, after each band's own gain, phase and delay, is -60 to -20 dB
  through the low mids. All three sit at -3 to -11 dB around 1.2-4 kHz on this 1 s phrase. They share that pattern.
  - ngspice's tolerance is ruled out: Hanwell at reltol 1e-4 and at 1e-6 differs by only -67 to -120 dB per band.
  - Those bands are where this phrase is weakest, 34-44 dB under its loudest band (315 Hz). The figure is relative to the netlist's own
    level in each band, so a small absolute mismatch reads large there.
  - Judge the per-band residual only in bands within about 30 dB of the phrase's loudest. A longer, broader DI would cover more of
    the spectrum.

## 2026-11-28 (UH-20): perceptual.py and the clip_character check

- **New module `perceptual.py`** (numpy + scipy; pyloudnorm if installed, else its own BS.1770). It has:
  - Rnonlin (Tan, Moore, Zacharov & Mattila 2004), following de Santis 2007 section 3.2: 40 gammatone filters, 30 ms frames, ±10 ms lags and level weighting. It uses the PEAQ outer-ear weighting.
  - `pdl_db(R) = 10 log10(1/R² - 1)`, the "perceived distortion level".
  - Predicted rating, GedLee Gm, BS.1770 LUFS, a Zwicker-type specific loudness, DIN 45692 and Aures sharpness, and a Daniel & Weber roughness estimate.
  - Cab-on texture descriptors: `crest_db`, `harmonic_spread_db` (1-4 kHz), `note_attack_db` and `difference_R` (how audible the difference between two outputs is).
  - `perceptual.py --selftest`: tanh at rising drive, hard vs soft clipping at equal THD, Gm closed form, and the sone, acum and asper calibration points. All 0 FAIL.
- **New check `clip_character`** (spec field `clip_character`; the fields are documented in its block comment in `amp_sanity.py`). At each context, Clip 0 -> 10 must:
  - hold LUFS within ±1 LU;
  - hold pdl within one unit of the gain knob at that context (floor 1 dB);
  - unless Clip 0's pdl is under -10.5 dB (clean), be audible in both halves of its travel. Audible means Rnonlin of Clip c against Clip 0 is under 0.985 (de Santis Table 5.2).
  - also unless clean, move at least one cab-on texture descriptor past its JND: spread 1 dB, crest 0.5 dB, roughness 17%, attack 1 dB, sharpness 10%.
- **It replaces Clip's `range_knobs` entry.** A knob named in `clip_character` is skipped by the range check, which reports that. Its `max_level_change_db` gain-tracking rule goes with it. Remove Clip's `range_knobs` entry from your spec once you add `clip_character`.
- **Finding: sharpness and waveform flat-tops can't carry the rule through a cab.**
  - In a synthetic soft-to-LED morph at constant pdl, through a 100 Hz-4.86 kHz fourth-order cab, DIN sharpness moves only +2.5 to +5% over the whole shift. Its JND is about 10%. Rindu saw 0-2%.
  - The waveform's flat tops do not survive the cab's filtering.
  - So texture is judged by the audible difference itself, plus descriptors that survive a cab.
  - In the same morph the difference is audible (R 0.95-0.99) within the first 10-20% of the shift.
- **Cost and requirements.** About 90-140 s for five contexts with 10 jobs. The heavy measures run in a process pool. CI needs scipy, plus pyloudnorm (optional).
- **Vendoring.** Copy `perceptual.py` next to `tools/amp_sanity.py`. The check imports it from the script's own folder.

## 2026-11-28 (Hanwell): per-amp tone floors, small_signal contexts

- **`tone_min_db` and `tone_dead_share` per amp** (spec fields, read by `tone_floor()` in the tone check). `tone_min_db` is `{knob: dB}` or `{knob: {context name: dB}}`; `tone_dead_share` is `{knob: share}`. Without them the suite's defaults apply (5 dB, 15%). They exist for an amp whose tone stack is a real reference circuit that cannot reach the generic floors: set them from that circuit's own measured values less a small margin, and say so in the spec.
- **small_signal entries may carry `knobs`**, the context they are measured in on top of base (for example Presence at full Feedback, where a presence control works).
- **Hanwell uses both** (approved in review, the same principle as the owner's per-amp small_signal thresholds). Its stack is a stock 2203 TMB with retuned pot laws. Floors in hanwell.json, with the measurements in its `tone_floor_notes`:
  - Middle 4.3 dB at base (measured 4.6).
  - Bass top-quarter share 12% (measured 13-14%).
  - Master-8 contexts at their measured values less 0.3 dB.
  - small_signal: Bass 11.5 dB, top quarter 0.8; Treble 6.3; Middle 1.6 (500 Hz re 2 kHz, its per-quarter floor dropped: that ratio cannot see a TMB Middle's first quarter, the shape check covers it); Presence 4 kHz re 150 Hz at Feedback 10, 1.9 dB each way.
- **Hanwell's pump_grid** now adds feedback {0, 10} x clip {0, 10} x gain {2, 5, 10} (the review's wider grid).

## 2026-11-28 (Hanwell): known_exceptions

- **Spec field `known_exceptions`**, a list of `[{test, case, why}]`. A failing check named exactly there is reported as WARN "known exception (why)" and doesn't fail the run. An exception that matches no check that ran is itself reported, as a WARN. Use it only for one setting the amp cannot meet for a documented reason review accepted.
- **Hanwell uses it twice:** aliasing_loud at "gain 10, master 10, treble 10, presence 10, bright" (every other corner passes with first-order ADAA on the phase inverter and power-character stages), and touch at "all gain 10" (a saturated square at any pick: which pick shows the higher THD flips; below Master 10 it cleans up). The numbers are in each `why`.

## 2026-11-28 (UH-20): UH-20 per-amp floors, from its reference stack

- **Bass small-signal floor.** UH-20's `small_signal` Bass floor is 6.0 dB at 100 Hz, set from its reference circuit as review ruled (the owner's principle).
  - The stock Mark III-style TMB in ngspice (`hardware/spice/stack_bass.py` in the UH-20 repo) spans 6.4 dB at 100 Hz. That's where the 6.0 comes from, with a margin.
  - The review's 12 dB was a generic guess.
  - The feel comes from the taper. A 7.5k A pot puts 21 / 29 / 30 / 17% of the range in each quarter, so every quarter gets at least 1 dB.
- **Middle and Treble are on audio tapers**, derived the same way (equal-dB quarters on the stock stack). No floors were lowered for them.

## 2026-11-28 (Rindu 2.2): Rindu's spec decisions (tests/sanity/rindu.json in the Rindu repo)

- **Sag is in `level_knobs`.** Its brown-out (the steady level falling while you play hard) counts as a quarter's effect in the quarters check. Review accepted this on one condition: the range check's supply rule must still pass over the full travel on its level-matched effects. It does: attack over body rises +2.5 dB, and soft-picking THD rises +3.4 dB at Sag 5 and +7.5 at Sag 10. Once a startup bias fault was fixed (every note swelled in for 150 ms), each quarter of a realistic Sag moved THD only 0.4-1.3 dB and attack 0.4-0.9 dB; the brown-out is 1.1-1.8 LU per quarter.
- **Clip uses `clip_character`**, and its `range_knobs` entry is gone. The contexts are base (clean, exempt), Volume 5, 7 and 10, Torn chime (Volume 7, Master 9) and low Master (Volume 8, Master 4).
- **Spec `switches`** now lists the pedal (Drive 0 ↔ 3), chorus, Clip, echo, reverb and Sag toggles, plus Volume, Bass and Glass jumps. The independent review heard clicks at the pedal, chorus and Clip toggles that no check covered. **`stereo_input`** uses the renderer's `stereo_in=1`. **`quarter_knobs`** adds Drive.
- **The renderer reads channel 1, as the plug-in does.** Averaging channels put a one-sided guitar in 6 dB low.
- **Finding for every amp: start-up bias.** A capacitor-coupled stage whose coupling cap starts at 0 V instead of its rest voltage makes every render's first ~150 ms quiet and swelling. The suite's signals start at t = 0, so this contaminates attack, pump and Sag measurements. Check `reset()` in each engine.

## 2026-11-28 (UH-20): per-amp quarter floors

- **Spec field `quarter_floors`.** It is `{knob: {context name: {shape_db, thd_db, attack_db}}}`, read by `quarter_floor()` in the quarters check.
  - It sets per-amp per-quarter floors measured from the amp's own reference circuit, with a margin. The UH-20 uses it for its tone knobs at lead settings: a stock Mark III-style stack ahead of the same saturating stages fades there, as every stack placed before the gain does.
  - This is a review ruling, on the owner's principle: when a check fights the reference circuit, derive the limit from the reference and get the feel from the tapers.
  - Only lower than the suite's floors where the reference itself measures lower. Say how each floor was measured in the spec.
