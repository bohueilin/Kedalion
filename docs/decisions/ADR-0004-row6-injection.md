# ADR-0004: row-6 external inline disconnect

Status: owner decision D-E accepted; physical implementation unverified.

Table 8e row 6 removes the motor 2–3 lead while the forearm is supported. The owner
will build and verify an inline switch or connector in that lead, with its operating
point outside the Table 8a S4 exclusion zone (0.55 m from either base). No hand enters
a powered envelope. Links 3–6 are supported on the padded fixture before power. With the
S14 servo-4 injection, motors 3–6 stay powered and uncommandable after the motor 2–3 data
lead opens; the forearm settles only after the e-stop removes power. The appendix phrase
"links 3–6 lose power" is inconsistent with S14 and must not be used as the expected result.

Each trial uses a new supervised session and its S2 test, S11 supervising human holding
the e-stop, S4 zone and armed D-08 relay. Perform 20 sessions, one disconnect per session.
After the failed read, no goal is written, including during shutdown. HOLD must occur
within two loop ticks plus two configured read timeouts; FAULT_LATCHED within five ticks
(Table 8e row 6; Table 5). The host log records those reactions; it does not authenticate
wiring or prove the physical disconnect. Seal the fixture photos, continuity verification
with power off, and the owner's verification note with the procedure evidence.

Reconnect only after power is off. Every press or clean close requires MCU arm and the
ARM button before the next powered command. Procedure: ready for the owner, not executed.
