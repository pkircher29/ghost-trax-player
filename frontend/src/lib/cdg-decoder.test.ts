import { describe, expect, it } from 'vitest';
import { CDG_HEIGHT, CDG_WIDTH, CdgDecoder, PACKET_SIZE } from './cdg-decoder';

function makePacket(instruction: number, payload: number[] = []): Uint8Array {
  const pkt = new Uint8Array(PACKET_SIZE);
  pkt[0] = 0x09;
  pkt[1] = instruction;
  for (let i = 0; i < payload.length && i < 16; i++) {
    pkt[4 + i] = payload[i];
  }
  return pkt;
}

function concatPackets(packets: Uint8Array[]): Uint8Array {
  const out = new Uint8Array(packets.length * PACKET_SIZE);
  packets.forEach((p, idx) => out.set(p, idx * PACKET_SIZE));
  return out;
}

describe('CdgDecoder', () => {
  it('decodes color table, memory preset, border, and normal/XOR tiles accurately', () => {
    // Load palette color 1 = Phosphor Mint approx (0x2, 0xF, 0x8) -> (34, 255, 136)
    // low byte bits: R3 R2 R1 R0 G3 G2 -> R=2 (0010), G_hi=3 (11) => 0b001011 = 0x0B
    // high byte bits: G1 G0 B3 B2 B1 B0 -> G_lo=3 (11), B=8 (1000) => 0b111000 = 0x38
    const clutLow = new Array<number>(16).fill(0);
    clutLow[2] = 0x0b; // color 1 low
    clutLow[3] = 0x38; // color 1 high

    const tileNormal = [0, 1, 2, 3, ...new Array<number>(12).fill(0x3f)]; // row 2 (y=24..35), col 3 (x=18..23)
    const tileXor = [0, 1, 2, 3, ...new Array<number>(12).fill(0x3f)]; // XOR back to 0

    const stream = concatPackets([
      makePacket(30, clutLow),
      makePacket(1, [0, 0]),
      makePacket(2, [0]),
      makePacket(6, tileNormal),
      makePacket(38, tileXor),
    ]);

    const dec = new CdgDecoder(stream);
    expect(dec.numPackets).toBe(5);

    // At packet 3 (tile normal applied), pixel (x=18, y=24) must be color 1 = (34, 255, 136)
    const frame3 = dec.renderToRgba(3 / 300);
    expect(frame3.changed).toBe(true);
    const pIdx = (24 * CDG_WIDTH + 18) * 4;
    expect([frame3.rgba[pIdx], frame3.rgba[pIdx + 1], frame3.rgba[pIdx + 2], frame3.rgba[pIdx + 3]]).toEqual([
      34, 255, 136, 255,
    ]);

    // At packet 4 (tile XOR clears it back to color 0 = black)
    const frame4 = dec.renderToRgba(4 / 300);
    expect([frame4.rgba[pIdx], frame4.rgba[pIdx + 1], frame4.rgba[pIdx + 2]]).toEqual([0, 0, 0]);

    // Rewinding back to packet 3 restores mint pixels accurately
    const rewound = dec.renderToRgba(3 / 300);
    expect([rewound.rgba[pIdx], rewound.rgba[pIdx + 1], rewound.rgba[pIdx + 2]]).toEqual([34, 255, 136]);
  });

  it('handles checkpoints and long forward/backward seeks cleanly', () => {
    const packets: Uint8Array[] = [makePacket(1, [0, 0])];
    for (let i = 1; i < 3200; i++) {
      if (i === 1600) {
        packets.push(makePacket(6, [0, 1, 5, 5, ...new Array<number>(12).fill(0x3f)]));
      } else {
        packets.push(new Uint8Array(PACKET_SIZE));
      }
    }
    const dec = new CdgDecoder(concatPackets(packets));
    const after = dec.renderToRgba(2000 / 300);
    const px = (60 * CDG_WIDTH + 30) * 4;
    expect(after.rgba[px]).toBe(255); // default white color 1

    const before = dec.renderToRgba(1000 / 300);
    expect(before.rgba[px]).toBe(0); // black before packet 1600
    expect(after.rgba.length).toBe(CDG_WIDTH * CDG_HEIGHT * 4);
  });
});
