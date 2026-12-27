import argparse
import hashlib
from pathlib import Path

import klayout.db as db
import klayout.lay as lay


def export(gds, palette, directory, width):
    view = lay.LayoutView()
    view.set_config("grid-visible", "false")
    view.set_config("text-visible", "false")
    view.set_config("ghost-cells-visible", "false")
    view.set_config("min-inst-label-size", "3000")
    index = view.load_layout(str(gds))
    layout = view.active_cellview().layout()
    top = layout.top_cell()
    if top.name != "kwt_e203_soc_top":
        raise ValueError(top.name)
    tile, = [inst for inst in top.each_inst() if inst.cell.name == "fc1_bridge"]
    view.select_cell(top.cell_index(), index)
    view.max_hier()
    view.load_layer_props(str(palette), False)
    directory.mkdir(parents=True, exist_ok=True)

    def render(name, region, numbers):
        # Keep the original FreePDK45 colors, fill patterns and layer order.
        found = set()
        for entry in view.each_layer():
            visible = entry.source_layer in numbers and entry.source_datatype == 0
            entry.visible = visible
            if visible:
                found.add(entry.source_layer)
        if found != set(numbers):
            raise ValueError((name, found))
        height = round(width*region.height()/region.width())
        path = directory/(name+".png")
        # Store the matching physical viewport alongside the native pixels.
        view.resize(width, height)
        view.zoom_box(region)
        view.save_image_with_options(str(path), width, height, 1, 3, 1.0, region, False)
        if path.stat().st_size == 0:
            raise ValueError(path)
        print("KLAYOUT_VIEW", path.name, region, width, height, flush=True)

    # The west-edge g_rdata[0] pin is 641.27 um above the macro origin.
    origin = tile.dbbox()
    x, y = origin.left, origin.bottom + 641.27
    render("routing", db.DBox(-38, -38, 3518, 3518), {13, 15, 19})
    render("interconnect", db.DBox(x-9, y-4, x+5, y+4), set(range(13, 20)))
    with gds.open("rb") as stream:
        print("GDS_SHA256", hashlib.file_digest(stream, "sha256").hexdigest())


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("gds", type=Path)
    parser.add_argument("palette", type=Path)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--width", type=int, default=1568)
    args = parser.parse_args()
    export(args.gds, args.palette, args.directory, args.width)
