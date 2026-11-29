# Robots

*The Robots page (the Robots item in the Configure sidebar): the robot's profile. After a connect it identifies the robot from the motors found, loads its system configuration and selects the motors by itself; you can also choose the robot, load any system configuration file and set the motor names here

## 1. What the Robots page is

A **robot type** is a kind of robot AxonDrive supports. Each one has its own **system configurations**: the files in `systems/` that hold the names, limits, home speeds, move defaults and couplings of its motors. The Robots page lists the robot types as cards, and for the one you pick it lists the configurations that belong to it.

The strip at the top shows the **current robot**: the robot the loaded configuration is for, and its file. A card carries a green **Current** mark when it is the current robot. Under the strip is a filter (All, Arm, Walking, Wheelbase) and a note of how many robot types are showing.

## 2. The robot types

| Robot type | Category | Label on the photo |
|---|---|---|
| **Torso Arm** | Arm | |
| **A2 Biped** | Walking | A2 |
| **A2.5 Wheelbase** | Wheelbase | A2.5 |
| **A3** | Walking | A3 |
| **A3 Wheelbase** | Wheelbase | A3 |

Each card shows a **photo** of the robot, the name, and the category with the number of configurations the robot has. The robots look alike, so the type's label (A2, A2.5, A3) is drawn on the photo. The A2 and A2.5 photos are cut from the Apollo studio picture, the A3 is the A3 photo, the Torso Arm is the lab photo cleaned up on a white background, and the A3 Wheelbase is a **mock-up**: the A3's upper body on the A2.5's column and base, until there is a photo of the real robot.

## 3. After a connect: identify, load, select

Press **Connect** at the top right. When the buses have been scanned the **Robots page opens by itself** (in developer mode; in user mode the same setup happens without leaving the Test page). A line under the strip at the top says what was found, for example "Found 3 motors (linear PB320, linear PB320, rotary RB430)", and then:

- **Exactly one saved configuration fits the motors found** (the same number, order, type and part). The robot is **identified**: its card is chosen, the file is loaded and the motors are selected, with no question. The line reads "Identified: Torso Arm - arm_rcm.json." and the status line "arm_rcm.json loaded for the Torso Arm. 3 of 3 motors selected."
- **Several fit.** There is more than one version or make of the robot (or a file for it that no robot type owns). Nothing is loaded; the line lists the files that fit. If they all belong to one robot its card is chosen. Pick one (step 2 below) and press **Apply**, or use **Browse ...**.
- **None fits.** The line says so. Choose the robot, save the build on the bench with **Save as ...** and mark it with **Assign file ...**, or **Browse ...** to use a file.
- **No motor was found.** Check the cables and the power, and press **Connect** again.

## 4. Setting up a robot by hand: choose, load, select

The same two steps, when the automatic setup could not decide or you want a different configuration:

