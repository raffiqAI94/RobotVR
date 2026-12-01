// Keeps the cockpit centred on whoever is wearing the headset, without anybody pressing anything. One headset passes
// through many hands at an exhibition: every time it goes on, the view, the camera and the panels line up with that person.
//
// AutoCentre decides WHEN, from the head's movement alone:
//   settling  on a head: the cockpit goes along with it until it has been steady for a moment, then everything is lined up
//   locked    being used: the cockpit stays where it is (Deck.follow looks after somebody who steps or turns away)
//   off       not on a head: asleep, not tracked, held at an angle, or lying still on a table. Inputs do not count.
const DEG = 180 / Math.PI;
export const WORN = { gap: 800, lost: 400, pitch: 60, roll: 45, tilt: 500, still: 4000, stillMove: 0.002, stillTurn: 0.15, steady: 600, longest: 4000 };

function pose(h) {
  const f = [-h[8], -h[9], -h[10]];
  return { p: [h[12], h[13], h[14]], f, pitch: Math.asin(Math.max(-1, Math.min(1, f[1]))) * DEG, roll: Math.atan2(h[1], h[5]) * DEG };
}
const apart = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1], a[2] - b[2]);
const angle = (a, b) => Math.acos(Math.max(-1, Math.min(1, a[0] * b[0] + a[1] * b[1] + a[2] * b[2]))) * DEG;

export class AutoCentre {
  constructor() { this.state = 'settling'; this.last = this.prev = this.lost = this.tilted = this.ref = this.steady = this.worn = null; this.dropped = false; }
  // The headset is being put on (or the headset's own recentre was used): line up again.
  begin() { this.state = 'settling'; this.steady = this.worn = this.tilted = this.ref = null; }
  // The session was hidden: the headset came off.
  drop() { if (this.state !== 'off') { this.state = 'off'; this.dropped = true; } this.ref = null; this.worn = this.steady = null; this.prev = null; }

  // Every frame. head = the head's matrix, or null when it is not tracked. Returns
  //   off      it has just come off a head: whatever was pressed or pushed no longer counts
  //   align    go along with the head in this frame
  //   centred  it has just settled on somebody: line everything up now
  step(t, head) {
    const out = { off: this.dropped, align: false, centred: false }; this.dropped = false;
    const dt = this.last == null ? 0 : t - this.last; this.last = t;
    const off = () => { if (this.state !== 'off') { this.state = 'off'; out.off = true; } this.worn = this.steady = null; };
    if (!head) {
      if (this.lost == null) this.lost = t;
      if (t - this.lost > WORN.lost) { off(); this.ref = null; }
      return out;
    }
    const broken = dt > WORN.gap || (this.lost != null && t - this.lost > WORN.lost); this.lost = null;
    const a = pose(head), b = this.prev; this.prev = a;
    const moved = b ? apart(a.p, b.p) : 0, turned = b ? angle(a.f, b.f) : 0, level = Math.abs(a.pitch) < WORN.pitch && Math.abs(a.roll) < WORN.roll;
    if (broken) { off(); this.begin(); }                                              // asleep, or tracking came back: a new start
    else if (b && dt < 200 && (moved > 0.5 || turned > 60) && this.state === 'locked') this.begin();   // tracking jumped: where it is now is what counts
    if (this.state === 'off') {
      if (!level) { this.tilted = t; return out; }
      const r = this.ref;                                                             // lying still: only movement wakes it
      if (r && apart(a.p, r.p) < 0.01 && angle(a.f, r.f) < 1) return out;
      if (this.tilted != null && t - this.tilted < 150) return out;
      this.begin();
    }
    if (!level) { if (this.tilted == null) this.tilted = t; } else this.tilted = null;
    if (this.state === 'settling') {
      if (!level) { this.steady = null; if (t - this.tilted > WORN.tilt) { off(); this.ref = null; } return out; }
      if (this.worn == null) this.worn = t;
      out.align = true;
      const s = dt / 1000, calm = b && dt > 0 && dt < 300 && turned / s < 40 && moved / s < 0.4 && Math.abs(a.pitch) < 40 && Math.abs(a.roll) < 25;
      if (!calm) this.steady = null; else if (this.steady == null) this.steady = t;
      if ((this.steady != null && t - this.steady >= WORN.steady) || t - this.worn >= WORN.longest) { this.state = 'locked'; this.ref = { p: a.p, f: a.f, t }; out.centred = true; }
      return out;
    }
    if (this.tilted != null && t - this.tilted > WORN.tilt) { off(); this.ref = null; return out; }
    // Nobody can hold their head this still: it is lying on a table or standing on its stand.
    const r = this.ref;
    if (!r || apart(a.p, r.p) > WORN.stillMove || angle(a.f, r.f) > WORN.stillTurn) this.ref = { p: a.p, f: a.f, t };
    else if (t - r.t > WORN.still) off();                                             // ref stays: movement from here wakes it
    return out;
  }
}

// When to start following, and when it has caught up: something has to last before anything moves, and then it moves gently.
export class Dwell {
  constructor(ms) { this.ms = ms; this.since = null; this.on = false; }
  // want = the reason holds now; done = caught up. Returns true while it should be moving.
  step(t, want, done) {
    if (this.on) { if (done) { this.on = false; this.since = null; } return this.on; }
    if (!want) { this.since = null; return false; }
    if (this.since == null) this.since = t;
    return this.on = t - this.since >= this.ms;
  }
  clear() { this.since = null; this.on = false; }
}
