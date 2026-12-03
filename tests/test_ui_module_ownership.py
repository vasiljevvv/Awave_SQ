"""Compatibility checks for presentation widgets moved into the UI package."""
from awavesq.car_map import CarSpeakerMap as LegacyCarSpeakerMap
from awavesq.dsp_copy_assistant import DspPasteWorker as LegacyDspPasteWorker
from awavesq.ui.car_map import CarSpeakerMap
from awavesq.ui.dsp_copy_assistant import DspPasteWorker


def test_legacy_car_map_import_is_a_ui_alias():
    assert LegacyCarSpeakerMap is CarSpeakerMap


def test_legacy_dsp_paste_worker_import_is_a_ui_alias():
    assert LegacyDspPasteWorker is DspPasteWorker
