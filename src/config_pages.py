"""The Configure window's sidebar: which items it has, which page each one opens, what each section holds, and its search.

It follows QGroundControl's Vehicle Configuration view, a list of setup areas down the left. The order is: Overview, Connection (the old Ports page),
Robots (QGroundControl's Airframe), Select, Motors (Enable and Move), Sensors, Battery, Collision, Failsafes (the Limits page), Failure Injection,
Drive Modes (QGroundControl's Flight Modes), Joystick, Radio, Return & Dock (Return & Land); a divider; then Parameters and Firmware, and AxonDrive's
Test and Monitor. A "Search configuration" box above the list filters it by name, keyword, and the parameters each section holds.

The pages themselves are frames the application builds; the first nine keep their old numbers (PAGE below: Connect, Select, Limits, Enable,
Move, Test, Monitor, Parameters, Robots), the rest are new. Nothing here needs Tk, so it is tested headless (simulation/test_config_pages.py).
"""
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

from . import params as P

# page numbers: the first nine are the pages AxonDrive always had, the rest are the new sections
PAGE: Dict[str, int] = {"connect": 0, "select": 1, "limits": 2, "enable": 3, "move": 4, "test": 5, "monitor": 6, "parameters": 7, "robots": 8,
                        "overview": 9, "battery": 10, "collision": 11, "failure_injection": 12, "drive_modes": 13,
                        "joystick": 14, "radio": 15, "return_dock": 16, "sensors": 17, "firmware": 18, "joint": 19}
PAGE_COUNT = len(PAGE)
USER_PAGES = (PAGE["test"], PAGE["monitor"])                       # what user mode shows
MOTOR_TABS: List[Tuple[str, int]] = []          # Motors and Moves are separate sidebar items now (0.8.30); no tab strip


@dataclass(frozen=True)
class Item:
    id: str
    label: str
    icon: str                       # a name in config_icons.py
    page: int                       # the page it opens
    subtitle: str                   # the line under the page title, as in QGroundControl
    keywords: str = ""              # extra words the search matches
    below: bool = False             # in the group under the divider
    dev_only: bool = True           # False: user mode shows it too
    help: str = ""                  # the help chapter F1 opens (a heading in the Configure guide); "" = none


