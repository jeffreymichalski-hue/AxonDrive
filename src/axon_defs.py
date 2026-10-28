"""Axon 6.2 EtherCAT definitions used by the master and the GUI.

Everything here was taken from the axon_rotary firmware sources
(interfaces/enums.hpp, interfaces/miso_metadata.hpp, state_machine/cia402_fsm.hpp,
axon_common/drivers/axon_fixed_point.cpp) so the GUI speaks the same dialect
as the firmware.
"""

APPTRONIK_VENDOR_ID = 0x08E9           # SII word 0x08 in data_in_eeprom.cpp
AXON_SLAVE_NAME = "Apptronik"          # SII name string

# CoE object indexes of the generated object lists
IDX_MISO = 0x6000       # TxPDO: slave -> master
IDX_MOSI = 0x7000       # RxPDO: master -> slave
IDX_PARAMS = 0x8001     # g_params
IDX_SERVICES = 0x8002   # g_services
SUB_SERVICE_ACTUATOR_TYPE = 0x02      # services_objectlist.cpp: actuator_type (VISIBLE_STRING)
SUB_SERVICE_HARDWARE_VERSION = 0x07   # services_objectlist.cpp: hardware_version (VISIBLE_STRING)
SUB_SERVICE_FIRMWARE_VERSION = 0x05   # services_objectlist.cpp: firmware_version (VISIBLE_STRING)
SUB_SERVICE_GIT_REVISION = 0x06       # services_objectlist.cpp: git_revision (VISIBLE_STRING)
IDX_RXPDO_MAP = 0x1600
IDX_TXPDO_MAP = 0x1A00

CYCLE_PERIOD_S = 0.0025  # 400 Hz, the rate the Synapse master runs

# --- control modes (interfaces/enums.hpp) -----------------------------------
MODES = {
    "OFF": 0,
    "MOTOR_CURRENT": 1,
    "MOTOR_POSITION": 2,
    "MOTOR_VELOCITY": 3,
    "ACTUATOR_EFFORT": 4,
    "ACTUATOR_IMPEDANCE": 5,
    "ACTUATOR_VELOCITY": 6,
    "CASCADE_POSITION": 11,
}
MODE_NAMES = {v: k for k, v in MODES.items()}

# --- CiA 402 control word commands (cia402_fsm.hpp) --------------------------
CW_DISABLE_VOLTAGE = 0x0000
CW_QUICK_STOP = 0x0002
CW_SHUTDOWN = 0x0006
CW_SWITCH_ON = 0x0007
CW_ENABLE_OPERATION = 0x000F
CW_FAULT_RESET = 0x0080   # 0 -> 1 edge on bit 7

# --- CiA 402 status word bits ------------------------------------------------
SW_READY_TO_SWITCH_ON = 1 << 0
SW_SWITCHED_ON = 1 << 1
SW_OPERATION_ENABLED = 1 << 2
SW_FAULT = 1 << 3
SW_VOLTAGE_ENABLED = 1 << 4
SW_QUICK_STOP = 1 << 5          # 1 = NOT in quick stop
SW_SWITCH_ON_DISABLED = 1 << 6
SW_WARNING = 1 << 7
SW_TARGET_REACHED = 1 << 10
SW_INTERNAL_LIMIT = 1 << 11


def cia402_state_name(sw: int) -> str:
    """Decode the CiA 402 state from the status word low bits (standard mask table)."""
    low = sw & 0x006F
    if (sw & 0x004F) == 0x0000:
        return "not ready to switch on"
    if (sw & 0x004F) == 0x0040:
        return "switch on disabled"
    if low == 0x0021:
        return "ready to switch on"
    if low == 0x0023:
        return "switched on"
    if low == 0x0027:
        return "operation enabled"
    if low == 0x0007:
        return "quick stop active"
    if (sw & 0x004F) == 0x000F:
        return "fault reaction active"
    if (sw & 0x004F) == 0x0008:
        return "fault"
    return "unknown (0x%04X)" % sw


