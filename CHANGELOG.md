# Changelog

## 0.3.0

Say which extras you insist on, get an answer when the washer refuses, and a planner to copy.

- **`set_program` can return its outcome.** Call it with `response_variable` and a refusal
  comes back as `accepted: false` with a fixed `reason` (such as `twindos_empty`,
  `not_offered`, `not_armed`) and a readable `message`, so an automation can act on it.
  Without a response variable a refusal is an error, as before.
- **An empty TwinDos is recognised and named**, from a capture of a real washer with an empty
  container, and the message says what to do: refill, or wash with `twindos: off`.
- **`twindos: off` works with an empty TwinDos.** It used to be refused because the setting
  was locked, although nothing was dosed anyway.
- **A maintenance program is not a wash.** When the washer rinses TwinDos for itself, the wash
  record says "Maintenance" instead of the program that was selected before it, and the
  measured minutes are never stored in that program's power profile.
- **Diagnostics.** Settings → Devices & services → Miele Mobile Control → Download
  diagnostics gives the washer's state and raw objects, without your account or the serial
  number. Home Assistant adds a list of your installed integrations to that file.
- **`set_program` takes `optional_extras`**: switched on when the selected program offers
  them and lets them be changed, skipped when it does not. `extras` keeps its meaning: an
  extra listed there that the program does not offer is refused. Use `extras` for what you
  chose and `optional_extras` for what is nice to have, such as a quiet wash at night. With
  either one given, every extra in neither list goes off.
- **Example: a play planner** (`examples/play_planner/`), a package and a dashboard section
  with stock cards. Pick a program and a start time, press Play, and the washer holds the
  wash on its own timer. Nothing is sent without a Play, and a refused plan is reported with its reason.

## 0.2.1

A rinse hold no longer splits a wash into fragments.

