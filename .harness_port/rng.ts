// Python random.Random (MT19937) compatible port for deterministic replay.
export class PyRandom {
  private mt = new Uint32Array(624);
  private index = 624;
  constructor(seed: number) {
    const key: number[] = [];
    let n = Math.abs(Math.trunc(seed));
    while (n > 0) { key.push(n % 4294967296); n = Math.floor(n / 4294967296); }
    if (key.length === 0) key.push(0);
    this.mt[0] = 19650218;
    for (let i = 1; i < 624; i++) {
      const prev = this.mt[i - 1];
      this.mt[i] = (Math.imul(1812433253, prev ^ (prev >>> 30)) + i) >>> 0;
    }
    let i = 1, j = 0;
    const k = Math.max(624, key.length);
    for (let cnt = 0; cnt < k; cnt++) {
      const prev = this.mt[i - 1];
      let v = (this.mt[i] ^ Math.imul(prev ^ (prev >>> 30), 1664525)) + key[j] + j;
      this.mt[i] = v >>> 0;
      i++; j++;
      if (i >= 624) { this.mt[0] = this.mt[623]; i = 1; }
      if (j >= key.length) j = 0;
    }
    for (let cnt = 0; cnt < 623; cnt++) {
      const prev = this.mt[i - 1];
      let v = (this.mt[i] ^ Math.imul(prev ^ (prev >>> 30), 1566083941)) - i;
      this.mt[i] = v >>> 0;
      i++;
      if (i >= 624) { this.mt[0] = this.mt[623]; i = 1; }
    }
    this.mt[0] = 0x80000000;
  }
  private genrand(): number {
    if (this.index >= 624) {
      for (let i = 0; i < 624; i++) {
        const y = (this.mt[i] & 0x80000000) | (this.mt[(i + 1) % 624] & 0x7fffffff);
        let nxt = this.mt[(i + 397) % 624] ^ (y >>> 1);
        if (y % 2 !== 0) nxt = (nxt ^ 0x9908b0df) >>> 0;
        this.mt[i] = nxt >>> 0;
      }
      this.index = 0;
    }
    let y = this.mt[this.index++];
    y ^= y >>> 11;
    y ^= (y << 7) & 0x9d2c5680;
    y ^= (y << 15) & 0xefc60000;
    y ^= y >>> 18;
    return y >>> 0;
  }
  random(): number {
    const a = this.genrand() >>> 5;
    const b = this.genrand() >>> 6;
    return (a * 67108864.0 + b) * (1.0 / 9007199254740992.0);
  }
  uniform(low: number, high: number): number {
    return low + (high - low) * this.random();
  }
}
