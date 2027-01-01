// Ports: the interfaces the core owns, one per outside service or package.
//
// An adapter in src/adapters implements a port, and the core and the actions use only the
// port, so swapping the outside service means writing one new adapter.

/** The database. Values always travel next to the question, never inside its text. */
export interface Database {
  /** Ask `sql`, with $1, $2 and so on for `values`; the rows that come back. */
  query<Row>(sql: string, values?: readonly unknown[]): Promise<readonly Row[]>;
  close(): Promise<void>;
}
