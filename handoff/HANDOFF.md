# UH-20 0.5.0: handoff. START HERE

State of 2026-12-27, about 22:00. Written for somebody who has seen none of the earlier work and can't see the Mac it was done on. Paths are relative to the repository (`repo:`) or to this pack (`pack:`).

## 1. What this is
UH-20 is an open-source guitar amp (github.com/ClayShentrup/unterholz-uh20, public): a real circuit of ordinary parts (JFET preamp, LM3886 power amp, a MOSFET switch in front of the speaker), and a plug-in that simulates that circuit. The circuit comes first: a change is proven in SPICE, then the plug-in's engine is matched to it. 0.4.1 is released, 0.5.0 is being built.

**First thing to know: the block has NOT passed its full set. The set stopped at a FAIL on its second scan, very probably the judge's mistake and not the circuit's (section 4).**

**Goal: one frozen circuit and engine on which every check has run once, then the release.** Two parts are open; everything else waits for them:
1. **The speaker block, "R186"**: it mutes the amp and opens the speaker switch when the mains goes, or when a fault puts DC on the output, so that no click and no DC reaches the speaker. Two other amps (Hanwell, Rickhouse) take it over once it has passed.
2. **Hard picks**: with the knobs high, a harder pick can come out quieter than a softer one. Limit: 0.7 phon.

## 2. Branches
**On GitHub the names are:** `sagblock` = `handoff/0.5.0` (this branch; it also contains `noservo`), `preamp` = `handoff/0.5.0-preamp`. Each is a snapshot on a shared base commit (6d711ac), so they still merge. Older commit names in this file and `m050` exist only on the owner's Mac. The text below uses the old names.

| branch | commit | what |
|---|---|---|
| `sagblock` | 3426f74 | the block R186: circuit, parts list, DESIGN.md, scan tool with its planted faults |
| `preamp` | 0eec6cd (engine bb4572e) | the preamp and the plug-in's engine |
| `noservo` | da8f3fc | texts (DESIGN, README, guide) |
| `m050` | f67fcf2 | older base of all three |

`sagblock` and `preamp` split at 6d711ac; merging them conflicts only in `hardware/RULINGS.md` and `hardware/verify/rulings_check.py`.
**The submodule `extern/rootstock` is pinned to 4f500b1, now on GitHub** (rootstock, branch `fast-j201-knee-tail`), so a normal submodule checkout works. Or unpack `pack:source/rootstock-4f500b1.tar.gz` into `extern/` (step 5).
The study engine for the hard picks is `preamp` plus `pack:source/engine_study.patch`. It only adds switches read from the environment and is not meant to be merged.

## 3. Decided. Don't reopen
- **Block**: the mute and the timing node's discharge are one thing, so every mute runs one full sequence: mute, switch opens 52 to 56 ms later, closes after 2 to 3 s, plays again after 5 to 7 s. `repo:hardware/DESIGN.md`, "The mute and the dump are one thing".
- Transistor QA open at a power loss is a known single fault; no part is added. An early opening is accepted; no diode.
- Ten faults in the DC detector's own parts go unnoticed (it no longer sees +3 V; harm needs a second fault). Known, not caused by R186, listed in DESIGN.md and in the guide's table (`pack:source/guide_block.md`).
- Any run without a result (solver stopped, not settled, file missing) counts as a FAIL, never as a pass. Limits aren't loosened for single points.
- **Drive 10** in 0.5.0 is cleaner than in 0.4.1 on purpose ("the clear singing lead"); the release notes say so in percent.
- **Candidate A for the hard picks is withdrawn** (Drive stage's drain resistor 68k -> 100k and the blend's Drive end limited to .47): it cleans up too little when you play softer.
- No microcontroller, no digital pots. No contact with vendors.
- Nothing is pushed, tagged or released without the owner's word.
- All earlier rulings: `repo:hardware/RULINGS.md`; `rulings_check.py` tests them. It prints 6 FAIL today; those six are known and must be 0 before the freeze.

