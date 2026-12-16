// A browser keeps six connections per server. Template pictures can take a second each to render, so a screen of them
// would hold every connection and make the API calls wait. At most a few pictures load at once; the rest take turns.
const MAX_AT_ONCE = 3;
let active = 0;
const waiting = [];

function next() {
  while (active < MAX_AT_ONCE && waiting.length) {
    const grant = waiting.shift();
    active++;
    let released = false;
    grant(() => {
      if (released) return;
      released = true;
      active--;
      next();
    });
  }
}

// Calls grant(release) when a place is free; the caller must call release() when its picture has loaded or failed.
// Returns a function that withdraws a request that has not been granted yet.
export function acquireThumbSlot(grant) {
  waiting.push(grant);
  next();
  return () => {
    const index = waiting.indexOf(grant);
    if (index >= 0) waiting.splice(index, 1);
  };
}
