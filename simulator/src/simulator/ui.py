from threading import Event, Thread
from time import perf_counter

from nicegui import ui

from .config import CONFIG, database, load_config, resolve_scenario
from .main import execute
from .metrics import Progress
from .sqlite_writer import reset


class Controller:
    """One writer shared by all local browser tabs."""

    def __init__(self, path):
        self.path = path
        self.stop = Event()
        self.state = "Idle"
        self.report = Progress(0, 0, 0, 0, 0)
        self.worker = None

    @property
    def busy(self):
        return bool(self.worker and self.worker.is_alive())

    def start(self, case, settings):
        if self.busy:
            return

        # Initialise run statistics
        self.stop.clear()
        self.report = Progress(0, 0, 0, 0, 0)
        self.started = perf_counter()
        self.state = "Running"

        def progress(value):
            self.report = value

        def replay():
            try:
                execute(self.path, case, overrides=settings, stop=self.stop, progress=progress)
                self.state = "Stopped" if self.stop.is_set() else "Completed"
            except Exception as error:
                self.state = f"Failed · {error}"

        # Open SQLite on the worker thread
        self.worker = Thread(target=replay, daemon=True)
        self.worker.start()


def main(path=CONFIG, port=8088):
    controller = Controller(path)
    config = load_config(path)
    reset_path = database(path)
    files = sorted(
        str(p.relative_to(path.parent)).replace(chr(92), "/")
        for p in (path.parent / "orders").glob("*.csv")
    )

    @ui.page("/")
    def panel():
        ui.colors(primary="#116458")
        ui.query("body").style("background:#f2f6f7;color:#173344")
        with ui.column().classes("w-full max-w-3xl mx-auto p-6 gap-5"):
            with ui.row().classes("w-full items-center justify-between"):
                ui.label("Order simulator").classes("text-3xl font-bold")
                state = ui.badge("Idle").classes("text-sm px-3 py-2")

            # Configure the replay
            with ui.card().classes("w-full p-6 gap-5"):
                with ui.grid(columns=2).classes("w-full gap-5"):
                    case = ui.select(
                        list(config["cases"]), label="Scenario", value=config["defaultCase"]
                    )
                    file = ui.select(files, label="CSV file")
                    repeat = ui.number("Repeat", min=1, step=1)
                    interval = ui.number("Interval (ms)", min=0, step=1)
                    size = ui.number("Batch size", min=1, max=100000, step=1)
                    fresh = ui.switch("Generate new IDs")
                ui.label(
                    "Interval applies between committed batches. Changes last for this run only."
                ).classes("text-grey-8")

                # Load the selected YAML defaults
                def load():
                    settings = resolve_scenario(config, case.value)
                    file.value = settings["file"]
                    repeat.value = settings["repeat"]
                    interval.value = settings["intervalMs"]
                    size.value = settings["batchSize"]
                    size.props('placeholder="Auto"')
                    fresh.value = settings["generateNewIds"]

                case.on_value_change(load)
                load()

                def start():
                    values = [repeat.value, interval.value, size.value]
                    if any(v is None or not float(v).is_integer() for v in values[:2]) or (
                        size.value is not None and not float(size.value).is_integer()
                    ):
                        ui.notify("Enter whole numbers", type="warning")
                        return
                    controller.start(
                        case.value,
                        dict(
                            file=file.value,
                            repeat=int(repeat.value),
                            intervalMs=int(interval.value),
                            batchSize=None if size.value is None else int(size.value),
                            generateNewIds=fresh.value,
                        ),
                    )

                # Confirm the selected database before clearing rows
                with ui.dialog() as dialog, ui.card():
                    ui.label("Clear all target_state rows?").classes("text-lg font-bold")
                    ui.label(str(reset_path))
                    ui.label("Restart or reconcile the backend afterwards to reload the store.")

                    def clear():
                        dialog.close()
                        if controller.busy:
                            return
                        try:
                            reset(reset_path)
                            controller.state = "Cleared"
                            controller.report = Progress(0, 0, 0, 0, 0)
                        except Exception as error:
                            ui.notify(str(error), type="negative")

                    with ui.row():
                        ui.button("Cancel", on_click=dialog.close).props("flat")
                        ui.button("Clear orders", on_click=clear, color="negative")

                with ui.row().classes("w-full items-center"):
                    run = ui.button("Start", on_click=start)
                    stop = ui.button("Stop", on_click=controller.stop.set).props("outline")
                    ui.space()
                    wipe = ui.button(
                        "Reset database", on_click=dialog.open, color="negative"
                    ).props("flat")

            # Display committed events and average throughput
            with ui.card().classes("w-full p-6"):
                events = ui.label().classes("text-xl font-bold")
                bar = ui.linear_progress(value=0, show_value=False)
                with ui.row().classes("w-full justify-between"):
                    orders = ui.label()
                    rate = ui.label()
                    elapsed = ui.label()

            def render():
                p = controller.report
                busy = controller.busy
                seconds = perf_counter() - controller.started if busy else p.elapsed
                state.set_text(controller.state)
                events.set_text(f"{p.events:,} / {p.total:,} events")
                bar.value = p.events / p.total if p.total else 0
                orders.set_text(f"{p.orders:,} unique orders")
                rate.set_text(f"{p.events / seconds if seconds else 0:,.1f} events/s")
                elapsed.set_text(f"{seconds:.1f} s elapsed")
                stop.set_enabled(busy)
                for control in (run, wipe, case, file, repeat, interval, size, fresh):
                    control.set_enabled(not busy)

            render()
            ui.timer(0.25, render)

    ui.run(host="127.0.0.1", port=port, title="Order simulator", show=False, reload=False)
