"""Test phase method argument parser for Alcedo RF calibration."""
from typing import Dict


class AlcedoRfCalArgs():
  """Alcedo RF calibration arguments.
  """

  def __init__(self, args: Dict[str, str], func_name: str):
    self.method_args = args
    self.func_name = func_name

  def build_phase_name(self):
    """Build test phase name.

    Returns:
      Test phase name.
    """
    func_name = self.func_name
    band = self.method_args.get('band')
    cal_items = self.method_args.get('cal_items', '').upper()
    if band:
      if ('lte_fhc_cal' in func_name or
          'wcdma_fhc_cal' in func_name or
          'ntn_fhc_cal' in func_name):
        func_name = f'{func_name}_B{band}'
      elif 'fr1_fhc_cal' in func_name:
        func_name = f'{func_name}_n{band}'
      else:
        func_name = f'{func_name}_{band}'

    if cal_items:
      for cal_item in cal_items.split(','):
        func_name = f'{func_name}_{cal_item}'

    return func_name
