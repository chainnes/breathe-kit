"""Minimal BME280 reader for MicroPython (I2C)."""

from machine import I2C
import time
import struct


class BME280:
    def __init__(self, i2c: I2C, address: int = 0x76):
        self.i2c = i2c
        self.address = address
        self.i2c.writeto_mem(self.address, 0xF2, b"\x01")
        self.i2c.writeto_mem(self.address, 0xF4, b"\x27")
        self.i2c.writeto_mem(self.address, 0xF5, b"\xA0")
        time.sleep_ms(50)
        self._load_calibration()

    def _u16(self, addr):
        data = self.i2c.readfrom_mem(self.address, addr, 2)
        return data[0] | (data[1] << 8)

    def _s16(self, addr):
        value = self._u16(addr)
        return value - 65536 if value > 32767 else value

    def _load_calibration(self):
        self.dig_T1 = self._u16(0x88)
        self.dig_T2 = self._s16(0x8A)
        self.dig_T3 = self._s16(0x8C)
        self.dig_H1 = self.i2c.readfrom_mem(self.address, 0xA1, 1)[0]
        self.dig_H2 = self._s16(0xE1)
        self.dig_H3 = self.i2c.readfrom_mem(self.address, 0xE3, 1)[0]
        e4 = self.i2c.readfrom_mem(self.address, 0xE4, 1)[0]
        e5 = self.i2c.readfrom_mem(self.address, 0xE5, 1)[0]
        e6 = self.i2c.readfrom_mem(self.address, 0xE6, 1)[0]
        self.dig_H4 = (e4 << 4) | (e5 & 0x0F)
        if self.dig_H4 > 2047:
            self.dig_H4 -= 4096
        self.dig_H5 = (e6 << 4) | (e5 >> 4)
        if self.dig_H5 > 2047:
            self.dig_H5 -= 4096
        self.dig_H6 = struct.unpack("b", self.i2c.readfrom_mem(self.address, 0xE7, 1))[0]
        self.t_fine = 0

    def read(self):
        data = self.i2c.readfrom_mem(self.address, 0xF7, 8)
        adc_h = (data[6] << 8) | data[7]
        adc_t = (data[3] << 12) | (data[4] << 4) | (data[5] >> 4)

        var1 = (((adc_t >> 3) - (self.dig_T1 << 1)) * self.dig_T2) >> 11
        var2 = (((((adc_t >> 4) - self.dig_T1) * ((adc_t >> 4) - self.dig_T1)) >> 12) * self.dig_T3) >> 14
        self.t_fine = var1 + var2
        temperature = ((self.t_fine * 5 + 128) >> 8) / 100

        v = self.t_fine - 76800
        v = (((((adc_h << 14) - (self.dig_H4 << 20) - (self.dig_H5 * v)) + 16384) >> 15) *
             (((((((v * self.dig_H6) >> 10) * (((v * self.dig_H3) >> 11) + 32768)) >> 10) + 2097152) *
               self.dig_H2 + 8192) >> 14))
        v = v - (((((v >> 15) * (v >> 15)) >> 7) * self.dig_H1) >> 4)
        v = 0 if v < 0 else v
        v = 419430400 if v > 419430400 else v
        humidity = (v >> 12) / 1024
        return temperature, humidity
