"""D-08 heartbeat relay of the e-stop MCU: line protocol and timer state machine.

Reference firmware (docs/protocols/week0-gate.md; appendix Table 8a S1; design D-08). The board
shim main.py feeds it the USB serial input, the S1 monitoring contact and the enabling pedal; it
returns the lines to print, and relay_on() is the level to drive. The relay is the D-08 backstop
only: the mushroom switch and the self-holding relay of S1 are hardware and never depend on it.

States: LATCHED (relay open; the boot state), ARMED (relay closed, timer idle) and RUNNING
(relay closed, timer running). Host lines: ARM (LATCHED -> ARMED, only with the contact closed),
HB (ARMED -> RUNNING; restarts the timer in RUNNING; ignored while LATCHED), HB,STOP (-> LATCHED)
and ? (status). No HB for timeout_ms in RUNNING, HB,STOP and a contact opening latch the relay
open; only ARM leaves LATCHED. MCU lines: M,<m>,EN,<e> and R,<state>,<reason> at start-up and
on every change; ARM and ? are answered by the M line and R,<state>,<reason>,<request>.

MicroPython subset (hardware/mcu/README.md): no imports, no f-strings, no annotations, no
decorators; str, list, int and bool operations only. Times are integer milliseconds from the
caller's clock; diff(a, b) is time.ticks_diff on the board, plain subtraction by default.
"""

LATCHED = "LATCHED"
ARMED = "ARMED"
RUNNING = "RUNNING"
LONGEST = 7  # len("HB,STOP"), the longest host line; a longer line is no command


def _minus(a, b):
    return a - b


def _bit(flag):
    if flag:
        return "1"
    return "0"


class Relay:
    def __init__(self, timeout_ms, diff=None):
        self.timeout_ms = timeout_ms
        self.diff = diff or _minus
        self.state = LATCHED
        self.reason = "BOOT"
        self.contact_closed = False
        self.pedal_held = False
        self.heartbeats = 0  # HB lines received in any state; the HB pin shows the lowest bit
        self.last_hb = 0
        self.buffer = ""

    def relay_on(self):
        return self.state != LATCHED

    def start(self, contact_closed, pedal_held):
        """The start-up lines, with the inputs read once by the shim."""
        self.contact_closed = contact_closed
        self.pedal_held = pedal_held
        return [self._inputs_line(), self._state_line("")]

    def inputs(self, contact_closed, pedal_held, now):
        """Report an input change; a contact opening latches the relay open."""
        out = []
        if contact_closed != self.contact_closed or pedal_held != self.pedal_held:
            opened = self.contact_closed and not contact_closed
            self.contact_closed = contact_closed
            self.pedal_held = pedal_held
            out.append(self._inputs_line())
            if opened and self.state != LATCHED:
                self._latch("CONTACT", out)
        return out

    def receive(self, chunk, now):
        """Check the timer first, then handle the characters of chunk (possibly empty)."""
        out = []
        if self.state == RUNNING and self.diff(now, self.last_hb) >= self.timeout_ms:
            self._latch("TIMEOUT", out)
        for char in chunk:
            if char == "\n":
                self._command(self.buffer.strip(), now, out)
                self.buffer = ""
            elif len(self.buffer) <= LONGEST:
                self.buffer = self.buffer + char
        return out

    def _command(self, line, now, out):
        if line == "HB":
            self.heartbeats = self.heartbeats + 1
            if self.state == ARMED:
                self.state = RUNNING
                self.reason = "HB"
                out.append(self._state_line(""))
            if self.state == RUNNING:
                self.last_hb = now
        elif line == "HB,STOP":
            if self.state != LATCHED:
                self._latch("STOP", out)
        elif line == "ARM" or line == "?":
            if line == "ARM" and self.state == LATCHED and self.contact_closed:
                self.state = ARMED
                self.reason = "ARM"
            out.append(self._inputs_line())
            out.append(self._state_line("," + line))

    def _latch(self, reason, out):
        self.state = LATCHED
        self.reason = reason
        out.append(self._state_line(""))

    def _inputs_line(self):
        return "M," + _bit(self.contact_closed) + ",EN," + _bit(self.pedal_held) + "\n"

    def _state_line(self, request):
        return "R," + self.state + "," + self.reason + request + "\n"