## 4. Where the two parts stand

### The block, on commit fcdc663 (same circuit as 3426f74; decks ead69b05b hot, 6e684c081 cold)
Results: `pack:results/block/` (one text per row), `pack:results/faults/`.

| check | result |
|---|---|
| switching off, silent, hot / cold | PASS: 5.81 / 6.91 mV of 8.67 |
| a mute that lands in a running one, 5 rows | PASS: 1.06 to 7.08 mV of 8.67 |
| the same with the mute broken on purpose (P_hh_openplant) | FAILS, as it must |
| late opening (P_hh) | PASS: opens 79.6 ms after the trip, ratio 1.835 (1.25 needed), cut -71.8 dB (limit -55) |
| earliest veto, low mains (P_early_slow_vlo) | PASS: ratio 2.02, cut -62.3 dB. First VOID (replay 1.07 mV off, 1 allowed), then .91 mV with a finer solver tolerance, committed in 3426f74; both planted faults of that replay are still caught |
| DC at full rail, 4 ohm, 132 V, hot, both signs, muted and playing | PASS: open after 27 ms, safe-area margin 3.17 to 3.95 |
| QA open: power loss / mains back after 2.2 s | 2.5 V for .23 s / 3.1 V peak, no DC (accepted) |
| switching on (P_on_typ) | .16 mV as it comes on, plays after 5.9 s |
| every part open and shorted, cold and hot | no new dangerous fault. The stamps say "dirty": the circuit was fcdc663's, but scripts were being edited, so it isn't a final run |
| scan tool's 19 planted faults | all found |

The words "band-passed ... FAIL" in the logs of P_hh, P_early_slow_vlo, P_QAopen_* and P_on_typ are the guitar note itself or the accepted fault: that line only counts for silent rows.

**Full set of scans: NOT PASSED.** 68 jobs, on 3426f74 with tool 4ab207d39 (`pack:results/set43/`):
- "phase", cold loud low: PASS, 0 FAIL of 372. "phase", cold loud: PASS, 0 FAIL of 384.
- "phase", hot loud low: **24 FAIL lines**, cut at 22:01 before its end.
- 65 jobs never started: "phase" at the other five corners, losses, sags, meet, length, dc, led, signs, edge, both random scans.

**The FAIL.** Scan "phase", corner "hot, loud, low": a loss of 300 ms, then a second one 2.43 to 2.53 s after the first, just as the switch closes again. 24 lines "IT OPENS AGAIN BY ITSELF". It was found late, after the block had been called clean so far, because `readset.py` only judged finished files; it now names FAIL lines in unfinished ones too.
- **What the runs show** (`results/block/why_opens_again.txt`, made by `work/exp/duck/why_opens_again.py`, three cases): the timing node lets go 111 ms after the second loss, wherever that loss is put. With the second loss at 2.33 s the switch is still open then, so nothing opens again and the case passes. The rail is at 28 V as the switch reopens. So the second loss causes the reopening, as it should; the amp doesn't do it by itself.
- **Where the mistake probably is**: `fell()` in `judge()`, `hardware/verify/dropouts.py`. It asks whether the mains sense reached its level before the node turned. The node has drifted here (20.07 down to 19.96 V), the level computed for it is about 1.7 V, and the sense stands at about 1.8 to 1.9 V as the node turns: just missed. This last step is my reading of the numbers, not proven.
- **Not repaired.** The rules: find the cause first; a repaired judge must still catch every planted fault, among them one that really opens again by itself and one where the loss comes too late to be the cause; no wider tolerance just to make these 24 pass. Then the whole set runs again from the start with the one new tool, "cold, loud, low" included.

