// Ports: the interfaces the core owns, one per outside service or package.
//
// An adapter in src/adapters implements a port, and the core and the features use only the
// port, so swapping the outside service means writing one new adapter. Import ports from
// here, this front door. src/adapters/README.md has a worked example.
export {};
