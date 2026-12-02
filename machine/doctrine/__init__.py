"""The Doctrine: the Machine's way of thinking, in its own language.

Everything that decides what the Machine says (when it speaks, which inputs it
listens to, how many calls of one kind a day may carry, how The Number and
Admin's One are chosen) is written in a small purpose-built language, in
data/v1/doctrine/current.doctrine. The engine reads its mind from there.

The Machine may rewrite its own Doctrine (evolve.py), inside Finch's restraints:
  - it may only change what the Doctrine marks as its own (MUTABLE); the rest is Admin's
  - it can never touch its tests, its evidence, the protocol or these restraints
  - every change must beat the current Doctrine blind, twice (a search half and a
    confirmation half of seasons it never saw), corrected for how many variants it tried
  - one change at most every 28 days, one step at a time
  - every change is versioned, timestamped, announced, and can be rolled back
"""
