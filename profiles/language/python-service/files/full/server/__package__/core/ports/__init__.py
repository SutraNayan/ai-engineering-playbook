"""Ports: the interfaces the core owns, one typing.Protocol per outside service.

An adapter in adapters/ implements a port, and the core and the actions use only the port,
so swapping the outside service means writing one new adapter. Import ports from here, this
front door. adapters/README.md has a worked example.
"""
