"""define """
from enum import unique
from cte_test.common.lib.toolkit import BaseEnum


@unique
class RfPort(BaseEnum):
  """
  RF port defined in CMP180
  """
  RF1_1 = "RF1.1"
  RF1_2 = "RF1.2"
  RF1_3 = "RF1.3"
  RF1_4 = "RF1.4"
  RF1_5 = "RF1.5"
  RF1_6 = "RF1.6"
  RF1_7 = "RF1.7"
  RF1_8 = "RF1.8"

  RF2_1 = "RF2.1"
  RF2_2 = "RF2.2"
  RF2_3 = "RF2.3"
  RF2_4 = "RF2.4"
  RF2_5 = "RF2.5"
  RF2_6 = "RF2.6"
  RF2_7 = "RF2.7"
  RF2_8 = "RF2.8"
