# -*- coding: utf-8 -*-
"""Saved equipment layout keys and validation."""


def layout_key(vehicle_cd, setup):
    return '%d:%d' % (vehicle_cd, setup)


def valid_layout(value, capacity):
    return (isinstance(value, (list, tuple)) and len(value) == capacity and
            all(isinstance(item, (int, long)) and not isinstance(item, bool) and item >= 0
                for item in value))
