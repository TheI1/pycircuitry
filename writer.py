import pygame as pg

pg.init()

pg.display.set_caption("PyCircuitry")
window = pg.display.set_mode((800, 600), pg.RESIZABLE)

window_open = True


def make_wire_tiles(color: str) -> list[pg.Surface]:
    single = pg.Surface([16, 16])
    pg.draw.rect(single, color, pg.Rect(6, 6, 4, 4))
    tiles = [single.copy() for _ in range(16)]

    lines = [
        (0b0001, pg.Rect(0, 6, 6, 4)),
        (0b0010, pg.Rect(6, 0, 4, 6)),
        (0b0100, pg.Rect(10, 6, 6, 4)),
        (0b1000, pg.Rect(6, 10, 4, 6)),
    ]

    for i, tile in enumerate(tiles):
        [pg.draw.rect(tile, color, line) for (mask, line) in lines if mask & i > 0]
    return tiles


TILES = [pg.Surface([16, 16])]
TILES.extend(make_wire_tiles("red"))
TILES.extend(make_wire_tiles("green"))
or_gate = TILES[1 + 0b0111].copy()
pg.draw.circle(or_gate, "blue", (8, 8), 6)
pg.draw.rect(or_gate, "blue", [2, 8, 12, 6])
TILES.append(or_gate)
not_gate = TILES[1 + 0b1010].copy()
pg.draw.polygon(not_gate, "yellow", [(8, 2), (2, 12), (14, 12)])
TILES.append(not_gate)
and_gate = TILES[1 + 0b0111].copy()
pg.draw.circle(and_gate, "purple", (8, 8), 6)
pg.draw.rect(and_gate, "purple", [2, 8, 12, 6])
TILES.append(and_gate)

try:
    with open("save.chunk", "rb") as save:
        chunk = bytearray(save.read())
except FileNotFoundError:
    chunk = bytearray([0 for _ in range(64 * 64)])


def get_tile(x: int, y: int) -> int:
    return chunk[x + y * 64] if 0 <= x < 64 and 0 <= y < 64 else 0


def set_tile(x: int, y: int, tile: int):
    if 0 <= x < 64 and 0 <= y < 64:
        chunk[x + y * 64] = tile


def is_wire(x: int, y: int) -> bool:
    return 1 <= get_tile(x, y) <= 32


def is_wire_on(x: int, y: int) -> bool:
    return 17 <= get_tile(x, y) <= 32


def is_gate(x, y):
    return 33 <= get_tile(x, y) <= 35


def connectable_sides(x, y) -> int:
    if is_wire(x, y):
        return 0b1111
    else:
        match get_tile(x, y):
            case 33:  # or gate
                return 0b0111
            case 34:  # not gate
                return 0b1010
            case 35:  # and gate
                return 0b0111
            case _:
                return 0b0000


def update_wire(x, y):
    if is_wire(x, y):
        tile = 1
        tile += 0b0001 if connectable_sides(x - 1, y) & 0b0100 else 0
        tile += 0b0010 if connectable_sides(x, y - 1) & 0b1000 else 0
        tile += 0b0100 if connectable_sides(x + 1, y) & 0b0001 else 0
        tile += 0b1000 if connectable_sides(x, y + 1) & 0b0010 else 0
        tile += 16 if is_wire_on(x, y) else 0
        set_tile(x, y, tile)


def update_gate(x, y):
    if is_gate(x, y):
        out = False
        match get_tile(x, y):
            case 33:  # or
                out = is_wire_on(x - 1, y) or is_wire_on(x + 1, y)
            case 34:  # not
                out = not is_wire_on(x, y + 1)
            case 35:  # and
                out = is_wire_on(x - 1, y) and is_wire_on(x + 1, y)
        if out:
            enable_wire(x, y - 1)
        else:
            disable_wire(x, y - 1)


def update_tile(x, y):
    update_wire(x, y)
    update_gate(x, y)


def update_around(x, y):
    update_tile(mx, my)
    update_tile(x - 1, y)
    update_tile(x, y - 1)
    update_tile(x + 1, y)
    update_tile(x, y + 1)


