# AxonDrive 0.8 - A Control-Station Interface for Apollo Actuators, Joints and Systems

*Design for the next release: a QGroundControl-style station with a persistent toolbar, a small set of top-level views, a guided configuration checklist, and expandable sub-menus. Draft, November 5, 2026.*

## 1. What QGroundControl gets right, and what carries over

QGroundControl (QGC) is the ground-control station for PX4 and ArduPilot vehicles. Its interface has four properties worth copying:

1. **A handful of top-level views, always one click away.** A view selector on the toolbar switches between Fly, Plan, Vehicle Configuration, Analyze and Application Settings; the toolbar itself never goes away.
2. **Toolbar indicators that are the vehicle's state at a glance.** Readiness (Ready to Fly / Not Ready / Armed / Flying / Communication Lost), vehicle messages, GPS, battery, flight mode, each expandable to the detail behind it, with arming and the emergency stop under the readiness indicator.
3. **Configuration as a checklist.** The Vehicle Configuration view has a sidebar of setup pages (Summary, Firmware, Airframe, Sensors, Radio, Flight Modes, Power, Motors, Safety, Tuning, Parameters); a page shows a red mark while its setup is incomplete, and the Summary page shows every block's state. You are not supposed to fly with anything red.
4. **Separation of authoring from running, and of both from analysis.** Plan is where a mission is built; Fly is where it runs with live instruments; Analyze is logs, replay and the raw message inspector.

AxonDrive's wizard (Connect, Select, Limits, Enable, Move, Test, Monitor) is the single-column ancestor of this. The 0.8 layout keeps the left-to-right order of operations as a checklist, and adds the views.

## 2. The model the interface is built on

```
System  = Joints + Sensors + the network they hang on
Joint   = one or more Motors with a leader, follower offsets, a skew guard, a home set,
          a gravity model and saved gains; a bare motor is a one-member joint
Motor   = an Axon actuator: identity, firmware generation, limits, calibration by serial
Sensor  = an IMU (internal to an Axon, or external) attached to a joint with a mounting frame,
          a calibration, and named criteria a test can judge against
Motion  = a profile (hold, step, ramp, sine, sweep) defined on a joint
Action  = a sequence of motions across joints with timing (today's "test" minus the verdict)
Test    = an action with pass/fail criteria (tracking, settling, sensor criteria), a DUT and a report
```

Everything downstream of System addresses joints. Coupling is a property of a joint, never a checkbox on a page.

## 3. Views and the toolbar

The toolbar is fixed across the top of every view, in two halves.

**Left, the view selector** (the "Q" icon in QGC): `Configure`, `Motion`, `Test`, `Analyze`, `Settings`. The active view is highlighted. User mode shows Test and Analyze only.

**Right, the indicators**, each a short label that expands to its detail when clicked:

