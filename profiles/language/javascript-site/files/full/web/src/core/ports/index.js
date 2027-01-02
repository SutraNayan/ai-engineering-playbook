// Ports: what the rules need from the outside, one per outside service or package.
//
// An adapter in src/adapters does what a port says, and the core and the features know only
// the port, so swapping the outside service means writing one new adapter.
// src/adapters/README.md has a worked example.
export {};
