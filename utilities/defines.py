"""This file is from p25, used to define GTS switch"""
from enum import unique, Enum


# Phi (horizontal) polarization is defined as 0 degrees
# theta (vertical) polarization is defined as 1 degrees.
switch_define_map = {
  "0-0": "0H",
  "0-1": "0V",
  "15-0": "1H",
  "15-1": "1V",
  "30-0": "2H",
  "30-1": "2V",
  "45-0": "3H",
  "45-1": "3V",
  "60-0": "4H",
  "60-1": "4V",
  "75-0": "5H",
  "75-1": "5V",
  "90-0": "6H",
  "90-1": "6V",
  "105-0": "7H",
  "105-1": "7V",
  "120-0": "8H",
  "120-1": "8V",
  "135-0": "9H",
  "135-1": "9V",
  "150-0": "10H",
  "150-1": "10V",
  "165-0": "11H",
  "165-1": "11V",
}


@unique
class ProductType(Enum):
  MT5: str = "mustang"
  BZ5: str = "blazer"
  FL5: str = "frankel"
  KM4: str = "komodo"
  TK4: str = "takumi"