1. **Choose the robot.** Click its card. The panel on the right shows its name and its system configurations.
2. **Choose its system configuration and Apply.** Click one in the list; the panel says **Selected: ... Click 'Apply'** (click the one marked **Current** and nothing is pending; **Discard** drops your choice). **Apply** A message says what will change; confirm it. Apply **loads** the file and then **selects the motors**: every Axon found is ticked and read (the Select page's button, **Select and Read Node Information**), so the robot is ready to use. The status line says what happened, for example "arm_rcm.json loaded for the Torso Arm. 3 of 3 motors selected." The strip at the top then reads "3 motors found, 3 selected".

The **tick under the list**, *Also select the motors*, turns the second half off: Apply then only loads the file; tick it again and Apply to select the motors.

**Assign file ...** is the alternative to the cards: it opens a file dialog (in `systems/`, but any folder works; a file from elsewhere is copied into `systems/`) and marks the file for the robot, so it gets a line in the list and can be applied.

**The EtherCAT interfaces must be connected first**, because a configuration is matched against the motors found. If they do not match, the page says what differs and keeps what you had; nothing is selected. Nothing is written to the drives. The Select item stays in the sidebar for choosing motors by hand.

## 5. The motor names and the system configuration controls

Under the configurations are the robot's profile controls: **Save** and **Save as ...** write the current names, limits, move defaults, home speeds and couplings to the robot's configuration in `systems/`, and the **motors** found have a name box each, taken when you save; a line says where the configuration came from ("3 motor(s): ML_001, ML_002, MR_003  source: arm_rcm.json"), with "[unsaved changes]" in orange while a Save is pending.

## 6. Giving a robot a configuration

A robot with no configuration says so in the list. There are two ways to give it one:

- **Save as ...** saves the configuration that is on the bench now under a name you choose in `systems/`; then **Assign file ...** marks it for the robot.
- **Assign file ...** marks a file that is already in `systems/` and not yet assigned to a robot (for instance an older bench file). Pick it from the list.

**Unassign selected** takes the robot's name out of the selected file again; the file stays in `systems/`.

## 7. How a configuration says which robot it is

A configuration file has an entry `"robot"` next to its version:

```
{
  "version": 1,
  "robot": "torso_arm",
  "motors": [ ... ],
  "couplings": { ... }
}
```

The value is the robot's id: `torso_arm`, `a2_biped`, `a2_5_wheelbase`, `a3` or `a3_wheelbase`. A file without the entry, or with one this version does not know, is **not assigned**. It still loads from the Connection page as before. The ids are stored in files, so they never change even if a robot is renamed.

## 8. Replacing the pictures

The photos are in `images/robots/`: `torso_arm.png`, `a2_biped.png`, `a2_5_wheelbase.png`, `a3.png` and `a3_wheelbase.png`, each 300 x 420 pixels, the robot on a white background. To use another photo put a PNG with the robot's id as its name in that folder (any size; it is scaled to fit and centered, so a portrait picture works best, and it should have a white background). The label (A2, A2.5, A3) is drawn over it by the program, so it is not part of the file. A robot with no photo file gets a line drawing instead.

## 9. Adding or renaming a robot type

Robot types are listed in `src/robots.py` (`ROBOTS`): the id, the name, the category, a one-line summary and the label drawn in the picture. To add one, add a line there and a picture if you have one. To rename one change its name, not its id. Run `python simulation/test_robots.py` afterwards.


## The node table

At the foot of the Robots page is **Select the EtherCAT Device Nodes**: every Axon found, with its tick (SELECT), motor number, name (double-click to rename), coupled group (click to cycle A B C ...), bus and node. **Select and Read Node Information** reads the ticked motors and starts their cyclic exchange; one tab per motor below shows its PDO layout. The Robots page's Apply does the same selection automatically; the table is for doing it by hand. The motor names and the system configuration controls (Load, Browse ..., Save system config, Save as ...) sit in the right column above Apply.

## The fleet

The system configuration also carries the robot IMU's orientation (`imus`, saved from the Sensors page). AxonDrive announces itself on the local network every few seconds (id, type, the configuration loaded, a hash of it), so AxonFleet's **Scan** finds it and **Import new robots** adds it to the fleet without anyone typing an id or copying a key: the fleet hands the key to AxonDrive, which keeps it in `fleet.json` next to its settings. From then on AxonDrive reports what it is doing every 5 s (cycles, enabled drives, E-STOP, link, tests) and the fleet can send it a configuration, which lands in `systems/` and is announced in the Status Log and on this page; load it with **Browse ...**. Nothing is loaded or moved by the fleet itself. Every Status Log line is sent to the fleet as well (its Logs page keeps every session, searchable), and when a test ends its report and the Monitor's recording of every motor go to the fleet's Tests page, where the steps and the signals can be read later from anywhere. `AXONDRIVE_NO_FLEET=1` switches the link off; delete `fleet.json` to re-import.
