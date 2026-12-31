"""Offline observer proposal. No actuator, live sensor, runtime import or trial override."""
from collections import deque
from dataclasses import dataclass
from enum import Enum

MIB = 1 << 20
GIB = 1024*MIB
BLOCK = 300_000
GROUPS = (6, 12, 24, 48, 96)  # 30, 60, 120, 240 and 480 minutes per lower median
# Number of fixed slots and total bytes per slot, including its header.
SLOTS = {'health': (120, 1024), 'minutes': (1440, 2048), 'terminal': (1, 65536)}
SLOTS.update({f'actor{i}': (20, 512) for i in range(4)})
SLOTS['pilot'] = (512, 512)  # validation only, complete compact ledger without overwriting
# Each predicate needs positive evidence from its own source. See OBSERVER.md.
REQUIRED = frozenset("""
    inputs containment loopback roster no_write no_restart host_reserve ownership
    queue_census service supervisor log_integrity
""".split())
EXIT = frozenset("""
    stop_admissions paused isolated no_write no_restart operations_retired
    owned_processes_gone port_free secrets_removed stage_removed summary_sealed
""".split())


class State(str, Enum):
    NORMAL = 'normal'
    UNHEALTHY = 'unhealthy'
    UNKNOWN = 'unknown'


@dataclass(frozen=True)
class Decision:
    state: State
    why: tuple


def check_facts(facts, keys):
    """None or absent is unknown. Only literal booleans count as attestations."""
    failed, missing = [], []
    if type(facts) is not dict:
        return [], ['missing-checks']
    for k in sorted(keys):
        if facts.get(k) is False:
            failed.append(k)
        elif facts.get(k) is not True:
            missing.append(k)
    if set(facts) - keys:
        missing.append('schema')
    return failed, missing


def decide(failed, missing):
    state = State.UNHEALTHY if failed else State.UNKNOWN if missing else State.NORMAL
    return Decision(state, tuple(failed + missing))


def nat(n):
    return type(n) is int and n >= 0


def reserves(physical, commit, tools_free, repo_free, scratch, mutable):
    checks = dict(physical=(physical, 2*GIB, True), commit=(commit, 2*GIB, True),
                  tools=(tools_free, 102*GIB+1, True), repo=(repo_free, 4*GIB+1, True),
                  scratch=(scratch, 4*GIB, False), mutable=(mutable, 64*MIB, False))
    facts = {name: (value >= boundary) == minimum if nat(value) else None
             for name, (value, boundary, minimum) in checks.items()}
    return decide(*check_facts(facts, checks.keys()))


def slot(section, serial, size):
    """Pure offset calculation, no file access. The consumer must independently validate continuity."""
    if type(section) is not str or section not in SLOTS or not nat(serial) or not nat(size) or not 0 < size <= SLOTS[section][1]:
        return None
    if section == 'pilot' and serial >= SLOTS[section][0]:
        return None
    offset = 0
    for key, (count, width) in SLOTS.items():
        if key == section:
            return offset + (serial % count)*width
        offset += count*width


def valid_ids(ids):
    return type(ids) in (tuple, list) and all(nat(x) for x in ids) and len(set(ids)) == len(ids)


def recoveries(connected_ms, ledger):
    """Check every report from login. Return the unique required (GC, first eligible reading) pairs."""
    if type(ledger) not in (tuple, list) or not 2 <= len(ledger) <= SLOTS['pilot'][0]:
        return None
    pairs, pending = [], None
    for i, entry in enumerate(ledger):
        if type(entry) is not tuple or len(entry) != 3 or not all(nat(v) for v in entry):
            return None
        number, ms, gc = entry
        if number != i or not i and ms != 0:
            return None
        if i:
            _, before, prior = ledger[i-1]
            if not 0 < ms - before < 20_000 or gc - prior not in (0, 1):
                return None
            if gc > prior and ms >= 120_000:
                if pending is not None:
                    return None
                pending = ms
        if pending is not None and ms-pending >= 30_000:
            if ms-pending >= 40_000:
                return None
            pairs.append((pending, ms))
            pending = None
    if pending is not None or not 0 <= connected_ms - ledger[-1][1] < 20_000:
        return None
    return pairs


