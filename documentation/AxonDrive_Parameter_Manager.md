# AxonDrive Parameter Manager

*Version 0.8.9. The first cut: the registry, the rules, the screen and the persistence. See the last section for what is next.*

## What it is

One place that lists every configuration parameter AxonDrive has, in the way QGroundControl's Parameters view lists a
vehicle's: each parameter has a **name**, a **group** it is listed under, a **category**, a **default**, the **value now**, the
**value saved**, its **units** and a **short explanation** (with a longer one under the table). It works on the values the
other pages already use, so a value can be changed on its page or here, and both show the same number.

The screen is the **Parameters** item in the Configure sidebar
list at the top: the master's fixed safety timing, or one motor's (a linear and a rotary motor have different defaults and units).
Groups are on the left, with how many parameters each holds and how many you have modified.

* **Double-click a value** to change it. Return keeps it, Escape cancels. A value outside its range, or not a number, is refused with a sentence that says why.
* **Search** filters by name, explanation, group or category. **Modified only** shows what differs from the default or the saved file.
* **Save** is the application's own save of the system configuration (it first takes the values from the pages, checks the Move settings, and asks for a file name when there is none). **Revert** goes back to the saved file.
* **Reset selected** and **Reset group** put defaults back (not saved until you save). **Export** writes every parameter of every motor to a readable JSON file; **Import** reads one back (motors are matched by id, units must agree).

Colors in the table: amber = differs from the saved file (unsaved), green = differs from the default (saved), grey = fixed in the code.

## What is not a parameter

**Parameters describe a robot**: Kp, Kd, feed-forward, limits, home, manual speeds, travel, and the motor and sensor setup. They are saved with the robot's system configuration and one day versioned and shared by AxonFleet. **Settings describe the program on this computer** - the default mode, the units and the color theme - and have their own Settings window (launch menu, `src/appsettings.py`, stored in `axondrive_settings.json`). Until 0.8.20 these were listed here as an Application group; they are not parameters and are no longer in the table.

## Seeing what changed

Learned from QGroundControl, whose parameter editor draws a value that differs from its default in bold orange, has a Modified tab, and shows a diff before a parameter file is loaded - and extended, because QGroundControl has no history and no baseline other than the default.

| Where | What it shows |
|---|---|
| Table colors | amber: differs from the saved file (unsaved); green: differs from the default (saved); grey: fixed |
| Line above the table | Unsaved, Changed from default, and the number of changes recorded |
| Sidebar badge | the number of unsaved parameters on the **Parameters** item, from every page |
| **Changes ...** | the change journal: time, user, motor, parameter, was, now, units, how (ui, reset, import, revert), configuration file |
| `changelog/param_changes.jsonl` | the same journal on disk, one JSON object per line, appended as it happens; survives a restart |
| Load diff | **Apply** and **Load file ...** list the values a configuration would change (motor, parameter, now, in the file) and ask first |

A parameter has three reference points: the **default** (the specification), the **saved** value (the configuration file) and the **value now**. AxonFleet adds a fourth, the **released** version of the configuration, and a fifth, what the robot reports it is running.

## Where the values live

The manager owns no values; it reads and writes where they already live.

| Parameter kind | Lives in | Saved when |
|---|---|---|
| Limits, Home, Manual, Control, Mechanics (per motor) | that motor's entry in the **system configuration** (`systems/*.json`): `limits`, `home`, `manual`, `mode_gains["5"]`, `travel`, `hold_on_enable` | you press Save (or the Save System Config button on the other pages) |
| Safety (`SAF_*`) | constants in `master.py` | fixed in the code for now; shown so they can be read |

**Default** is the value the code uses when nothing is stored. **Saved** is what the file on disk holds (a motor with no file yet is at its
defaults). **Value** is what the program holds now. State: *default* (all three agree), *changed* (differs from the default, and saved),
*unsaved* (differs from the file).

Only the two position-and-speed limits (`LIM_MAX_VEL`, `LIM_POS_WINDOW`) are stored in SI (rad/s, rad or m/s, m) and shown in degrees or
millimeters, as the Limits page does. Home, Manual and Travel are stored in the units they are shown in (deg or mm), as their pages keep them.
A parameter's default, minimum and maximum in `params.py` are in storage units.

## When a change takes effect

| Applies | Meaning |
|---|---|
| page | held in the system configuration; the active motor's pages are reloaded from it at once (the same reload as switching to its tab), and the master takes the limits at that reload. Other motors pick the value up when their tab opens. |
| restart | takes effect the next time AxonDrive starts (units, mode and theme) |
| fixed | fixed in the code for now |

A limit written here always writes the whole set of eight limits, filled from that motor type's defaults, never a partial one (a partial dictionary would fill the rest from the rotary defaults and mis-limit a linear motor).

## Adding a parameter

1. Add a `_p(...)` line to `PARAMS` in `src/params.py`: name (upper case, `GROUP_WORD`), group, category, scope, type, default, units, min and max, a short explanation (80 characters or fewer) and a long one, and the store and key it lives in.
2. If the value is new (no page or dictionary holds it yet), add it to the place that persists it (`MotorCfg` for a motor parameter, `axondrive_settings.json` for an application one) and make the code that needs it read it from there.
3. Run `python simulation/test_params.py`. It checks the registry for mistakes, that every `Limits` field, Home, Manual and gain default agrees with the code, and that this document lists the parameter.
4. Add the row to the table below (the test names the ones missing).

## The parameters

