"""CDG player library: decode a CDG packet stream and render frames.

This module reads raw CDG subcode packets (24 bytes each, 300 packets per
second) and reconstructs the 300x216 16-color frame buffer.

It follows the OpenKJ / CD+G redbook layout:
  * Packet command byte must be 0x09 (masked with 0x3F)
  * Instruction is in byte 1 (masked with 0x3F)
  * Tile block instruction = 6 (normal), 38 (XOR)
  * Load color-table instructions = 30 (low), 31 (high)
  * Memory preset = 1, border preset = 2
  * Scroll preset = 20, scroll copy = 24
  * Define transparent color = 28
  * Tiles are 6 pixels wide by 12 pixels tall
  * Screen is 50 columns x 18 rows = 300 x 216
"""

from collections import OrderedDict
from dataclasses import dataclass
from typing import List, Optional, Tuple


PACKET_SIZE = 24
TILE_WIDTH = 6
TILE_HEIGHT = 12
SCREEN_TILE_COLS = 50
SCREEN_TILE_ROWS = 18
SCREEN_WIDTH = SCREEN_TILE_COLS * TILE_WIDTH    # 300
SCREEN_HEIGHT = SCREEN_TILE_ROWS * TILE_HEIGHT  # 216
PACKETS_PER_SECOND = 300

DEFAULT_PALETTE = [
    (0, 0, 0),         # 0  black  (background)
    (255, 255, 255),   # 1  white  (past/upcoming text)
    (0, 0, 255),       # 2  blue   (active line)
    (128, 128, 128),   # 3  gray   (unused)
    (0, 0, 0),
    (0, 0, 0),
    (0, 0, 0),
    (0, 0, 0),
    (0, 0, 0),
    (0, 0, 0),
    (0, 0, 0),
    (0, 0, 0),
    (0, 0, 0),
    (0, 0, 0),
    (0, 0, 0),
    (0, 0, 0),
]


@dataclass
class CDGFrame:
    index: int
    time: float
    pixels: bytes  # 300x216x3 bytes RGB buffer


@dataclass
class CDGState:
    current_idx: int
    screen: List[List[int]]
    palette: List[Tuple[int, int, int]]
    border_color_idx: int
    h_offset: int
    v_offset: int
    last_cmd_was_mempreset: bool