# --- fault / status bit names ------------------------------------------------
FAULT0_BITS = ["GATE_DRIVER", "PHASE_OVERCURRENT", "PHASE_IMBALANCE", "BUS_VOLTAGE", "BOARD_THERMAL",
               "MOTOR_THERMAL", "POSITION", "VELOCITY", "EFFORT", "COMMUTATION_ENCODER",
               "JOINT_ENCODER", "ENCODER_MISMATCH", "NAN", "COMMUTATION_OFFSET",
               "COMMUTATION_INCOMPLETE", "CONFIG_INVALID"]
FAULT1_BITS = ["PHASE_A_OC", "PHASE_B_OC", "PHASE_C_OC", "MOSFET_A_OT", "MOSFET_B_OT", "MOSFET_C_OT",
               "DRIVER_OT", "STO_LOAD_SW_A", "STO_LOAD_SW_B", "STO_TPLD_A", "STO_TPLD_B", "PMIC",
               "WATCHDOG", "ICMU_MOTOR_CRC", "ICMU_OUTPUT_CRC", "HW_TRIP_LATCHED"]
STATUS0_FAULT_PRESENT_BIT = 1 << 8
STATUS0_MOTOR_DISABLED_BIT = 1 << 12
STATUS0_HARDWARE_STO_BIT = 1 << 14     # faults.c update_status0_flags: set while the E-stop input is asserted
# Fault0 bits that stop the motor (faults.c is_fault_reaction_required). The rest are informational:
# POSITION, VELOCITY, JOINT_ENCODER, ENCODER_MISMATCH, COMMUTATION_OFFSET, COMMUTATION_INCOMPLETE,
# PHASE_OVERCURRENT (saturates via the CMPSS trip instead of stopping).
FAULT0_STOPPING_MASK = sum(1 << FAULT0_BITS.index(n) for n in
                           ("GATE_DRIVER", "PHASE_IMBALANCE", "BUS_VOLTAGE", "BOARD_THERMAL", "MOTOR_THERMAL",
                            "EFFORT", "COMMUTATION_ENCODER", "NAN"))
STATUS1_BITS = ["MOTOR_VOLTAGE_SATURATION", "BOARD_THERMAL_SATURATION", "MOTOR_THERMAL_SATURATION", "POSITION_SATURATION",
                "VELOCITY_SATURATION", "EFFORT_SATURATION", "", "", "BUS_VOLTAGE_WARNING", "BOARD_THERMAL_WARNING",
                "MOTOR_THERMAL_WARNING", "POSITION_WARNING", "VELOCITY_WARNING", "EFFORT_WARNING"]
STATUS0_BITS = {7: "WARNING_PRESENT", 8: "FAULT_PRESENT", 9: "LOST_ECAT_COMMS", 10: "TARGET_REACHED",
                11: "INTERNAL_LIMIT", 12: "MOTOR_DISABLED", 13: "TELEMETRY_CLIPPED", 14: "HARDWARE_STO"}


def bits_set(word: int, names) -> list:
    out = []
    if isinstance(names, dict):
        for bit, name in names.items():
            if word & (1 << bit):
                out.append(name)
    else:
        for bit, name in enumerate(names):
            if word & (1 << bit):
                out.append(name)
    return out


# --- slow-comm multiplexer (interfaces/miso_metadata.hpp) --------------------
MUX_IDS = {0: "admt_fault_r", 1: "bus_voltage__fxp_v", 2: "diag__faults_1__x", 3: "diag__mode",
           4: "diag__status_1__x", 5: "diag_drv_faults_x", 6: "diag_drv_stat0_x", 7: "diag_drv_stat1_x",
           8: "driver_temp_max__fxp_c", 9: "motor__core_temp__fxp_c", 10: "motor__temp_observer_est__fxp_c",
           11: "param_checksum"}


def fxp_group_for(field_name: str):
    """Which fixed_point__<group>__shift/step services scale this PDO field.

    Rule derived from axon_fixed_point.cpp:
      name ending in '__fxp'     -> group is the whole name (e.g. motor__effort__a__fxp)
      name containing '__fxp_'   -> group is 'fxp_' + suffix (e.g. ..._fxp_rad -> fxp_rad)
      otherwise                  -> not fixed point
    """
    if isinstance(field_name, (bytes, bytearray)):
        field_name = field_name.decode(errors="replace")
    if field_name.endswith("__fxp"):
        return field_name
    if "__fxp_" in field_name:
        return "fxp_" + field_name.rsplit("__fxp_", 1)[1]
    return None