def get_connected(x, y) -> tuple[list[tuple[int, int]], list[tuple[int, int]]]:
    checked = []
    gates = []
    queue = [(x, y)]
    while len(queue) > 0:
        x, y = queue.pop()
        if (x, y) not in checked and is_wire(x, y):
            checked.append((x, y))
            queue.append((x - 1, y))
            queue.append((x, y - 1))
            queue.append((x + 1, y))
            queue.append((x, y + 1))
        if is_gate(x, y) and (x, y) not in gates:
            gates.append((x, y))
    return checked, gates


def enable_wire(x, y):
    if is_wire_on(x, y):
        return
    wires, gates = get_connected(x, y)
    for wx, wy in wires:
        if not is_wire_on(wx, wy):
            set_tile(wx, wy, get_tile(wx, wy) + 16)

    for gx, gy in gates:
        update_gate(gx, gy)


def disable_wire(x, y):
    if not is_wire_on(x, y):
        return
    wires, gates = get_connected(x, y)
    for wx, wy in wires:
        if is_wire_on(wx, wy):
            set_tile(wx, wy, get_tile(wx, wy) - 16)

    for gx, gy in gates:
        update_gate(gx, gy)


brush_mode = ""
brush_tile = 1
selection_pos = (0, 0)
selection_size = (0, 0)
select_mode = 0

clipboard = bytearray()
clipboard_width = 1

while window_open:
    for event in pg.event.get():
        match event.type:
            case pg.QUIT:
                window_open = False
            case pg.KEYDOWN:
                if 48 <= event.key <= 57:
                    num = event.key - 48
                    if num == 1:
                        brush_tile = 1
                    if 2 <= num <= 4:
                        brush_tile = 31 + num
                elif event.key == pg.K_s:
                    # cycle 0-3
                    select_mode = select_mode + 1 if select_mode < 3 else 0
                elif event.key in {pg.K_c, pg.K_x} and select_mode in {2, 3, 4}:
                    clipboard_width, height = selection_size
                    sx, sy = selection_pos
                    clipboard.clear()
                    for y in range(height):
                        for x in range(clipboard_width):
                            clipboard.append(get_tile(x + sx, y + sy))
                            if event.key == pg.K_x:
                                set_tile(
                                    x + sx, y + sy, 0
                                )  # clear as well if x was pressed
                    select_mode = 4
                elif event.key == pg.K_v and select_mode == 4:
                    clipboard_width, height = selection_size
                    sx, sy = selection_pos
                    for y in range(height):
                        for x in range(clipboard_width):
                            set_tile(x + sx, y + sy, clipboard[x + y * clipboard_width])

    for y in range(64):
        row = chunk[y * 64 : y * 64 + 64]
        for x, tile in enumerate(row):
            window.blit(TILES[tile], (x * 16, y * 16))

    mx, my = (p // 16 for p in pg.mouse.get_pos())

    if get_tile(mx, my) == 0:
        preview = TILES[brush_tile].copy()
        preview.set_alpha(128)
        window.blit(preview, [mx * 16, my * 16, 16, 16])
    pg.draw.rect(window, "green", [mx * 16, my * 16, 16, 16], 2)

    if select_mode > 0:
        if select_mode == 1:
            selection_pos = (mx, my)
            selection_size = (1, 1)
        elif select_mode == 2:
            selection_size = (
                max(1, mx + 1 - selection_pos[0]),
                max(1, my + 1 - selection_pos[1]),
            )
        elif select_mode == 4:
            selection_pos = (mx, my)

        # draw the selection bounding box
        dimensions = [*selection_pos, *selection_size]
        pg.draw.rect(window, "teal", [d * 16 for d in dimensions], 2)

    left_click, middle_click, right_click = pg.mouse.get_pressed()

    if left_click:
        set_tile(mx, my, brush_tile)
        update_around(mx, my)
        enable_wire(mx, my)
        disable_wire(mx, my)

    if right_click:
        set_tile(mx, my, 0)
        update_around(mx, my)
        enable_wire(mx, my)
        disable_wire(mx, my)

    if middle_click:
        if brush_mode == "":
            brush_mode = "disable" if is_wire_on(mx, my) else "enable"
        if brush_mode == "enable":
            enable_wire(mx, my)
        elif brush_mode == "disable":
            disable_wire(mx, my)
    else:
        brush_mode = ""

    pg.display.flip()

with open("save.chunk", "wb") as save:
    save.write(chunk)

pg.quit()