class CDGPlayer:
    """Decode and render CDG packet stream into RGB frames."""

    def __init__(
        self,
        data: bytes,
        palette: Optional[list] = None,
        max_cache_frames: int = 256,
    ):
        self.data = data
        self.initial_palette = palette if palette is not None else DEFAULT_PALETTE.copy()
        self.num_packets = len(data) // PACKET_SIZE
        self.max_cache_frames = max(0, int(max_cache_frames))
        self.frame_cache: "OrderedDict[int, CDGFrame]" = OrderedDict()
        self.checkpoints: dict[int, CDGState] = {}

        # Reset rendering state
        self._reset_state()

    def _reset_state(self):
        self.current_idx = -1
        self.screen = [[0] * SCREEN_WIDTH for _ in range(SCREEN_HEIGHT)]
        self.palette = list(self.initial_palette)
        self.border_color_idx = 0
        self.h_offset = 0
        self.v_offset = 0
        self.last_cmd_was_mempreset = False
        self._update_cached_palette()

    def _load_checkpoint(self, state: CDGState):
        self.current_idx = state.current_idx
        self.screen = [row[:] for row in state.screen]
        self.palette = list(state.palette)
        self.border_color_idx = state.border_color_idx
        self.h_offset = state.h_offset
        self.v_offset = state.v_offset
        self.last_cmd_was_mempreset = state.last_cmd_was_mempreset
        self._update_cached_palette()

    def _save_checkpoint(self) -> CDGState:
        return CDGState(
            current_idx=self.current_idx,
            screen=[row[:] for row in self.screen],
            palette=list(self.palette),
            border_color_idx=self.border_color_idx,
            h_offset=self.h_offset,
            v_offset=self.v_offset,
            last_cmd_was_mempreset=self.last_cmd_was_mempreset,
        )

    def _update_cached_palette(self):
        self.palette_bytes = [bytes(rgb) for rgb in self.palette]
        self.border_rgb = self.palette_bytes[self.border_color_idx]
        self.border_row = self.border_rgb * SCREEN_WIDTH
        self.left_border = self.border_rgb * 6
        self.right_border = self.border_rgb * 6

    def _decode_color(self, low: int, high: int) -> Tuple[int, int, int]:
        """Decode two 6-bit CDG color bytes to 24-bit RGB (OpenKJ mapping)."""
        red = 0
        if low & 0x20:
            red += 8
        if low & 0x10:
            red += 4
        if low & 0x08:
            red += 2
        if low & 0x04:
            red += 1

        green = 0
        if low & 0x02:
            green += 8
        if low & 0x01:
            green += 4
        if high & 0x20:
            green += 2
        if high & 0x10:
            green += 1

        blue = 0
        if high & 0x08:
            blue += 8
        if high & 0x04:
            blue += 4
        if high & 0x02:
            blue += 2
        if high & 0x01:
            blue += 1

        return (red * 17, green * 17, blue * 17)

    def _apply_tile(self, idx: int, xor: bool):
        """Decode and apply a 6x12 tile block to the screen."""
        off = idx * PACKET_SIZE
        color0 = self.data[off + 4] & 0x0F
        color1 = self.data[off + 5] & 0x0F
        tile_row = self.data[off + 6] & 0x1F
        tile_col = self.data[off + 7] & 0x3F

        if tile_row >= SCREEN_TILE_ROWS or tile_col >= SCREEN_TILE_COLS:
            return

        masks = (0x20, 0x10, 0x08, 0x04, 0x02, 0x01)
        base_x = tile_col * TILE_WIDTH
        base_y = tile_row * TILE_HEIGHT

        for row in range(TILE_HEIGHT):
            byte = self.data[off + 8 + row]
            for col in range(TILE_WIDTH):
                c = color1 if byte & masks[col] else color0
                x = base_x + col
                y = base_y + row
                if xor:
                    self.screen[y][x] ^= c
                else:
                    self.screen[y][x] = c

    def _apply_border(self, screen: list, color: int):
        """Paint the 12-pixel top/bottom and 6-pixel left/right borders."""
        for y in range(SCREEN_HEIGHT):
            if y < 12 or y >= SCREEN_HEIGHT - 12:
                screen[y] = [color] * SCREEN_WIDTH
            else:
                screen[y][:6] = [color] * 6
                screen[y][-6:] = [color] * 6

    def _apply_scroll(self, idx: int, scroll_type: str):
        """Apply horizontal/vertical scroll commands using list slicing."""
        off = idx * PACKET_SIZE
        color = self.data[off + 4] & 0x0F
        h_scroll = self.data[off + 5] & 0x3F
        v_scroll = self.data[off + 6] & 0x3F
        h_cmd = (h_scroll & 0x30) >> 4
        h_offset = h_scroll & 0x07
        v_cmd = (v_scroll & 0x30) >> 4
        v_offset = v_scroll & 0x0F

        # Horizontal scroll: shift 6 pixels left/right
        if h_cmd == 2:  # left
            for y in range(SCREEN_HEIGHT):
                left = self.screen[y][:6]
                fill = left if scroll_type == "copy" else [color] * 6
                self.screen[y] = self.screen[y][6:] + fill
        elif h_cmd == 1:  # right
            for y in range(SCREEN_HEIGHT):
                right = self.screen[y][-6:]
                fill = right if scroll_type == "copy" else [color] * 6
                self.screen[y] = fill + self.screen[y][:-6]

        # Vertical scroll: shift 12 pixels up/down
        if v_cmd == 2:  # up
            top = self.screen[:12]
            fill = top if scroll_type == "copy" else [[color] * SCREEN_WIDTH for _ in range(12)]
            self.screen[:] = self.screen[12:] + fill
        elif v_cmd == 1:  # down
            bottom = self.screen[-12:]
            fill = bottom if scroll_type == "copy" else [[color] * SCREEN_WIDTH for _ in range(12)]
            self.screen[:] = fill + self.screen[:-12]

        self.h_offset = min(h_offset, 5)
        self.v_offset = min(v_offset, 11)

    def _process_packets(self, target_idx: int):
        """Bring self.screen and state up to target_idx using checkpoints and increments."""
        if self.num_packets == 0:
            self.current_idx = -1
            return
        target_idx = max(0, min(target_idx, self.num_packets - 1))

        if target_idx < self.current_idx:
            # Seek backwards: load closest checkpoint at or before target
            chk_idx = -1
            for k in sorted(self.checkpoints.keys()):
                if k <= target_idx:
                    chk_idx = k
                else:
                    break
            if chk_idx != -1:
                self._load_checkpoint(self.checkpoints[chk_idx])
            else:
                self._reset_state()
        else:
            # Seek forwards: check if we can jump forward via checkpoint
            chk_idx = -1
            for k in sorted(self.checkpoints.keys()):
                if self.current_idx < k <= target_idx:
                    chk_idx = k
                elif k > target_idx:
                    break
            if chk_idx != -1:
                self._load_checkpoint(self.checkpoints[chk_idx])

        # Process packets incrementally up to target_idx
        palette_changed = False
        for idx in range(self.current_idx + 1, target_idx + 1):
            cmd = self.data[idx * PACKET_SIZE] & 0x3F
            if cmd != 9:
                continue

            instruction = self.data[idx * PACKET_SIZE + 1] & 0x3F
            off = idx * PACKET_SIZE

            if instruction == 1:  # memory preset
                color = self.data[off + 4] & 0x0F
                repeat = self.data[off + 5] & 0x0F
                if not (self.last_cmd_was_mempreset and repeat):
                    self.screen = [[color] * SCREEN_WIDTH for _ in range(SCREEN_HEIGHT)]
                self.last_cmd_was_mempreset = True

            elif instruction == 2:  # border preset
                self.border_color_idx = self.data[off + 4] & 0x0F
                self._apply_border(self.screen, self.border_color_idx)
                palette_changed = True
                self.last_cmd_was_mempreset = False

            elif instruction == 6:  # tile block normal
                self._apply_tile(idx, xor=False)
                self.last_cmd_was_mempreset = False

            elif instruction == 38:  # tile block XOR
                self._apply_tile(idx, xor=True)
                self.last_cmd_was_mempreset = False

            elif instruction == 20:  # scroll preset
                self._apply_scroll(idx, scroll_type="preset")
                self.last_cmd_was_mempreset = False

            elif instruction == 24:  # scroll copy
                self._apply_scroll(idx, scroll_type="copy")
                self.last_cmd_was_mempreset = False

            elif instruction == 30:  # load color table low
                for i in range(8):
                    self.palette[i] = self._decode_color(
                        self.data[off + 4 + i * 2],
                        self.data[off + 5 + i * 2],
                    )
                palette_changed = True
                self.last_cmd_was_mempreset = False

            elif instruction == 31:  # load color table high
                for i in range(8):
                    self.palette[i + 8] = self._decode_color(
                        self.data[off + 4 + i * 2],
                        self.data[off + 5 + i * 2],
                    )
                palette_changed = True
                self.last_cmd_was_mempreset = False

            elif instruction == 28:  # define transparent color
                self.last_cmd_was_mempreset = False
            else:
                self.last_cmd_was_mempreset = False

            # Save checkpoint every 1500 packets (5 seconds)
            if idx > 0 and idx % 1500 == 0:
                if idx not in self.checkpoints:
                    self.checkpoints[idx] = self._save_checkpoint()

        self.current_idx = target_idx
        if palette_changed:
            self._update_cached_palette()

    def render_frame(self, packet_index: int) -> CDGFrame:
        """Render the screen state at a given packet index into RGB bytes."""
        if packet_index in self.frame_cache:
            self.frame_cache.move_to_end(packet_index)
            return self.frame_cache[packet_index]

        self._process_packets(packet_index)

        # Generate flat RGB bytes applying h_offset and v_offset
        rows = []
        for y in range(SCREEN_HEIGHT):
            if y < 12 or y >= SCREEN_HEIGHT - 12:
                rows.append(self.border_row)
            else:
                src_y = min(SCREEN_HEIGHT - 1, y + self.v_offset)
                v_row = self.screen[src_y]
                indices = v_row[6 + self.h_offset : 294 + self.h_offset]
                active = b"".join(self.palette_bytes[idx] for idx in indices)
                rows.append(self.left_border + active + self.right_border)

        frame = CDGFrame(packet_index, packet_index / PACKETS_PER_SECOND, b"".join(rows))
        if self.max_cache_frames > 0:
            self.frame_cache[packet_index] = frame
            self.frame_cache.move_to_end(packet_index)
            while len(self.frame_cache) > self.max_cache_frames:
                self.frame_cache.popitem(last=False)
        return frame

    def iter_frames(self):
        """Yield every packet-aligned frame for playback."""
        for i in range(self.num_packets):
            yield self.render_frame(i)
