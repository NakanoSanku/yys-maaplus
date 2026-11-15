// Pure TypeScript ISO 18004 Byte-mode QR code generator (Versions 1-9, ECC Level L).
// Supports UTF-8 payloads up to 230 bytes, zero external dependencies.

const ALIGNMENT_POSITIONS: ReadonlyArray<readonly number[]> = [
  [],
  [], // V1
  [6, 18], // V2
  [6, 22], // V3
  [6, 26], // V4
  [6, 30], // V5
  [6, 34], // V6
  [6, 22, 38], // V7
  [6, 24, 42], // V8
  [6, 26, 46], // V9
];

interface VersionSpec {
  size: number;
  dataCodewords: number;
  ecPerBlock: number;
  blocks: number;
  blockDataLen: number;
}

// ISO 18004 ECC Level L specs for Versions 1..9 (Group 2 is always 0 blocks for 1..9 L).
const VERSION_SPECS_L: ReadonlyArray<VersionSpec | null> = [
  null,
  { size: 21, dataCodewords: 19, ecPerBlock: 7, blocks: 1, blockDataLen: 19 },
  { size: 25, dataCodewords: 34, ecPerBlock: 10, blocks: 1, blockDataLen: 34 },
  { size: 29, dataCodewords: 55, ecPerBlock: 15, blocks: 1, blockDataLen: 55 },
  { size: 33, dataCodewords: 80, ecPerBlock: 20, blocks: 1, blockDataLen: 80 },
  { size: 37, dataCodewords: 108, ecPerBlock: 26, blocks: 1, blockDataLen: 108 },
  { size: 41, dataCodewords: 136, ecPerBlock: 18, blocks: 2, blockDataLen: 68 },
  { size: 45, dataCodewords: 156, ecPerBlock: 20, blocks: 2, blockDataLen: 78 },
  { size: 49, dataCodewords: 194, ecPerBlock: 24, blocks: 2, blockDataLen: 97 },
  { size: 53, dataCodewords: 232, ecPerBlock: 30, blocks: 2, blockDataLen: 116 },
];

const GF_EXP = new Uint8Array(512);
const GF_LOG = new Uint8Array(256);
(() => {
  let x = 1;
  for (let i = 0; i < 255; i++) {
    GF_EXP[i] = x;
    GF_LOG[x] = i;
    x <<= 1;
    if (x & 0x100) {
      x ^= 0x11d;
    }
  }
  for (let i = 255; i < 512; i++) {
    GF_EXP[i] = GF_EXP[i - 255];
  }
})();

function gfMul(a: number, b: number): number {
  if (a === 0 || b === 0) return 0;
  return GF_EXP[GF_LOG[a] + GF_LOG[b]];
}

function rsGeneratorPoly(degree: number): number[] {
  let poly = [1];
  for (let i = 0; i < degree; i++) {
    const next = new Array<number>(poly.length + 1).fill(0);
    const root = GF_EXP[i];
    for (let j = 0; j < poly.length; j++) {
      next[j] ^= poly[j];
      next[j + 1] ^= gfMul(poly[j], root);
    }
    poly = next;
  }
  return poly;
}

function rsComputeEc(data: Uint8Array, ecCount: number): Uint8Array {
  const gen = rsGeneratorPoly(ecCount);
  const res = new Uint8Array(ecCount);
  for (let i = 0; i < data.length; i++) {
    const factor = data[i] ^ res[0];
    res.copyWithin(0, 1);
    res[ecCount - 1] = 0;
    for (let j = 0; j < ecCount; j++) {
      res[j] ^= gfMul(gen[j + 1], factor);
    }
  }
  return res;
}

function encodeFormatInfo(mask: number): number {
  // EC Level L = 0b01
  const data = (0b01 << 3) | mask;
  let rem = data << 10;
  const gen = 0b10100110111;
  for (let i = 4; i >= 0; i--) {
    if ((rem >> (i + 10)) & 1) {
      rem ^= gen << i;
    }
  }
  return ((data << 10) | rem) ^ 0b101010000010010;
}

function encodeVersionInfo(version: number): number {
  let rem = version << 12;
  const gen = 0b1111100100101;
  for (let i = 5; i >= 0; i--) {
    if ((rem >> (i + 12)) & 1) {
      rem ^= gen << i;
    }
  }
  return (version << 12) | rem;
}

function maskCondition(mask: number, r: number, c: number): boolean {
  switch (mask) {
    case 0:
      return (r + c) % 2 === 0;
    case 1:
      return r % 2 === 0;
    case 2:
      return c % 3 === 0;
    case 3:
      return (r + c) % 3 === 0;
    case 4:
      return (Math.floor(r / 2) + Math.floor(c / 3)) % 2 === 0;
    case 5:
      return ((r * c) % 2) + ((r * c) % 3) === 0;
    case 6:
      return (((r * c) % 2) + ((r * c) % 3)) % 2 === 0;
    case 7:
    default:
      return (((r + c) % 2) + ((r * c) % 3)) % 2 === 0;
  }
}