- **`sensor.<machine>_status` knows rinse hold** (Status 11, taken from Home Assistant
  core's Miele integration; not yet read on the WSI863). Previously it showed
  "unknown", and because no code knew it, the hold closed the wash record and the
  power measurement: only the minutes after the hold survived, stored as if they were
  the whole program.
- **A wash standing still in the rinse water stays one wash.** 5 → 11 → 5 → 7 is one
  record, `finished`, timed from the real start; switching off during the hold
  (5 → 11 → 1) closes it as `interrupted`, like any other end.
- **Measured runs leave out the hold minutes.** How long the washer holds is the
  user's choice, not part of the program: a stored run keeps the washing minutes only
  (`hold_at` marks where the hold sat; `kwh` still comes from the energy meter over
  the whole wash). A wash that is still running is still drawn against the clock, hold
  included, and a Home Assistant restart during the hold keeps it. A washer first seen
  while it holds is skipped, like one first seen mid-wash.
- **Stored data migrates to version 2 on load:** runs that are certainly hold
  fragments of version 1 (shorter than 30 minutes, and not QuickPowerWash, which
  really is that short) are dropped; everything else is kept.

## 0.2.0

Laundry liquid (TwinDos) control, and a start time the washer keeps itself.

- **`set_program` takes `start_at`** (a date and time). The delay is written to the washer
  and its own timer is armed, the way the Miele app does a delayed start: the washer shows
  the countdown, waits, and starts by itself — also when Home Assistant is offline at that
  moment. Counted in whole minutes; refused when the washer does not offer a delayed start
  for the selected program; a moment in the past starts at once.
- After a start or a delayed start the entities are refreshed before the action returns, so
  an automation can read `sensor.<machine>_status` right after the call.
- **`wash_started` and `wash_duration` count from the real start.** With a delayed start the
  wash record still opens when the washer begins waiting, but the time on the washer's timer
  is no longer counted as washing.
- Seen on a real wash: delayed start, running and "finished" (Status 7), with Mobile Start
  reading on until the wash ends.

- **`select.<machine>_twindos`** with Off, Whites and Colours. It shows the choice the washer
  currently holds, and reads unknown when the washer shows a combination that was never
  measured. Nothing is guessed.
- **`switch.<machine>_detergent`**: off washes without laundry liquid; on brings back the last
  Whites or Colours choice the integration saw on this washer, and is refused with a clear
  message when it has seen none.
- **`set_program` takes `twindos`** (`off` / `whites` / `colours`) **and `detergent`**
  (true / false). Giving both with values that contradict each other is refused before
  anything is written. The result is read back from the machine like every other option.
- **Written whole or not at all.** A TwinDos change is only sent when the washer reports
  exactly two TwinDos containers and both can be changed, for off as well as on.
- **Raw diagnostic sensors** `sensor.<machine>_twindos_1_dosing` and `_twindos_2_dosing`.
- **The wash record keeps the laundry liquid:** `twindos` (raw values) and `twindos_mode`
  attributes on `sensor.<machine>_wash_extras`, and `binary_sensor.<machine>_wash_detergent`.
  Wash records stored by 0.1.1 still load; their laundry liquid is unknown.
- Example dashboard: a "Laundry liquid" row.

- **Measured power profiles** from a power-measuring plug chosen in the new options
  (**Configure**: a power sensor and optionally an energy sensor per washing machine; empty =
  no plug, and then nothing new appears). While the washer runs (not while it waits for a
  delayed start) the plug's samples become one time-weighted value per minute (Wh); minutes
  without a valid reading are stored as missing, never as 0. A finished wash with at most
  10 % missing minutes is stored under the key of its program, temperature, eco, spin,
  soiling and extras (`Cottons|20|eco=0|1600|soil=2|none`); TwinDos is not part of the key.
  The 5 most recent runs per key are kept in Home Assistant's storage; a wash running during
  a restart keeps its measured minutes.
- New sensors, only with a plug: `sensor.<machine>_wash_energy` (kWh of the current / last
  wash, per-minute detail as attributes), `_power_profile` (profile of the selected
  combination), `_power_profiles` (the whole matrix for templates), diagnostic `_power_plug`.
- **`miele_mobile_control.forget_profile`** removes a stored profile (default: the one shown).
- Example dashboard: a power profile card read from `sensor.<machine>_power_profile`.
- Existing entity ids, unique ids and behaviour are unchanged.

The three TwinDos combinations (Off = 0/0, Whites = 1/0, Colours = 0/2) were measured on one
WSI863 with UltraPhase 1 and UltraPhase 2 in its containers, program Cottons. Other detergent
configurations are untested.

## 0.1.1

The wash keeps its details.

- **A wash record per washer**, frozen the moment the program begins (waiting to start or
  running) from the last program context read while Mobile Start was armed. One sensor per
  detail, all kept during and after the run: `wash_program`, `wash_temperature` (°C, `eco`
  attribute), `wash_spin_speed`, `wash_soiling`, `wash_extras` (readable names plus one
  boolean attribute per offered extra), `wash_started`, `wash_finished`, `wash_duration`
  and `wash_state` (`none` / `running` / `finished` / `interrupted`). A new wash replaces
  the record.
- **One `wash_<extra>` binary sensor per extra** (17): on when that extra was selected for
  the recorded wash, each chartable and usable in automations.
- **The record survives a Home Assistant restart**: it is restored into the coordinator
  before the first poll and the wash sensors are RestoreSensors.
- **Started at the machine without the integration seeing a program?** The record takes
  the program from `/State` `ProgramID` and marks temperature, spin, soiling and extras
  unknown — nothing is invented.
- **Live readings while the program runs**: `target_temperature`, `current_spin_speed`,
  `elapsed_time`, the raw `program_phase` number (diagnostic sensor, no invented names) and
  `start_time` for a delayed start.
- Existing entity ids, unique ids and behaviour are unchanged; new unique ids follow
  `f"{fab}_{key}"`.

No real wash has been run through this integration yet: everything after "program selected"
is covered by tests only, and whether the program context can still be read while the washer
waits or runs is untested (the record does not depend on it). See the README limitations.

## 0.1.0

First release.

- Sign in with the e-mail and password of your Miele account, the one the Miele app uses.
- One device per washing machine on the account, with:
  - selects for program, temperature, spin speed and soiling, showing only what the selected program offers;
  - a switch per extra (Extra quiet, Soak, Extra gentle, Quick, SingleWash, Water plus, Pre-wash, Rinse hold,
    Pre-ironing, AllergoWash, Intensive and more);
  - status, remaining time, finish time, Mobile Start and door sensors, which work whether or not the machine
    is armed;
  - a Start button.
- `miele_mobile_control.set_program`: program, temperature, spin, soiling and extras in one action, with or
  without start.
- Controls work only while Mobile Start is armed at the machine. A start happens only when you press the button
  or call the action with `start: true`.
- Every change is validated against what the program offers and read back from the machine. Changes in quick
  succession are applied one after another.
- Example dashboard built from stock cards in `examples/dashboard.yaml`.
- Talks only to Miele's cloud (`rest-eu.domestic.miele-iot.com`).

Tested on a Miele WSI863 (Wi-Fi module EK057, firmware 08.37). Starting from Home Assistant has not been
exercised on a real machine in this release; see the limitations in the README.
