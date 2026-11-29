# Welcome to AxonDrive Help

*AxonDrive 0.8.103. This help is built from the same guides that are in the documentation folder, so what you read here is what is in them.*

## What AxonDrive is

AxonDrive is a laptop program that talks EtherCAT to Apptronik Axon actuators. With it you connect a bench, read what is on it, set each motor's limits, enable the drives, move them by hand, and run **tests**: fixed sequences of enable, home, move and check steps written in files, so the same test runs the same way every time and leaves a report.

It opens on the **launch screen** (the Apollo picture with a menu). **Test** runs tests in user mode, **Configure** is the engineer's workbench, and the connection state, with a **Connect / Disconnect** button, is shown at the top right at all times. See [The Launch Screen and Windows](10_launch_screen.md).

## How to use this help

- **Contents** (the list on the left) holds the books; open a book to see its chapters, a chapter to see its sections. Click a name to read it.
- **Search** (the box above the contents): type one or more words and press Return, or just keep typing. Every word you type must appear in a topic for it to be listed, and parts of words match (`home` finds Find Home). Put a phrase in quotes, such as `"skew guard"`. Click a result to read it; the words you searched for are highlighted.
- **Links** in the text jump to another topic. **Back** and **Forward** retrace your steps; **Home** returns to this page.
- **F1** anywhere in AxonDrive opens the help at the page you are working on. **Ctrl+F** puts the cursor in the search box, **F3** and **Shift+F3** step through the highlighted words in the topic, and **Esc** clears the search.

## Where to start

| I want to | Read |
|---|---|
| run a test and read the result | [Training, Part 1 - Running Tests](Training_1_User_Mode.md) |
| connect a bench, set limits, define moves, write tests | [Training, Part 2 - Developing Tests](Training_2_Developer_Mode.md) |
| see a quick tour of the screens | [Quick Start](20_quick_start.md) |
| understand the launch screen, the connection banner and the windows | [The Launch Screen and Windows](10_launch_screen.md) |
| see, search or change a configuration value | [AxonDrive Parameter Manager](AxonDrive_Parameter_Manager.md) |
| choose the robot type and its system configuration | [Robots](40_robots.md) |
| write a move or a test file by hand | [Test Writer's Manual](TEST_WRITERS_MANUAL.md) |
| understand the RCM tester test (tm01) | [RCM Test Fixture Script Guide](RCM_Test_Fixture_Script_Guide.md) |
| fix something that is not working | [Troubleshooting](30_troubleshooting.md) |
| find a key or a mouse action | [Keyboard and Mouse](90_shortcuts.md) |
| see what changed in 0.8 and how to test it | [What's New in 0.8 and How to Test It](95_whats_new.md) |