function penaltyScore(modules: Uint8Array, size: number): number {
  let penalty = 0;
  // Rule 1 & 3 (rows and cols)
  for (let r = 0; r < size; r++) {
    let runRow = 0;
    let lastRow = -1;
    let runCol = 0;
    let lastCol = -1;
    for (let c = 0; c < size; c++) {
      const vr = modules[r * size + c];
      if (vr === lastRow) {
        runRow += 1;
        if (runRow === 5) penalty += 3;
        else if (runRow > 5) penalty += 1;
      } else {
        runRow = 1;
        lastRow = vr;
      }

      const vc = modules[c * size + r];
      if (vc === lastCol) {
        runCol += 1;
        if (runCol === 5) penalty += 3;
        else if (runCol > 5) penalty += 1;
      } else {
        runCol = 1;
        lastCol = vc;
      }
    }
  }
  // Rule 2: 2x2 blocks
  for (let r = 0; r < size - 1; r++) {
    for (let c = 0; c < size - 1; c++) {
      const v = modules[r * size + c];
      if (
        v === modules[r * size + c + 1] &&
        v === modules[(r + 1) * size + c] &&
        v === modules[(r + 1) * size + c + 1]
      ) {
        penalty += 3;
      }
    }
  }
  // Rule 4: balance
  let dark = 0;
  for (let i = 0; i < modules.length; i++) {
    if (modules[i]) dark += 1;
  }
  const percent = (dark * 100) / (size * size);
  const k = Math.floor(Math.abs(percent - 50) / 5);
  return penalty + k * 10;
}