def comparable(opening, connected_ms, ledger, cuts):
    """Validation only. Cuts bind each eligible pulse to aligned before, type and after totals."""
    if not nat(opening) or not 0 < opening < 512 or not nat(connected_ms) or not 1_200_000 <= connected_ms <= 1_800_000:
        return False
    required = recoveries(connected_ms, ledger)
    if not required or type(cuts) not in (tuple, list) or len(cuts) != len(required) or len(cuts) < 2:
        return False
    baseline = None
    previous = None
    for row, expected in zip(cuts, required):
        if type(row) is not tuple or len(row) != 6:
            return False
        when, pulse, read, before, types, after = row
        if (not all(nat(x) for x in (when, pulse, read, before, after)) or (when, pulse) != expected
                or not pulse <= read < when+40_000 or read > connected_ms
                or (previous is not None and when <= previous)
                or type(types) is not tuple or len(types) != 6 or not all(nat(n) for n in types)
                or not 0 < sum(types) == before == after <= opening + 96):
            return False
        if baseline is None:
            baseline = types
        if sum(max(0, v-b) for v, b in zip(types, baseline)) > 8:
            return False
        previous = read
    return cuts[-1][2] - cuts[0][2] >= BLOCK


def custody(issued, live, released, due):
    """One closed audit interval, including pending IDs brought forward from the last one."""
    if not all(valid_ids(s) for s in (issued, live, released, due)):
        return None
    current, final = set(live), set(released)
    if current & final or set(issued) != current | final or not set(due) <= set(issued):
        return None
    return not current.intersection(due)


class Operations:
    """Contiguous logical issue numbers, independent census and close notifications per checkpoint."""
    def __init__(self):
        self.last = 0
        self.live = ()

    def check(self, new, observed, ended, due):
        if not valid_ids(new) or any(x != self.last+i+1 for i, x in enumerate(new)):
            return None
        answer = custody(self.live + tuple(new), observed, ended, due)
        if answer is True:
            self.last += len(new)
            self.live = tuple(observed)
        return answer


@dataclass(frozen=True)
class Meter:
    ms: int
    handles: int
    threads: int
    private: int
    virtual: int
    gc2: int
    queue: int
    loops: int
    carry: int


def rising(values):
    """Preserve both original windows as observable events, including simultaneous hits."""
    return tuple(s for s in (1, 3) if len(values) >= 4*s+1 and
                 all(values[-1-i*s] > values[-1-(i+1)*s] for i in range(4)))