| Name | Group | Scope | Default | Units | Range | What it is |
|---|---|---|---|---|---|---|
| `LIM_MAX_VEL` | Limits | each motor | 60 | deg/s / mm/s | 0 to 720 / 0 to 1000 | Fastest speed the master will command. |
| `LIM_MAX_EFFORT` | Limits | each motor | 5 / 100 | N m / N | 0 to 150 / 0 to 4500 | Largest feed-forward effort the master will command. |
| `LIM_MAX_KP` | Limits | each motor | 200 / 50000 | N m/rad / N/m | 0 to 5000 / 0 to 500000 | Highest position gain Kp any move may use. |
| `LIM_MAX_KD` | Limits | each motor | 5 / 1000 | N m s/rad / N s/m | 0 to 100 / 0 to 20000 | Highest damping gain Kd any move may use. |
| `LIM_POS_WINDOW` | Limits | each motor | 372.423 / 200 | deg / mm | 0 to 720 / 0 to 1000 | How far from the enable point a target may be. |
| `LIM_MAX_CURRENT` | Limits | each motor | 3 | A | 0 to 40 | Largest motor current the master will command. |
| `LIM_MAX_SPRING` | Limits | each motor | 8 / 200 | N m / N | 0 to 150 / 0 to 5000 | Largest spring effort Kp x position error may produce. |
| `LIM_MIN_BUS_V` | Limits | each motor | 0 | V | 0 to 60 | A move fails when the bus voltage sags below this (0 = off). |
| `HOME_FAST` | Home | each motor | 30 / 40 | deg/s / mm/s | 0.1 to 360 / 0.1 to 400 | Find Home speed along the travel. |
| `HOME_SLOW` | Home | each motor | 10 / 8 | deg/s / mm/s | 0.1 to 360 / 0.1 to 400 | Find Home speed inside the slow zone near a stop. |
| `HOME_SLOW_ZONE` | Home | each motor | 8 / 4 | deg / mm | 0 to 90 / 0 to 100 | Distance before a stop where Find Home slows down. |
| `HOME_CENTER` | Home | each motor | 45 / 50 | deg/s / mm/s | 0.1 to 360 / 0.1 to 400 | Speed of the move back to the center. |
| `HOME_FF` | Home | each motor | 0 | N m / N | -150 to 150 / -4500 to 4500 | Gravity feed-forward: the effort that holds the load. |
| `HOME_SEARCH_FORCE` | Home | each motor | 6 / 300 | N m / N | 0 to 150 / 0 to 4500 | How hard Find Home pushes above the feed-forward to find a stop. |
| `MAN_JOG` | Manual | each motor | 10 / 5 | deg/s / mm/s | 0 to 360 / 0 to 400 | Jog speed. |
| `MAN_AMPLITUDE` | Manual | each motor | 5 | deg / mm | 0 to 360 / 0 to 400 | Amplitude of the generated sine, step and ramp moves. |
| `MAN_PERIOD` | Manual | each motor | 4 | s | 0.05 to 600 | Period of the generated sine move. |
| `MAN_RAMP_SPEED` | Manual | each motor | 15 / 10 | deg/s / mm/s | 0 to 360 / 0 to 400 | Speed of the generated ramp. |
| `MAN_SWEEP_SPEED` | Manual | each motor | 4.5 / 10 | deg/s / mm/s | 0 to 360 / 0 to 400 | Speed of the sweep over the whole travel. |
| `MAN_MARGIN` | Manual | each motor | 5 / 3 | deg / mm | 0 to 90 / 0 to 100 | Margin the sweep keeps from each stop. |
| `GAIN_KP` | Control | each motor | 150 / 55000 | N m/rad / N/m | 0 to 5000 / 0 to 500000 | Impedance Kp: the stiffness a hold or move starts with. |
| `GAIN_KD` | Control | each motor | 1.25 / 1000 | N m s/rad / N s/m | 0 to 100 / 0 to 20000 | Impedance Kd: the damping a hold or move starts with. |
| `TRV_WORKING` | Mechanics | each motor | 0 | deg / mm | 0 to 720 / 0 to 500 | Working travel of this unit (0 = use the specification). |
| `TRV_ABSOLUTE` | Mechanics | each motor | 0 | deg / mm | 0 to 720 / 0 to 500 | Absolute travel of this unit (0 = use the specification). |
| `HOLD_ON_ENABLE` | Mechanics | each motor | on |  |  | Enable holds the position instead of floating. |
| `SAF_DEADMAN_S` | Safety | application | 0.5 | s |  | The GUI must refresh the deadman this often. |
| `SAF_WKC_MISS` | Safety | application | 40 | cycles |  | Consecutive bad working counters before the link is lost. |
| `SAF_ENABLE_TIMEOUT_S` | Safety | application | 1 | s |  | Longest wait for each step of the enable sequence. |

Defaults and ranges shown as "rotary / linear" differ by motor type. Ranges are in display units.

## What is next

* **AxonFleet**: the change journal is the feed for versioned, reviewed configurations (development, candidate release, released) shared across a fleet; see `AxonFleet_Architecture.pdf`.

* **Apply to a running motor** from the manager (today the active motor's pages are reloaded and the limits taken at that reload; Apply on the Limits page is still the way to push the page's other settings).
* **The fixed safety constants** (`SAF_*`) read from the manager instead of `master.py`, so the deadman, the working-counter limit and the enable timeout can be changed and saved.
* **Per-group and per-joint parameters** (coupling skew, follower offsets and phase) once joints exist (0.8.1 plan in `AxonDrive_0.8_UI_Design.md`).
* **The drive's own parameters**: the firmware's writable SDO parameters, read from and written to the motor, with their own defaults and a snapshot and compare, in the same table.
* **Parameter sets**: named sets (bench, fixture, field) to switch between, and a compare of two sets.
* **A launch-menu entry** for Parameters, if you want it reachable without opening Configure.
