from __future__ import annotations

from pathlib import Path

from legionforge.printer.postmortem_optimizer import (
    CurrentTune,
    PID,
    PostMortemAnalyzer,
    PrinterConfigUpdater,
)
from legionforge.printer.telemetry_daemon import InMemoryTelemetryBuffer, KlippyTelemetryParser, KlippyWarRoomDaemon


def test_telemetry_parser_extracts_heater_and_mcu_fields() -> None:
    parser = KlippyTelemetryParser()
    line = (
        "Stats 12345: mcu: mcu_task_avg=0.000201 mcu_task_stddev=0.000037 "
        "extruder: target=220 temp=219.5 pwm=0.412"
    )
    sample = parser.parse_line(line)
    assert sample is not None
    assert sample.heater == "extruder"
    assert sample.target_c == 220.0
    assert sample.temp_c == 219.5
    assert sample.mcu_task_avg == 0.000201
    assert sample.mcu_task_stddev == 0.000037


def test_war_room_daemon_polls_incrementally(tmp_path: Path) -> None:
    log_path = tmp_path / "klippy.log"
    sink = InMemoryTelemetryBuffer()
    daemon = KlippyWarRoomDaemon(log_path, sink)

    log_path.write_text(
        "noise line\n"
        "Stats 1: mcu: mcu_task_avg=0.000100 mcu_task_stddev=0.000020 extruder: target=210 temp=209.8\n",
        encoding="utf-8",
    )
    first = daemon.poll_once()
    second = daemon.poll_once()
    assert first == 1
    assert second == 0
    assert len(sink.items) == 1


def test_postmortem_optimizer_and_cfg_update(tmp_path: Path) -> None:
    rows = [
        {"heater": "extruder", "temp_c": 220.2, "mcu_task_stddev": 0.0012},
        {"heater": "extruder", "temp_c": 219.0, "mcu_task_stddev": 0.0013},
        {"heater": "heater_bed", "temp_c": 60.3, "mcu_task_stddev": 0.0011},
        {"heater": "heater_bed", "temp_c": 59.6, "mcu_task_stddev": 0.0010},
    ]
    analyzer = PostMortemAnalyzer()
    result = analyzer.analyze(
        telemetry_rows=rows,
        base_extruder_pid=PID(14.7, 0.46, 116.4),
        base_bed_pid=PID(68.6, 1.55, 758.8),
        base_currents=CurrentTune(0.8, 0.8, 0.8, 0.9),
    )
    assert result.extruder_temp_stddev > 0.0
    assert result.bed_temp_stddev > 0.0

    cfg = tmp_path / "printer.cfg"
    cfg.write_text(
        "[extruder]\n"
        "pid_kp: 14.700000\n"
        "pid_ki: 0.460000\n"
        "pid_kd: 116.400000\n"
        "[heater_bed]\n"
        "pid_kp: 68.600000\n"
        "pid_ki: 1.550000\n"
        "pid_kd: 758.800000\n"
        "[tmc2209 stepper_x]\n"
        "run_current: 0.800000\n"
        "[tmc2209 stepper_y]\n"
        "run_current: 0.800000\n"
        "[tmc2209 stepper_z]\n"
        "run_current: 0.800000\n"
        "[tmc2209 extruder]\n"
        "run_current: 0.900000\n",
        encoding="utf-8",
    )

    updater = PrinterConfigUpdater()
    backup_path = updater.apply_optimization(cfg, result)
    new_text = cfg.read_text(encoding="utf-8")
    assert backup_path.exists()
    assert "pid_kp:" in new_text
    assert "run_current:" in new_text
