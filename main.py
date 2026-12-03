"""AwaveSQ application entry point and dependency composition root."""
import sys

from PySide6.QtWidgets import QApplication

from awavesq.infrastructure.bootstrap import (
    build_calibration_service,
    build_export_service,
    build_measurement_service,
    build_project_service,
)
from awavesq.ui.window import Window


def main() -> int:
    app = QApplication(sys.argv)
    app.setOrganizationName("AwaveSQ")
    app.setApplicationName("AwaveSQ")
    window = Window(
        measurement_service=build_measurement_service(),
        project_service=build_project_service(),
        calibration_service=build_calibration_service(),
        export_service=build_export_service(),
    )
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
