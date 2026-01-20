"""This file is from p25, used to control GTS chamber test process"""
import os
import time
import pandas as pd
from typing import Dict, Any
from mars import conf
# from station_drivers.uwb.defines import UwbUciActionType as ActionType
# from station_drivers.uwb.defines import UwbUciRangingRole as RangingRole
# from station_drivers.uwb.defines import UWBMeasurement
from station_drivers.rz1800 import TurnTable, SwitchAtt
import station_drivers.rz1800 as rz1800
from cte_test.common.lib.toolkit.rf import defines as rf_def
from cte_test.common.lib.toolkit.rf.lte import defines as lte_def
from cte_test.common.lib.toolkit.rf.nr5g_sub6 import defines as nr5g_sub6_def
from cte_test.common.lib.toolkit.rf.nb_iot import defines as nb_iot_def
from cte_test.common.lib.toolkit.rf.gnss import defines as gnss_def
from cte_test.common.equipment.rf.rns.cmw100.measure import MeasureFunction
from cte_test.common.equipment.base_rf import base_rf_equipment as base_rf_equip
from utilities import rf_path_map, common
from utilities.defines import switch_define_map
from utilities import toolkits
import station_build_lib
from datetime import datetime
from station_build_lib import rf_builder

LS_NS = 29.9702547  # Speed of Light in air value (cm/ns)
RCTU = 0.01565  # Ranging Counter Time Unit (0.01565ns = 15.65ps)
TRIM_LINEAR_REGRESSION_SLOPE = 0.045


