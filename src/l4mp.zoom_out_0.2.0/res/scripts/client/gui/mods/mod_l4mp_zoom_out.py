"""Extends the native arcade Commander Camera range when it is available."""

import logging

LOG = logging.getLogger("L4mp.ZoomOut")
DISTANCES = (100, 200, 300, 400)
_original = None
_camera_type = None
_maximum = None


def _read_configs(camera, *args, **kwargs):
    result = _original(camera, *args, **kwargs)
    if type(camera) is not _camera_type:
        return result
    try:
        switcher = camera._ArcadeCamera__zoomStateSwitcher
        states = switcher._ZoomStateSwitcher__zoomStates
        if len(states) != 2 or tuple(states[-1].distRange) != (20, 32):
            LOG.warning("Unsupported Commander Camera configuration")
            return result
        commander = states[-1]
        states[-1] = commander._replace(
            distRange=type(commander.distRange)(commander.distRange.min, float(_maximum))
        )
        LOG.info("Commander Camera maximum: %s m", _maximum)
    except (AttributeError, TypeError, ValueError, IndexError):
        LOG.exception("Could not set Commander Camera maximum")
    return result


def init():
    global _original, _camera_type, _maximum
    if _original is not None:
        return
    import ResMgr
    from AvatarInputHandler.DynamicCameras.ArcadeCamera import ArcadeCamera

    settings = ResMgr.openSection("mods/l4mp_zoom_out.xml")
    if settings is None:
        LOG.warning("Zoom Out settings are missing")
        return
    distance = settings.readInt("maximum", 0)
    if distance not in DISTANCES:
        LOG.warning("Unsupported Zoom Out maximum: %s", distance)
        return

    _maximum = distance
    _camera_type = ArcadeCamera
    _original = ArcadeCamera.__dict__["_readConfigs"]
    ArcadeCamera._readConfigs = _read_configs


def fini():
    global _original, _camera_type, _maximum
    if _original is not None and _camera_type.__dict__.get("_readConfigs") is _read_configs:
        _camera_type._readConfigs = _original
        _original = _camera_type = _maximum = None
