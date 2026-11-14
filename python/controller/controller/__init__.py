"""Laptop controller for BiteCount Auto (DESIGN, UNTESTED on hardware).

Owns the Mega serial port, tails the Brain phone's receiver file, reads a
ready-made bearing feed and a mono audio trigger, and drives a small state
machine (SEARCH, TRIGGERED, APPROACH, ARRIVED, HOLD). Anything stale,
missing, malformed, or non-finite means HOLD. The interface it implements
is PROPOSED in docs/INTERFACES.md. Everything simulated is SYNTHETIC.
"""
