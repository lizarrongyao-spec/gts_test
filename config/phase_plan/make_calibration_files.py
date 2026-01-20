"""
create files in calibration folder with calibration items
"""
import os
import csv

folder = 'calibration'
path = os.getcwd()
calibration_folder = os.path.join(path, folder)
if not os.path.exists(calibration_folder):
  os.mkdir(calibration_folder)
filenames = os.listdir(path)

for filename in filenames:
  if not filename.endswith('csv'):
    continue
  if 'normal' not in filename.lower():
    continue

  print(filename)
  file = os.path.join(path, filename)

  with open(file, 'r') as f:
    rows = csv.reader(f, delimiter=',')
    rows = [x for x in rows]

  header_i = -1
  for row_i, row in enumerate(rows):
    if 'phase' in row:
      header_i = row_i
      break

  if header_i == -1:
    continue

  header = rows[header_i]
  phase_i = -1
  if 'phase' in header:
    phase_i = header.index('phase')
  tx_i = -1
  if 'tx_measurements' in header:
    tx_i = header.index('tx_measurements')
  rx_i = -1
  if 'rx_measurements' in header:
    rx_i = header.index('rx_measurements')
  bb_i = -1
  if 'bb_measurements' in header:
    bb_i = header.index('bb_measurements')
  meas_item_i = -1
  if 'meas_items' in header:
    meas_item_i = header.index('meas_items')
  delay_i = -1
  if 'delay_ms_before_meas' in header:
    delay_i = header.index('delay_ms_before_meas')
  standard_i = -1
  if 'standard' in header:
    standard_i = header.index('standard')
  channel_i = -1
  if 'channel' in header:
    channel_i = header.index('channel')
  coupler_i = -1
  if 'station_rf_path_scheme' in header:
    coupler_i = header.index('station_rf_path_scheme')

  new_rows = []
  for row_i, row in enumerate(rows):
    if row_i <= header_i:
      new_rows.append(row)
      continue

    # remove item with desense in phase
    if phase_i != -1 and 'desense' in row[phase_i].lower():
      continue
    # remove item with sensitivity in rx items, for LTE and NB-IOT
    if rx_i != -1 and 'sensitivity' in row[rx_i].lower():
      continue
    # remove item with sensitivity in measure items, for WIFI and BT
    if meas_item_i != -1 and 'sensitivity' in row[meas_item_i].lower():
      continue

    # replace for remove tune code items in row, for LTE, NB-IOT
    if meas_item_i == -1:
      if bb_i != -1 and row[bb_i]:
        row[bb_i] = ''
      if delay_i != -1 and row[delay_i]:
        row[delay_i] = 100
      if tx_i != -1 and 'power' in row[tx_i].lower():
        row[tx_i] = 'POWER'
      if rx_i != -1 and 'power' in row[rx_i].lower():
        row[rx_i] = 'POWER'
      new_rows.append(row)

    # change item to power in calibration, for wifi, bt, gnss
    if meas_item_i != -1:
      if 'data_rate' in row[meas_item_i].lower():
        row[meas_item_i] = 'POWER'
      if 'ber' in row[meas_item_i].lower():
        row[meas_item_i] = 'POWER'
      if 'per' in row[meas_item_i].lower():
        row[meas_item_i] = 'POWER'
      if 'signal_to_noise' in row[meas_item_i].lower():
        row[meas_item_i] = 'SIGNAL_TO_NOISE'
      if standard_i != -1 and 'edr' in row[standard_i].lower():
        continue

      is_bdr = standard_i != -1 and 'bdr' in row[standard_i].lower()
      is_channel_in = channel_i != -1 and row[channel_i].lower() in ['0', '78']
      if is_bdr and is_channel_in:
        continue
      if coupler_i != -1 and 'opt' in row[coupler_i].lower():
        continue

      new_rows.append(row)

  new_file = os.path.join(calibration_folder, filename)
  with open(new_file, 'w', newline='') as f:
    writer = csv.writer(f, delimiter=',')
    writer.writerows(new_rows)
