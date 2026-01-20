"""Dragonfly version builder"""
import os

current_dir = os.path.dirname(os.path.realpath(__file__))
parent_dir = os.path.dirname(current_dir)
cte_test_dir = os.path.dirname(parent_dir)


def version() -> str:
  """Build up the version of this Dragonfly instance.

  Returns:
    The version information.
  """
  name = 'TRP'
  ver = '0.2.0'
  info = f'{name}-{ver}'

  package_info_file = os.path.join(cte_test_dir, 'PACKAGE_INFO')
  if os.path.exists(package_info_file):
    with open(package_info_file, encoding='utf-8') as f:
      package_info = f.readlines()

    for line in package_info:
      if 'test_asset_file_name' in line:
        info = line.split(':')[-1]
        info = info.replace('"', '')
        info = info.replace('.zip\n', '')
        info = info.strip()
        break

  return info

