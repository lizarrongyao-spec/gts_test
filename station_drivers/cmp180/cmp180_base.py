""" CMW100 base module. """
from typing import Union
import logging
from cte_test.common.communication.socket_scpi.socket_scpi import SocketScpi
from cte_test.common.equipment.base_equipment.scpi_command_manager import \
  ScpiCommandManager
from cte_test.common.equipment.base_rf import RfDirection
from cte_test.common.equipment.base_rf.base_rf_equipment import RfEquipment
from cte_test.common.equipment.rf.rns.cmw100.cmw100_base import PowerAutoRange
from cte_test.common.equipment.rf.rns.scst import ScstManager
from cte_test.common.equipment.rf.rns.scst import ResourceType
from cte_test.common.equipment.rf.rns import define as rns_def
from station_drivers.cmp180.define import RfPort
from station_drivers.cmp180.gprf import Gprf
from station_drivers.cmp180.lte import Lte


SMART_CHANNEL_OPTION = 'CMP-K108'


class Cmp180(RfEquipment):
  """ class of CMP180 driver """

  def __init__(
      self,
      *args,
      ip_address=None,
      port,
      socket_scpi=None,
      timeout=10,
      batch_mode=True,
      scst_config=None,
      log_to_file: Union[str, None] = None,
      log_to_console: bool = False,
      min_log_level: int = logging.INFO,
      **kwargs,
  ):  # real signature unknown
    """
    Args:
          log_to_file:  Log file path to send log messages to.  Set to None to
            disable logging to a file.  Set to 'default', to log to default file
            path which will be put in same directory path as the parent equip.
            logger and the file name will be equip-rf-<tech>.log.
          log_to_console:  Set to True to enable logging to console window.
          min_log_level:  Minimum log level for a log message to send to the log
            handlers of the log channel.  Any log message at a log level below
            this will be ignored.
    """
    super().__init__(*args, **kwargs)
    self._supported_interfaces = [self.Interface.SOCKET_SCPI]
    self._default_interface = self.Interface.SOCKET_SCPI
    self._socket_scpi = socket_scpi
    if self._socket_scpi is None:
      self._socket_scpi = SocketScpi(
        ip_address=ip_address,
        port=port,
        timeout=timeout,
        logger=self.logger,
      )
    self.scpi_manager = ScpiCommandManager(equip=self, batch_mode=batch_mode)
    self.is_virtual_mode = False
    self.power_auto_range = PowerAutoRange(
      enable=True, power_step=8, adjust_count=3
    )
    self._log_to_file = log_to_file
    self._log_to_console = log_to_console
    self._min_log_level = min_log_level
    self.id_info = None
    self.options = None
    self.software_options = None
    self.hardware_options = None
    self.software_packages = None
    self.options_version = None
    self.module_versions = None
    self.module_versions_list = None
    self.device_id = None
    self.device_count = None
    self.device_sub_index = None
    self.device_subs = None
    self._total_radio_test_heads = None
    self.temperature = None
    self._rf_ports_available = None
    self._scst_manager = ScstManager(equip=self, resource_config=scst_config)

  def enable_auto_range(self, on_off: bool, power_step_db: float = 5,
                        adjust_count: int = 2):
    self.power_auto_range.enable = on_off
    self.power_auto_range.power_step_db = power_step_db
    self.power_auto_range.adjust_count = adjust_count

  @property
  def scst_manager(self):
    return self._scst_manager

  def check_error(self):  # real signature unknown
    """
    Check error sending SYST:ERR?

        Warnings:
          This function will NOT raise an exception on an error.  To raise an
          exception, wrap the returned error message in the appropriate
          Exception class at the calling function.

        Returns:
          sys_error_code and error message
    """
    response = self._query('SYST:ERR?')
    return 'No error' not in response

  def setup(self):  # real signature unknown
    """ Performs any required setup before the equipment object is used. """
    self._send('*RST')
    self._send('SYSTem:DISPlay:UPDate OFF')
    self.get_instrument_info()
    self.temperature = self.get_temperature()
    self.delete_all_fdcorr_tables()
    self._create_rf_sub_functions()
    self._scst_manager.create_resources()

  def _create_rf_sub_functions(self) -> None:
    self.logger.info('Create sub functions in CMP180')
    self._functions = []
    self._gprf = Gprf(
      equip=self,
      log_to_file=self._log_to_file,
      log_to_console=self._log_to_console,
      min_log_level=self._min_log_level,
    )
    self._functions.append(self._gprf)

    # create LTE measure module
    if 'LTE_Meas' in self.software_packages:
      self._lte = Lte(
        equip=self,
        log_to_file=self._log_to_file,
        log_to_console=self._log_to_console,
        min_log_level=self._min_log_level,
      )
      self._functions.append(self._lte)

    # Create NRSub6G_Meas measure module
    if 'NRSub6G_Meas' in self.software_packages:
      pass

  def delete_all_fdcorr_tables(self):  # real signature unknown
    """ delete all path loss tables in FDACT. """
    self.logger.info('Delete all tables in FDcorr system')
    self._query('DELete:SYSTem:ATTenuation:CTABle:ALL;*OPC?')

  def get_instrument_info(self):  # real signature unknown
    """
    Get equipment information.

        Returns:
          equipment information
    """
    info = {}
    if self.id_info is None:
      self.id_info = self._query('*IDN?')
    id_fields = self.id_info.split(',')
    info['manufacturer'] = id_fields[0]
    info['model'] = id_fields[1]
    info['serial_number'] = id_fields[2]

    if self.software_options is None:
      self.software_options = self._query(
        'SYSTem:BASE:OPTion:LIST? SWOPtion,VALid').replace('"', '').split(',')
    info['software_options'] = ','.join(self.software_options)
    if self.hardware_options is None:
      self.options = self._query('*OPT?').replace('"', '').split(',')
      self.hardware_options = self._query(
        'SYSTem:BASE:OPTion:LIST? HWOPtion,FUNCtional').replace('"', '').split(
        ',')
    info['hardware_options'] = ','.join(self.hardware_options)

    if self.software_packages is None:
      # BASE,Bluetooth_Meas,CMW_CDMA2000_Meas,
      # CMW_CmdSet_1_Support,CMW_SCST,Complete Setup,GPRF_Gen,
      # GPRF_Meas,GSM_Meas,LRWPAN_Meas,LTE_Meas,Linux OS,
      # MEASSCPI,NBIOT_Meas,NRSub6G_Meas,SELFTEST,WCDMA_Meas,
      # WEBGUI,WLAN_Meas
      self.software_packages = self._query(
        'SYSTem:BASE:OPTion:LIST? SWPackage').replace('"', '').split(',')
    if self.options_version is None:
      self.options_version = self._query('SYSTem:BASE:OPTion:VERSion?').replace(
        '"', '').split(',')
      self.module_versions = self._parse_module_versions()
      self.module_versions_list = ','.join(
        [f'{module}:{version}' for module, version in
         self.module_versions.items()]
      )
    info['software_packages'] = f'{id_fields[3]},{self.module_versions_list}'

    # if self.device_id is None:
    #     self.device_id=self._query('SYSTem:BASE:DEVice:ID?')
    if self.device_sub_index is None:
      self.device_sub_index = int(self._query('*DEV?'))
      info['device_sub_index'] = self.device_sub_index
    if self.device_count is None:
      self.device_count = int(self._query('SYST:BASE:DEV:COUN?'))
      info['total_sub_instrument_available'] = self.device_count
    if self.device_subs is None:
      self.device_subs = self._query('SYST:BASE:DEV:SUB?')
    if self.temperature is None:
      self.temperature = self.get_temperature()
    info['temperature_degC'] = self.temperature

    return info

  def get_temperature(self):  # real signature unknown
    """
    get temperature in CMW100.

        Returns:
          equipment temperature.
    """
    temp_result = str(self._query('SENSe:BASE:TEMP:OPER:AMB?')).split(',')
    return str(float(temp_result[0]))

  def assign_path_loss(
      self,
      direction: RfDirection,
      rf_port: Union[RfPort, str],
      path_loss_table: dict
  ) -> None:
    if isinstance(rf_port, str):
      rf_port = RfPort(rf_port)
    table_name = (f'{direction.name}_{rf_port.value}_sub_inst_'
                  f'{self.device_sub_index}')
    all_created_fdcorr_tables = self.get_all_fdcorr_tables()
    if table_name in all_created_fdcorr_tables:
      self.delete_fdcorr_table(table=table_name)
    self.create_fdcorr_table(table=table_name, path_loss_table=path_loss_table)
    direction_map_from_dut_to_equip = {
      RfDirection.TX: rns_def.PathLossDirection.RX,
      RfDirection.RX: rns_def.PathLossDirection.TX
    }
    self.active_fdcorr_table(
      direction=direction_map_from_dut_to_equip[direction],
      rf_port=rf_port,
      table=table_name
    )

  def get_all_fdcorr_tables(self) -> list:
    catalog = self._query(scpi='CATalog:SYSTem:ATTenuation:CTABle?')
    tables = catalog.strip('\n')[1:-1].split(',')
    tables = list(table for table in tables)
    return tables

  def delete_fdcorr_table(self, table: str) -> None:
    self.logger.info(f'Delete the fdcorr path loss table {table}')
    self._query(scpi=f'DELete:SYSTem:ATTenuation:CTABle "{table}";*OPC?')

  def delete_all_fdcorr_table(self):
    self.logger.info('Delete all tables in FDCorr system')
    self._query(scpi='CONFigure:BASE:FDCorrection:CATABle:DELete:ALL;*OPC?')

  def create_fdcorr_table(self, table: str, path_loss_table: dict) -> None:
    path_loss_array = []
    for frequency_mhz in path_loss_table:
      if frequency_mhz < 400 or frequency_mhz > 8000:
        raise ValueError(
          f'R&S CMP180 create_fdcorr_table error: Path loss correnction table'
          f' {table} frequency value of {frequency_mhz} is outside valid '
          f'range of 400-8000 MHz. Note ,the table frequency value must '
          f'be in units of MHz'
        )
      path_loss_db = path_loss_table[frequency_mhz]
      if path_loss_db < -50 or path_loss_db > 90:
        raise ValueError(
          f'R&S CMP180 create_fdcorr_table error: Path loss correnction table'
          f' {table} frequency value of {frequency_mhz} is outside valid '
          f'range of 400-8000 MHz. Note ,the table frequency value must '
          f'be in units of MHz'
        )
      path_loss_array.append(f'{int(frequency_mhz * 1E6)},{path_loss_db}')
    path_loss_list = ','.join(path_loss_array)
    self._create_fdcorr_table(table=table, path_loss=path_loss_list)

  def _create_fdcorr_table(self, table: str, path_loss: str) -> None:
    """Create path loss table in FDACT
    Args：
        table:path loss table name
        path_loss: string of list of freq to offset
    """
    self._send(scpi=f'CREate:SYSTem:ATTenuation:CTABle "{table}",{path_loss}')

  def active_fdcorr_table(
      self,
      direction: rns_def.PathLossDirection,
      rf_port: RfPort,
      table: str
  ) -> None:
    self.logger.info(
      f'Activate the path loss table {table} '
      f'to {direction.name} rf port {rf_port.value}'
    )
    # 'CONFigure:TENVironment:SPATh:CTABle:TX "RF1.4", "RF1.4_RX"'
    self._query(
      scpi=f'CONFigure:TENVironment:SPATh:CTABle:{direction.name} '
           f'"{rf_port.value}","{table}";*OPC?')

  def release_resource(self, resource_type: ResourceType,
                       resource_name: str):  # real signature unknown
    """
    release scst resource

        Args:
          resource_type: Mutex or Spectral Barrier
          resource_name: name of resource
    """
    self._scst_manager.unlock_resource(resource_type=resource_type,
                                       resource_name=resource_name)

  def teardown(self):  # real signature unknown
    """
    Performs any required cleaning up for the Equipment object once
        completed
    """
    for function in self._functions:
      if function:
        function.teardown()
    self.scpi_manager.run()
    self._scst_manager.teardown()
    self.check_error()

  def _parse_module_versions(self):  # real signature unknown
    """
    Parse out each technology module version.

        Examples:
          'V3.8.11;CMW_BLUETOOTH_Meas'

        Args:
          option_versions:  Queried list of option versions to parse.

        Returns:
          Dictionary of module versions.
    """
    module_versions = {}
    for option in self.options_version:
      fields = option.split(';')
      if len(fields) == 2:
        module_versions[fields[1]] = fields[0]
    return module_versions

  def _query(self, scpi: str, timeout=None,
             except_on_error=True) -> str:  # real signature unknown
    """
    send scpi command with reading response


        Replace cmd for better understanding

        Args:
            scpi: scpi command to be run in RF equipment.
            timeout: Timeout in seconds to wait for scpi completion. Defaults to
              None but leaves definition of None behavior to the specific
              interface.
            except_on_error: Bool flag to throw an exception on error or fail
              silently.

        Returns:
          Response object detailing the output of query_scpi.
    """
    return self.scpi_manager.query(
      scpi=scpi, timeout=timeout, except_on_error=except_on_error
    )

  def _send(self, scpi: str):  # real signature unknown
    """
    send scpi command without reading response

        Args:
            scpi: scpi command to be sent to RF equipment.
    """
    return self.scpi_manager.send(scpi=scpi)