**Not run on R186 at all:** the rest of the full set; the random scan on the new block with this tool; the random scan on the old circuit beyond seed 209 (0 to 209 did not find the known hang; it must find it by 300, otherwise make the scan larger, not smarter); whole-amp rows early_fast, hh_c, ch_hi, ch_lo, ride (40 ms loss), quickplay, quickwait, quickopen, vetofault, lit, pick, P_loss8_low; `ratetest`; the planted thump that condition 5 of the loss rule needs (supplies recover in time, but the speaker gets more than the limit: must FAIL).
Job files of the older circuit for the moved-time rows: `pack:work/q/held/r35old/` (they name old run trees; change r35/r37 to the new one).

### Hard picks: where the Drive stage's drain rests
A lost touch because with 100k the drain rests at 2.6 V, not because of the resistor: today's 68k set to rest at 2.6 V loses it too (`touch2.txt`). So the rest point is to be chosen, with 100k and the .47 limit kept. **All three conditions must hold:**
1. touch (points of distortion per 6 dB of playing) at least 2/3 of today's at Drive 2, 4, 6 and 8;
2. hard picks no worse than A, in the worst phon AND in the number of readings over .7, at all three settings;
3. Drive 10's distortion within 3 points of today's on each of the four recordings.

| rest | touch, share of today's at Drive 2/4/6/8 | hard picks: worst phon (readings over .7) at T10P10, T5P10, T10P5 | Drive 10 %, puzzle/shape/chorus/red | verdict |
|---|---|---|---|---|
| today (68k) | 1 (10.6/12.9/13.9/13.4 points) | -3.01 (344), -2.15 (58), -2.07 (71) | 51.1/46.0/45.7/48.3 | |
| A, 2.6 V | .67/.57/.58/.58 | -1.61 (42), -.75 (4), -1.04 (33) | 48.5/47.0/47.2/46.4 | touch fails |
| 3.3 V | .73/.66/.69/.69 | -1.53 (53), -.80 (4), -1.12 (44) | 47.9/46.1/46.1/45.9 | touch short by a hair at Drive 4; hard picks fail; Drive 10: puzzle -3.2 |
| 4 V | .77/.73/.78/.79 | -1.51 (64), -.83 (4), -1.17 (50) | 47.3/45.2/45.0/45.2 | hard picks fail; Drive 10: puzzle -3.8, red -3.1 |
| 6 V | .85/.84/.91/.93 | -1.50 (99), -.85 (7), -1.24 (68) | 45.7/42.6/42.4/43.5 | hard picks and Drive 10 fail |
| 8 V | .88/.88/.94/.99 | -1.66 (123), -.84 (13), -1.26 (68) | 44.6/40.6/40.7/42.0 | hard picks and Drive 10 fail |

**No rest point meets all three, and the owner's side said: search no further, bring the trade.** What the table says: touch and hard picks pull against each other. 4 V gives most of the touch back and is far better than today's amp on hard picks (64 readings against 344), but it isn't as good as A, and Drive 10 is up to 3.8 points cleaner than today's. The builder recommended 4 V. **RULED (previous coordinator, 2026-12-27): take 4 V as the working point and go on.** The three conditions were the coordinator's, not the owner's: 4 V misses the second by readings just over .7 while its worst pick is no worse than A's at the loudest setting, and the third by .8 points at most. The owner hears the result before it ships; if hard picks still feel flat, 3.3 V is the way back. The rows still over .7 stay open and are named as such.
T10P10 = Volume, Drive, Master, Middle, Treble, Presence 10, Bass 0; the others with Treble 5 or Presence 5 (`pack:work/exp/harder/rows3.txt`). Both polarities of the signal count.
Not measured: share only (.47 without 100k) on hard picks; the J201's spread at the new rest point; hiss and headroom.

## 5. Setting up a Linux machine
Tested only on the Mac: this pack in a fresh folder gave the same engine output bit for bit, the same touch row and the same block hashes, and `mkset.sh` built its decks and 68 jobs. The repository came from local copies there, not from GitHub. Nothing here has been run on Linux yet.

    sudo apt install build-essential clang cmake ninja-build git zsh zstd bc gawk ffmpeg python3 python3-venv
