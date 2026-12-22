"""Local simulator workbench. The worker is shared by all browser tabs."""

import csv
import io
import os
from datetime import UTC, datetime, timedelta
from pathlib import Path
from threading import Event, Thread
from time import perf_counter

import yaml
from engine import DEFAULT, generate, replay, run, schema
from nicegui import ui

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "scenarios" / "simulator.yaml"
config = yaml.safe_load(CONFIG.read_text(encoding="utf-8"))
DB = Path(os.getenv("STUDIO_DB") or (CONFIG.parent / config["database"]).resolve())


class Writer:
    worker = None
    status = "Ready"
    counts = (0, 0)
    elapsed = 0
    total = 0
    stop = Event()

    @property
    def busy(self):
        return self.worker is not None and self.worker.is_alive()

    def start(self, rows, **options):
        if self.busy:
            raise ValueError("Another run is active")
        self.status = "Running"
        self.stop.clear()
        self.total = len(rows) * options["repeat"]
        self.counts = (0, 0)
        self.started = perf_counter()

        def committed(events, orders):
            self.counts = events, orders

        def write():
            try:
                run(DB, rows, stop=self.stop, progress=committed, **options)
                self.status = "Stopped" if self.stop.is_set() else "Complete"
            except Exception as error:
                self.status = f"Failed · {error}"
            finally:
                self.elapsed = perf_counter() - self.started

        self.worker = Thread(target=write, daemon=True)
        self.worker.start()


writer = Writer()


def worksheet_text(book, name):
    # Convert only the selected sheet, preserving file order and empty cells.
    buffer = io.StringIO()
    output = csv.writer(buffer)
    for row in book[name].values:
        if any(v is not None for v in row):
            output.writerow(
                [v.date() if isinstance(v, datetime) and i == 0 else v for i, v in enumerate(row)]
            )
    return buffer.getvalue()