ITEMS: List[Item] = [
    Item("overview", "Overview", "overview", PAGE["overview"], "A summary of the robot, its configuration and whether it is ready.",
         "summary status ready readiness", help="Overview"),
    Item("connect", "Connection", "ports", PAGE["connect"], "Connect the EtherCAT interfaces that the motors are on.",
         "connect ports ethernet interface nic adapter bus ethercat simulator scan system configuration load save", help="Connection"),
    Item("robots", "Robots", "robots", PAGE["robots"], "Choose the robot type and the system configuration that goes with it.",
         "airframe robot type torso arm biped wheelbase a2 a3 configuration"),
    Item("motors", "Motors", "motors", PAGE["enable"], "Enable and disable the drives, reset faults, set the gains the drives hold with.",
         "enable disable fault reset motor actuator node select tick coupled", help="Motors"),
    Item("moves", "Moves", "move", PAGE["move"], "Define moves (ramp, hold, sine), run them by hand, find and go home.",
         "move jog find home go home ramp sine hold speed limits define", help="Moves"),
    Item("joint", "Joint", "joint", PAGE["joint"], "The joints: which motors act together, their coupling and travel.",
         "joint coupled group skew kinematics travel", help="Joint"),
    Item("sensors", "Sensors", "sensors", PAGE["sensors"], "The IMUs on the boards: live attitude, mount orientation, six-side and gyro calibration, level horizon.",
         "encoder imu a1333 admt4000 bmi270 bmi330 asm330 vn100 position sensor calibration orientation gyro level horizon",
         help="Sensors"),
    Item("battery", "Battery", "battery", PAGE["battery"], "The supply the actuators run from, and the voltage below which a move stops.",
         "power supply voltage bus", help="Battery"),
    Item("collision", "Collision", "collision", PAGE["collision"], "Contact and stall detection, and the travel limits that keep a joint off its stops.",
         "contact stall stop travel window spring force", help="Collision"),
    Item("failsafes", "Failsafes", "failsafes", PAGE["limits"], "The limits that keep a motor safe, enforced in the master every cycle, and the failsafe timing.",
         "limits limit ceiling velocity effort kp kd window current spring travel override apply deadman link loss wkc working counter timeout estop e-stop fault safety",
         help="Failsafes"),
    Item("failure_injection", "Failure Injection", "failure", PAGE["failure_injection"], "Make failures happen on purpose to check the failsafes (simulator only).",
         "fault simulate drop link test failsafe", help="Failure Injection"),
    Item("drive_modes", "Drive Modes", "drive_modes", PAGE["drive_modes"], "The control modes of the actuator and the starting gains each one uses.",
         "mode control impedance kp kd gain stiffness damping", help="Drive Modes"),
    Item("joystick", "Joystick", "joystick", PAGE["joystick"], "Jog joints with a gamepad or joystick.", "gamepad controller jog", help="Joystick"),
    Item("radio", "Radio", "radio", PAGE["radio"], "Remote control inputs. What this page is for is still to be decided.", "remote wireless rc", help="Radio"),
    Item("return_dock", "Return & Dock", "home", PAGE["return_dock"], "How a joint finds, and returns to, its home and dock positions.",
         "home find go dock return center speed", help="Return & Dock"),
    Item("parameters", "Parameters", "parameters", PAGE["parameters"], "Every configuration parameter, with its default and saved value.",
         "parameter settings default saved export import", below=True),
    Item("firmware", "Firmware", "firmware", PAGE["firmware"], "The firmware on each actuator.", "version update flash", below=True, help="Firmware"),
    Item("test", "Test", "test", PAGE["test"], "Run, build and edit tests.", "tests run report dut", below=True, dev_only=False),
    Item("monitor", "Monitor", "monitor", PAGE["monitor"], "The Monitor, in its own window beside this one: the motors' and the IMUs' signals live.", "plot chart signals csv imu track", below=True, dev_only=False),
]
BY_ID: Dict[str, Item] = {i.id: i for i in ITEMS}


def item_for_page(page: int) -> Optional[Item]:
    """The sidebar item a page belongs to. The old Select page (its content is at the foot of the Robots page) belongs to Robots."""
    if page in [p for _, p in MOTOR_TABS]:
        return BY_ID["motors"]
    if page == PAGE["select"]:
        return BY_ID["robots"]
    return next((i for i in ITEMS if i.page == page), None)


def visible(dev: bool) -> List[Item]:
    return [i for i in ITEMS if dev or not i.dev_only]


def subtitle(page: int) -> str:
    it = item_for_page(page)
    return it.subtitle if it else ""


def help_chapter(page: int) -> str:
    it = item_for_page(page)
    return it.help if it else ""


def allowed(page: int, dev: bool) -> bool:
    return 0 <= page < PAGE_COUNT and (dev or page in USER_PAGES)


# ---------------------------------------------------------------------------------------------- the sections built from parameters
@dataclass(frozen=True)
class Section:
    intro: str
    params: Tuple[str, ...] = ()
    planned: Tuple[str, ...] = ()
    coming_soon: bool = False


