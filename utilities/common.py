""" This file is from p25, used to build name"""
from functools import wraps
import logging
import time
from typing import Dict


# pylint disable=broad-except
def catch_error(func):
  """Catches the error to form test paln method and Surppress it.

  For some reason,there is a error raise from the driver.Howwver,wo dont
  hope mars receive the error to block the whole test. Instead the error
  messages woule be reported as the test result. Then we can collect the
  data(impact range,frequency) to identify the root cause of the problem.
  if allowed, we can use a retry to cover the problem .
  """

  @wraps(func)
  def decorated_func(*args, **kwargs):
    test_data = args[1]
    target_logger = test_data.logger
    try:
      result = func(*args, **kwargs)
    except OSError as er:
      result = str(er)
      target_logger.exception(er)
    return result

  return decorated_func


def retry(logger: logging.Logger, max_retries=3, delay=1,
          exceptions=(Exception,)):
  def decorator(func):
    @wraps(func)
    def wrapper(*args, **kwargs):
      retries = 0
      result = None
      while retries < max_retries:
        try:
          result = func(*args, **kwargs)
          res = result.get("result", False)
          if res:
            return result
          else:
            retries += 1
            logger.error(
              f"handler failed, retrying {retries}/{max_retries}..."
            )
            if retries < max_retries:
              time.sleep(delay)
        except exceptions as e:
          retries += 1
          logger.error(f"Exception: {e}, retrying {retries}/{max_retries}...")
          time.sleep(delay)
      logger.error(
        f"Failed after {max_retries} retries, returning default value: {result}"
      )
      return result

    return wrapper

  return decorator


def build_angle_list(turn_angle_setting: dict):
  start = turn_angle_setting["start"]
  stop = turn_angle_setting["stop"]
  step = turn_angle_setting["step"]
  is_contain_start = turn_angle_setting["is_contain_start"]
  angle_list = list(range(start, stop, step))
  return angle_list, is_contain_start


# def build_phi_angle_list(turn_angle_setting: dict) -> tuple[list, bool]:
#     start = turn_angle_setting["start"]
#     stop = turn_angle_setting["stop"]
#     step = turn_angle_setting["step"]
#     phi_is_contain_start = turn_angle_setting["is_contain_start"]
#     phi_angle_list = list(range(start, stop, step))
#     return phi_angle_list, phi_is_contain_start


def build_meas_info_full_key_name(
    polar: int,
    prefix_full_meas_name: str,
    phi_angle: int,
    theta_angle: int,
    meas_name: str,
):
  """
  Args:
      polar: 0 or 1
      prefix_full_meas_name: str
      phi_angle: int
      theta_angle: int
      meas_name: str
  """
  key_name = build_meas_info_key_name(
    meas_name=meas_name, polar=polar, phi_angle=phi_angle,
    theta_angle=theta_angle
  )
  full_meas_name = f"{prefix_full_meas_name}_{key_name}"
  return full_meas_name, key_name


def build_meas_info_key_name(
    meas_name: str, polar: int, phi_angle: int, theta_angle: int
):
  if polar == 0:
    name = "Polar_Phi"
  else:
    name = "Polar_Theta"
  if "carrier_to_noise_ratio_db_hz" in meas_name:
    meas_name = "CNo"
  key_name = f"Phi@{phi_angle}_Theta:{name}@{theta_angle}_{meas_name}"
  return key_name


def build_meas_info_name(args, phi_angle: int, theta_angle: int,
                         polar: int) -> str:
  meas_info_name = ""
  if args.is_tx_being_measured:
    for meas_name in args.tx_measurement_names:
      key_name = build_meas_info_key_name(
        meas_name=meas_name,
        polar=polar,
        phi_angle=phi_angle,
        theta_angle=theta_angle,
      )
      if meas_name in ["tx_power_dbm", "tx_max_txp_avg_dbm"]:
        meas_info_name = key_name
        break
  # if args.is_rx_config_required:
  if args.is_rx_being_measured:
    for meas_name in args.rx_measurement_names:
      key_name = build_meas_info_key_name(
        meas_name=meas_name,
        polar=polar,
        phi_angle=phi_angle,
        theta_angle=theta_angle,
      )
      if meas_name == "rx_power_dbm":
        meas_info_name = key_name
        break
  return meas_info_name


def build_meas_info_names(
    args, phi_angle: int, theta_angle: int, polar: int
) -> Dict[str, str]:
  meas_dict = {}
  if args.is_tx_being_measured:
    for meas_name in args.tx_measurement_names:
      key_name = build_meas_info_key_name(
        meas_name=meas_name,
        polar=polar,
        phi_angle=phi_angle,
        theta_angle=theta_angle,
      )
      meas_dict[meas_name] = key_name
  if args.is_rx_config_required:
    for meas_name in args.rx_measurement_names:
      key_name = build_meas_info_key_name(
        meas_name=meas_name,
        polar=polar,
        phi_angle=phi_angle,
        theta_angle=theta_angle,
      )
      meas_dict[meas_name] = key_name
  return meas_dict