@ui.page("/")
def panel():
    ui.colors(primary="#136a58")
    ui.query("body").style("background:#f1f4f6;color:#17283e")
    ui.add_css("""
    .q-card{box-shadow:none;border:1px solid #dce3e8;border-radius:12px}
    .q-btn{text-transform:none;font-weight:600;letter-spacing:0}
    .q-table th{background:#eef2f6;color:#465973}
    .q-table td,.numbers{font-variant-numeric:tabular-nums}
    .q-uploader{width:100%;box-shadow:none}
    """)
    presets = {"Trading session": (120, 20, 350), "Rendering burst": (5000, 500, 0)}
    sources = {"KDB schema": DEFAULT}
    workbook = None
    with ui.column().classes("w-full max-w-6xl mx-auto p-4 gap-4"):
        with ui.row().classes("w-full items-center"):
            ui.icon("stacked_line_chart", size="32px", color="primary")
            ui.label("Simulator").classes("text-2xl font-bold")
            ui.space()
            ui.label("LOCAL  /  SQLITE").classes("text-xs font-bold tracking-widest text-slate-500")
        with ui.row().classes("w-full items-start gap-4"):
            with ui.card().classes("w-full sm:w-64 p-5 gap-2"):
                ui.label("Scenarios").classes("text-lg font-bold")
                ui.label("Generate").classes("text-slate-500 text-xs uppercase mt-3")

                def selector(name):
                    def choose():
                        load(name)

                    ui.button(name, on_click=choose, icon="tune").props(
                        "flat no-caps align=left"
                    ).classes("w-full")

                for name in presets:
                    selector(name)
                ui.separator()
                ui.label("Replay").classes("text-slate-500 text-xs uppercase mt-3")
                for name, case in config["cases"].items():
                    if "file" in case:
                        selector(name)
                ui.separator()
                ui.label(
                    "Select a scenario to edit its settings for this run. Each run appends to SQLite."
                ).classes("text-xs text-slate-500")
            with ui.column().classes("flex-1 gap-4").style("min-width:min(100%,360px)"):
                with ui.card().classes("w-full p-5 gap-4"):
                    title = ui.label().classes("text-xl font-bold")
                    mode = ui.toggle(["Generate", "Replay"], value="Generate")
                    source = ui.label().classes("text-slate-600 text-sm")
                    sheet = ui.select([], label="Worksheet").classes("w-full")
                    sheet.set_visibility(False)
                    with ui.grid(columns=3).classes("w-full gap-4"):
                        orders = ui.number("Orders", value=120, min=1, max=100000, precision=0)
                        seed = ui.number("Seed", value=42, precision=0)
                        speed = ui.select(
                            {
                                "fixed": "Fixed interval",
                                "1": "1× original",
                                "5": "5× original",
                                "10": "10× original",
                                "100": "100× original",
                            },
                            value="fixed",
                            label="Timing",
                        )
                        batch = ui.number("Batch size", min=1, precision=0)
                        interval = ui.number("Interval (ms)", min=0, precision=0)
                        repeat = ui.number("Repeat", min=1, precision=0)
                    fresh = ui.switch("Allocate new IDs on each repeat", value=True)

                    uploader = ui.upload(
                        label="Upload schema CSV in Generate, or CSV / XLSX in Replay",
                        auto_upload=True,
                        max_file_size=10000000,
                    ).props('accept=".csv,.xlsx" flat bordered hide-upload-btn')
                    with ui.row().classes("items-center w-full"):
                        start = ui.button(
                            "Run scenario",
                            icon="play_arrow",
                            on_click=lambda: submit(True),
                        ).props("unelevated")
                        ui.button(
                            "Preview", icon="table_rows", on_click=lambda: submit(False)
                        ).props("outline")
                        ui.space()
                        stop = ui.button(
                            "Stop",
                            icon="stop",
                            on_click=writer.stop.set,
                            color="negative",
                        ).props("flat")
                with ui.card().classes("w-full p-5 gap-3 numbers"):
                    status = ui.label().classes("font-bold")
                    bar = ui.linear_progress(value=0, show_value=False)
                    stats = ui.label()
                    ui.label(str(DB)).classes("text-xs text-slate-500 break-all")
                preview = ui.column().classes("w-full overflow-auto")

    # Bind controls only after the whole panel exists.
    def visibility():
        generating = mode.value == "Generate"
        for field in (orders, seed):
            field.set_visibility(generating)
        speed.set_visibility(not generating)
        sheet.set_visibility(not generating and workbook is not None)
        fixed = generating or speed.value == "fixed"
        interval.set_enabled(fixed)
        batch.set_enabled(fixed)
        source.set_text(
            "Schema · " + sources.get("schema_name", "target_state.csv")
            if generating
            else "Data · " + sources.get("data_name", "Upload a CSV or XLSX file")
        )
        preview.clear()

    def load(name):
        nonlocal workbook
        title.set_text(name)
        speed.value = "fixed"
        repeat.value = 1
        fresh.value = True
        if name in presets:
            mode.value = "Generate"
            orders.value, batch.value, interval.value = presets[name]
        else:
            case = config["defaults"] | config["cases"][name]
            file = (CONFIG.parent / case["file"]).resolve()
            if not file.is_relative_to(CONFIG.parent.resolve()):
                raise ValueError("Expected file in scenarios")
            sources["data"] = file.read_text(encoding="utf-8-sig")
            sources["data_name"] = file.name
            workbook = None
            mode.value = "Replay"
            interval.value = case["intervalMs"]
            batch.value = case.get("batchSize") or (1 if interval.value else 500)
            repeat.value = case["repeat"]
            fresh.value = case["generateNewIds"]
        visibility()

    async def upload(event):
        nonlocal workbook
        try:
            name = event.file.name
            content = await event.file.read()
            if mode.value == "Generate":
                text = content.decode("utf-8-sig")
                schema(text)
                sources.update({"KDB schema": text, "schema_name": name})
            elif name.lower().endswith(".xlsx"):
                from openpyxl import load_workbook

                workbook = load_workbook(io.BytesIO(content), read_only=True, data_only=True)
                sheet.set_options(workbook.sheetnames, value=workbook.sheetnames[0])
                sources["data_name"] = name
            else:
                text = content.decode("utf-8-sig")
                replay(text)
                workbook = None
                sources.update(data=text, data_name=name)
            title.set_text("Custom run")
            visibility()
        except ImportError:
            ui.notify(
                "Install openpyxl in the simulator environment for XLSX",
                type="negative",
            )
        except Exception as error:
            ui.notify(str(error), type="negative")

    def submit(start_run):
        try:
            fields = None
            factor = None
            if mode.value == "Generate":
                count = int(orders.value)
                if not 1 <= count <= 100000:
                    raise ValueError("Enter 1–100,000 orders")
                fields = schema(sources["KDB schema"])
                day = (datetime.now(UTC) + timedelta(hours=8)).date().isoformat()
                rows = list(generate(fields, count, int(seed.value), day))
            else:
                text = (
                    worksheet_text(workbook, sheet.value) if workbook else sources.get("data", "")
                )
                rows = replay(text)
                if speed.value != "fixed":
                    factor = float(speed.value)
            if start_run:
                writer.start(
                    rows,
                    fields=fields,
                    repeat=int(repeat.value),
                    batch=1 if factor else int(batch.value),
                    interval=0 if factor else int(interval.value),
                    fresh=fresh.value,
                    speed=factor,
                )
            preview.clear()
            with preview:
                ui.label(
                    f"Input preview · first {min(len(rows), 8)} of {len(rows):,} events, before ID allocation"
                )
                ui.table(rows=rows[:8]).classes("w-full").props("flat dense")
        except Exception as error:
            ui.notify(str(error), type="negative")

    def refresh():
        events, unique = writer.counts
        elapsed = perf_counter() - writer.started if writer.busy else writer.elapsed
        status.set_text(f"{writer.status}   ·   {events:,} / {writer.total:,} events")
        stats.set_text(
            f"{unique:,} orders   ·   {elapsed:.1f} s   ·   {events / max(elapsed, 0.001):,.0f} events/s"
        )
        bar.value = events / max(writer.total, 1)
        start.set_enabled(not writer.busy)
        stop.set_enabled(writer.busy)

    uploader.on_upload(upload)
    mode.on_value_change(visibility)
    speed.on_value_change(visibility)
    load("Trading session")
    refresh()
    ui.timer(0.25, refresh)


if __name__ in {"__main__", "__mp_main__"}:
    ui.run(
        host="127.0.0.1",
        port=8088,
        show=False,
        reload=False,
        title="AlgoMonitor · Simulator",
    )
