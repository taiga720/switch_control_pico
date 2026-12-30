# PokeCon Field Feedback Log

This log stores confirmed observations and the resulting implementation or
validation. It is not a claim that the automation has been tested on hardware
unless a user explicitly reports that result.

## 2026-11-01 — FireRed Lugia loop feedback

### User-observed feedback

- The user provided a video showing the game flow through copyright screen,
  `PUSH START`, continue menu, story/overworld, Lugia encounter/battle, and
  soft reset.
- The continue/story transition took too long; the user asked to advance with
  A.
- The user reported the reset had not happened; subsequent video evidence
  showed the reset sequence returning through the title flow, so reset success
  must be judged by the screen transition, not by whether reset buttons were
  sent.
- The user asked to remove the start-screen confirmation dialog and begin by
  identifying the current game screen.
- The user then asked for A presses during the post-reset transition until the
  title `PUSH START` screen is reached.

### Confirmed implementation and offline checks

- The script classifies known screens in a loop; the title `PUSH START` banner
  is detected from orange pixels near the top of the frame. The copyright
  screen uses `title.png` and is a distinct state.
- The continue-menu selection now uses a short post-A wait so the main screen
  loop can advance story screens with short A presses instead of sitting
  through a long fixed delay.
- After soft reset, the script sends short A presses while waiting for the
  `PUSH START` screen, then presses PLUS and continues to the save menu.
- Offline video samples distinguished the title banner from continue and
  battle screens; template scores at the sampled frames were above the
  configured continue-menu and Lugia detection thresholds. Python syntax and
  whitespace checks passed.

### Not verified on hardware

- No live Switch/PokeCon run has been observed by Copilot. The user's next
  real-device run is required to confirm button timing and screen transitions.
- A shiny Lugia sample has not been used to validate color classification.
- Arbitrary Switch HOME, other games, and unknown screens are not verified
  safe starting points.
- This automation remains **実機確認待ち** until the user reports a run of the
  current revision. For the reset flow, confirm `PUSH START` → continue/story
  progression → Lugia encounter and report any mismatch with its log or
  capture. Do not use a shiny candidate to test reset/recovery.

## 2026-12-28 — Lugia shiny detection margin and capture history

### User-observed feedback

- After many resets without a shiny, the user asked whether one had been missed.

### Evidence inspected

- All 1,314 saved `normal_*` captures show the normal blue belly; no candidate
  capture exists. Earlier captures had been overwritten because numbering
  restarted at 1 on each launch.
- A battle frame recolored with the FRLG shiny palette scored about 0.911,
  only just above the previous 0.90 Lugia threshold. Falling below it would
  have led to A presses during the battle.

### Changes in `ShinyHunting.py`

- Lugia threshold lowered to 0.80; a reset now also requires the blue belly
  color. Pink belly or an unresolved result stops without a reset.
- Captures have timestamped names; the encounter total is kept in
  `capture/total_count.txt`.

### Validation

- Offline only: saved captures, a synthetic shiny, and simulated fades.
- Hardware outcome: **実機確認待ち**. No real shiny frame has been tested.

## 2026-12-29 — Audit of retained Lugia captures

### User request

- The user asked whether the retained captures show that a shiny Lugia had not
  appeared.

### Offline evidence

- The capture folder contained 155 PNGs: 151 `normal_*` images, one
  `candidate_*`, and three images without Lugia.
- Reapplying the current detector classified all 151 `normal_*` images as
  normal. Their lowest Lugia template score was 0.9847; blue-belly ratio was
  0.0386 (normal threshold 0.03), with no pink pixels.
- The older candidate image matched Lugia (0.9845), but the detector correctly
  left it unclear because it was very dark. The template-masked belly pixels
  were blue-hued (median HSV 106/219/55), not pink; visual inspection also
  shows a blue belly.
- No retained image confirms a shiny. The dark candidate is inconclusive, and
  deleted captures were not re-inspected as part of this audit.
- `total_count.txt` reports 2,455 encounters; the retained capture set is only
  a subset, so this audit does not establish that no shiny appeared in every
  encounter.

### Hardware outcome

- This was an offline review of saved images only. No live Switch run was
  observed; shiny detection remains **実機確認待ち**.

### Independent follow-up

- At the follow-up, the capture folder contained 243 PNGs: 239 `normal_*`
  encounter frames, the same one dark `candidate_*` frame, and three
  non-encounter screens.
- Independently of the PokeCon classifier, a fixed belly crop
  (x=852..901, y=186..259) was reviewed visually and scanned using raw BGR
  channel dominance, without template matching or the detector thresholds.
- All 240 encounter frames had blue-dominant belly pixels and zero pink-
  dominant pixels in that crop. The dark candidate's median BGR was (71, 32,
  27), also blue-dominant; the latest normal frame's was (240, 109, 93).
- This independent review found no shiny appearance among the retained
  encounter screenshots. It cannot verify deleted screenshots or encounters
  without a saved frame; no live Switch run was observed.

## Entry template

For future feedback, append an entry containing:

- Date and affected command/file.
- User-observed expected versus actual screen/action.
- Evidence inspected (log, image, video, or none).
- Root cause or hypothesis, clearly labeled.
- Change made and relevant validation results.
- Hardware outcome: `実機確認待ち`, or the exact scenario/result reported by
  the user. Do not mark the change usable based on offline checks alone.
