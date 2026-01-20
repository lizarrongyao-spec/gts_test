""" rz1800 control"""
import os
import sys
from pythonnet import load
from typing import Any, Tuple, Union
from datetime import datetime

load("coreclr")  # load .net core runtime
import clr #pylint: disable=wrong-import-position

clr.AddReference("System")
clr.AddReference("System.IO")
clr.AddReference("System.Runtime")
clr.AddReference("System.Collections")
from System.IO import FileLoadException #pylint: disable=wrong-import-position

# program with class "ExceptionHelper"
from System import Enum #pylint: disable=wrong-import-position

os.environ["path"] += os.pathsep + os.path.join(
  os.getcwd(), "station_drivers", "gts_depends"
)
sys.path.append(os.path.join(os.getcwd(), "station_drivers", "gts_depends"))
# add GTS dll reference
try:
  clr.AddReference("GTS.RZ1800Controller")  # add dll reference
except FileLoadException as flex:
  print(flex.Message)
from GTS.RZ1800Controller.BasicFunc import ExceptionHelper as exhlp #pylint: disable=wrong-import-position

for enm in Enum.GetNames(exhlp.GTS_RESULT):
  print(f"{enm}: {exhlp.GetErrorMessage(Enum.Parse(exhlp.GTS_RESULT, enm))}")

from GTS.RZ1800Controller import Turntable, Switch #pylint: disable=wrong-import-position
# from System.Collections.Generic import List
from GTS.RZ1800Controller import Algorithm as algo #pylint: disable=wrong-import-position

# import global classes
from GTS.RZ1800Controller.BasicFunc import ( #pylint: disable=wrong-import-position
  SignalMode as signal,
  Polarization as plr,
  Link as lnk,
  TRPConfig as trpcfg,
  # TISEISConfig as teiscfg,
  # TISEIRPConfig as tiseirpcfg,
  # EISData as eisdata,
  # PathLossConfig as losscfg,
  # AmpGainConfig as ampcfg,
  Logger as logger,
)

print('--- program with class "Logger" ---')

TYPE = "RZ1800"
log = None


def log_enable(log_dir):
  global log
  log = logger()
  if log_dir is None:
    log_dir = os.path.join(
      os.path.expanduser("~"), "rawdata", datetime.now().strftime("%Y-%m-%d")
    )
    if not os.path.exists(log_dir):
      os.makedirs(log_dir)
  callres = log.SetLogPath(log_dir)
  print(callres)
  callres = log.Enable()


def log_disable():
  print("--- end of demo ---")
  # global log
  # callres = log.Disable()


