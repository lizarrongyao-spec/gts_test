"""Helper class for RF path map management."""

from typing import Union

from cte_test.common.lib.toolkit.rf import defines as rf
from station_rf_path import RFPathManager
from station_rf_path.path_definition import PathCalData


class RfPathHelper:
  """RF path management helper functions."""

  rf_path_managers = {}

  @staticmethod
  def get_rf_path_manager(test_data):
    """Get RF path manager.

    Args:
      test_data:  Test data which describes testing such as the station test
        fixture slot.

    Returns:
      RF path manager object.
    """
    path_manager = None
    if test_data is None:
      slot = "0-0"
    else:
      slot = test_data.async_dut_index.strip()
    # Priority is to always use RF path manager that is in test_data to share
    # same RF path manager across test phase portable wheels
    if test_data and test_data.state:
      path_manager = test_data.state.get("path_manager", None)
    if path_manager is None:
      path_manager = RfPathHelper.rf_path_managers.get(slot, None)
    return path_manager

  @staticmethod
  def load_path_loss(
      test_data, connector_map_file_path: str, station_loss_file_path: str
  ) -> RFPathManager:
    """Create RF path manager and load station RF path loss.

    Args:
      test_data:  Test data which describes testing such as the station test
        fixture slot.
      connector_map_file_path: File path of rf connector map.
      station_loss_file_path: File path of station RF path loss value.

    Returns:
       RFPathManager object.
    """
    if test_data is None:
      slot = "0-0"
    else:
      slot = test_data.async_dut_index.strip()

    # Check if RF connector map has already been loaded in RF path manager
    path_manager = RfPathHelper.rf_path_managers.get(slot, None)
    if path_manager is None:
      path_manager = RFPathManager()
      # path_manager.declare_node("station_rf_path_scheme")
      connector_map_file_path = connector_map_file_path.replace("<slot>", slot)
      path_manager.load_path_definition_file(connector_map_file_path)
      station_loss_file_path = station_loss_file_path.replace("<slot>", slot)
      path_manager.load_path_loss_file(station_loss_file_path)
      RfPathHelper.rf_path_managers[slot] = path_manager
    if test_data and "path_manager" not in test_data.state:
      test_data.state["path_manager"] = path_manager
    return path_manager

  @staticmethod
  def load_uwb_path_loss(
      test_data,
      connector_map_file_path: str,
      station_loss_file_path: str,
      station_delay_file_path: str,
      station_attenuation_file_path: str,
  ) -> RFPathManager:
    """Create RF path manager and load station RF path loss.

    Args:
      test_data:  Test data which describes testing such as the station test
        fixture slot.
      connector_map_file_path: File path of rf connector map.
      station_loss_file_path: File path of station RF path loss value.

    Returns:
       RFPathManager object.
    """
    if test_data is None:
      slot = "0-0"
    else:
      slot = test_data.async_dut_index.strip()

    # Check if RF connector map has already been loaded in RF path manager
    path_manager = RfPathHelper.rf_path_managers.get(slot, None)
    if path_manager is None:
      path_manager = RFPathManager()
      path_manager.declare_node("antenna_coupler")
      path_manager.declare_node("uwb_path_id")
      path_manager.declare_node("angle")
      path_manager.declare_node("polar")
      connector_map_file_path = connector_map_file_path.replace("<slot>", slot)
      path_manager.load_path_definition_file(connector_map_file_path)
      path_manager.load_path_delay_file(station_delay_file_path)
      path_manager.load_path_gain_file(station_attenuation_file_path)
      station_loss_file_path = station_loss_file_path.replace("<slot>", slot)
      path_manager.load_path_loss_file(station_loss_file_path)
      RfPathHelper.rf_path_managers[slot] = path_manager
    if test_data and "path_manager" not in test_data.state:
      test_data.state["path_manager"] = path_manager
    return path_manager

  @staticmethod
  def write_path_loss(
      test_data,
      output_file_path: str,
      write_test_only: bool = True,
  ):
    """cte-rf-path module write loss file

    Args:
      test_data:  Test data which describes testing such as the station test
        fixture slot.
      output_file_path: target file path to write
      write_test_only: True - only save data from add_path_loss, False - save
        data include original reading
    """
    path_manager = RfPathHelper.get_rf_path_manager(test_data)
    with_clean_data = bool(write_test_only is False)
    path_manager.station_loss_file.save(
      output_file_path, with_clean_data=with_clean_data
    )

  @staticmethod
  def add_path_loss(test_data, target_path: PathCalData, loss_table: dict):
    """cte-rf-path module add new loss or replace existing loss definition

    Args:
      test_data:  Test data which describes testing such as the station test
        fixture slot.
      target_path: target path
      loss_table: frequency vs loss db dictionary
    """
    path_manager = RfPathHelper.get_rf_path_manager(test_data)
    for center_freq, loss_value in loss_table.items():
      path_manager.add_loss(
        path_data_index=target_path,
        center_freq=center_freq,
        loss_value=loss_value,
      )

  @staticmethod
  def get_path_info_by_tech(
      test_data,
      technology: str,
  ) -> list:
    """Get all path information by given technology

    Args:
      test_data:  Test data which describes testing such as the station test
        fixture slot.
      technology: technology string
    """
    all_paths = []
    path_manager = RfPathHelper.get_rf_path_manager(test_data)
    for path in path_manager.paths.values():
      if path.nodes["technology"].upper() == technology.upper():
        all_paths.append(path)

    all_path_series_data = [path.as_series for path in all_paths]

    return all_path_series_data

  @staticmethod
  def get_test_path(
      test_data,
      rf_path: Union[str, rf.RfPath, None],
      band: Union[str, None] = None,
      antenna_type: Union[str, None] = None,
      technology: Union[str, None] = None,
      is_tx: Union[bool, None] = None,
      antenna_connector: Union[str, None] = None,
      instrument_connector: Union[str, None] = None,
      station_rf_path_scheme: Union[str, None] = None,
  ) -> PathCalData:
    if rf_path is not None:
      if isinstance(rf_path, str):
        rf_path = rf.RfPath[rf_path]
      rf_direction = rf.RfPath.get_rf_path_type_direction(rf_path)
      is_tx = bool(rf_direction == rf.RfDirection.UPLINK)
      if is_tx:
        rx_rf_path = None
        tx_rf_path = rf_path.name
      else:
        rx_rf_path = rf_path.name
        tx_rf_path = None
    else:
      rx_rf_path = None
      tx_rf_path = None

    path_manager = RfPathHelper.get_rf_path_manager(test_data)
    if station_rf_path_scheme is None:
      selector = path_manager.create_path_selector(
        dut_tx_path=tx_rf_path,
        dut_rx_path=rx_rf_path,
        band=band,
        antenna_type=antenna_type,
        technology=technology,
        is_tx=is_tx,
        antenna_connector=antenna_connector,
        instrument_connector=instrument_connector,
      )
    else:
      selector = path_manager.create_path_selector(
        dut_tx_path=tx_rf_path,
        dut_rx_path=rx_rf_path,
        band=band,
        antenna_type=antenna_type,
        technology=technology,
        is_tx=is_tx,
        antenna_connector=antenna_connector,
        instrument_connector=instrument_connector,
        station_rf_path_scheme=station_rf_path_scheme,
      )
    return path_manager.select_path_by_path_selector(selector)

  @staticmethod
  def query_test_path(
      test_data,
      tx_rf_path: Union[str, None] = None,
      rx_rf_path: Union[str, None] = None,
      band: Union[str, None] = None,
      antenna_type: Union[str, None] = None,
      technology: Union[str, None] = None,
      is_tx: Union[bool, None] = None,
      antenna_connector: Union[str, None] = None,
      instrument_connector: Union[str, None] = None,
      station_rf_path_scheme: Union[str, None] = None,
  ) -> PathCalData:
    path_manager = RfPathHelper.get_rf_path_manager(test_data)
    if station_rf_path_scheme is None:
      selector = path_manager.create_path_selector(
        dut_tx_path=tx_rf_path,
        dut_rx_path=rx_rf_path,
        band=band,
        antenna_type=antenna_type,
        technology=technology,
        is_tx=is_tx,
        antenna_connector=antenna_connector,
        instrument_connector=instrument_connector,
      )
    else:
      selector = path_manager.create_path_selector(
        dut_tx_path=tx_rf_path,
        dut_rx_path=rx_rf_path,
        band=band,
        antenna_type=antenna_type,
        technology=technology,
        is_tx=is_tx,
        antenna_connector=antenna_connector,
        instrument_connector=instrument_connector,
        station_rf_path_scheme=station_rf_path_scheme,
      )
    return path_manager.select_path_by_path_selector(selector)

  @staticmethod
  def get_antenna(
      technology: rf.Technology,
      band: str,
      rf_path: Union[rf.RfPath, str],
      station_rf_path_scheme: Union[str, None] = None,
  ):
    """Get the antenna for a given RF path.

    Args:
      technology:  Technology to get associated antenna for.
      band:  Band to get associated antenna for.
      rf_path:  DUT RF path to get associated antenna for.
      station_rf_path_scheme:  Station RF path scheme.  This is to support
        having multiple RF paths to the same DUT antenna.

    Returns:
      Antenna name the RF path is connected to.
    """
    path_info = RfPathHelper.get_test_path(
      test_data=None,
      rf_path=rf_path,
      band=band,
      technology=technology.name,
      station_rf_path_scheme=station_rf_path_scheme,
    )
    return path_info.info["antenna_connector"]

  @staticmethod
  def query_antenna(
      technology: rf.Technology,
      band: str,
      tx_rf_path: Union[str, None] = None,
      rx_rf_path: Union[str, None] = None,
      station_rf_path_scheme: Union[str, None] = None,
  ):
    """Get the antenna for a given RF path.

    Args:
      technology:  Technology to get associated antenna for.
      band:  Band to get associated antenna for.
      rf_path:  DUT RF path to get associated antenna for.
      station_rf_path_scheme:  Station RF path scheme.  This is to support
        having multiple RF paths to the same DUT antenna.

    Returns:
      Antenna name the RF path is connected to.
    """
    path_info = RfPathHelper.query_test_path(
      test_data=None,
      tx_rf_path=tx_rf_path,
      rx_rf_path=rx_rf_path,
      band=band,
      technology=technology.name,
      station_rf_path_scheme=station_rf_path_scheme,
    )
    return path_info.info["antenna_connector"]

  @staticmethod
  def get_rf_ports(
      test_data,
      technology: rf.Technology,
      band: str,
      rf_paths: str,
      station_rf_path_scheme: Union[str, None],
  ) -> list:
    """Get list of RF ports being used for a given test case list of RF paths.

    Args:
      test_data:  Test data which describes testing such as the station test
        fixture slot.
      technology:  Technology to get associated RF ports for.
      band:  Band to get associated RF ports for.
      rf_paths:  List of RF paths to get associated RF ports for.
      station_rf_path_scheme:  Station RF path scheme.  This is to support
        having multiple RF paths to the same DUT antenna.

    Returns:
      List of RF ports.
    """
    rf_ports = []
    for rf_path in rf_paths.split(","):
      path_info = RfPathHelper.get_test_path(
        test_data=test_data,
        rf_path=rf_path,
        band=band,
        technology=technology.name,
        station_rf_path_scheme=station_rf_path_scheme,
      )
      rf_ports.append(path_info.info["instrument_connector"])
    return rf_ports

  @staticmethod
  def query_rf_ports(
      test_data,
      technology: rf.Technology,
      band: str,
      station_rf_path_scheme: Union[str, None] = None,
      tx_rf_paths: Union[str, None] = None,
      rx_rf_paths: Union[str, None] = None,
  ) -> list:
    """Get list of RF ports being used for a given test case list of RF paths.

    Args:
      test_data:  Test data which describes testing such as the station test
        fixture slot.
      technology:  Technology to get associated RF ports for.
      band:  Band to get associated RF ports for.
      rf_paths:  List of RF paths to get associated RF ports for.
      station_rf_path_scheme:  Station RF path scheme.  This is to support
        having multiple RF paths to the same DUT antenna.

    Returns:
      List of RF ports.
    """
    is_tx = bool(tx_rf_paths)
    rf_ports = []
    path_info = RfPathHelper.query_test_path(
      test_data=test_data,
      tx_rf_path=tx_rf_paths,
      rx_rf_path=rx_rf_paths,
      band=band,
      is_tx=is_tx,
      technology=technology.name,
      station_rf_path_scheme=station_rf_path_scheme,
    )
    rf_ports.append(path_info.info["instrument_connector"])
    return rf_ports

  @staticmethod
  def get_rf_scu_path(
      test_data,
      technology: rf.Technology,
      band: str,
      rf_path: Union[rf.RfPath, str],
      station_rf_path_scheme: Union[str, None] = None,
  ):
    """Get RF SCU path for a give DUT RF path.

    Args:
      test_data:  Test data which describes testing such as the station test
        fixture slot.
      technology:  Technology to get associated RF SCU path for.
      band:  Band to get associated RF SCU path for.
      rf_path:  DUT RF path to get associated RF SCU path for.
      station_rf_path_scheme:  Station RF path scheme.  This is to support
        having multiple RF paths to the same DUT antenna.

    Returns:
      RF SCU path or None if no RF SCU path is used.
    """
    path_info = RfPathHelper.get_test_path(
      test_data=test_data,
      rf_path=rf_path,
      band=band,
      technology=technology.name,
      station_rf_path_scheme=station_rf_path_scheme,
    )
    if "scu_path" not in path_info.info:
      return None
    return path_info.info["scu_path"]

  @staticmethod
  def get_tech_path_loss_tables(
      test_data,
      technology: rf.Technology,
      station_rf_path_scheme: Union[str, None],
  ) -> dict:
    """Get station path loss tables for a given technology.

    Args:
      test_data:  Test data which describes testing such as the station test
        fixture slot.
      technology:  Technology.
      station_rf_path_scheme:  Station RF path scheme.  Set to None or
        DEFAULT to use default scheme.  Station RF path scheme defines
        the complete path from the RF test equipment RF port to the fixture
        antenna coupler/connector which can include RF switches, etc.  This
        allows ability to have different RF paths to the same DUT antenna.

    Returns:
      Dictionary of station RF path loss table.
    """
    loss_table = {"RX": {}, "TX": {}}
    path_list = RfPathHelper.get_path_info_by_tech(
      test_data=test_data, technology=technology.name
    )
    for path in path_list:
      # If station RF paths defined, make sure retrieved path is in this list
      if (
          station_rf_path_scheme is not None
          and path.station_rf_path_scheme != station_rf_path_scheme
      ):
        test_data.logger.info(
          "Skipping station path loss table with station RF path=%s,"
          " RF direction=%s, instrument connector=%s since its not in defined"
          " station RF path scheme '%s'.",
          path.station_rf_path_scheme,
          path.path_direction,
          path.instrument_connector,
          station_rf_path_scheme,
        )
        continue
      # If this path's instr connector already in loss table being built, then
      # skip if not using station_rf_path_scheme; otherwise, if using
      # station_rf_path_scheme, then merge into one loss table
      if (
          path.instrument_connector in loss_table[path.path_direction]
          and station_rf_path_scheme is None
      ):
        test_data.logger.warning(
          "Skipping station path loss table with RF direction=%s,"
          " instrument connector=%s since this instrument connector has"
          " been assigned to another table already.  Path info:  %s",
          path.path_direction,
          path.instrument_connector,
          path,
        )
        continue
      if path.cal_table["loss"] is None:
        raise ValueError(
          f"Cannot find station path loss data for {technology.name} path:"
          f" {path}"
        )
      if path.instrument_connector not in loss_table[path.path_direction]:
        loss_table[path.path_direction][path.instrument_connector] = []
      loss_table[path.path_direction][path.instrument_connector].append(path)
    return loss_table

  @staticmethod
  def build_loss_measurements_by_tech(
      test_data,
      technology: rf.Technology,
      meas_info_format: bool,
  ):
    """Build a dict from station path loss information by given technology.

    Args:
      test_data:  Test data which describes testing such as the station test
        fixture slot.
      technology: Technology to get station path loss measurement names for.
      meas_info_format:  Set to True when used for building the test plan at
        startup.  Set to False when logging the results when running the test
        phase.
    """
    path_manager = RfPathHelper.get_rf_path_manager(test_data)
    loss_measurements = {"status": 0}
    tech = technology.name
    if technology == rf.Technology.NR5G_SUB6:
      tech = "NR5G"
    for path in path_manager.paths.values():
      if path.nodes["technology"].upper() == technology.name.upper():
        path_direction = path.nodes["path_direction"]
        antenna_connector = path.nodes["antenna_connector"]
        instrument_connector = path.nodes["instrument_connector"]

        station_rf_path_scheme = None
        if "station_rf_path_scheme" in path.nodes:
          station_rf_path_scheme = path.nodes["station_rf_path_scheme"]
        if station_rf_path_scheme:
          station_rf_path_scheme = "_" + station_rf_path_scheme
        else:
          station_rf_path_scheme = ""

        loss_info = path.as_series.cal_table["loss"]
        if loss_info is not None:
          for center_freq, loss_value in loss_info.items():
            measurement_name = (
              f"RF_path_loss"
              f"_{tech}"
              f"_{path_direction}"
              f"_{antenna_connector}"
              f"{station_rf_path_scheme}"
              f"_{instrument_connector}"
              f"_{center_freq:.3f}MHz"
            )
            loss_measurements[measurement_name] = float(loss_value)

    if meas_info_format:
      meas_info_list = []
      for base_name in loss_measurements:
        new_meas_info = {"key_name": base_name}
        if base_name == "status":
          full_name = f"{tech}_instrument_init_{base_name}"
        else:
          full_name = base_name
        new_meas_info["full_name"] = full_name
        meas_info_list.append(new_meas_info)
      return meas_info_list
    else:
      return loss_measurements
