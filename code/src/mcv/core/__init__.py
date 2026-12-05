"""The constant core: a pure validation engine.

Imports only itself and the standard library. No clock, network, randomness, database, files or
environment variables. Every bank-specific fact arrives in the parsed ruleset.
"""

ENGINE_VERSION = "1.0.0"