- **ngspice 47**, built from source with XSPICE (the scans read their waves through its `filesource` model) and KLU; see `./configure --help` for both switches. `ngspice -v` must say "ngspice-47" and "Compiled with KLU". Every figure in this pack comes from 47; packaged versions of a distribution are usually older and were never tried. It must be on the PATH.
- **Compiler**: clang++ with C++20 (the Mac used Apple clang 21). The repository's CI builds the engine on Ubuntu too.
- **Python 3.10**, main environment: numpy 2.2.6, scipy 1.13.1, soundfile 0.14.0, pyloudnorm 0.2.0, numba 0.68.1, librosa 0.11.0.
- **A second environment for loudness**, Python 3.10: mosqito 1.2.1, numpy 2.2.6, scipy 1.14.1, soundfile 0.14.0.

        export UH20_WORK=/abs/path/to/pack/work  P=/abs/main-env/bin/python  PHON_PY=/abs/loudness-env/bin/python
        cd $UH20_WORK/m050
        git clone https://github.com/ClayShentrup/unterholz-uh20 w16 && git -C w16 checkout handoff/0.5.0
        git -C w16 worktree add ../pre handoff/0.5.0-preamp
        for t in w16 pre; do tar xzf ../../source/rootstock-4f500b1.tar.gz -C $t/extern; done
        bash $UH20_WORK/setup_decks.sh                      # writes your paths into the stored decks
        # study engine and v0.4.1 (only for the hard picks)
        git -C pre apply $UH20_WORK/../source/engine_study.patch
        cd pre && clang++ -std=c++20 -O3 -DNDEBUG -ffast-math -DUH20_TUNE=1 -Isource -Iextern/rootstock -Iextern/rootstock/include tools/uh20_cli.cpp -o $UH20_WORK/exp/harder/cli_hw
        git worktree add ../v041 v0.4.1; mkdir -p $UH20_WORK/exp/null; clang++ -std=c++20 -O3 -DNDEBUG -ffast-math ../v041/tools/uh20_cli.cpp -o $UH20_WORK/exp/null/cli_041
        bash $UH20_WORK/exp/harder/refs.sh                  # the four public recordings as WAV

**First prove the machine**, before any new figure counts:
1. `cd $UH20_WORK/exp/harder && "$P" touch2.py 4 'A6V|DRD=100000 WMX=0.47 DTRIM=6'` must give +10.8 points, +4.21 LU, 5.8 14.6 25.8 38.2.
2. A scan the Mac has passed, "phase" at "cold, loud, low": job file `$UH20_WORK/q/new43/1800_p1_phase.sh`. Expect 372 cases, 0 FAIL, 0 without a result (it names run tree r43: use the one `mkset.sh 44` makes).

**Can't be done there:** the checks against captures of real amps (private files, `AMP_REFS`), so also not the strict full suite; building and signing the Mac plug-in; anything in REAPER; listening. The 12 older "family" picks (picks.wav) are private: `grid.py`'s and `match5.py`'s own runs need them, `vgrid.py` and `touch*.py` don't. `vpicks.py` in this pack cuts its picks from the public Opus files, the Mac's runs from the WAV masters: the same setting of A read -1.65 and 42 readings from Opus, -1.61 and 42 from the masters. Measure A again there before comparing anything with it.