# --- fallback PDO layouts, from the preprocessed object lists (HW 6.2) --------
# (name, bits, type) in wire order. Used only if the slave's PDO mapping cannot be read.
MISO_LAYOUT_DEBUG = [
    ("A1339_angle", 32, "f"), ("A1339_field_strength_mT", 32, "f"), ("A1339_temp_c", 32, "f"),
    ("driver_fet_temp_A_c", 32, "f"), ("driver_fet_temp_B_c", 32, "f"), ("driver_fet_temp_C_c", 32, "f"),
    ("ecat_miss_count", 32, "u"), ("loop_dt_ns", 32, "u"), ("motor__core_2_temp__c", 32, "f"),
    ("motor__phase_current_A_a", 32, "f"), ("motor__phase_current_B_a", 32, "f"), ("motor__phase_current_C_a", 32, "f"),
    ("motor__position__rad", 32, "f"), ("quad_qposilat", 32, "u"), ("quad_qposlat", 32, "u"),
    ("slow_comms__mux", 32, "u"), ("stepper_position", 32, "f"), ("timestamp__ns", 32, "u"),
    ("timestamp__s", 32, "u"), ("uptime_s", 32, "u"),
    ("A1339_error", 16, "u"), ("A1339_status", 16, "u"), ("A1339_warning", 16, "u"),
    ("actuator__effortDes__fxp", 16, "i"), ("actuator__effort__fxp_nm", 16, "i"),
    ("actuator__position__fxp_rad", 16, "i"), ("actuator__velocity__fxp_radps", 16, "i"),
    ("aps__position__fxp_rad", 16, "i"), ("diag__faults_0__x", 16, "u"), ("diag__ref1p5__v__fxp", 16, "i"),
    ("diag__status_0__x", 16, "u"), ("motor__effortDes__a__fxp", 16, "i"), ("motor__effort__a__fxp", 16, "i"),
    ("motor__position__rad__fxp", 16, "i"), ("motor__velocity__radps__fxp", 16, "i"),
    ("motor__voltage__fxp_v", 16, "i"), ("packet_counter", 16, "u"), ("quad_num_index_event", 16, "u"),
    ("quad_num_wraps", 16, "i"), ("vbus_current__a__fxp", 16, "i"),
]
MOSI_LAYOUT_DEBUG = [
    ("cmd__actuator__position__rad", 32, "f"),
    ("cmd__actuator__effort__fxp_nm", 16, "i"), ("cmd__actuator__velocity__fxp_radps", 16, "i"),
    ("cmd__motor__effort__a__fxp", 16, "i"), ("cmd__motor__position__rad__fxp", 16, "i"),
    ("cmd__motor__velocity__radps__fxp", 16, "i"), ("control_mode", 16, "u"), ("control_word", 16, "u"),
    ("gain__actuator_impedance_kd__fxp_nmsprad", 16, "i"), ("gain__actuator_impedance_kp__fxp_nmprad", 16, "i"),
]
MISO_LAYOUT_PROD = [
    ("slow_comms__mux", 32, "u"), ("actuator__effortDes__fxp", 16, "i"), ("actuator__effort__fxp_nm", 16, "i"),
    ("actuator__position__fxp_rad", 16, "i"), ("actuator__velocity__fxp_radps", 16, "i"),
    ("aps__position__fxp_rad", 16, "i"), ("diag__faults_0__x", 16, "u"), ("diag__status_0__x", 16, "u"),
]
MOSI_LAYOUT_PROD = [
    ("cmd__actuator__position__rad", 32, "f"), ("cmd__actuator__effort__fxp_nm", 16, "i"),
    ("cmd__actuator__velocity__fxp_radps", 16, "i"), ("control_mode", 16, "u"), ("control_word", 16, "u"),
    ("gain__actuator_impedance_kd__fxp_nmsprad", 16, "i"), ("gain__actuator_impedance_kp__fxp_nmprad", 16, "i"),
]