class CountHistory:
    """Project counts only. Even a complete projection cannot certify resource lifetimes."""
    def __init__(self):
        self.opening = self.prev = None
        self.recent = deque()
        self.raw = deque(maxlen=13)
        self.windows = self.crossings = 0
        self.bucket = []
        self.block = 0
        self.floors = deque(maxlen=3*max(GROUPS))
        self.flags = ()

    def add(self, ms, h):
        failed, missing = [], []
        if not nat(h) or not h:
            return [], ['handle-sample']
        if self.opening is None:
            if h >= 512:
                failed.append('startup')
        if h >= 640 or (self.opening is not None and h - self.opening[1] >= 192):
            failed.append('handle-budget')
        if not nat(ms):
            return failed, ['cadence']
        if self.prev is None:
            self.opening = (ms, h)
        elif not 0 < ms - self.prev[0] < 20_000:
            return failed, ['cadence']
        first_ms, base = self.opening
        self.raw.append(h)
        self.flags = rising(self.raw)
        self.windows += int(len(self.raw) >= 5) + int(len(self.raw) >= 13)
        self.crossings += len(self.flags)
        # No reset for connection, a collection, a single dip, or a log rotation.
        if self.prev and h - self.prev[1] >= 64:
            failed.append('handle-jump')
        while self.recent and ms - self.recent[0][0] > 60_000:
            self.recent.popleft()
        if self.recent and h - min(x[1] for x in self.recent) >= 96:
            failed.append('handle-minute')
        if len(self.recent) >= 24:
            return failed, ['sample-overflow']
        self.recent.append((ms, h))
        self.prev = (ms, h)
        index = (ms - first_ms) // BLOCK
        if index != self.block:
            if not 50 <= len(self.bucket) <= 72 or index != self.block + 1:
                return failed, ['incomplete-block']
            # Nearest-rank lower decile. A lone low outlier cannot erase a rise.
            self.floors.append(sorted(self.bucket)[(len(self.bucket)-1)//10])
            self.bucket.clear()
            self.block = index
            floors = list(self.floors)
            if floors[-1] - base >= 128:
                failed.append('high-floor')
            if len(floors) >= 3 and floors[-1] - floors[-2] >= 12 and floors[-2] - floors[-3] >= 12:
                failed.append('rising-floor')
            for size in GROUPS:
                if len(floors) < 3*size:
                    break
                # Slide by one block. Longer histories expose gradual drift below a single short window.
                start = len(floors) - 3*size
                a, b, c = (sorted(floors[i:i+size])[(size-1)//2]
                           for i in range(start, len(floors), size))
                if b-a >= 2 and c-b >= 2 and c-a >= 6:
                    failed.append('slow-drift')
                    break
        if len(self.bucket) >= 72:
            return failed, ['sample-overflow']
        self.bucket.append(h)
        return failed, missing


@dataclass(frozen=True)
class ManualExit:
    guest_logged_in: bool
    owner_requested: bool
    disconnect_ms: int  # relative to the first exit signal
    zero_since_ms: int  # beginning of the final continuously witnessed zero-session interval


class Observer:
    """Fail-closed reference over normalized evidence. No access to a running process."""
    resident_limit = 4
    completed_timers = False
    process_limits = (48, 192*MIB, 512*MIB)

    def __init__(self, server):
        self.server = server  # expected (PID, OS creation tick), bound by the supervisor at launch
        self.counts = CountHistory()
        self.ordinal = 0
        self.prior = None
        self.queues = [deque(maxlen=13) for _ in range(4)]
        self.stop = None
        self.closed = False

    def silence(self, age_ms):
        """External supervisor input even when no more rows arrive. No session time limit."""
        if self.closed:
            raise ValueError('closed observer')
        if not self.stop and (not nat(age_ms) or age_ms >= (20_000 if self.prior else 150_000)):
            self.stop = decide([], ['missing-heartbeat'])
        return self.stop

    def pulse(self, server, number, meter, town, facts):
        if self.closed:
            raise ValueError('closed observer')
        if self.stop:
            return self.stop
        failed, missing = check_facts(facts, REQUIRED)
        if (type(server) is not tuple or len(server) != 2 or not all(nat(x) and x for x in server)
                or server != self.server or not nat(number) or number != self.ordinal):
            missing.append('stream')
        if type(meter) is not Meter:
            missing.append('meter')
        else:
            if not all(nat(x) for x in vars(meter).values()) or not all(
                    (meter.handles, meter.private, meter.virtual, meter.threads)):
                missing.append('meter')
            if self.prior and nat(meter.gc2) and meter.gc2 < self.prior.gc2:
                missing.append('gc-counter')
            if self.prior and nat(meter.loops) and not meter.loops:
                failed.append('service-stopped')
            if nat(meter.carry) and meter.carry:
                failed.append('timer-carry')
            if any(nat(n) and n >= limit for n, limit in zip(
                    (meter.threads, meter.private, meter.virtual), self.process_limits)):
                failed.append('process-budget')
            if 'stream' not in missing:
                bad, gaps = self.counts.add(meter.ms, meter.handles)
                failed.extend(bad)
                missing.extend(gaps)
            if nat(meter.queue):
                self.queues[0].append(meter.carry if self.completed_timers else meter.queue)
            self.prior = meter
        if number == 0 and town is None:
            pass
        elif (number == 0 or type(town) is not tuple or len(town) != 3
              or not all(nat(v) and v <= self.resident_limit for v in town)):
            missing.append('town')
        else:
            for series, value in zip(self.queues[1:], town):
                series.append(value)
        for values, name in zip(self.queues, ('timers', 'waiting', 'routes', 'reserved')):
            if rising(values):
                failed.append(name)
        self.ordinal += 1
        decision = decide(failed, missing)
        if decision.state != State.NORMAL:
            self.stop = decision
        return decision

    def finish(self, reason, elapsed, facts, manual=None):
        """Independent teardown evidence. Never convert an earlier stop into a normal exit."""
        if self.closed:
            raise ValueError('duplicate close')
        self.closed = True
        failed, missing = check_facts(facts, EXIT)
        if reason in ('disconnect', 'child-fault', 'supervisor-fault'):
            failed.append(reason)
        elif reason == 'validation-limit':
            missing.append('no-manual-close')
        elif reason not in ('owner-close', 'safety-stop'):
            missing.append('unclassified-exit')
        if not self.prior or reason == 'safety-stop' and not self.stop:
            missing.append('no-prefix-or-cause')
        if not nat(elapsed):
            missing.append('cleanup-clock')
        elif elapsed > 20_000:
            failed.append('cleanup-timeout')
        if reason == 'owner-close':
            if (type(manual) is not ManualExit or manual.owner_requested is not True
                    or manual.guest_logged_in is not True):
                missing.append('unwitnessed-close')
            elif (not all(nat(x) for x in (elapsed, manual.disconnect_ms, manual.zero_since_ms))
                  or not manual.disconnect_ms <= manual.zero_since_ms <= elapsed - 6000):
                missing.append('unwitnessed-settle')
        if self.stop:
            (failed if self.stop.state == State.UNHEALTHY else missing).extend(self.stop.why)
        return decide(failed, missing)