class TurnTable:
  """Turn table control """
  def __init__(self, turn_table_logger: Any, com: str):
    self.turn_table_logger = turn_table_logger
    self.table = None
    self.com = com

  def connect(self) -> bool:
    self.table = Turntable(TYPE)
    self.table.Connect(self.com)
    callres, connected = self.table.IsConnected()
    self.turn_table_logger.info(f"{callres}, {connected}")
    if connected is False:
      self.turn_table_logger.error("table.Connect is Fail")
      return False
    return True

  def set_reset(self, offset: int) -> bool:
    """
    parameter:
        offset : initial offset of the turntable. PLEASE CONTACT THE
        ADMINISTRATOR TO CONFIRM
        THE VALUE!
    Returns:
        A value of the enumeration type GTS_RESULT .
    """
    callres = self.table.Reset(offset)
    self.turn_table_logger.info(callres)
    if int(callres) != 0:
      raise ValueError("table.Reset is Fail")
    return True

  def set_rotation_speed(self, speed: int) -> bool:
    """
    The turntable could rotate at different speed for the sake of different
    usecases.
    SetSpeed() should be invoked before Rotate() , that is, DO NOT change
    rotation speed during rotating.
        parameter:
            speed : how fast the turntable should rotate. Accepted inputs:
            {5, 10, 20, 30, 40} . The unit
                is °/S .
        Returns:
            A value of the enumeration type GTS_RESULT ..
    """
    callres = self.table.SetSpeed(speed)
    self.turn_table_logger.info(callres)
    if int(callres) != 0:
      raise ValueError("table.SetSpeed is Fail")
    return True

  def get_rotation_speed(self) -> int:
    """
    parameter:
        speed : The current roration speed of the turntable.
        Range: {5, 10, 20, 30, 40} . The unit is
        °/S .
    Returns:
        A value of the enumeration type GTS_RESULT .
    """
    callres, speed = self.table.GetSpeed()
    self.turn_table_logger.info(f"{callres}, {speed}")
    print(f"{callres}, {speed}")
    if int(callres) != 0:
      raise ValueError("table.GetSpeed is Fail")
    return speed

  def set_rotate(self, angle: float, timeout: int) -> bool:
    """
    Control the turntable to rotate to a specified angle (position) within a
    reasonable timeout. Please
    note that the library will estimate the lower bound of the timeout
    internally, therefore, a
    GTS_E_BAD_TIMEOUT error will be reported in case a smaller timeout is
    provided. Estimated
    timeout (in ms ) = The angle difference that the turntable needs to move /
    speed * 1000 + Extra
    time (in ms ) 3000 .
        parameter:
            angle : The angle that the turntable needs to rotate to. Range:
            [0, 360] . That is, the
                turntable will stop at the provided angle.
            timeout : Maximum allowable time to complete the action (in ms ).
        Returns:
            A value of the enumeration type GTS_RESULT .
    """
    callres = self.table.Rotate(angle, timeout)
    self.turn_table_logger.info(f"set TurnTable angle:{angle}°={callres}")
    if int(callres) != 0:
      raise ValueError("table.Rotate is Fail")
    return True

  def get_angle(self) -> float:
    """
    Get the current rotation angle
        Returns:
            A value of the enumeration type GTS_RESULT .
    """
    callres, angle = self.table.GetAngle()
    self.turn_table_logger.info(f"{callres}, {angle}")
    if int(callres) != 0:
      raise ValueError("table.GetAngle is Fail")
    return angle

  def disconnect(self) -> bool:
    callres = self.table.Disconnect()
    self.turn_table_logger.info(callres)
    if int(callres) != 0:
      raise ValueError("table.Disconnect is Fail")
    return True


class SwitchAtt:
  """ Switch control"""
  def __init__(self, switch_logger: Any, com: str):
    self.switch_logger = switch_logger
    self.switch = None
    self.com = com

  def connect(self) -> bool:
    self.switch = Switch(TYPE)
    self.switch.Connect(self.com)
    callres, connected = self.switch.IsConnected()
    self.switch_logger.info(f"{callres}, {connected}")
    if connected is False:
      raise ValueError("switch.Connect is Fail")
    return connected

  def reset(self) -> bool:
    callres = self.switch.Reset()
    self.switch_logger.info(callres)
    if int(callres) != 0:
      raise ValueError("switch.Reset is Fail")
    return True

  def switch_angle_polar(self, angle: float, polar: int, timeout: int) -> bool:
    """
    The antenna's angle and polarization are always set together.
    parameter:
        angle : The angle of the antenna to be used. Range:
        {0, 15, 30, 45, 60, 75, 90, 105, 120,
        135, 150, 165} . The unit is ° .
        polar : The polarization of the antenna to be tested. 0 : Phi ,
        1 : Theta   .
        timeout : Maximum allowable time to complete the action (in ms ).
        The default value of the
        timeout is 2000ms.
    Returns:
        A value of the enumeration type GTS_RESULT .
    """
    polar_enum = Enum.ToObject(plr, polar)
    callres = self.switch.SwitchAngleAndPolar(angle, polar_enum, timeout)
    polar_str = "Phi" if polar == 0 else "Theta"
    self.switch_logger.info(
      f"set SwitchAtt angle:polar={angle}°:{polar_str}={callres}")
    return int(callres) == 0

  def get_angle(self) -> float:
    callres, angle = self.switch.GetAngle()
    self.switch_logger.info(f"{callres}, {angle}")
    if int(callres) != 0:
      raise ValueError("switch.GetAngle is Fail")
    return angle

  def get_polar(self):
    callres, polar = self.switch.GetPolar()
    self.switch_logger.info(f"{callres}, {polar}")
    if int(callres) != 0:
      raise ValueError("switch.GetPolar is Fail")
    return polar

  def set_link(self, link: int) -> bool:
    """
    parameter:
        link : Link to be tested. Generally, the TRP test should choose the
        uplink, and the TIS test
            should choose the downlink. : 0 :UpLink , 1 : DownLink.
    Returns:
        A value of the enumeration type GTS_RESULT .
    """
    link_enum = Enum.ToObject(lnk, link)
    callres = self.switch.SetLink(link_enum)
    self.switch_logger.info(callres)
    if int(callres) != 0:
      raise ValueError("switch.SetLink is Fail")
    return True

  def set_port(self, link: int, port: int) -> bool:
    """
    parameter:
        link : the link to be tested. 0 :UpLink , 1 : DownLink.
        port : port for the specified link. Range: {1, 2, 3, 4} .
    Returns:
        A value of the enumeration type GTS_RESULT .
    """

    link_enum = Enum.ToObject(lnk, link)
    callres = self.switch.SetPort(link_enum, port)
    self.switch_logger.info(callres)
    if int(callres) != 0:
      raise ValueError("switch.SetPort is Fail")
    return True

  def disconnect(self) -> bool:
    callres = self.switch.Disconnect()
    self.switch_logger.info(callres)
    if int(callres) != 0:
      raise ValueError("switch.Disconnect is Fail")
    return True