export function encodeQrMatrix(text: string): boolean[][] | null {
  const bytes = new TextEncoder().encode(text);
  let version = -1;
  for (let v = 1; v < VERSION_SPECS_L.length; v++) {
    const spec = VERSION_SPECS_L[v]!;
    // 4-bit mode + 8-bit count + payload bytes + 4-bit terminator rounded up
    if (2 + bytes.length <= spec.dataCodewords) {
      version = v;
      break;
    }
  }
  if (version === -1) return null;

  const spec = VERSION_SPECS_L[version]!;
  const bits: number[] = [];
  const pushBits = (val: number, len: number) => {
    for (let i = len - 1; i >= 0; i--) {
      bits.push((val >> i) & 1);
    }
  };

  pushBits(0b0100, 4); // Byte mode
  pushBits(bytes.length, 8);
  for (const b of bytes) pushBits(b, 8);

  const totalDataBits = spec.dataCodewords * 8;
  const terminator = Math.min(4, totalDataBits - bits.length);
  for (let i = 0; i < terminator; i++) bits.push(0);
  while (bits.length % 8 !== 0) bits.push(0);

  const dataCw = new Uint8Array(spec.dataCodewords);
  for (let i = 0; i < bits.length; i += 8) {
    let val = 0;
    for (let j = 0; j < 8; j++) val = (val << 1) | bits[i + j];
    dataCw[i >> 3] = val;
  }
  let padIdx = bits.length >> 3;
  let toggle = true;
  while (padIdx < spec.dataCodewords) {
    dataCw[padIdx++] = toggle ? 0xec : 0x11;
    toggle = !toggle;
  }

  // Build data + EC blocks and interleave
  const dataBlocks: Uint8Array[] = [];
  const ecBlocks: Uint8Array[] = [];
  for (let b = 0; b < spec.blocks; b++) {
    const start = b * spec.blockDataLen;
    const block = dataCw.subarray(start, start + spec.blockDataLen);
    dataBlocks.push(block);
    ecBlocks.push(rsComputeEc(block, spec.ecPerBlock));
  }

  const allBits: number[] = [];
  for (let i = 0; i < spec.blockDataLen; i++) {
    for (let b = 0; b < spec.blocks; b++) {
      pushBitsTo(allBits, dataBlocks[b][i], 8);
    }
  }
  for (let i = 0; i < spec.ecPerBlock; i++) {
    for (let b = 0; b < spec.blocks; b++) {
      pushBitsTo(allBits, ecBlocks[b][i], 8);
    }
  }
  const remainder = version >= 2 && version <= 6 ? 7 : 0;
  for (let i = 0; i < remainder; i++) allBits.push(0);

  const size = spec.size;
  const baseModules = new Uint8Array(size * size);
  const isFunction = new Uint8Array(size * size);

  const setFn = (r: number, c: number, dark: boolean) => {
    if (r < 0 || r >= size || c < 0 || c >= size) return;
    baseModules[r * size + c] = dark ? 1 : 0;
    isFunction[r * size + c] = 1;
  };

  const drawFinder = (r0: number, c0: number) => {
    for (let dr = -1; dr <= 7; dr++) {
      for (let dc = -1; dc <= 7; dc++) {
        const r = r0 + dr;
        const c = c0 + dc;
        if (r < 0 || r >= size || c < 0 || c >= size) continue;
        const inBox = dr >= 0 && dr <= 6 && dc >= 0 && dc <= 6;
        const dark =
          inBox &&
          (dr === 0 ||
            dr === 6 ||
            dc === 0 ||
            dc === 6 ||
            (dr >= 2 && dr <= 4 && dc >= 2 && dc <= 4));
        setFn(r, c, dark);
      }
    }
  };

  drawFinder(0, 0);
  drawFinder(0, size - 7);
  drawFinder(size - 7, 0);

  const centers = ALIGNMENT_POSITIONS[version];
  for (const rCenter of centers) {
    for (const cCenter of centers) {
      if (isFunction[rCenter * size + cCenter]) continue;
      for (let dr = -2; dr <= 2; dr++) {
        for (let dc = -2; dc <= 2; dc++) {
          const dark = Math.max(Math.abs(dr), Math.abs(dc)) !== 1;
          setFn(rCenter + dr, cCenter + dc, dark);
        }
      }
    }
  }

  for (let i = 8; i < size - 8; i++) {
    setFn(6, i, i % 2 === 0);
    setFn(i, 6, i % 2 === 0);
  }

  setFn(size - 8, 8, true); // Dark module

  // Reserve format info cells
  for (let i = 0; i <= 8; i++) {
    if (i !== 6) {
      setFn(8, i, false);
      setFn(i, 8, false);
    }
  }
  for (let i = 0; i < 8; i++) {
    setFn(8, size - 1 - i, false);
    if (i < 7) setFn(size - 1 - i, 8, false);
  }

  if (version >= 7) {
    const verBits = encodeVersionInfo(version);
    for (let i = 0; i < 18; i++) {
      const bit = ((verBits >> i) & 1) === 1;
      const r = Math.floor(i / 3);
      const c = size - 11 + (i % 3);
      setFn(r, c, bit);
      setFn(c, r, bit);
    }
  }

  // Place data bits zig-zag upward/downward
  let bitIdx = 0;
  let upward = true;
  for (let right = size - 1; right >= 1; right -= 2) {
    if (right === 6) right = 5;
    for (let step = 0; step < size; step++) {
      const r = upward ? size - 1 - step : step;
      for (const c of [right, right - 1]) {
        if (!isFunction[r * size + c]) {
          baseModules[r * size + c] = bitIdx < allBits.length ? allBits[bitIdx++] : 0;
        }
      }
    }
    upward = !upward;
  }

  let bestMask = 0;
  let bestScore = Number.POSITIVE_INFINITY;
  let bestGrid: Uint8Array | null = null;

  for (let mask = 0; mask < 8; mask++) {
    const candidate = new Uint8Array(baseModules);
    for (let r = 0; r < size; r++) {
      for (let c = 0; c < size; c++) {
        if (!isFunction[r * size + c] && maskCondition(mask, r, c)) {
          candidate[r * size + c] ^= 1;
        }
      }
    }
    const fmt = encodeFormatInfo(mask);
    for (let i = 0; i < 15; i++) {
      const bit = (fmt >> i) & 1;
      if (i < 6) candidate[8 * size + i] = bit;
      else if (i < 8) candidate[8 * size + i + 1] = bit;
      else candidate[8 * size + (size - 15 + i)] = bit;

      if (i < 8) candidate[(size - 1 - i) * size + 8] = bit;
      else if (i < 9) candidate[7 * size + 8] = bit;
      else candidate[(14 - i) * size + 8] = bit;
    }

    const score = penaltyScore(candidate, size);
    if (score < bestScore) {
      bestScore = score;
      bestMask = mask;
      bestGrid = candidate;
    }
  }

  const finalGrid = bestGrid ?? baseModules;
  void bestMask;
  const rows: boolean[][] = [];
  for (let r = 0; r < size; r++) {
    const row: boolean[] = [];
    for (let c = 0; c < size; c++) {
      row.push(finalGrid[r * size + c] === 1);
    }
    rows.push(row);
  }
  return rows;
}

function pushBitsTo(out: number[], val: number, len: number): void {
  for (let i = len - 1; i >= 0; i--) {
    out.push((val >> i) & 1);
  }
}

export function renderQrPathD(matrix: boolean[][], quietZone = 4): string {
  const parts: string[] = [];
  for (let r = 0; r < matrix.length; r++) {
    const row = matrix[r];
    for (let c = 0; c < row.length; c++) {
      if (row[c]) {
        parts.push(`M${c + quietZone},${r + quietZone}h1v1h-1z`);
      }
    }
  }
  return parts.join('');
}