## 6. Commands
- **Queue**: `cd $UH20_WORK/q && nohup python3 runner.py &` runs `q/todo/*.sh` in name order, at most the number in `q/cap` at once. Create `todo run done log` first. One line per job in `q/history.txt`; a file named `stop` ends it. Never move a file out of `q/run`.
- **Full set of the block**: `bash $UH20_WORK/q/mkset.sh 44` (branch handoff/0.5.0 checked out and clean in w16; builds a frozen copy r44 and its decks d44), `python3 $UH20_WORK/q/mkjobs.py 44`, then copy `q/new44/*.sh` to `q/todo/`. `mkset.sh` prepares `new44` itself, so the second command is only needed to make the jobs again. `mkdir -p $UH20_WORK/runs34 $UH20_WORK/exp/duck/waits` first. (43 is the number of the run that was cut.)
- **Read it**: `python3 $UH20_WORK/q/readset.py 44`: one line per scan and a verdict at the end.
- **One whole-amp row**: see `q/rows_r42/`; they source `q/pt42.sh`, which names the run tree (r42: change it to yours). Then `"$P" $UH20_WORK/q/before.py f42 ROW` and, for rows with a note, `hardware/verify/cut_cycle.py FOLDER after=T`.
- **Faults**: `exp/duck/faultsS8.py DECKDIR CORNER..` (0 to 7), then `faultrest.py` for those where the amp never plays.
- **Hard picks**: `"$P" vgrid.py OUT.json 'NAME|cli_hw|DRD=100000 WMX=0.47 DTRIM=4' rows3.txt`; touch: `"$P" touch2.py 2,4,6,8,10 'NAME|...'`. DRD = drain resistor, WMX = the blend's limit, DTRIM = the drain's rest in volts.
- Times on the Mac, one core each: one "phase" scan 22 to 40 minutes with two or three others beside it, one whole-amp row 3 to 18, one hard-pick setting 3 to 4, one touch row about 1.5.

**Runs that were cut at the handoff, and how to repeat them**
- Full set, "phase" at hot loud low (after its 24 FAIL lines) and the 65 jobs that never started: `mkset.sh 44`, copy `q/new44/*.sh` to `q/todo/`, start the queue. Only after the judge is settled.
- Hard picks for "share only": `"$P" vgrid.py s.json 'S|cli_hw|WMX=0.47' rows3.txt` in `exp/harder`.

## 7. Next three steps
1. **Block**: settle the FAIL in the judge (section 4), then run the full set from the start, then the rows named as not run. At the first FAIL stop and find the cause before changing any part. When everything has passed, report it in one message with all summary lines; the block is then confirmed and the other two amps take it over.
2. **Hard picks**: with the rest point at 4 V, refit the Drive knob's curve so that the average distortion of the four recordings matches today's (with the four shown beside it); loudness must not fall anywhere from Drive 0 to 10, made up in the output pad if hiss and headroom allow; J201 at its spread corners (a trimmer set by meter is allowed); the 33 rows, the whole grid, hiss, the "pristine" check; SPICE before anything is built. Show the owner a short plain-language summary of the table before the build.
3. **Then** merge `preamp` and `sagblock`, freeze both, run the whole-amp rows once on that commit, clear rulings_check, make the golden files new once at the very end, finish the release notes (`pack:source/release_050_draft.md`).

Before the release: the squash plan in the rulings (own reference files, RULINGS.md and its checker out of the public tree) hasn't been carried out.

## 8. In this pack
- `work/` the scripts, in the folder layout they expect; `source/` rootstock, the study patch, text drafts; `results/` the tables as text.
- ngrun.py, dropouts.py, power_thump.py, cut_cycle.py, mute_tail.py are in the repository (`hardware/spice`, `hardware/verify`), not here.

## 9. Only on the owner's Mac
- The raw runs (about 75 GB): too large, and every one can be made again from commit and command. The text results are here.
- The scans' stored solutions (860 MB): only save time; valid only for the same ngspice build.
- Recordings, WAV masters, amp captures and picks.wav: private.
- The rules shared by the three amps (COMMON.md) and the full work diary (STATE.md): private notes. What UH-20 needs from them is in sections 3, 4 and 7.
- Manufacturers' data sheets: not ours to pass on; DESIGN.md and the parts list name each one.
- Older study folders for circuits that were dropped.