class Algorithm:
  """TRP algorithm"""
  def __init__(
      self,
      algorithm_logger: Any,
      ul_port: int,
      dl_port: int,
      frequency: int,
      raw_data_path: str,
      loss_path: str,
      external_att_in: float = 0,
  ):
    trp_cfg = trpcfg()
    trp_cfg.signalMode = signal.GPRS
    trp_cfg.ulPort = ul_port
    trp_cfg.dlPort = dl_port
    trp_cfg.frequency = frequency
    # r"C:\kobepang\drivers\GTS\win-x64\rawdata.csv"
    trp_cfg.rawDataPath = raw_data_path
    # r"C:\kobepang\drivers\GTS\win-x64\pathloss.csv"
    trp_cfg.lossPath = loss_path
    # Whether the amplifier selects the bypass link.
    trp_cfg.isBypassed = True
    # The path of the amplifier gain file.
    trp_cfg.amplifierGainPath = ""
    # External input attenuation (in dB).
    trp_cfg.externalAttIn = external_att_in
    self.trp_cfg = trp_cfg
    self.algorithm_logger = algorithm_logger
  def calculate_trp(self) -> Tuple[bool, float]:
    callres, trp = algo.CalculateTRP(self.trp_cfg)
    self.algorithm_logger.info(f"{callres}, {trp}")
    return int(callres) == 0, trp

def setup(config_data: Union[dict, None], logger):
  assert isinstance(config_data, dict)
  state = config_data["state"]
  if not state:
    return None, None

  log_enable(None)
  # turntable

  serial_port = config_data["serial_port"]
  reset_angle = int(config_data["turn_table"]["reset_angle"])
  rotation_speed = int(config_data["turn_table"]["rotation_speed"])

  turn_table = TurnTable(logger, serial_port)
  turn_table.connect()
  turn_table.set_reset(reset_angle)
  turn_table.set_rotation_speed(rotation_speed)
  speed = turn_table.get_rotation_speed()
  logger.info("Turn table speed is set to %d", speed)

  switch = SwitchAtt(logger, serial_port)
  switch.connect()
  switch.reset()
  link = int(config_data["link"])
  port = int(config_data["port"])
  logger.info(f"Link:{link}")
  logger.info(f"Port:{port}")
  switch.set_port(link, port)
  return turn_table, switch
