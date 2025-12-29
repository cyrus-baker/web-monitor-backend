from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from pathlib import Path
from quantify_adapter import (
    get_all_runs,
    parse_run,
    get_metadata,
    get_dataset,
    draw_figure,
    to_gridded_dataset,
)
import json
from plotly.utils import PlotlyJSONEncoder

from fastapi.middleware.gzip import GZipMiddleware

from typing import Optional, Literal

app = FastAPI()

app.add_middleware(GZipMiddleware, minimum_size=1000)


base_dir = Path("/tmp/quantify-data")


@app.get("/", response_class=HTMLResponse)
async def root():
    html_file = Path(__file__).parent / "plotly_viewer.html"
    return html_file.read_text(encoding="utf-8")


@app.get("/v1/experiments")
async def get_experiments():
    return {
        str(i): str(d.name) for (i, d) in enumerate(base_dir.iterdir()) if d.is_dir()
    }


def get_experiment_from_id(experiment_id: str) -> Optional[Path]:
    experiment_dir_list = [d for d in base_dir.iterdir() if d.is_dir()]
    try:
        return experiment_dir_list[int(experiment_id)]
    except IndexError:
        return None


def get_run_from_id(experiment_id: str, run_id: str) -> Optional[Path]:
    experiment_dir = get_experiment_from_id(experiment_id)
    if experiment_dir is None:
        return None
    run_dir_list = get_all_runs(experiment_dir)
    try:
        return run_dir_list[int(run_id)]
    except IndexError:
        return None



@app.get("/v1/experiments/{experiment_id}/runs")
async def get_runs(experiment_id: str):
    experiment_dir = get_experiment_from_id(experiment_id)
    if experiment_dir is None:
        return {"error": "Experiment not found"}

    all_runs = get_all_runs(experiment_dir)
    return {str(i): str(d.name) for (i, d) in enumerate(all_runs)}



@app.get("/v1/experiments/{experiment_id}/runs/{run_id}")
async def get_run_info(experiment_id: str, run_id: str):
    run_dir = get_run_from_id(experiment_id, run_id)
    if run_dir is None:
        return {"error": "Run not found"}
    return parse_run(run_dir)


@app.get("/v1/experiments/{experiment_id}/runs/{run_id}/metadata")
async def get_run_metadata(experiment_id: str, run_id: str) -> dict:
    run_dir = get_run_from_id(experiment_id, run_id)
    if run_dir is None:
        return {"error": "Run not found"}
    return get_metadata(run_dir)



@app.get("/v1/experiments/{experiment_id}/runs/{run_id}/base_figure")
async def get_run_base_figure(
    experiment_id: str,
    run_id: str,
    figure_type: Literal[
        "amp", "phase", "real", "imag", "power", "original"
    ] = "original",
    elec_delay: float = 0.0,
) -> dict:
    run_dir = get_run_from_id(experiment_id, run_id)
    if run_dir is None:
        return {"error": "Run not found"}

    dset = get_dataset(run_dir)

    if len(dset.coords) % 2 == 0:
        dset = to_gridded_dataset(dset)

    return {
        "figures": json.dumps(
            draw_figure(dset, type=figure_type, elec_delay=elec_delay),
            cls=PlotlyJSONEncoder,
        )
    }


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="127.0.0.1", port=8000)