SECTIONS: Dict[str, Section] = {
    "joint": Section(
        "A joint is the thing that moves: one motor, or several that act together. Coupled motors (the same letter in the node table's COUPLED column) move as "
        "one joint and protect each other; the allowed skew between them and the joint's travel are set here.",
        planned=("a name for each joint", "joint travel limits in joint units (the motors' travel, through the mechanism)", "kinematic sign and ratio per motor",
                 "an order of joints for a robot: the arm from shoulder to wrist")),
    "battery": Section(
        "The bus voltage each actuator reports is checked while it moves. Set the lowest voltage a move may run at: a move fails when the bus sags "
        "below it, which catches supply droop and a bench supply that has gone into current limit. 0 turns the check off.",
        ("LIM_MIN_BUS_V",),
        ("The supply itself: nominal voltage, the current limit of the bench supply or the battery, and a warning level.",
         "A live bus-voltage and current readout.")),
    "collision": Section(
        "Today a joint is kept off its stops by the position window around where it was enabled and by the spring clamp, and Find Home finds a stop "
        "by stall detection with a limited push. These are the settings that do that.",
        ("LIM_POS_WINDOW", "LIM_MAX_SPRING", "HOME_SEARCH_FORCE"),
        ("Contact detection during moves: stop on an effort that was not expected.",
         "Limits between neighbouring joints, so two joints cannot be driven into each other.")),
    "failure_injection": Section(
        "Failure injection makes a failure happen on purpose, so you can watch the failsafes do their job. It will work in the simulator only.",
        (), ("Drop the link.", "Fault a drive.", "Make a drive stop answering.", "Lose a sensor."), True),
    "drive_modes": Section(
        "A drive mode is a control mode of the actuator. The saved Kp and Kd of mode 5 (actuator impedance) are the starting gains that every hold, "
        "Find Home and move uses. The gains of the other modes (7 joint impedance, 8 joint position, 11 cascade position) are kept per motor and "
        "edited on the Move tab of Motors.",
        ("GAIN_KP", "GAIN_KD"),
        ("One table of the modes each actuator generation offers, with the saved gains of each.",
         "Choose which mode a move or a test step uses.")),
    "joystick": Section(
        "Jog a joint with a gamepad or joystick, as QGroundControl's Joystick page does for a vehicle.", (),
        ("Detect and calibrate a gamepad.", "Map its axes to joints, with a dead man button.", "Set the jog speed per joint."), True),
    "radio": Section(
        "Remote control inputs. What this page is for in AxonDrive is still to be decided; QGroundControl uses its page to calibrate a radio.", (),
        ("To be defined.",), True),
    "return_dock": Section(
        "How a joint finds its home and returns to it. Find Home runs the joint to both stops by stall detection and records the center; "
        "Go Home returns to the center. These are the speeds, the feed-forward that holds the load, and the push used to find a stop. "
        "The buttons that run them are on the Move tab of Motors.",
        ("HOME_FAST", "HOME_SLOW", "HOME_SLOW_ZONE", "HOME_CENTER", "HOME_FF", "HOME_SEARCH_FORCE"),
        ("A dock position, separate from the center, and a button to go to it.",)),
    "sensors": Section(
        "The position sensors on each actuator, from the specification of its part number. IMUs are not shown here yet.", (),
        ("The IMU on each Axon controller (BMI270): orientation, calibration and a live view.",
         "Encoder calibration status and the stops and center recorded for each unit.")),
    "firmware": Section(
        "The firmware on each actuator.", (),
        ("Show each Axon's firmware and hardware version, read from the drive.", "Update the firmware from a file."), True),
}

# parameters that belong to a sidebar item without being listed in a section
_GROUP_ITEM = {"Limits": "failsafes", "Manual": "motors", "Mechanics": "failsafes", "Control": "drive_modes", "Home": "return_dock",
               "Safety": "failsafes"}


def item_for_param(name: str) -> Optional[str]:
    """The sidebar item that holds a parameter: the section that lists it, else the item of its group."""
    for iid, sec in SECTIONS.items():
        if name in sec.params:
            return iid
    d = P.DEFS.get(name)
    return _GROUP_ITEM.get(d.group) if d else None


def search(query: str, dev: bool = True) -> List[Item]:
    """The sidebar items that match every word of the query: in the item's name, keywords or subtitle, in the explanation of the section,
    or in the name and explanation of a parameter that item holds. Order is the sidebar's. An empty query matches everything."""
    words = [w for w in query.lower().split() if w]
    items = visible(dev)
    if not words:
        return items
    hay: Dict[str, str] = {i.id: " ".join((i.label, i.keywords, i.subtitle)).lower() for i in items}
    for iid, sec in SECTIONS.items():
        if iid in hay:
            hay[iid] += " " + sec.intro.lower() + " " + " ".join(sec.planned).lower()
    for d in P.PARAMS:
        iid = item_for_param(d.name)
        if iid in hay:
            hay[iid] += " " + d.name.lower() + " " + d.short.lower() + " " + d.group.lower()
    return [i for i in items if all(w in hay[i.id] for w in words)]
