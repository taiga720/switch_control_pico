---
name: pokecon-field-feedback
description: "Use when the user reports PokeCon or Switch automation behavior from a real-device run, shares a screenshot, video, or log, asks to fix a stuck or mistimed screen transition, or wants to improve the FireRed Lugia shiny-hunting loop from field feedback."
argument-hint: "Describe what happened and attach the relevant PokeCon log, screenshot, or video."
---

# PokeCon Field Feedback

Turn real-device feedback into a small, testable improvement to the PokeCon
FireRed Lugia automation. The user operates the Switch and reports what
happened; do not claim to observe or control the running PokeCon process unless
an explicit monitoring/control integration is available.

## Scope

- Main command: `Poke-Controller-Modified-Extension/SerialController/Commands/PythonCommands/original/ShinyHunting.py`
- Related templates: `Poke-Controller-Modified-Extension/SerialController/Template/original/ShinyHunting/`
- Local PokeCon logs: `Poke-Controller-Modified-Extension/SerialController/log/`
- Shiny-hunting captures: `Poke-Controller-Modified-Extension/SerialController/Template/original/ShinyHunting/capture/`
- Record confirmed field observations and changes in [field-feedback-log.md](./references/field-feedback-log.md).

## Workflow

1. **Capture the report.** Identify the expected and actual screen, the last
   successful action, whether the run was at startup or after a reset, and any
   user-observed timing. Use the supplied screenshot/video/log. If the screen
   or expected behavior is ambiguous, ask one focused question before changing
   input behavior.
2. **Trace the current implementation.** Read the relevant state transitions
   and input timing in `ShinyHunting.py`, then inspect the exact template assets
   and related log/capture evidence. Do not assume a template filename
   describes its screen: `title.png` is the copyright screen, while the
   `PUSH START` screen is detected by its orange banner.
3. **Reproduce offline when possible.** For supplied video, sample the actual
   transitions and evaluate the existing detector against both positive and
   negative frames (especially battle frames that may contain similar colors).
   Do not send controller input to the user's console during reproduction.
4. **Make a surgical change.** Prefer correcting the relevant wait, button
   cadence, screen classification, or transition. Preserve soft-reset
   confirmation, shiny-candidate stop behavior, and error visibility. Unknown
   screens must not be described as universally safe to mash through: short A
   presses can make unintended selections outside the known in-game flow.
5. **Validate offline.** Run Python syntax validation and whitespace checks
   for the edited file. Run the smallest relevant offline test available; for
   screen-detection changes, check both matching and non-matching frames from
   supplied media. These checks are necessary but do not prove the automation
   is usable on a Switch.
6. **Require a real-device acceptance run.** Before describing the change as
   working or complete, have the user run the actual PokeCon command with the
   actual capture device and Switch, using the scenario affected by the change.
   Ask them to report the observed screen transitions, whether inputs were
   accepted at the right time, whether the run completed or stopped safely,
   and provide the relevant log/capture if anything differs. For a reset-flow
   change, the run must verify the reset reaches `PUSH START`, progresses
   through continue/story screens, and reaches the Lugia encounter. For a
   screen-detection or input-timing change, verify both the target screen and
   a nearby non-target screen when safely reproducible. Never deliberately
   reset or advance past a shiny candidate to test recovery.
7. **Iterate on failures.** If the field run fails or the user is unsure,
   inspect the new evidence, make the next surgical change, repeat offline
   validation, and ask for another field run. Do not treat a sent button, a
   successful script launch, or an offline video replay as a successful
   acceptance test.
8. **Report the verification state.** Until the user confirms the relevant
   real-device scenario, label it **実機確認待ち** and state the exact
   remaining check. Once confirmed, report which scenario the user verified;
   do not generalize one successful run to untested starting screens,
   hardware, or shiny-color classification.
9. **Record durable evidence.** Append a concise entry to
   [field-feedback-log.md](./references/field-feedback-log.md) only for
   observed user feedback or confirmed validation. Separate user-observed
   hardware outcomes from offline checks and hypotheses. Never record secrets
   or unrelated personal data from logs.

## Safety and change boundaries

- Do not automatically start/stop PokeCon, operate the console, or change
  controller connections as part of this feedback workflow.
- Do not claim hands-on hardware verification unless the user reports the
  run's outcome or an explicitly available, authorized hardware test actually
  provides evidence. A local script launch is not a Switch acceptance test.
- Do not let Copilot apply speculative changes directly to a running
  automation loop. Review the current diff first and preserve unrelated
  worktree changes.
- Keep recovery conservative: require evidence that soft reset reached the
  expected title screen; stop and save a capture on timeout or a shiny
  candidate.
- Treat the supported startup set as the known FireRed in-game screens from
  the user's flow. Switch HOME, other games, and unrecognized screens are not
  verified entry points.
- Do not infer success because a button was sent. Confirm the expected screen
  transition using image evidence where available.