class RfBase:
  """ Rf test basic functions"""
  dataframe = None
  min_diff_row = None

  def __init__(self):
    if RfBase.dataframe is None:
      pathloss = os.path.join(
        os.getcwd(), station_build_lib.rz1800_path_loss_file
      )
      RfBase.dataframe = pd.read_csv(pathloss).dropna(axis=1, how="all")

  @classmethod
  def build_csv_dir(cls, test_data, args):
    csv_dir = test_data.state.get("build_csv_dir", None)
    if csv_dir is None:
      dir_name = (f"{test_data.async_dut_index}_{test_data.dut_sn}_"
                  f"{test_data.start_time}")
      csv_dir = os.path.join(
        os.path.expanduser("~"),
        "rawdata",
        datetime.now().strftime("%Y-%m-%d"),
        dir_name,
      )
      test_data.state["build_csv_dir"] = csv_dir

    csv_path = os.path.join(csv_dir, test_data.phase_name)
    if not os.path.exists(csv_path):
      os.makedirs(csv_path, exist_ok=True)
    return csv_path

  @classmethod
  def reset_angle(cls) -> int:
    return int(
      station_build_lib.config_yaml_dict["rz1800"]["turn_table"]["reset_angle"]
    )

  @classmethod
  def rotation_speed(cls) -> int:
    return int(
      station_build_lib.config_yaml_dict["rz1800"]["turn_table"][
        "rotation_speed"]
    )

  @classmethod
  def switch_turn_angle_setting(cls) -> Dict[str, str]:
    return station_build_lib.config_yaml_dict["rz1800"]["switch"][
      "turn_angle_setting"
    ]

  @classmethod
  def turntable_turn_angle_setting(cls) -> Dict[str, str]:
    return station_build_lib.config_yaml_dict["rz1800"]["turn_table"][
      "turn_angle_setting"
    ]

  @classmethod
  def get_link_and_port(cls) -> tuple[int, int]:
    config_data = station_build_lib.config_yaml_dict["rz1800"]
    link = config_data["link"]
    port = config_data["port"]
    return link, port

  @classmethod
  def rz1800_state(cls) -> bool:
    return station_build_lib.config_yaml_dict["rz1800"]["state"]

  @classmethod
  def rz1800_switch_config(cls, test_data):
    if not cls.rz1800_state():
      return
    # init rz1800
    turn_table = test_data.state["rz1800_turntable"]
    turn_table.set_reset(cls.reset_angle())
    switch = test_data.state["rz1800_switch"]
    switch.reset()
    link, port = cls.get_link_and_port()
    switch.set_port(link, port)

  @classmethod
  def rf_generator_config(
      cls, rf_equip: base_rf_equip.RfEquipment, args,
      rf_connector_map_query_kwargs,
      rx_sync: bool = False
  ):
    """Configure the test equipment RF generator.

    Args:
      test_data:  Test data which describes testing such as the station test
        fixture slot.
      rf_equip:  RF equipment driver object.
      args:  Cellular arguments to configure.
      rx_sync:  Set to True if this config is for Rx sync so use the
        rx_sync_power_dbm for the RF generator output power level.  Otherwise,
        if False, then the normal rx_power_dbm will be used.
    """
    # if not args.is_rx_downlink_signal_on:
    if not args.is_rx_meas_on:
      rf_equip.gprf.rfgen.turn_off()
      rf_equip.gprf.config(except_on_error=True)
      return

    # if args.technology == rf_def.Technology.WIFI:
    #     rf_ports = rf_path_map.RfPathHelper.query_rf_ports(
    #         test_data=test_data,
    #         technology=args.technology,
    #         band=args.band_name,
    #         station_rf_path_scheme=args.station_rf_path_scheme,
    #         rx_rf_paths=args.rx_rf_paths,
    #     )
    # else:
    #     rf_ports = rf_path_map.RfPathHelper.get_rf_ports(
    #         test_data=test_data,
    #         technology=args.technology,
    #         band=args.band_name,
    #         rf_paths=args.rx_rf_paths,
    #         station_rf_path_scheme=args.station_rf_path_scheme,
    #     )
    # rf_equip.gprf.rfgen.set_rf_port(rf_ports[0])

    tx_rf_connector_map_table = \
      rf_builder.rf_connector_map_manager.query_table(
        **rf_connector_map_query_kwargs
      )

    instrument_connector_list = list(
      tx_rf_connector_map_table["instrument_connector"].unique()
    )

    if len(instrument_connector_list) != 1:
      raise ValueError(f"Config rf_analyzer error, instrument_connector should "
                       f"be unique but get {instrument_connector_list}")

    instrument_connector = instrument_connector_list[0]
    rf_equip.gprf.rfgen.set_rf_port(instrument_connector)

    waveform_info = args.dl_waveform_info
    rf_equip.gprf.rfgen.set_frequency(
      args.dl_frequency_hz + waveform_info["freq_offset_hz"]
    )

    if rx_sync:
      rf_equip.gprf.rfgen.set_power(power_dbm=args.rx_sync_power_dbm)
    else:
      rf_equip.gprf.rfgen.set_power(power_dbm=args.rx_power_dbm)

    rf_equip.gprf.rfgen.set_external_attenuation(args.external_attenuation)
    rf_equip.gprf.rfgen.set_waveform(
      is_cw=bool(args.rx_waveform == "CW"),
      waveform_file=waveform_info["file_path"],
    )
    rf_equip.gprf.rfgen.turn_on()
    rf_equip.gprf.config(except_on_error=True)

  @classmethod
  def gts_test(
      cls, test_data, args, rf_equip: Any, log_dir_path: str
  ) -> Dict[str, Any]:
    """gts_test function is used to run the GTS test for the LTE technology."""
    # test_logger = toolkits.get_test_loggers(test_data)
    meas_info_list = {}
    # init rz1800
    rz1800.log_enable(log_dir_path)
    rz1800_state = cls.rz1800_state()
    if rz1800_state:
      turn_table = test_data.state["rz1800_turntable"]
      assert isinstance(turn_table, TurnTable)
      switch = test_data.state["rz1800_switch"]
      assert isinstance(switch, SwitchAtt)
    else:
      turn_table = None
      switch = None

    # Theta (vertical) polarization
    turn_angle_setting = cls.switch_turn_angle_setting()
    theta_angle_list, theta_is_contain_start = common.build_angle_list(
      turn_angle_setting
    )

    # Phi (horizontal) polarization
    turn_angle_setting = cls.turntable_turn_angle_setting()
    phi_angle_list, phi_is_contain_start = common.build_angle_list(
      turn_angle_setting
    )

    results = []
    for phi_angle in phi_angle_list:
      if phi_is_contain_start is False and phi_angle == 0:
        continue
      if rz1800_state:
        turn_table.set_rotate(angle=phi_angle, timeout=25000)
      phi_powers = []
      theta_powers = []
      for theta_angle in theta_angle_list:
        if theta_is_contain_start is False and theta_angle == 0:
          continue
        for polar_location in [0, 1]:
          if rz1800_state:
            switch.switch_angle_polar(
              theta_angle, polar_location, timeout=20000
            )

          measure_power, meas_info_name = cls.rf_measure(
            test_data,
            args=args,
            rf_equip=rf_equip,
            phi_angle=phi_angle,
            theta_angle=theta_angle,
            polar_location=polar_location,
          )
          # create measurement info
          if args.technology == rf_def.Technology.GNSS:
            dl_frequency = args.dl_frequency
            loss = cls.get_rf_loss_from_chamber_loss(
              dl_frequency, theta_angle, polar_location
            )
            if loss is None:
              loss = args.external_attenuation
            meas_info_list[meas_info_name] = round(measure_power + loss, 2)
          else:
            meas_info_list[meas_info_name] = measure_power
          if polar_location == 0:
            phi_powers.append(measure_power)
          else:
            theta_powers.append(measure_power)
      results.append(
        {
          "turn_angle": phi_angle,
          "phi_powers": phi_powers,
          "theta_powers": theta_powers,
        }
      )

    meas_info_list = cls.calculate_trp(
      test_data,
      args,
      log_dir_path,
      theta_is_contain_start,
      results,
      meas_info_list,
      theta_angle_list,
      is_tof=False,
    )
    rz1800.log_disable()
    return meas_info_list
 
  @classmethod
  def calculate_trp(
      cls,
      test_data,
      args,
      log_dir_path: str,
      theta_is_contain_start,
      results,
      meas_info_list,
      theta_angle_list,
      is_tof=False,
  ) -> Dict[str, Any]:
    theta_data = []
    phi_data = []
    polars_data = []
    power_data = []
    if theta_is_contain_start is False:
      theta_angle_list = theta_angle_list[1:]
    for i in range(len(results)):
      item = results[i]
      assert isinstance(item, dict)
      turn_angle = item.get("turn_angle")
      phi_power = item.get("phi_powers")
      theta_power = item.get("theta_powers")
      # columns = ["Theta", "Phi", "Polar", "Power"]
      for j in range(len(theta_angle_list)):
        theta_data.append(theta_angle_list[j])
        theta_data.append(theta_angle_list[j])
        phi_data.append(turn_angle)
        phi_data.append(turn_angle)
        polars_data.append("Phi")
        polars_data.append("Theta")
        power_data.append(phi_power[j])
        power_data.append(theta_power[j])
    data = {
      "Theta": theta_data,
      "Phi": phi_data,
      "Polar": polars_data,
      "Power": power_data,
    }
    df = pd.DataFrame(data)
    if is_tof:
      csv_path = os.path.join(
        log_dir_path, f"rawdata_tof_{args.ul_frequency_hz}.csv"
      )
    else:
      csv_path = os.path.join(
        log_dir_path, f"rawdata_{args.ul_frequency_hz}.csv"
      )

    df.to_csv(csv_path, index=False)
    if not os.path.exists(csv_path):
      raise OSError(
        f"rawdata_{args.ul_frequency_hz}.csv is not exist")

    test_logger = toolkits.get_test_loggers(test_data)
    if is_tof:
      loss_path = station_build_lib.config_yaml_dict["rz1800"][
        "path_loss_file_tof"
      ]
    else:
      loss_path = station_build_lib.config_yaml_dict["rz1800"]["path_loss_file"]
    _, port = cls.get_link_and_port()
    algo = rz1800.Algorithm(
      algorithm_logger=test_logger,
      ul_port=port,
      dl_port=port,
      frequency=args.ul_frequency_mhz,
      raw_data_path=csv_path,
      loss_path=loss_path,
      external_att_in=0,
    )
    _, trp = algo.calculate_trp()
    test_data.logger.info(f"TRP:{trp}")
    if is_tof:
      meas_info_list["TRP_TOF"] = round(trp, 2)
    else:
      meas_info_list["TRP"] = round(trp, 2)
    return meas_info_list

  @classmethod
  def gts_uwb_cal_path_delay(
      cls, test_data, args, method_params, log_dir_path: str
  ) -> Dict[str, Any]:
    """gts_test function is used to run the GTS test for the UWB technology."""
    dut_driver = test_data.state["slsi"]
    dut_driver.logger.info("TestBegin	" + ("=" * 100))
    dut_driver.logger.info(
      f"TestBegin	Starting test {test_data.phase_name}..."
    )

    meas_info_list = {}
    # init rz1800
    rz1800.log_enable(log_dir_path)
    rz1800_state = cls.rz1800_state()
    if rz1800_state:
      turn_table = test_data.state["rz1800_turntable"]
      assert isinstance(turn_table, TurnTable)
      switch = test_data.state["rz1800_switch"]
      assert isinstance(switch, SwitchAtt)
    else:
      turn_table = None
      switch = None

    # Theta (vertical) polarization
    turn_angle_setting = cls.switch_turn_angle_setting()
    theta_angle_list, theta_is_contain_start = common.build_angle_list(
      turn_angle_setting
    )

    # Phi (horizontal) polarization
    turn_angle_setting = cls.turntable_turn_angle_setting()
    phi_angle_list, phi_is_contain_start = common.build_angle_list(
      turn_angle_setting
    )

    for phi_angle in phi_angle_list:
      if phi_is_contain_start is False and phi_angle == 0:
        continue
      if rz1800_state:
        turn_table.set_rotate(angle=phi_angle, timeout=25000)
      for theta_angle in theta_angle_list:
        if theta_is_contain_start is False and theta_angle == 0:
          continue
        for polar_location in [0, 1]:
          if rz1800_state:
            switch.switch_angle_polar(
              theta_angle, polar_location, timeout=20000
            )
          delay_ms_before_meas = method_params.get("delay_ms_before_meas", 0)
          if delay_ms_before_meas > 0:
            dut_driver.logger.info(
              "Delaying %d ms before starting measurements",
              delay_ms_before_meas,
            )
            time.sleep(delay_ms_before_meas / 1000)

          meas_info_names = common.build_meas_info_names(
            args, phi_angle, theta_angle, polar_location
          )
          channel = int(method_params["channel"])
          using_frequency = cls.uwb_get_frequency(channel)
          path_id = cls.uwb_get_path_id(
            method_params["tx_asdiv_path"], method_params["rx_path"]
          )
          path_manager = rf_path_map.RfPathHelper.get_rf_path_manager(
            test_data
          )
          polar_switch = switch_define_map.get(
            f"{theta_angle}-{polar_location}", "0H"
          )
          path_selector = path_manager.create_path_selector(
            dut_tx_path=method_params["tx_asdiv_path"],
            uwb_path_id=path_id,
            technology=rf_def.Technology.UWB.name,
            angle=str(phi_angle),
            polar=polar_switch,
          )
          target_path = path_manager.select_path_by_path_selector(
            path_selector
          )

          delay = None
          if target_path.cal_series.delay is not None:
            delay = target_path.cal_series.delay.get(using_frequency)

          dut_results = RfBase._uwb_ranging(
            test_data,
            method_params,
            delay=delay,
          )

          if (
              dut_results["tof"] != -9999
              and dut_results["stdev_tof"] != -9999
          ):
            path_delay = round(dut_results["tof"] + delay, 4)
            dut_results["path_delay"] = path_delay
            path_manager = rf_path_map.RfPathHelper.get_rf_path_manager(
              test_data
            )
            path_manager.add_delay(
              path_data_index=target_path,
              center_freq=using_frequency,
              delay_value=path_delay,
            )

          # Update the measurement results with the measurement info names
          for meas_name in args.tx_measurement_names:
            cls.update_dut_results(dut_results, meas_info_names, meas_name)
          meas_info_list.update(dut_results)
    rz1800.log_disable()
    return meas_info_list

  @classmethod
  def get_path_delay(
      cls, test_data, method_params, phi_angle, theta_angle, direction
  ):
    channel = int(method_params["channel"])
    using_frequency = cls.uwb_get_frequency(channel)
    path_id = cls.uwb_get_path_id(
      method_params["tx_asdiv_path"], method_params["rx_path"]
    )
    path_manager = rf_path_map.RfPathHelper.get_rf_path_manager(test_data)
    polar_switch = switch_define_map.get(f"{theta_angle}-{direction}", "0H")
    path_selector = path_manager.create_path_selector(
      dut_tx_path=method_params["tx_asdiv_path"],
      uwb_path_id=path_id,
      technology=rf_def.Technology.UWB.name,
      angle=str(phi_angle),
      polar=polar_switch,
    )
    target_path = path_manager.select_path_by_path_selector(path_selector)

    delay = None
    if target_path.cal_series.delay is not None:
      delay = target_path.cal_series.delay.get(using_frequency)
    return delay

  @classmethod
  def _get_cal_key(cls, function_name, method_params):
    # cal_key example: delay_ch9_TX1_RX1
    param = []
    param.append(function_name)
    param.append("ch" + str(method_params["channel"]))
    param.append(method_params["tx_asdiv_path"])
    rx_path = method_params["rx_path"]
    if rx_path is not None:
      sub_rx_path = rx_path.split(",")
      for path in sub_rx_path:
        param.append(path)
    key = "_".join(param)

    return key

  @classmethod
  def uwb_ranging_cal_offset_xtal_trim(
      cls, test_data, method_params, phi_angle, theta_angle, direction
  ) -> Dict[str, Any]:
    result = {}
    default_packet_number = method_params["packet_number"]
    test_logger = toolkits.get_test_loggers(test_data)
    test_logger.info(
      f"default packet number from test plan is {default_packet_number}"
    )
    try:
      method_params["channel"] = int(method_params["channel"])
      method_params["test_mode"] = "cal_tof_offset_xtal_trim"
      method_params = cls._apply_cal_results(test_data, method_params)
      cal_xtal = method_params["xtal_trim"] = 1000
      dut_params = conf.dut
      if (
          "xtal_idx" in dut_params[dut_params["using"]]
          and dut_params[dut_params["using"]]["xtal_idx"] != ""
      ):
        cal_xtal = method_params["xtal_trim"] = int(
          dut_params[dut_params["using"]]["xtal_idx"]
        )

      result = cls.uwb_ranging_cal_offset(
        test_data, method_params, phi_angle, theta_angle, direction
      )
      cfo = result["rtb_tof_freq_err"]  # b/364985217
      result["cal_tx_xtal_meas_init"] = cfo
      test_logger.info(
        f"first round of pkt_number is {result['pkt_count_tof']}"
      )
      if cfo != -999:
        test_logger.info(
          f"cal_tx_xtal: xtal={cal_xtal}, CFO={cfo}ppm"
        )
        if abs(cfo) >= 0.5:
          #  here use the cfo report from DUT side, need negates it to make
          #  it same as EVK report cfo
          cal_xtal = int(cfo / TRIM_LINEAR_REGRESSION_SLOPE + cal_xtal)

          # Re-run xtal trim cal, second run will go with less packet_num
          # option 1: if xtal_meas_init > +-5ppm will do second xtal_trim?
          # option 2: implement to all devices
          method_params["xtal_trim"] = cal_xtal
          method_params["packet_number"] = 20
          second_result = cls.uwb_ranging_cal_offset(
            test_data,
            method_params,
            phi_angle=phi_angle,
            theta_angle=theta_angle,
            direction=direction,
          )

          second_cfo = second_result["rtb_tof_freq_err"]
          test_logger.info(
            f"second round of pkt_number is {second_result['pkt_count_tof']}"
          )

          if second_cfo != -999:
            test_logger.info(
              f"cal_tx_xtal_second_run: xtal={cal_xtal}, CFO={second_cfo}ppm"
            )
            #  here use the cfo report from DUT side, need negates it to
            #  make it same as EVK report cfo
            cal_xtal = int(
              second_cfo / TRIM_LINEAR_REGRESSION_SLOPE + cal_xtal
            )

        result["cal_xtal_trim"] = cal_xtal
        cls.uwb_write_cal_to_device(test_data, "xtal_trim", cal_xtal)
      else:
        result["cal_xtal_trim"] = -999
        test_logger.info(
          "uwb_ranging_cal_offset_xtal_trim got -999 tof result!"
        )
    except ValueError as error:
      error_message = "uwb_ranging_cal_offset_xtal_trim exception: " + str(
        error)
      test_logger.info("uwb_ranging_cal_offset_xtal_trim", error_message)

    finally:
      if method_params["packet_number"] is not None:
        method_params["packet_number"] = default_packet_number

    return result

  @classmethod
  def uwb_ranging_cal_offset_triangle(
      cls, test_data, method_params, phi_angle, theta_angle, direction
  ) -> Dict[str, Any]:
    result = {}
    try:
      method_params["channel"] = int(method_params["channel"])
      dut_driver = test_data.state["slsi"]
      rtb_driver = test_data.state["rtb_slsi"]
      rtb_2_driver = test_data.state["rtb_2_slsi"]

      if (
          "test_mode" not in method_params
      ):  # cal_tof_offset_xtal_trim will first define "test_mode"
        method_params["test_mode"] = "cal_tof_offset_triangle"
      method_params = RfBase._apply_cal_results(test_data, method_params)

      if "delta1" in test_data.phase_name:  # EVK1 to EVK2
        first_driver = rtb_driver
        second_driver = rtb_2_driver
        first_params = conf.rtb
        second_params = conf.rtb_2
      elif "delta2" in test_data.phase_name:  # DUT to EVK1
        first_driver = dut_driver
        second_driver = rtb_driver
        first_params = conf.dut
        second_params = conf.rtb
      elif "delta3" in test_data.phase_name:  # DUT to EVK2
        first_driver = dut_driver
        second_driver = rtb_2_driver
        first_params = conf.dut
        second_params = conf.rtb_2
      else:
        raise ValueError("Setting not support in triangle test!")

      test_data.state["first_driver"] = first_driver
      test_data.state["second_driver"] = second_driver

      # run ranging test and get measure result
      result = cls._uwb_ranging_triangle(
        test_data,
        method_params,
        first_driver,
        second_driver,
        first_params,
        second_params,
        phi_angle,
        theta_angle,
        direction,
      )

      result["cal_tof_offset"] = "FFFF"

    except ValueError as error:
      error_message = "uwb_ranging_cal_offset exception: " + str(error)
      test_data.logger.info("uwb_ranging_cal_offset", error_message)

    return result

  @classmethod
  def _apply_cal_results(cls, test_data, method_params):
    # in xtal_trim, use default start trim value
    if method_params["test_mode"] != "cal_tof_offset_xtal_trim":
      cal_value_hex = RfBase.uwb_read_cal_from_device(test_data, "xtal_trim")
      if cal_value_hex is not None:
        method_params["xtal_trim"] = int(cal_value_hex)

    # delay info from persist in verification test
    if (
        method_params["test_mode"] != "cal_tof_offset"
        and method_params["test_mode"] != "cal_tof_offset_xtal_trim"
        and method_params["test_mode"] != "cal_tof_offset_triangle"
    ):
      dut_delay_cal = RfBase.uwb_read_all_delay_cal_from_device(test_data)
      method_params["ant_delay"] = dut_delay_cal
    # delay info from yaml in delay calibration test
    else:
      method_params["ant_delay"] = cls._get_golden_delay_from_yaml(test_data)

    return method_params

  @classmethod
  def uwb_read_cal_from_device(cls, test_data, key):
    value = None
    all_values = {}

    try:
      # acquire dut handle
      dut = test_data.state["dut"]
      # sw version
      response = dut.shell("cat /mnt/vendor/persist/uwb/uwb.cal")

      if "No such file" in str(response):
        raise ValueError("The persist file does not exist")
      else:
        items = response.stdout.strip().split("\n")
        for item in items:
          tokens = item.split(",")
          tokens = [x for x in tokens if x != ""]
          all_values[tokens[0].strip()] = tokens[1].strip()

          if key == tokens[0].strip():
            value = tokens[1].strip()
            break
    except ValueError as error:
      test_data.logger.error(f"uwb_read_cal_to_device error:  {error}")

    return value

  @classmethod
  def uwb_read_all_delay_cal_from_device(cls, test_data):
    value = None
    all_delay_values = {}

    try:
      # acquire dut handle
      dut = test_data.state["dut"]
      # get UWB persist values
      response = dut.shell("cat /mnt/vendor/persist/uwb/uwb.cal")

      if "No such file" in str(response):
        raise ValueError("The persist file does not exist")
      else:
        items = response.stdout.strip().split("\n")

      for item in items:
        tokens = item.split(",")
        tokens = [x for x in tokens if x != ""]

        key = tokens[0].strip()
        value = int(tokens[1].strip())
        all_delay_values[key] = value
    except ValueError as error:
      test_data.logger.error(
        f"uwb_read_all_delay_cal_from_device error:  {error}"
      )

    return all_delay_values

  @classmethod
  def _get_golden_delay_from_yaml(cls, test_data):
    dut_params = conf.dut
    all_delay_values = {}
    golden_delay_items = dut_params[dut_params["using"]][
      "golden_cal_values"].split(
      " "
    )
    try:
      for item in golden_delay_items:
        tokens = item.split(",")
        tokens = [x for x in tokens if x != ""]

        nv_name = tokens[0].strip()
        value = int(tokens[1].strip())
        all_delay_values[nv_name] = value
    except ValueError as error:
      test_data.logger.error(
        f"_get_golden_delay_from_yaml error:  {error}"
      )

    return all_delay_values
  
  @classmethod
  def update_dut_results(cls, dut_results, meas_info_names, key):
    if key in meas_info_names.keys():
      value = meas_info_names[key]
      dut_results[value] = dut_results[key]
    return dut_results

  @classmethod
  def rf_measure(
      cls, test_data, args, rf_equip, phi_angle, theta_angle, polar_location
  ):
    test_logger = toolkits.get_test_loggers(test_data)
    meas_info_name = common.build_meas_info_name(
      args, phi_angle, theta_angle, polar_location
    )

    if args.is_tx_being_measured:
      rf_equip_tx_results = cls.rf_measurement_power(test_data, rf_equip, args)
      res = rf_equip_tx_results.get("result", False)
      tx_power_dbm = -9999
      if res:
        tx_power_dbm = rf_equip_tx_results.get("tx_power_dbm", -9999)

      measure_result = (
          tx_power_dbm - args.external_attenuation
      )  # 40 is the attenuation
      if tx_power_dbm == -9999:
        measure_result = -9999
        test_logger.info(f"measure_power={measure_result}dbm")
      else:
        measure_result = round(measure_result, 2)
        test_logger.info(
          f"measurement-attenuation={tx_power_dbm}-{args.external_attenuation}="
          f"{measure_result}dbm"
        )

    elif args.is_rx_being_measured:
      rf_equip_tx_results = cls.rf_rx_measurement(test_data, args)
      prx_rx_power_dbm = rf_equip_tx_results.get("PRX_rx_power_dbm", None)
      drx_rx_power_dbm = rf_equip_tx_results.get("DRX_rx_power_dbm", None)

      if prx_rx_power_dbm or drx_rx_power_dbm:
        if args.rx_rf_paths == "DRX":
          test_logger.info(f"measure_power_drx={drx_rx_power_dbm}dB")
          drx_rx_power_dbm -= args.external_attenuation
          measure_result = round(drx_rx_power_dbm, 2)
        elif args.rx_rf_paths == "PRX":
          test_logger.info(f"measure_power_prx={prx_rx_power_dbm}dB")
          prx_rx_power_dbm -= args.external_attenuation
          measure_result = round(prx_rx_power_dbm, 2)
      else:
        # GNSS
        prx_signal_to_noise = rf_equip_tx_results.get("PRX_rx_snr", None)
        drx_signal_to_noise = rf_equip_tx_results.get("DRX_rx_snr", None)

        if prx_signal_to_noise or drx_signal_to_noise:
          if args.rx_rf_paths == "DRX":
            test_logger.info(f"SIGNAL_TO_NOISE_drx={drx_signal_to_noise}dB")
            drx_signal_to_noise -= args.external_attenuation
            measure_result = round(drx_signal_to_noise, 2)
          elif args.rx_rf_paths == "PRX":
            test_logger.info(f"SIGNAL_TO_NOISE_prx={prx_signal_to_noise}dB")
            prx_signal_to_noise -= args.external_attenuation
            measure_result = round(prx_signal_to_noise, 2)
        else:
          sensitivity_level = rf_equip_tx_results.get(
            "SENSITIVITY_LEVEL", None
          )
          if sensitivity_level:
            test_logger.info(f"SENSITIVITY_LEVEL={sensitivity_level}dB")
            sensitivity_level += args.external_attenuation
            measure_result = round(sensitivity_level, 2)
          else:
            raise NameError(
              "measure_power is not exist in RX measurement result"
            )
    else:
      raise NameError("unrecognized type")

    return measure_result, meas_info_name

  @classmethod
  def rf_rx_measurement(cls, test_data, args):
    if args.technology.name == rf_def.Technology.LTE:
      dut_result = cls.lte_rf_measurement_gts(test_data=test_data, args=args)
      return dut_result
    elif args.technology.name == rf_def.Technology.NR5G_SUB6:
      dut_result = cls.nr5g_rf_measurement_gts(test_data=test_data, args=args)
      return dut_result
    elif args.technology.name == rf_def.Technology.GNSS:
      dut_result = cls.gnss_rf_measurement_gts(test_data=test_data, args=args)
      return dut_result
    elif args.technology.name == rf_def.Technology.NB_IOT:
      dut_result = cls.nbiot_rf_measurement_gts(test_data=test_data, args=args)
      return dut_result
    else:
      raise NameError(f"not identification technology {args.technology.name}")

  @classmethod
  def lte_rf_measurement(cls, test_data, args):
    # Start LTE measurement with the DUT
    dut = test_data.state.get("dut", None)
    dut_meas_start_info = dut.rf.lte.measure_start(
      rx_rf_paths=args.rx_rf_paths,
      meas_rx_power=args.is_rx_meas_on(lte_def.RxMeasurementType.POWER),
      meas_rx_rsrp=args.is_rx_meas_on(lte_def.RxMeasurementType.RSRP),
      meas_rx_error_rate=args.is_rx_meas_on(
        lte_def.RxMeasurementType.DATA_ERROR_RATE
      ),
      meas_rx_estimated_sensitivity=args.is_rx_meas_on(
        lte_def.RxMeasurementType.SENSITIVITY_LEVEL
      ),
      tx_rf_paths=args.tx_rf_paths,
      # TODO(stukrut): update meas_tx_power flag o get from args
      meas_tx_power=False,
      get_antenna_tune_codes=args.is_bb_meas_on(
        lte_def.BasebandMeasurementType.ANTENNA_TUNE_CODES
      ),
    )
    # Wait for DUT measurement to complete
    dut_meas_stop_info = dut.rf.lte.measure_stop(
      process_info=dut_meas_start_info,
      timeout=25,
      except_on_error=False,
    )
    # Process DUT RX measurement results
    dut_results = cls.process_dut_rx_measurements(
      test_data=test_data,
      measurements=dut_meas_stop_info.results,
      error=dut_meas_stop_info.error,
      args=args,
    )
    return dut_results

  @classmethod
  def nr5g_rf_measurement(cls, test_data, args):
    # Start measurement with the DUT
    dut = test_data.state.get("dut", None)
    dut_meas_start_info = dut.rf.nr5g_sub6.measure_start(
      rx_rf_paths=args.rx_rf_paths,
      meas_rx_power=args.is_rx_meas_on(nr5g_sub6_def.RxMeasurementType.POWER),
      meas_rx_rsrp=args.is_rx_meas_on(nr5g_sub6_def.RxMeasurementType.RSRP),
      meas_rx_error_rate=args.is_rx_meas_on(
        nr5g_sub6_def.RxMeasurementType.DATA_ERROR_RATE
      ),
      meas_rx_estimated_sensitivity=args.is_rx_meas_on(
        nr5g_sub6_def.RxMeasurementType.SENSITIVITY_LEVEL
      ),
      tx_rf_paths=args.tx_rf_paths,
      # TODO(stukrut): update meas_tx_power flag o get from args
      meas_tx_power=False,
      get_antenna_tune_codes=args.is_bb_meas_on(
        nr5g_sub6_def.BasebandMeasurementType.ANTENNA_TUNE_CODES
      ),
    )
    # Wait for DUT measurement to complete
    dut_meas_stop_info = dut.rf.nr5g_sub6.measure_stop(
      process_info=dut_meas_start_info,
      timeout=25,
      except_on_error=False,
    )
    # Process DUT RX measurement results
    dut_results = cls.process_dut_rx_measurements(
      test_data=test_data,
      measurements=dut_meas_stop_info.results,
      error=dut_meas_stop_info.error,
      args=args,
    )
    return dut_results

  @classmethod
  def gnss_rf_measurement(cls, test_data, args):
    # Start gss measurement with the DUT
    dut = test_data.state.get("dut", None)
    dut_meas_stop_info = dut.rf.gnss.measure(
      timeout=5, except_on_error=True, meas_rx_cnr=True, meas_rx_freq_error=True
    )
    # Process DUT RX measurement results
    # {"SIGNAL_TO_NOISE": 0.0}
    dut_result = cls.process_dut_rx_measurements(
      test_data=test_data,
      measurements=dut_meas_stop_info.results,
      error=dut_meas_stop_info.error,
      args=args,
    )

    return dut_result

  @classmethod
  def process_dut_rx_measurements(cls, test_data, measurements, error, args):
    results = {}
    if error is not None:
      test_data.logger.error("DUT measurement error: %s", error)
    if measurements is not None:
      # rf_path=RX0,path_results=dict,{"POWER":PowerResult().power_dbm}
      for rf_path, path_results in measurements.items():
        if not path_results:
          continue
        if (
            rf_def.RfPath.get_rf_path_type_direction(rf_path)
            != rf_def.RfDirection.DOWNLINK
        ):
          continue

        for meas_type, measurements_to_test in args.rx_measurements.items():
          if meas_type not in path_results:
            continue
          meas_results = path_results[meas_type]
          for meas_name in measurements_to_test:
            meas_result_name = meas_name.replace("rx_", "")
            results[meas_type] = getattr(meas_results, meas_result_name)
    return results

  @classmethod
  def rf_measurement_power(cls, test_data, rf_equip, args) -> Dict[str, Any]:
    measure_result = {"result": False}
    if args.is_tx_being_measured and rf_equip:
      rf_equip_error = None
      rf_equip_results = None
      try:
        cls.enable_measurements(rf_equip=rf_equip, args=args)
        # if args.rf_analyzer_type == rf_def.Technology.GPRF:
        rf_equip_results = rf_equip.gprf.measure(
          # tx_meas_cycles=args.tx_meas_cycles,
          tx_meas_cycles=1,
          except_on_error=True,
        )
        # else:
        #     rf_equip_results = rf_equip.lte.measure(
        #         tx_meas_cycles_total_subframes=
        #         args.tx_meas_cycles_total_subframes,
        #         tx_meas_cycles_subframes_to_process=
        #         args.tx_meas_cycles_subframes_to_meas,
        #         # pylint: disable=line-too-long
        #         tx_meas_cycles=args.tx_meas_cycles,
        #         except_on_error=True,
        #     )
      except Exception as er:  # pylint: disable=broad-except
        rf_equip_error = er

      rf_equip_tx_results = cls.process_rf_equip_tx_measurements(
        test_data=test_data,
        measurements=rf_equip_results,
        error=rf_equip_error,
        args=args,
      )
      # {"tx_power_dbm": "Timed out waiting for signal trigger to
      # start the measurement"}
      tx_power_dbm = rf_equip_tx_results.get("tx_power_dbm", None)
      if args.technology == rf_def.Technology.WIFI:
        tx_power_dbm = rf_equip_tx_results.get("tx_max_txp_avg_dbm", None)
      if tx_power_dbm and isinstance(tx_power_dbm, float):
        measure_result["tx_power_dbm"] = tx_power_dbm
        measure_result["result"] = True
      else:
        measure_result["tx_power_dbm"] = -9999
        measure_result["result"] = False
    return measure_result

  @classmethod
  def enable_measurements(cls, rf_equip, args):
    measurements = list(args.tx_measurements.keys())
    rf_equip.gprf.enable_measurements(measurements)

  @classmethod
  def gprf_analyzer_config(cls, rf_equip, args,
                           rf_connector_map_query_kwargs):
    """Configure the test equipment GPRF RF analyzer.

    GPRF analyzer can only be used for spectrum measurements. such as power. It
    cannot be used for modulation measurements such as EVM. GPRF is useful to
    avoid the need RF test equipment technology specific licence to rduce cost.

    Args:
        test_data: Test data for running this test phase.
        rf_equip: RF equipment object.
        args: LTE verify arguments.

    """
    rf_equip.gprf.rfanz.set_frequency(frequency_hz=args.ul_frequency_hz)
    rf_equip.gprf.rfanz.set_filter_type(filter_type="BANDpass")
    rf_equip.gprf.rfanz.set_bandwidth(args.tx_bandwidth.value * 1e-6)
    rf_equip.gprf.rfanz.set_expected_power(
      power_dbm=args.expected_tx_power_dbm, user_margin=12
      # power_dbm = args.expected_tx_power_dbm, user_margin = args.margin
    )
    if args.external_attenuation:
      rf_equip.gprf.rfanz.set_external_attenuation(args.external_attenuation)
    else:
      rf_equip.gprf.rfanz.set_external_attenuation(0)

    # min_gap 0-0.01s TDD:0.00005
    rf_equip.gprf.rfanz.set_trigger_min_time_gap(
      # min_time=args.min_gap, function=MeasureFunction.POW
      min_time=0, function=MeasureFunction.POW
    )
    if args.technology.name == rf_def.Technology.LTE:
      if lte_def.is_tdd_band(args.band):
        rf_equip.gprf.rfanz.set_step_length(length_us=500)
        rf_equip.gprf.rfanz.set_measurement_length(length_us=450)
      else:
        rf_equip.gprf.rfanz.set_step_length(length_us=1000)
        rf_equip.gprf.rfanz.set_measurement_length(length_us=950)
    elif args.technology.name == rf_def.Technology.NR5G_SUB6:
      if nr5g_sub6_def.is_tdd_band(args.band):
        rf_equip.gprf.rfanz.set_step_length(length_us=500)
        rf_equip.gprf.rfanz.set_measurement_length(length_us=450)
      else:
        rf_equip.gprf.rfanz.set_step_length(length_us=1000)
        rf_equip.gprf.rfanz.set_measurement_length(length_us=950)
    else:
      rf_equip.gprf.rfanz.set_step_length(length_us=1000)
      rf_equip.gprf.rfanz.set_measurement_length(length_us=950)
    # if args.technology == rf_def.Technology.WIFI:
    #   rf_ports = rf_path_map.RfPathHelper.query_rf_ports(
    #     test_data=test_data,
    #     technology=args.technology,
    #     band=args.band_name,
    #     station_rf_path_scheme=args.station_rf_path_scheme,
    #     tx_rf_paths=args.tx_rf_paths,
    #     rx_rf_paths=args.rx_rf_paths,
    #   )
    # else:
      #     rf_ports = rf_path_map.RfPathHelper.get_rf_ports(
      #         test_data=test_data,
      #         technology=args.technology,
      #         band=args.band_name,
      #         rf_paths=args.tx_rf_paths,
      #         station_rf_path_scheme=args.station_rf_path_scheme,
      #     )
      # rf_equip.gprf.rfanz.set_rf_port(rf_ports[0])

    tx_rf_connector_map_table = \
      rf_builder.rf_connector_map_manager.query_table(
        **rf_connector_map_query_kwargs
      )

    instrument_connector_list = list(
      tx_rf_connector_map_table["instrument_connector"].unique()
    )

    if len(instrument_connector_list) != 1:
      raise ValueError(
        f"Config rf_analyzer error, instrument_connector should "
        f"be unique but get {instrument_connector_list}")

    instrument_connector = instrument_connector_list[0]
    rf_equip.gprf.rfanz.set_rf_port(instrument_connector)

    # rf_equip.gprf.rfanz.set_trigger_source("Free Run")
    # rf_equip.gprf.rfanz.set_trigger_mode(
    #     mode="ONCE", function=MeasureFunction.POW
    # )

    rf_equip.gprf.rfanz.set_trigger_source(args.trigger_source)
    # # ONCE | SWEep | ALL | PRESelect
    if args.trigger_source == "Free Run":
      rf_equip.gprf.rfanz.set_trigger_mode(
        mode="ONCE", function=MeasureFunction.POW
      )
    else:
      rf_equip.gprf.rfanz.set_trigger_mode(
        mode="ALL", function=MeasureFunction.POW
      )

    # set trigger offset based Rx sync and what sub-frame is being measured
    rf_equip.gprf.rfanz.set_trigger_threshold(-50)
    if args.rx_sync == rf_def.RxSync.NO:
      rf_equip.gprf.rfanz.set_trigger_offset(0)  # 25usec guard time
    else:
      trigger_offset = 0.000025 + (args.tx_meas_subframe_to_meas * 0.001)
      rf_equip.gprf.rfanz.set_trigger_offset(trigger_offset)

    cls.enable_measurements(rf_equip=rf_equip, args=args)

  @classmethod
  def lte_analyzer_config(cls, rf_equip, args,
                          rf_connector_map_query_kwargs):
    """Configure the test equipment LTE RF analyzer.

    LTE analyzer can be used for both spectrum and modulation measurements. such
    as power and EVM. LTE analyzer is useful for more detailed RF testing.

    Args:
        test_data: Test data for running this test phase.
        rf_equip: RF equipment object.
        args: LTE verify arguments.

    """

    rf_equip.lte.set_band(band=args.band)
    rf_equip.lte.set_frequency(frequency_hz=args.ul_frequency_hz)
    rf_equip.lte.set_bandwidth(bandwidth_mhz=args.tx_bandwidth.value / 1e6)
    rf_equip.lte.set_modulation(args.tx_modulation)
    rf_equip.lte.set_tx_rb_allocation(
      rb_number=args.tx_rb_num, rb_start_pos=args.tx_rb_pos
    )
    rf_equip.lte.set_tx_expected_power(
      power_dbm=args.expected_tx_power_dbm, user_margin=15
    )
    # rf_ports = rf_path_map.RfPathHelper.get_rf_ports(
    #     test_data=test_data,
    #     technology=args.technology,
    #     band=args.band_name,
    #     rf_paths=args.tx_rf_paths,  # TX_MAIN
    #     station_rf_path_scheme=args.station_rf_path_scheme,
    # )

    tx_rf_connector_map_table = \
      rf_builder.rf_connector_map_manager.query_table(
        **rf_connector_map_query_kwargs
      )

    instrument_connector_list = list(
      tx_rf_connector_map_table["instrument_connector"].unique()
    )

    if len(instrument_connector_list) != 1:
      raise ValueError(f"Config rf_analyzer error, instrument_connector should "
                       f"be unique but get {instrument_connector_list}")

    instrument_connector = instrument_connector_list[0]
    rf_equip.lte.set_rf_port(instrument_connector)

    rf_equip.lte.set_trigger_source(args.trigger_source)

    # Enable the lte TX measurements that are defined for this test case.
    measurements = list(args.tx_measurements.keys())
    rf_equip.lte.enable_measurements(measurements)

    rf_equip.lte.config(except_on_error=True)

  @classmethod
  def nr5g_sub6_analyzer_config(cls, test_data, rf_equip, args):
    """Configure the test equipment LTE RF analyzer.

    LTE analyzer can be used for both spectrum and modulation measurements. such
    as power and EVM. LTE analyzer is useful for more detailed RF testing.

    Args:
        test_data: Test data for running this test phase.
        rf_equip: RF equipment object.
        args: LTE verify arguments.

    """

    rf_equip.nr5g_sub6.set_band(band=args.band)
    rf_equip.nr5g_sub6.set_frequency(frequency_hz=args.ul_frequency * 1e6)
    rf_equip.nr5g_sub6.set_bandwidth(
      bandwidth_mhz=args.tx_bandwidth.value / 1e6)
    rf_equip.nr5g_sub6.set_modulation(args.tx_modulation)
    rf_equip.nr5g_sub6.set_tx_rb_allocation(
      rb_number=args.tx_rb_num, rb_start_pos=args.tx_rb_pos
    )
    rf_equip.nr5g_sub6.set_tx_expected_power(
      power_dbm=args.expected_power, user_margin=args.margin
    )
    rf_ports = rf_path_map.RfPathHelper.get_rf_ports(
      test_data=test_data,
      technology=args.technology,
      band=args.band_name,
      rf_paths=args.tx_rf_paths,  # TX_MAIN
      station_rf_path_scheme=args.station_rf_path_scheme,
    )
    rf_equip.nr5g_sub6.set_rf_ports(rf_ports[0])
    rf_equip.nr5g_sub6.set_trigger_source(args.trigger_source)

    # Enable the lte TX measurements that are defined for this test case.
    measurements = list(args.tx_measurements.keys())
    rf_equip.nr5g_sub6.enable_measurements(measurements)

    rf_equip.nr5g_sub6.config(except_on_error=True)

  @classmethod
  def get_min_diff_row(cls, dl_frequency):
    if cls.min_diff_row is not None:
      return cls.min_diff_row
    if RfBase.dataframe is None:
      pathloss = os.path.join(
        os.getcwd(), station_build_lib.rz1800_path_loss_file
      )
      RfBase.dataframe = pd.read_csv(pathloss).dropna(axis=1, how="all")
    df = RfBase.dataframe
    freq_diff = (df["Freq(MHz)"] - dl_frequency).abs()
    RfBase.min_diff_row = df.loc[freq_diff.idxmin()]
    return RfBase.min_diff_row

  @classmethod
  def get_rf_loss_from_chamber_loss(cls, dl_frequency, angle, direction):
    min_diff_row = cls.get_min_diff_row(dl_frequency)
    polar_switch = switch_define_map.get(f"{angle}-{direction}", "0H")
    if not min_diff_row.empty:
      link, port = cls.get_link_and_port()
      if link == 0:
        link_loss = min_diff_row[f"UpLink{port}"]
      else:
        link_loss = min_diff_row[f"DownLink{port}"]

      loss = min_diff_row[polar_switch]
      loss += link_loss
      return round(loss, 2)
    else:
      return None

  @classmethod
  def process_rf_equip_tx_measurements(
      cls,
      test_data,
      measurements,
      error,
      args,
  ):
    """Process RF equip Tx measurements for logging back to upper test framework

    Args:
    test_data:  Test phase data info.
    measurements:  RF equipment measurement results.
    error:  Exception error that occurred during measurement.  None if no
        error.
    args:  Test case (test phase) arguments.

    Returns:
    Processed results to log back to upper test framework.
    """
    test_logger = toolkits.get_test_loggers(test_data)
    results = {}
    if error is not None:
      test_data.logger.error("RF equipment measurement error:  %s", error)

    meas_type = None
    measurements_to_test = None
    for meas_type, measurements_to_test in args.tx_measurements.items():
      meas_results = None
    if measurements and measurements.results:
      meas_results = measurements.results.get(meas_type, None)
    for meas_name in measurements_to_test:
      # if args.rf_analyzer_type == rf_def.Technology.GPRF and (
      if (
          meas_name in ("tx_power_dbm", "tx_max_txp_avg_dbm")
      ):
        # GPRF uses average_power_dbm and peak_power_dbm for tuple names
        meas_result_name = "average_power_dbm"
      else:
        meas_result_name = meas_name.replace("tx_", "")
      if meas_results and hasattr(meas_results, meas_result_name):
        results[meas_name] = getattr(meas_results, meas_result_name)
      elif error is not None:
        results[meas_name] = str(error)
      else:
        # Result not available and no overall error
        results[meas_name] = "NAV"
    if results:
      test_logger.info("RF equipment measurement results: %s", results)
    return results

  @classmethod
  def uwb_get_frequency(cls, channel):
    table_freq = {
      5: 6489.6,
      9: 7987.2,
    }
    if channel in table_freq:
      freqency_mhz = table_freq[channel]
    else:
      raise ValueError("Unsupported UWB channel parameter")

    return freqency_mhz

  @classmethod
  def uwb_get_path_id(cls, tx_asdiv_path, rx_path):
    path_id = None
    if tx_asdiv_path is not None:
      path_id = tx_asdiv_path
    if rx_path is not None:
      sub_rx_path = rx_path.split(",")
      for path in sub_rx_path:
        path_id = path_id + path

    return path_id
