// Playback state over a list of steps. Every control only moves an index, so
// stepping backward costs the same as stepping forward.

const BASE_INTERVAL_MS = 500;

export class Player {
  constructor(onChange) {
    this._onChange = onChange;
    this._timer = null;
    this.length = 0;
    this.index = 0;
    this.playing = false;
    this.speed = 1;
  }

  load(length) {
    this._stop();
    this.length = length;
    this.index = 0;
    this._onChange();
  }

  get atEnd() {
    return this.index >= this.length - 1;
  }

  seek(index) {
    if (!this.length) return;
    this.index = Math.max(0, Math.min(this.length - 1, index));
    this._onChange();
  }

  // Manual navigation pauses playback.
  step(delta) {
    this._stop();
    this.seek(this.index + delta);
  }

  jump(index) {
    this._stop();
    this.seek(index);
  }

  toggle() {
    if (this.playing) this.pause();
    else this.play();
  }

  play() {
    if (this.length < 2) return;
    if (this.atEnd) this.index = 0;
    this.playing = true;
    this._schedule();
    this._onChange();
  }

  pause() {
    this._stop();
    this._onChange();
  }

  setSpeed(speed) {
    this.speed = speed;
    if (this.playing) {
      clearTimeout(this._timer);
      this._schedule();
    }
  }

  _stop() {
    this.playing = false;
    clearTimeout(this._timer);
    this._timer = null;
  }

  _schedule() {
    this._timer = setTimeout(() => {
      if (!this.playing) return;
      this.index += 1;
      if (this.atEnd) this._stop();
      else this._schedule();
      this._onChange();
    }, BASE_INTERVAL_MS / this.speed);
  }
}