| Indicator | Shows | Expands to |
|---|---|---|
| Network | buses up, cycle time, WKC misses (green / amber / red) | per-bus table, Rescan |
| Readiness | Ready / Not ready (what's missing) / Enabled / Moving / Released / Link lost | the checklist state; Enable / Disable (soft release) per joint |
| Messages | count of warnings and faults since last clear, red when a fault is new | the status log, filtered to warnings and faults, with the decoded names for the firmware generation |
| Configuration | the loaded system file name, "[unsaved]" in amber | Load / Save / Save as |
| Power | bus voltage per bus where the firmware reports it, supply floor | per-motor bus voltage and current |
| Position | the selected joint's position from its center | per-joint positions |
| **E-STOP** | the only hard stop | immediate quick stop and OFF on every motor |

The E-STOP stays a button, not an indicator, at the far right, as today.

## 4. Configure view - the checklist

The configuration sidebar lists the order of operations as pages, each with a state mark: grey (not started), amber (in progress / unsaved), green (done), red (needed and missing). A Summary page at the top shows all of them as blocks. Nothing stops you jumping around, but Readiness in the toolbar reflects the marks.

```
Configure
   Summary               every page's state as blocks; the loaded file; what Readiness is waiting for
   Network               interfaces, Connect / Rescan, slave table; simulator switch
   Configuration         pick / load / save the system file; motor ids, names, firmware per motor
   Joints                define joints from motors: name, members, leader, follower delta and phase;
                         skew limit, search force, home speeds, centre tolerance; hold on enable
   Sensors
      Discovery          internal IMUs (per Axon), external devices (VN100, BMI270 ...) and their links
      Mounting           sensor -> joint, frame / orientation
      Calibration        at-rest bias, gravity vector, alignment, with a live readout
   Limits                per motor: velocity, effort, Kp/Kd ceilings, window, current, spring, bus floor
   Gravity and gains     per joint: gravity model (linear ff / rotary torque + zero), saved mode gains,
                         a "measure" helper (hold, read sag, compute)
   Parameters            the drive's own parameters and services by name: read, write, save to flash,
                         mode with its description for the firmware generation; a snapshot/compare
```

QGC's "Firmware" page has an Apollo equivalent one day (flash a release to a drive); until then Configuration shows what each motor runs and Parameters shows what it carries.

## 5. Motion view - define and drive

QGC's Plan is where a mission is authored; Fly is where the vehicle is driven with instruments on screen. AxonDrive merges the two for a single joint, because defining a motion and trying it are one loop on a bench.

```
Motion
   Joint                 which joint the page acts on (a dropdown at the top of the view)
   Profiles              define / check / try / save a profile on the joint; the C-checks as a panel
   Home                  Find Home, Go Home, the calibration by serial
   Manual                jog, generated sine / step / ramp, sweep, Apply / Hold; the command-on-the-wire readout
   Actions               sequence motions across joints with timing (a test without a verdict); run one
```

The live instruments (position, velocity, effort, the IMU trace of the joint) sit in a panel at the right of the Motion view, the way the instrument panel sits over the Fly map.

## 6. Test view - author, run, judge

```
Test
   Run                   the test list, Run / Stop, Progress, the result screen, Test Next DUT (serial prompt)
   Editor                steps and the palette, start times, durations, sync labels (developer)
   Criteria              named pass/fail checks: tracking, settling, worst skew, sensor-derived (peak g,
                         residual vibration, settling from the IMU); a test step references them by name
   Reports               browse, open, compare runs; export
```

A `sensor_check` step is how IMU feedback becomes a verdict: the step names a sensor, a window (the previous step, or a time span) and a criterion; the engine computes the metric from the capture and judges it.

## 7. Analyze view

```
Analyze
   Capture               the Monitor: motors and sensors on one time base, signal picker, record / save
   Logs                  status logs and reports, filtered; the decoded fault and warning history
   Inspector             the raw PDO and SDO traffic for a motor (QGC's MAVLink Inspector)
   Characterize          metrics from a run: tracking, settling, g at the fixture, spectra
   Learn                 joint-level optimisation (gains, feed-forward, profile shapes from measured runs)
   Optimize              system-level: actions across joints, from the same data
   Agent                 the Claude hook: a conversation that can read runs, propose and apply changes
                         through the same APIs the pages use, with every change logged and reversible
```

Learn, Optimize and Agent are the last three items in the order of operations. They sit under Analyze because they consume what Analyze shows, and because their output is a proposal into Configure or Motion, not a direct command.

## 8. Settings view

```
Settings
   General               units (mm / deg), developer vs user mode, theme, language of the reports
   Links                 interface preferences, the simulator, the Atlas backend when it exists
   Data                  where reports, captures and logs go; retention; the DMS upload when it exists
   Safety                soft-release speeds and ramp times, the default skew and centre tolerances
   Help                  version, documentation, the manual
```

## 9. Sub-menus and the sidebar

Each view has a sidebar on its left, a tree: the view's pages as sections, sub-pages indented, the current one highlighted. Clicking a section expands it and opens its first page; Back / Next walk the pages in order, so the wizard flow is still there for a first-time user. The tree collapses to icons on a narrow window, the way QGC's toolbar collapses on a phone.

A page is one thing: a form, a table, or a live panel, with its own Save where a save applies. The long scrolling Move page becomes Profiles, Home and Manual; the Limits page becomes a tab per motor under Configure › Limits; the Connect page splits into Network and Configuration.

## 10. The order of operations as the checklist

| # | Step | Where |
|---|---|---|
| 1 | Connecting to the network | Configure › Network |
| 2 | Loading the system configuration | Configure › Configuration |
| 3 | Coupling motors into joints | Configure › Joints |
| 4 | Discovering sensors | Configure › Sensors › Discovery |
| 5 | Calibrating sensors | Configure › Sensors › Calibration |
| 6 | Actuator and motion limits | Configure › Limits, Gravity and gains |
| 7 | Base actuator motions | Motion › Profiles (on a one-motor joint) |
| 8 | Joint motions | Motion › Profiles (on a coupled joint) |
| 9 | System actions | Motion › Actions |
| 10 | Authoring and running tests | Test |
| 11 | Joint learning and optimisation | Analyze › Learn |
| 12 | System learning and action optimisation | Analyze › Optimize |
| 13 | Application options | Settings |
| 14 | Parameter management | Configure › Parameters |

## 11. What changes in the code

- `Joint` replaces the group dict plus the per-motor home / gains / gravity / manual sets: one object, one file section, one page.
- `Sensor` with a driver interface (internal Axon IMU over the PDO, external over serial / USB), a frame, a calibration record, and `metrics(window)`.
- The runner and the test engine address joints; `coupled_move` disappears, `move` on a joint is coupled when the joint is.
- `Criterion` objects; `sensor_check` and `tracking_check` steps use them.
- A `Station` shell: toolbar with indicators, view selector, per-view sidebar tree, page registry. Pages are classes that register their checklist state.
- The backend seam stays (`AxonMaster` / `SimBackend`), with Atlas as the planned second backend for A3 and HIL.

## 12. Delivery plan

| Release | Contents |
|---|---|
| 0.7.2 (tagged) | the RCM shaker test on the fixture; the baseline |
| 0.8.0 | the Station shell: toolbar, indicators, view selector, sidebar trees; today's pages mapped into Configure / Motion / Test / Analyze / Settings with no behaviour change |
| 0.8.1 | Joints and the joint-addressed Motion and Test; coupled checkboxes gone |
| 0.8.2 | Sensors: internal Axon IMU, one external device, calibration, Capture on one time base, `sensor_check` |
| 0.8.3 | Readiness checklist and Summary; Parameters snapshot / compare; Criteria page |
| 0.9 | Characterize and Learn; the Agent hook |
| 1.0 | Atlas backend; A3 |
